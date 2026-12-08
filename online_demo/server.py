"""Hosted live demo for TraceLens: one HTTP port, no external services.

The service serves a single page and a small JSON API. A *live* run executes the real
agent code from ``src/tracelens`` in this sandbox: it restores a snapshot of the buggy
repository, shows it the failure report, and streams every model call, tool call and
graph node to the page while the investigation runs. A *recorded* run is one of the
runs stored by the evaluation, replayed together with its rubric scores.

What is deliberately not shipped: the reference patches, so that neither a visitor nor a
probe executed by the agent can read the answer from disk.

The model key is read server-side from ``model-settings.env`` and never reaches the browser. Live runs
are limited by a queue of one worker, a per-client window and a daily budget.
"""
from __future__ import annotations

import json
import os
import queue
import re
import shutil
import subprocess
import sys
import tarfile
import threading
import time
import uuid
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent
# Model settings live server-side only, in a file that is not part of the source tree.
from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / "model-settings.env")
sys.path.insert(0, str(ROOT / "src"))

from tracelens.agent.graph import Limits, TraceLensAgent  # noqa: E402
from tracelens.baselines import run_one_shot, run_one_shot_retrieved  # noqa: E402
from tracelens.benchmark import VENVS_DIR, load_cases, run_tests, write_failure_report  # noqa: E402
from tracelens.llm import LLM, Usage, setting  # noqa: E402
from tracelens.reports import prepare  # noqa: E402
from tracelens.tools.workspace import Workspace  # noqa: E402

WEB = ROOT / "web"
SNAPSHOTS = ROOT / "snapshots"
RECORDED = ROOT / "recorded"
COMPAT = ROOT / "compat"

WORKFLOWS = ("tracelens", "one_shot", "one_shot_retrieved")
MODES = ("full", "symptom_only")
DAILY_CAP = int(os.environ.get("DEMO_DAILY_CAP", "60"))          # live model runs per day, all visitors together
IP_WINDOW = (int(os.environ.get("DEMO_IP_RUNS", "6")), 600)        # (runs, seconds) per client address
QUEUE_MAX = 3
RUNS_KEPT = 60
MAX_BODY = 4096
PROJECT_URL = os.environ.get("DEMO_PROJECT_URL", "https://zqn-cloud.github.io/TraceLens/")
REPO_URL = os.environ.get("DEMO_REPO_URL", "https://github.com/zqn-cloud/TraceLens")
_ID = re.compile(r"^[a-z0-9_-]{1,40}$")
KEY = setting("OPENAI_API_KEY")

CASES = {c.case_id: c for c in load_cases()}
STATE = {cid: {"checked": False, "live": False, "reason": ""} for cid in CASES}
SYMPTOMS: dict[str, str] = {}
# Cases that fail for the right reason under a modern interpreter, with the failure
# signature each must show here (written by scripts/check_live_cases.py).
LIVE_CASES = json.loads((ROOT / "live_cases.json").read_text(encoding="utf-8")) if (ROOT / "live_cases.json").exists() else {}
_ERROR_LINE = re.compile(r"^(?:E\s+)?([\w.]*(?:Error|Exception))\b:?\s*(.*)$")


def failure_signature(text: str) -> tuple[str, str]:
    for line in reversed(text.splitlines()):
        m = _ERROR_LINE.match(line.strip())
        if m:
            return m.group(1).split(".")[-1], m.group(2).strip()[:60]
    return "", ""


# --------------------------------------------------------------------------- environment


def _site_dirs() -> list[str]:
    """Package directories of the interpreter this server runs on (depended on by the case runs)."""
    return [p for p in sys.path if p and Path(p).is_dir() and (p.endswith("site-packages") or p.endswith("dist-packages"))]


def _interpreter(target: Path) -> Path | None:
    """The interpreter of a case environment, if it exists on this platform."""
    exe = target / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    return exe if exe.exists() else None


