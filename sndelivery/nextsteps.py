"""Tell the PM which tasks come next, what is missing, and what needs a scope decision."""
from __future__ import annotations

from pathlib import Path

from .knowledge import bundle_root, load_index
from .notes import read_note
from .validate import find_root

PHASES = ("Get started", "Initiate", "Plan", "Execute", "Deliver", "Close")


def _plan(root: Path) -> dict[str, dict]:
    out = {}
    for p in sorted((root / "10-Plan").rglob("*.md")):
        fm = read_note(p).fm
        if fm.get("task_id"):
            out[fm["task_id"]] = fm
    return out


def _delivered(root: Path) -> set[tuple[str, str]]:
    """(template name lower-case, task id) of every deliverable in 20-Deliverables."""
    out = set()
    d = root / "20-Deliverables"
    if d.is_dir():
        for p in d.rglob("*.md"):
            if p.name.endswith(".review.md"):
                continue
            fm = read_note(p).fm
            if fm.get("template") and fm.get("task"):
                out.add((str(fm["template"]).strip().lower(), str(fm["task"]).strip()))
    return out


def next_steps(root, phase: str | None = None) -> dict:
    root = find_root(root)
    idx = load_index(bundle_root())
    if phase is not None:
        match = [p for p in PHASES if p.lower() == str(phase).strip().lower()]
        if not match:
            raise ValueError(f"unknown phase: {phase!r}; valid: {', '.join(PHASES)}")
        phase = match[0]
    plan = _plan(root)
    tasks = [t for t in idx["tasks"] if t["id"] in plan]  # index order; skip missing notes

    def scope(t): return plan[t["id"]].get("scope", "")
    def progress(t): return plan[t["id"]].get("progress", "")

    if phase is None:
        for want in (lambda t: scope(t) == "in scope" and progress(t) != "done",
                     lambda t: scope(t) == "candidate"):
            hit = [t["phase"] for t in tasks if want(t) and t["phase"] in PHASES]
            if hit:
                phase = min(hit, key=PHASES.index)
                break
    result = {"phase": phase, "next_tasks": [], "missing_deliverables": [],
              "needs_scope_decision": []}
    if phase is None:
        return result
    cur = [t for t in tasks if t["phase"] == phase]
    result["next_tasks"] = [
        {"task_id": t["id"], "name": t["name"], "owner": plan[t["id"]].get("owner", "")}
        for t in cur if scope(t) == "in scope" and progress(t) != "done"]
    delivered = _delivered(root)
    missing = []
    for t in cur:
        if scope(t) != "in scope":
            continue
        sks = [sk for sk in idx["skeletons"] if t["id"] in (sk.get("task_ids") or [])]
        templates = {sk["name"].lower() for sk in sks if sk.get("source") == "template"}
        for sk in sks:
            if sk.get("source") == "derived" and f"{sk['name'].lower()} template" in templates:
                continue  # the template skeleton covers it
            if (sk["name"].lower(), t["id"]) in delivered:
                continue
            missing.append({"task_id": t["id"], "skeleton": sk["name"]})
    result["missing_deliverables"] = sorted(missing, key=lambda m: (m["task_id"], m["skeleton"]))
    result["needs_scope_decision"] = [t["id"] for t in cur if scope(t) == "candidate"]
    return result


def render(res: dict) -> str:
    def bullets(items):
        return items or ["- None"]
    lines = [f"# Next steps — {res['phase'] or 'none'}", "", "## Next tasks", ""]
    lines += bullets([f"- {t['task_id']}: {t['name']} (owner: {t['owner']})" for t in res["next_tasks"]])
    lines += ["", "## Missing deliverables", ""]
    lines += bullets([f"- {m['task_id']}: {m['skeleton']}" for m in res["missing_deliverables"]])
    lines += ["", "## Needs scope decision", ""]
    lines += bullets([f"- {t}" for t in res["needs_scope_decision"]])
    return "\n".join(lines) + "\n"
