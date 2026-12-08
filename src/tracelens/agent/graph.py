"""TraceLens LangGraph workflow.

    analyze_issue -> retrieve_evidence -> generate_hypotheses
        -> plan_investigation -> execute_tools -> evaluate_hypotheses
        -> (loop while budget allows and hypotheses are unresolved)
        -> write_report (with evidence-grounding audit)

Every node writes to a shared state; the loop is bounded by ``max_rounds`` and
``max_tool_calls``. The model never executes anything itself: it only chooses tool
calls, and every execution goes through the sandboxed workspace tools.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import TypedDict

from langgraph.graph import END, StateGraph

from ..llm import LLM, Usage
from ..schema import Diagnosis, DIAGNOSIS_SCHEMA
from ..tools.workspace import ToolError, ToolResult, Workspace, TOOL_SPECS
from . import prompts as P
from .retrieval import EvidenceStore, initial_retrieval


class AgentState(TypedDict, total=False):
    case_id: str
    bug_report: str
    analysis: dict
    evidence: list[dict]
    hypotheses: list[dict]
    hypothesis_log: list[dict]
    tool_calls: list[dict]
    round: int
    used_tools: int
    pending_actions: list[dict]
    observations: list[str]
    model_done: bool
    stop_reason: str
    report: dict
    audit: dict
    steps: list[dict]


@dataclass
class Limits:
    max_rounds: int = 6
    max_tool_calls: int = 20
    max_actions_per_round: int = 3
    max_hypotheses: int = 4


@dataclass
class RunResult:
    case_id: str
    workflow: str
    diagnosis: dict
    evidence: list[dict]
    hypotheses: list[dict]
    hypothesis_log: list[dict]
    tool_calls: list[dict]
    audit: dict
    usage: dict
    limits: dict
    stop_reason: str
    duration_s: float
    steps: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return self.__dict__.copy()


def _now() -> float:
    return time.time()


class TraceLensAgent:
    def __init__(self, workspace: Workspace, bug_report: str, llm: LLM | None = None, limits: Limits | None = None):
        self.ws = workspace
        self.bug_report = bug_report
        self.limits = limits or Limits()
        self.llm = llm or LLM()
        self.store = EvidenceStore()
        self.t0 = _now()
        self.steps: list[dict] = []

    # ------------------------------------------------------------------ helpers
    def _step(self, node: str, summary: str, **extra) -> dict:
        rec = {"node": node, "t": round(_now() - self.t0, 2), "summary": summary, **extra}
        self.steps.append(rec)
        return rec

    def _render_hypotheses(self, hyps: list[dict]) -> str:
        out = []
        for h in hyps:
            loc = h.get("fault_location") or {}
            loc_s = f"{loc.get('file', '?')}::{loc.get('function', '?')}" if isinstance(loc, dict) else str(loc)
            out.append(f"- {h.get('id')}: {h.get('statement') or h.get('revised_statement')} [location {loc_s}] status={h.get('status', 'untested')} confidence={h.get('confidence', '?')}")
        return "\n".join(out) if out else "(none)"

    def _cite(self, value) -> list[str]:
        ids = self.store.ids()
        if isinstance(value, str):
            value = [value]
        return [v for v in (value or []) if isinstance(v, str) and v in ids]

    # ------------------------------------------------------------------ nodes
    def analyze_issue(self, state: AgentState) -> dict:
        data = self.llm.json("analyze_issue", P.ISSUE_SYSTEM, P.ISSUE_USER.format(bug_report=self.bug_report))
        analysis = {
            "symptoms": [str(s) for s in data.get("symptoms", [])][:6],
            "expected_behavior": str(data.get("expected_behavior", "")),
            "implicated_symbols": [str(s) for s in data.get("implicated_symbols", [])][:8],
            "suspected_areas": [str(s) for s in data.get("suspected_areas", [])][:5],
            "repro_command": str(data.get("repro_command", "")),
        }
        self._step("analyze_issue", f"{len(analysis['symptoms'])} symptoms, symbols: {', '.join(analysis['implicated_symbols'][:4])}", analysis=analysis)
        return {"analysis": analysis}

    def retrieve_evidence(self, state: AgentState) -> dict:
        self.store = initial_retrieval(self.ws, self.bug_report, state["analysis"].get("implicated_symbols"))
        self._step("retrieve_evidence", f"{len(self.store.items)} evidence items retrieved", evidence_ids=[e.id for e in self.store.items])
        return {"evidence": self.store.to_dict()}

    def generate_hypotheses(self, state: AgentState) -> dict:
        data = self.llm.json(
            "generate_hypotheses", P.HYP_SYSTEM,
            P.HYP_USER.format(analysis=json.dumps(state["analysis"], indent=1), bug_report=self.bug_report,
                              evidence=self.store.render(), k_min=2, k_max=self.limits.max_hypotheses),
        )
        hyps = []
        for i, h in enumerate((data.get("hypotheses") or [])[: self.limits.max_hypotheses], 1):
            loc = h.get("fault_location") or {}
            hyps.append({
                "id": f"H{i}", "statement": str(h.get("statement", "")), "mechanism": str(h.get("mechanism", "")),
                "fault_location": {"file": str(loc.get("file", "")) if isinstance(loc, dict) else "", "function": str(loc.get("function", "")) if isinstance(loc, dict) else ""},
                "confidence": h.get("confidence", 0.5), "check": str(h.get("check", "")), "status": "untested",
                "evidence_for": [], "evidence_against": [],
            })
        log = [{"round": 0, "hypotheses": json.loads(json.dumps(hyps))}]
        self._step("generate_hypotheses", f"{len(hyps)} hypotheses: " + "; ".join(f"{h['fault_location']['file']}::{h['fault_location']['function']}" for h in hyps), hypotheses=hyps)
        return {"hypotheses": hyps, "hypothesis_log": log, "round": 0, "used_tools": 0}

    def plan_investigation(self, state: AgentState) -> dict:
        tools = "\n".join(f"- {t['name']}({', '.join(t['args'])}): {t['what']}" for t in TOOL_SPECS)
        user = P.PLAN_USER.format(
            analysis=json.dumps(state["analysis"], indent=1), hypotheses=self._render_hypotheses(state["hypotheses"]),
            evidence=self.store.render(), round=state["round"] + 1, max_rounds=self.limits.max_rounds,
            used=state["used_tools"], max_tools=self.limits.max_tool_calls, max_actions=self.limits.max_actions_per_round,
        )
        data = self.llm.json("plan_investigation", P.PLAN_SYSTEM.format(tools=tools), user)
        return {"pending_actions": (data.get("actions") or [])[: self.limits.max_actions_per_round]}

    def execute_tools(self, state: AgentState) -> dict:
        actions = state.get("pending_actions", [])
        budget = self.limits.max_tool_calls - state["used_tools"]
        seen = {(c["tool"], json.dumps(c["args"], sort_keys=True)) for c in state["tool_calls"]}
        pairs: list[tuple[dict, ToolResult]] = []
        for a in actions:
            tool, args = a.get("tool"), a.get("args") or {}
            if not isinstance(args, dict):
                args = {}
            if len(pairs) >= budget:
                pairs.append((a, ToolResult("budget", {}, False, f"tool-call budget ({self.limits.max_tool_calls}) exhausted", 0.0)))
                continue
            key = (tool, json.dumps(args, sort_keys=True))
            if key in seen:
                pairs.append((a, ToolResult(str(tool), args, False, "skipped: this exact call was already made", 0.0)))
                continue
            seen.add(key)
            t0 = _now()
            try:
                res = self.ws.call(tool, args)
            except ToolError as e:
                res = ToolResult(str(tool), args, False, f"tool error: {e}", round(_now() - t0, 3))
            except TypeError as e:
                res = ToolResult(str(tool), args, False, f"invalid arguments: {e}", round(_now() - t0, 3))
            res.duration_s = round(_now() - t0, 3)
            pairs.append((a, res))
        calls, obs = [], []
        for a, res in pairs:
            rec = res.to_dict()
            rec.update({"rationale": a.get("rationale", ""), "prediction": a.get("prediction", ""), "hypothesis_id": a.get("hypothesis_id", ""), "round": state["round"] + 1})
            calls.append(rec)
            if res.tool != "budget":
                ev = self.store.add(f"tool:{res.tool}", f"{res.tool}({json.dumps(res.args)}) -> {'ok' if res.ok else 'failed'}", res.output, ref=res.ref)
                obs.append(f"[{ev.id}] from {a.get('hypothesis_id', '?')}: {ev.description}\nrationale: {a.get('rationale', '')}\nprediction: {a.get('prediction', '')}\n{ev.content}")
        executed = len([c for c in calls if c["tool"] != "budget"])
        self._step("execute_tools", f"round {state['round'] + 1}: " + ", ".join(f"{c['tool']}({'ok' if c['ok'] else 'fail'})" for c in calls), tool_calls=calls)
        return {"tool_calls": state["tool_calls"] + calls, "observations": obs, "used_tools": state["used_tools"] + executed, "evidence": self.store.to_dict()}

    def evaluate_hypotheses(self, state: AgentState) -> dict:
        index = "\n".join(f"[{e.id}] {e.description}" for e in self.store.items)
        user = P.EVAL_USER.format(bug_report=self.bug_report, hypotheses=self._render_hypotheses(state["hypotheses"]),
                                  observations="\n\n".join(state["observations"]) or "(none)", evidence_index=index)
        data = self.llm.json("evaluate_hypotheses", P.EVAL_SYSTEM, user)
        by_id = {h["id"]: dict(h) for h in state["hypotheses"]}
        for upd in data.get("hypotheses", []):
            hid = str(upd.get("id", ""))
            if hid not in by_id:
                continue
            h = by_id[hid]
            status = str(upd.get("status", "untested")).lower()
            if status not in {"supported", "contradicted", "revised", "untested"}:
                status = "untested"
            h["status"] = status
            h["reasoning"] = str(upd.get("reasoning", ""))
            h["evidence_for"] = self._cite(upd.get("evidence_for"))
            h["evidence_against"] = self._cite(upd.get("evidence_against"))
            if status == "revised":
                rl = upd.get("revised_location") or {}
                h["revised_statement"] = str(upd.get("revised_statement") or h["statement"])
                if isinstance(rl, dict) and rl.get("file"):
                    h["fault_location"] = {"file": str(rl.get("file", "")), "function": str(rl.get("function", ""))}
        hyps = list(by_id.values())
        n = len(hyps)
        for new in (data.get("new_hypotheses") or [])[: max(0, self.limits.max_hypotheses - n)]:
            n += 1
            loc = new.get("fault_location") or {}
            hyps.append({"id": f"H{n}", "statement": str(new.get("statement", "")), "mechanism": str(new.get("mechanism", "")),
                         "fault_location": {"file": str(loc.get("file", "")) if isinstance(loc, dict) else "", "function": str(loc.get("function", "")) if isinstance(loc, dict) else ""},
                         "confidence": new.get("confidence", 0.4), "check": str(new.get("check", "")), "status": "untested",
                         "evidence_for": [], "evidence_against": [], "reasoning": "added during investigation"})
        supported = [h for h in hyps if h["status"] == "supported" and h["evidence_for"]]
        done = bool(data.get("done")) and bool(supported)
        if bool(data.get("done")) and not supported:
            done = False  # the model claims completion without any supported hypothesis: keep investigating
        rnd = state["round"] + 1
        log = state["hypothesis_log"] + [{"round": rnd, "hypotheses": json.loads(json.dumps(hyps)), "next_step": str(data.get("next_step", ""))}]
        self._step("evaluate_hypotheses", f"round {rnd}: " + ", ".join(f"{h['id']}={h['status']}" for h in hyps) + (" — done" if done else ""), hypotheses=hyps)
        return {"hypotheses": hyps, "hypothesis_log": log, "round": rnd, "model_done": done}

    def _continue(self, state: AgentState) -> str:
        if state.get("model_done"):
            return "write_report"
        if state["round"] >= self.limits.max_rounds:
            return "write_report"
        if state["used_tools"] >= self.limits.max_tool_calls:
            return "write_report"
        if not state.get("observations"):
            return "write_report"  # nothing new was observed: further planning cannot help
        return "plan_investigation"

    def write_report(self, state: AgentState) -> dict:
        if state.get("model_done"):
            reason = "agent converged on a supported hypothesis"
        elif state["round"] >= self.limits.max_rounds:
            reason = f"round limit ({self.limits.max_rounds}) reached"
        else:
            reason = f"tool-call limit ({self.limits.max_tool_calls}) reached"
        hyps = self._render_hypotheses(state["hypotheses"])
        ev = self.store.render()
        audit = {"attempts": 0, "invalid_citations": [], "dropped": []}
        data: dict = {}
        for attempt in range(2):
            feedback = "None" if attempt == 0 else f"Your previous report cited evidence ids that do not exist: {audit['invalid_citations']}. Cite only the ids listed above."
            data = self.llm.json("write_report", P.REPORT_SYSTEM_AGENT, P.REPORT_USER_AGENT.format(bug_report=self.bug_report, hypotheses=hyps, evidence=ev, audit=feedback))
            audit["attempts"] += 1
            cited = [str(c.get("evidence_id", "")) for c in (data.get("evidence") or []) if isinstance(c, dict)]
            audit["total_citations"] = len(cited)
            audit["invalid_citations"] = [c for c in cited if c not in self.store.ids()]
            if not audit["invalid_citations"]:
                break
        # Final guard: never let a non-existent id into the report.
        kept = [c for c in (data.get("evidence") or []) if isinstance(c, dict) and str(c.get("evidence_id", "")) in self.store.ids()]
        audit["dropped"] = [c for c in (data.get("evidence") or []) if c not in kept]
        data["evidence"] = kept
        audit["valid_citations"] = len(kept)
        audit["groundedness"] = round(len(kept) / audit["total_citations"], 3) if audit["total_citations"] else 0.0
        diag: Diagnosis = Diagnosis.from_llm(data)
        report = diag.model_dump()
        self._step("write_report", f"{report['fault_location']['file']}::{report['fault_location']['function']} (confidence {report['confidence']})", report=report)
        return {"report": report, "audit": audit, "stop_reason": reason}

    # ------------------------------------------------------------------ graph
    def build(self):
        g = StateGraph(AgentState)
        g.add_node("analyze_issue", self.analyze_issue)
        g.add_node("retrieve_evidence", self.retrieve_evidence)
        g.add_node("generate_hypotheses", self.generate_hypotheses)
        g.add_node("plan_investigation", self.plan_investigation)
        g.add_node("execute_tools", self.execute_tools)
        g.add_node("evaluate_hypotheses", self.evaluate_hypotheses)
        g.add_node("write_report", self.write_report)
        g.set_entry_point("analyze_issue")
        g.add_edge("analyze_issue", "retrieve_evidence")
        g.add_edge("retrieve_evidence", "generate_hypotheses")
        g.add_edge("generate_hypotheses", "plan_investigation")
        g.add_edge("plan_investigation", "execute_tools")
        g.add_edge("execute_tools", "evaluate_hypotheses")
        g.add_conditional_edges("evaluate_hypotheses", self._continue, {"plan_investigation": "plan_investigation", "write_report": "write_report"})
        g.add_edge("write_report", END)
        return g.compile()

    def run(self, case_id: str) -> RunResult:
        app = self.build()
        final: AgentState = app.invoke({"case_id": case_id, "bug_report": self.bug_report, "tool_calls": [], "hypothesis_log": []}, config={"recursion_limit": 100})
        return RunResult(
            case_id=case_id, workflow="tracelens", diagnosis=final["report"], evidence=self.store.to_dict(),
            hypotheses=final["hypotheses"], hypothesis_log=final["hypothesis_log"], tool_calls=final["tool_calls"],
            audit={**final["audit"], "limits": self.limits.__dict__}, usage=self.llm.usage.to_dict(), limits=self.limits.__dict__,
            stop_reason=final["stop_reason"], duration_s=round(_now() - self.t0, 1), steps=self.steps,
        )


def run_tracelens(workspace: Workspace, bug_report: str, llm: LLM | None = None, limits: Limits | None = None) -> RunResult:
    agent = TraceLensAgent(workspace, bug_report, llm=llm, limits=limits)
    return agent.run(workspace.case.case_id)