def _make_venv(target: Path) -> None:
    if _interpreter(target) is not None and (target / "pyvenv.cfg").exists():
        return
    if target.exists():
        # An environment built on another platform (the bundle may have been served elsewhere) is no use here.
        shutil.rmtree(target, ignore_errors=True)
    target.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run([sys.executable, "-m", "venv", "--system-site-packages", "--without-pip", str(target)],
                       capture_output=True, text=True, timeout=600)
    if r.returncode != 0:
        raise RuntimeError(f"could not create the case environment: {r.stderr[-300:]}")
    if os.name == "nt":
        site = target / "Lib" / "site-packages"
    else:
        site = next(target.glob("lib/python*/site-packages"))
    site.mkdir(parents=True, exist_ok=True)
    # The case runs must see the packages installed for this server.
    (site / "_tracelens_demo.pth").write_text("\n".join(_site_dirs()) + "\n", encoding="utf-8")
    for shim in COMPAT.glob("*.py"):
        shutil.copy(shim, site / shim.name)


def prepare_environments() -> None:
    """Give every case an interpreter directory, as the benchmark does with its per-case venvs."""
    shared = VENVS_DIR / "_shared"
    _make_venv(shared)
    for cid in CASES:
        link = VENVS_DIR / cid
        if _interpreter(link) is not None:
            continue
        try:
            os.symlink(shared, link)
        except (OSError, NotImplementedError):
            _make_venv(link)  # Windows without symlink rights: one more real environment


def _clear(dest: Path) -> bool:
    """Remove a directory, moving it aside if some entries refuse to disappear."""
    for _ in range(3):
        shutil.rmtree(dest, ignore_errors=True)
        if not dest.exists():
            return True
        time.sleep(0.5)
    try:
        os.replace(dest, dest.with_name(f"{dest.name}.stale-{time.time_ns()}"))
        return True
    except OSError:
        return False


def restore_workspace(case) -> None:
    """Put the pristine buggy snapshot back before an investigation (probes may write files)."""
    dest = case.workspace
    if dest.exists() and not _clear(dest):
        return  # cannot clean it: investigate the snapshot in place
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(SNAPSHOTS / f"{case.case_id}.tar.gz") as tf:
        try:
            tf.extractall(dest, filter="data")
        except TypeError:  # Python < 3.12
            tf.extractall(dest)


PINNED = ("needs the benchmark's pinned Python 3.8 setup (see the repository). "
          "Its recorded runs are still available.")


def check_case(case) -> None:
    """Reproduce one bug here. A case is live only if it fails here for the benchmark's reason:
    it must qualify under a modern interpreter (see scripts/check_live_cases.py) and its test
    must fail with the same exception type and message as in that check."""
    st = STATE[case.case_id]
    sig = LIVE_CASES.get(case.case_id)
    try:
        # Up to three attempts: a transient failure of the environment must not take a case offline.
        for attempt in range(3):
            restore_workspace(case)
            results = run_tests(case)
            failed = [r for r in results if not r.passed]
            got = failure_signature("\n".join(r.output for r in failed)) if failed else ("", "")
            if not sig:
                st["reason"] = "This case " + PINNED
                break
            if not failed:
                st["reason"] = ("The failing test passes in the hosted environment, so there is no bug to "
                                "investigate here. This case " + PINNED)
                break
            if got[0] == sig["type"] and got[1].startswith(sig["message"].strip()[:40]):
                # The report shown to the model is captured in this environment, so its
                # paths and messages match the code the tools can read.
                write_failure_report(case, results)
                st.update(live=True, reason="", detail="")
                break
            st["detail"] = f"attempt {attempt + 1}: exit codes {[r.returncode for r in failed]}, signature {got!r}"
            st["reason"] = (f"The test fails here with {got[0] or 'a different error'}: {got[1][:60]}, "
                            f"not with the benchmark's {sig['type']}. This case " + PINNED)
            time.sleep(1)
    except Exception as e:  # noqa: BLE001 - one broken case must not block the others
        st["reason"] = f"Could not be prepared in the hosted environment ({type(e).__name__}: {str(e)[:160]})."
    st["checked"] = True


def check_cases() -> None:
    # Candidates first, so the live cases are ready before the others are ruled out.
    for cid in sorted(CASES, key=lambda c: c not in LIVE_CASES):
        check_case(CASES[cid])


def recheck_candidates(rounds: int = 30, every: int = 20) -> None:
    """Keep giving a candidate that failed its check another chance (environment hiccups)."""
    for _ in range(rounds):
        time.sleep(every)
        todo = [CASES[c] for c in LIVE_CASES if not STATE[c]["live"]]
        if not todo:
            return
        for case in todo:
            check_case(case)


