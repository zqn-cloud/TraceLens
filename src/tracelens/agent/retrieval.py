"""Deterministic evidence retrieval shared by TraceLens and the retrieval baseline.

The same function produces the *initial evidence set* for the TraceLens agent and for
the "one-shot + retrieval" baseline, so the only difference between those two workflows
is the iterative investigation loop.
"""
from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field

from ..tools.workspace import ToolError, Workspace

MAX_ITEMS = 12
MAX_ITEM_CHARS = 5000


@dataclass
class Evidence:
    id: str
    kind: str          # repo_map | traceback_frame | symbol_definition | test_source | search_hits | tool:<name>
    description: str
    content: str
    ref: str = ""

    def to_dict(self) -> dict:
        return {"id": self.id, "kind": self.kind, "description": self.description, "content": self.content, "ref": self.ref}


@dataclass
class EvidenceStore:
    items: list[Evidence] = field(default_factory=list)

    def add(self, kind: str, description: str, content: str, ref: str = "") -> Evidence:
        ev = Evidence(id=f"E{len(self.items) + 1}", kind=kind, description=description, content=content[:MAX_ITEM_CHARS], ref=ref)
        self.items.append(ev)
        return ev

    def ids(self) -> set[str]:
        return {e.id for e in self.items}

    def render(self, items: list[Evidence] | None = None, with_content: bool = True) -> str:
        items = items if items is not None else self.items
        out = []
        for e in items:
            head = f"[{e.id}] ({e.kind}) {e.description}" + (f" — {e.ref}" if e.ref else "")
            out.append(head + ("\n" + e.content if with_content else ""))
        return "\n\n".join(out) if out else "(no evidence yet)"

    def to_dict(self) -> list[dict]:
        return [e.to_dict() for e in self.items]


def _safe(ws: Workspace, fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except ToolError as e:
        return None
    except Exception:
        return None


def _traceback_targets(report: str) -> list[tuple[str, int]]:
    """Return (file, line) pairs referenced by Python tracebacks in the report."""
    out = []
    for m in re.finditer(r'File "([^"]+)", line (\d+)', report):
        f = m.group(1).replace("\\", "/")
        if f.startswith("C:") or "/lib/" in f or "site-packages" in f or "\\lib\\" in m.group(1):
            continue
        out.append((f, int(m.group(2))))
    seen, uniq = set(), []
    for t in out:
        if t not in seen:
            seen.add(t)
            uniq.append(t)
    return uniq


def _called_functions(report: str) -> list[str]:
    return list(dict.fromkeys(re.findall(r"^\s*in (\w+)\b", report, flags=re.M)))


def _module_names(report: str) -> list[str]:
    # unittest ids like test.test_utils.TestUtil.test_match_str ; pytest paths a/b.py::Class::test
    names = []
    for m in re.finditer(r"(?:^|\s)(?:python(?:3)? -m unittest \S+ |pytest )([\w./:]+)", report):
        names.append(m.group(1))
    return names


def initial_retrieval(ws: Workspace, bug_report: str, implicated_symbols: list[str] | None = None) -> EvidenceStore:
    store = EvidenceStore()
    listing = _safe(ws, ws.list_files, "", 300)
    if listing:
        store.add("repo_map", "Source files in the repository snapshot", listing.output)

    # 1. Frames of the traceback that point into the project.
    for f, line in _traceback_targets(bug_report)[:3]:
        start = max(1, line - 40)
        r = _safe(ws, ws.inspect_file, f, start, line + 15)
        if r:
            store.add("traceback_frame", f"Code around traceback frame at line {line}", r.output, ref=r.ref)

    # 2. Definitions of functions on the traceback.
    for name in _called_functions(bug_report)[:4]:
        found = _safe(ws, ws.find_symbol, name)
        if not found or found.output == "no definitions found":
            continue
        m = re.match(r"([^:]+):(\d+):", found.output)
        if m:
            r = _safe(ws, ws.inspect_file, m.group(1), int(m.group(2)), int(m.group(2)) + 80)
            if r:
                store.add("symbol_definition", f"Definition of {name}()", r.output, ref=r.ref)

    # 3. Test module and failing test body.
    for ident in _module_names(bug_report)[:2]:
        path = ident.split("::")[0]
        if not path.endswith(".py"):
            path = path.replace(".", "/") + ".py"
        test_name = ident.split("::")[-1].split(".")[-1]
        r = _safe(ws, ws.find_symbol, test_name)
        if r and r.output != "no definitions found":
            m = re.match(r"([^:]+):(\d+):", r.output)
            if m:
                body = _safe(ws, ws.inspect_file, m.group(1), max(1, int(m.group(2)) - 3), int(m.group(2)) + 60)
                if body:
                    store.add("test_source", f"Failing test {test_name}", body.output, ref=body.ref)

    # 4. Definitions / usages of symbols flagged by the issue analysis.
    for sym in (implicated_symbols or [])[:4]:
        r = _safe(ws, ws.find_symbol, sym)
        if r and r.output != "no definitions found":
            m = re.match(r"([^:]+):(\d+):", r.output)
            if m:
                body = _safe(ws, ws.inspect_file, m.group(1), int(m.group(2)), int(m.group(2)) + 80)
                if body:
                    store.add("symbol_definition", f"Definition of {sym}", body.output, ref=body.ref)
        else:
            hits = _safe(ws, ws.search_code, rf"\b{re.escape(sym)}\b", "*.py")
            if hits and hits.output != "no matches":
                store.add("search_hits", f"Usages of {sym}", hits.output)

    # De-duplicate identical content and cap the number of items.
    seen, dedup = set(), []
    for e in store.items:
        if e.content in seen:
            continue
        seen.add(e.content)
        dedup.append(e)
    store.items = dedup[:MAX_ITEMS]
    for i, e in enumerate(store.items, 1):
        e.id = f"E{i}"
    return store


def functions_in_file(path: str) -> list[tuple[str, int, int]]:
    """(name, start_line, end_line) for every top-level function/method in a Python file."""
    try:
        tree = ast.parse(open(path, encoding="utf-8", errors="replace").read())
    except (OSError, SyntaxError):
        return []
    out = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out.append((node.name, node.lineno, node.end_lineno or node.lineno))
    return out