def load_symptoms() -> None:
    for cid in CASES:
        p = RECORDED / "full" / "tracelens" / f"{cid}.json"
        if not p.exists():
            continue
        report = json.loads(p.read_text(encoding="utf-8"))["run"].get("bug_report", "")
        sig = failure_signature(prepare(report, "symptom_only"))
        SYMPTOMS[cid] = (f"{sig[0]}: {sig[1]}" if sig[0] else "")[:170]


# --------------------------------------------------------------------------- live run


class LiveLLM(LLM):
    """The unchanged client, reporting each model call to the page."""

    def __init__(self, emit, **kw):
        super().__init__(**kw)
        self.emit = emit

    def _invoke(self, node, system, user, json_mode):
        self.emit({"type": "model", "node": node, "phase": "start"})
        try:
            out = super()._invoke(node, system, user, json_mode)
        except Exception as e:
            self.emit({"type": "model", "node": node, "phase": "error", "error": type(e).__name__})
            raise
        rec = self.usage.records[-1]
        self.emit({"type": "model", "node": node, "phase": "end", "latency_s": rec.latency_s, "tokens": rec.prompt_tokens + rec.completion_tokens})
        return out


class LiveWorkspace(Workspace):
    """The unchanged sandbox tools, reporting each tool call to the page."""

    def __init__(self, case, emit):
        super().__init__(case)
        self.emit = emit

    def call(self, tool, args):
        shown = json.dumps(args, ensure_ascii=False)
        self.emit({"type": "tool", "tool": str(tool), "args": shown[:300], "phase": "start"})
        try:
            res = super().call(tool, args)
        except Exception as e:
            self.emit({"type": "tool", "tool": str(tool), "phase": "error", "error": type(e).__name__})
            raise
        self.emit({"type": "tool", "tool": str(tool), "phase": "end", "ok": bool(res.ok), "duration_s": res.duration_s})
        return res


class LiveAgent(TraceLensAgent):
    """The unchanged graph, reporting each completed node to the page."""

    def __init__(self, *a, emit, **kw):
        super().__init__(*a, **kw)
        self.emit = emit

    def _step(self, node, summary, **extra):
        rec = super()._step(node, summary, **extra)
        ev = dict(rec)
        if node == "execute_tools":
            ev["evidence"] = self.store.to_dict()
        self.emit({"type": "step", **ev})
        return rec


def investigate(case, workflow: str, mode: str, emit) -> dict:
    restore_workspace(case)
    ws = LiveWorkspace(case, emit)
    report = prepare((case.dir / "bug_report.md").read_text(encoding="utf-8"), mode)
    emit({"type": "input", "report": report})
    usage = Usage()
    llm = LiveLLM(emit, usage=usage)
    if workflow == "tracelens":
        res = LiveAgent(ws, report, llm=llm, limits=Limits(), emit=emit).run(case.case_id)
    elif workflow == "one_shot":
        res = run_one_shot(ws, report, llm=llm)
    else:
        res = run_one_shot_retrieved(ws, report, llm=llm)
    data = res.to_dict()
    data.update({"model": llm.model_name, "timestamp": datetime.now().isoformat(timespec="seconds"),
                 "bug_report": report, "report_mode": mode, "attempts": 1, "live": True})
    return data


def _describe(exc: BaseException) -> str:
    """Error text with the chain of causes: a library's 'Connection error' alone says nothing."""
    parts, seen, cur = [], 0, exc
    while cur is not None and cur is not cur.__cause__ and cur is not cur.__context__ and seen < 4:
        parts.append(f"{type(cur).__name__}: {str(cur)[:300]}")
        cur = cur.__cause__ or cur.__context__
        seen += 1
    return " <- caused by ".join(parts)


class Manager:
    """One worker for all live runs, a per-client window and a daily budget."""

    def __init__(self):
        self.lock = threading.Lock()
        self.queue: queue.Queue = queue.Queue(maxsize=QUEUE_MAX)
        self.runs: dict[str, dict] = {}
        self.current: str | None = None
        self.day = date.today().isoformat()
        self.used = 0
        self.ip_runs: dict[str, list[float]] = {}
        threading.Thread(target=self._worker, daemon=True).start()

    def _roll_day(self) -> None:
        today = date.today().isoformat()
        if today != self.day:
            self.day, self.used, self.ip_runs = today, 0, {}

    def submit(self, cid: str, workflow: str, mode: str, ip: str):
        now = time.time()
        with self.lock:
            self._roll_day()
            recent = [t for t in self.ip_runs.get(ip, []) if now - t < IP_WINDOW[1]]
            if self.used >= DAILY_CAP:
                return 429, {"error": "The live demo has reached its budget of model runs for today. Recorded runs are still available."}
            if len(recent) >= IP_WINDOW[0]:
                return 429, {"error": f"Too many live runs from this address in a row (limit {IP_WINDOW[0]} per {IP_WINDOW[1] // 60} minutes). Try again shortly, or replay a recorded run."}
            if self.queue.qsize() >= QUEUE_MAX:
                return 409, {"error": "The live queue is full. Wait for the current investigation to finish and try again."}
            rid = uuid.uuid4().hex[:12]
            run = {"id": rid, "case": cid, "workflow": workflow, "mode": mode, "status": "queued",
                   "started_at": now, "finished_at": None, "events": [], "result": None, "error": None}
            self.runs[rid] = run
            recent.append(now)
            self.ip_runs[ip] = recent
            self.used += 1
            self._prune()
        self.queue.put(run)
        return 202, {"id": rid}

    def _prune(self) -> None:
        if len(self.runs) <= RUNS_KEPT:
            return
        for rid, run in sorted(self.runs.items(), key=lambda kv: kv[1]["started_at"]):
            if len(self.runs) <= RUNS_KEPT:
                break
            if rid != self.current and run["finished_at"] is not None:
                del self.runs[rid]

    def snapshot(self) -> dict:
        with self.lock:
            self._roll_day()
            return {"enabled": bool(KEY) and any(s["live"] for s in STATE.values()),
                    "checking": any(not s["checked"] for s in STATE.values()),
                    "running": self.current, "queued": self.queue.qsize(),
                    "used_today": self.used, "daily_cap": DAILY_CAP, "per_window": IP_WINDOW[0], "window_s": IP_WINDOW[1]}

    def _worker(self) -> None:
        while True:
            run = self.queue.get()
            # One investigation at a time: the snapshot a run works in belongs to one case.
            with self.lock:
                self.current = run["id"]
                run["status"] = "running"
            t0 = time.time()

            def emit(ev: dict) -> None:
                ev["t"] = round(time.time() - t0, 2)
                run["events"].append(ev)

            try:
                run["result"] = investigate(CASES[run["case"]], run["workflow"], run["mode"], emit)
                run["status"] = "done"
            except Exception as e:  # noqa: BLE001 - shown to the visitor, never fatal for the service
                run["error"] = _describe(e)[:900]
                run["status"] = "error"
            run["finished_at"] = time.time()
            with self.lock:
                self.current = None
            time.sleep(1)


MANAGER = Manager()


# --------------------------------------------------------------------------- HTTP


def _valid(value: str | None, allowed) -> bool:
    return bool(value) and _ID.match(value) and value in allowed


class Handler(BaseHTTPRequestHandler):
    server_version = "TraceLensDemo/1.0"

    def log_message(self, fmt, *args):  # keep the sandbox log small
        pass

    def _client_ip(self) -> str:
        fwd = self.headers.get("X-Forwarded-For", "")
        return (fwd.split(",")[0].strip() if fwd else "") or self.headers.get("X-Real-IP") or self.client_address[0]

    def _send(self, code: int, body: bytes, ctype: str = "application/json; charset=utf-8") -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code: int, obj) -> None:
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        if KEY and len(KEY) > 8:
            body = body.replace(KEY.encode("utf-8"), b"[redacted]")
        self._send(code, body)

    def _config(self) -> dict:
        cases = []
        for cid in sorted(CASES, key=lambda c: (CASES[c].project, CASES[c].bug_id)):
            c, st = CASES[cid], STATE[cid]
            cases.append({"id": cid, "project": c.project, "bug_id": c.bug_id, "symptom": SYMPTOMS.get(cid, ""),
                          "test": c.test_cmds[0], "live": st["live"], "checked": st["checked"], "reason": st["reason"],
                          "detail": st.get("detail", "")})
        return {"cases": cases, "workflows": list(WORKFLOWS), "modes": list(MODES), "model": setting("MODEL"),
                "live": MANAGER.snapshot(), "project_url": PROJECT_URL, "repo_url": REPO_URL,
                "python": sys.version.split()[0], "max_rounds": Limits().max_rounds, "max_tool_calls": Limits().max_tool_calls}

    def do_GET(self) -> None:  # noqa: N802
        u = urlparse(self.path)
        q = parse_qs(u.query)
        p = u.path
        try:
            if p in ("/", "/index.html"):
                return self._send(200, (WEB / "index.html").read_bytes(), "text/html; charset=utf-8")
            if p == "/healthz":
                return self._json(200, {"ok": True})
            if p == "/api/config":
                return self._json(200, self._config())
            if p == "/api/live":
                return self._json(200, MANAGER.snapshot())
            if p == "/api/recorded":
                mode, wf, cid = (q.get(k, [None])[0] for k in ("mode", "workflow", "case"))
                if not (_valid(mode, MODES) and _valid(wf, WORKFLOWS) and _valid(cid, CASES)):
                    return self._json(400, {"error": "unknown selection"})
                path = RECORDED / mode / wf / f"{cid}.json"
                if not path.exists():
                    return self._json(404, {"error": "no recorded run for this selection"})
                return self._json(200, json.loads(path.read_text(encoding="utf-8")))
            if p.startswith("/api/run/"):
                rid = p[len("/api/run/"):]
                if not _ID.match(rid):
                    return self._json(400, {"error": "bad run id"})
                run = MANAGER.runs.get(rid)
                if run is None:
                    return self._json(404, {"error": "this live run is no longer kept (the service may have restarted)"})
                try:
                    since = max(0, int(q.get("since", ["0"])[0]))
                except ValueError:
                    since = 0
                return self._json(200, {
                    "id": rid, "case": run["case"], "workflow": run["workflow"], "mode": run["mode"], "status": run["status"],
                    "started_at": run["started_at"], "finished_at": run["finished_at"], "error": run["error"],
                    "events": run["events"][since:], "result": run["result"] if run["finished_at"] else None,
                })
            return self._json(404, {"error": "not found"})
        except BrokenPipeError:
            pass
        except Exception as e:  # noqa: BLE001
            self._json(500, {"error": f"{type(e).__name__}: {str(e)[:300]}"})

    def do_POST(self) -> None:  # noqa: N802
        try:
            if urlparse(self.path).path != "/api/run":
                return self._json(404, {"error": "not found"})
            length = int(self.headers.get("Content-Length") or 0)
            if length <= 0 or length > MAX_BODY:
                return self._json(400, {"error": "bad request body"})
            req = json.loads(self.rfile.read(length) or b"{}")
            cid, wf, mode = req.get("case"), req.get("workflow"), req.get("mode")
            if not (_valid(cid, CASES) and _valid(wf, WORKFLOWS) and _valid(mode, MODES)):
                return self._json(400, {"error": "unknown selection"})
            st = STATE[cid]
            if not KEY:
                return self._json(503, {"error": "Live runs are switched off on this server."})
            if not st["checked"]:
                return self._json(409, {"error": "This case is still being checked in the hosted environment. Try again in a few seconds."})
            if not st["live"]:
                return self._json(409, {"error": st["reason"]})
            code, body = MANAGER.submit(cid, wf, mode, self._client_ip())
            return self._json(code, body)
        except Exception as e:  # noqa: BLE001
            self._json(500, {"error": f"{type(e).__name__}: {str(e)[:300]}"})


def main() -> None:
    port = int(os.environ.get("PORT", "8787"))

    def warm_up() -> None:
        try:
            prepare_environments()
        except Exception as e:  # noqa: BLE001
            for st in STATE.values():
                st.update(checked=True, live=False,
                          reason=f"The hosted environment could not be prepared ({type(e).__name__}: {str(e)[:160]}).")
            return
        check_cases()
        recheck_candidates()

    load_symptoms()
    threading.Thread(target=warm_up, daemon=True).start()
    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    server.daemon_threads = True
    print(f"TraceLens live demo listening on port {port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
