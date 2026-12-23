"""Deterministic scaffolds: deliverable files and workshop briefs."""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

from .knowledge import load_index, parse_asset
from .notes import parse_table, read_note
from .validate import find_root
from .wiki import _assigned, _fm, _lead, _write

_BAD = re.compile(r'[/\\:*?"<>|]')
FILL = "<!-- fill -->"


class AmbiguousQuery(Exception):
    def __init__(self, candidates: list[str]):
        super().__init__(", ".join(candidates))
        self.candidates = candidates


def match(query: str, names: list[str]) -> list[str]:
    q = query.strip().lower()
    for n in names:
        if n.lower() == q:
            return [n]
    words = q.split()
    hits = sorted({n for n in names if words and all(w in n.lower() for w in words)})
    if len(hits) > 1:
        starts = [n for n in hits if n.lower().startswith(q)]
        if len(starts) == 1:
            return starts
    if len(hits) == 1:
        return hits
    raise AmbiguousQuery(hits)


def _file_name(name: str) -> str:
    return re.sub(r"\s+", " ", _BAD.sub("", name)).strip()


def _hint(text: str) -> str:
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    while "--" in s:
        s = s.replace("--", "-")
    return s


def _team(root: Path) -> list[dict]:
    p = root / "00-Project" / "Team-and-Roles.md"
    if not p.is_file():
        return []
    out = []
    for row in parse_table(read_note(p).body):
        name = row.get("Name", "")
        if not name or name.startswith("[TBD"):
            continue
        roles = [r.strip() for r in row.get("Roles", "").split(",") if r.strip()]
        out.append({"name": name, "side": row.get("Side", ""), "roles": roles})
    return out


def _people(team: list[dict]) -> dict[str, list[str]]:
    m: dict[str, list[str]] = {}
    for member in team:
        for role in member["roles"]:
            names = m.setdefault(role.lower(), [])
            if member["name"] not in names:
                names.append(member["name"])
    return m


def _scopes(root: Path) -> dict[str, str]:
    out = {}
    for p in (root / "10-Plan").rglob("*.md"):
        fm = read_note(p).fm
        if fm.get("task_id"):
            out[fm["task_id"]] = fm.get("scope", "")
    return out


def _load_skeleton(bundle: Path, sk: dict) -> dict:
    return json.loads((bundle / "skeletons" / f"{sk['id']}.json").read_text(encoding="utf-8"))


def new_deliverable(root, query: str, bundle, today: date) -> Path:
    root, bundle = find_root(root), Path(bundle)
    idx = load_index(bundle)
    sks = idx["skeletons"]
    q = query.strip().lower()
    exact = [s for s in sks if s["name"].lower() == q]
    exact.sort(key=lambda s: s["source"] != "template")  # prefer template skeletons
    if exact and exact[0]["source"] != "template":
        # "project charter" -> "Project Charter Template" when that template exists
        tpl = [s for s in sks if s["source"] == "template" and s["name"].lower() == f"{q} template"]
        if tpl:
            exact = tpl
    if exact:
        pool, chosen = exact, [exact[0]["name"]]
    else:
        pool = [s for s in sks if s["source"] == "template"]
        try:
            chosen = match(query, [s["name"] for s in pool])
        except AmbiguousQuery as e:
            if e.candidates:
                raise
            pool = [s for s in sks if s["source"] == "derived"]
            chosen = match(query, [s["name"] for s in pool])
    sk = next(s for s in pool if s["name"] == chosen[0])
    data = _load_skeleton(bundle, sk)

    scopes = _scopes(root)
    tids = sk.get("task_ids") or []
    tid = next((t for want in ("in scope", "candidate") for t in tids if scopes.get(t) == want),
               tids[0] if tids else None)
    task = next((t for t in idx["tasks"] if t["id"] == tid), None)
    raci = task["raci"] if task else {}
    people = _people(_team(root))
    r_roles = raci.get("R", [])
    owner = _lead(r_roles, people)
    contributors: list[str] = []
    first = True
    for r in r_roles:
        if people.get(r.lower()) and first:
            first = False
            continue
        for n in _assigned([r], people):
            if n not in owner.split(", ") and n not in contributors:
                contributors.append(n)
    a_roles = raci.get("A", [])
    approver = ", ".join(_assigned(a_roles, people)) or "[TBD: approver]"
    sides = {r["name"].lower(): r["side"] for r in idx.get("roles", [])}
    side = "customer" if any(sides.get(r.lower()) == "customer" for r in a_roles) else "delivery"

    base = _file_name(sk["name"])
    d = root / "20-Deliverables"
    path = d / (f"{base}-{today.isoformat()}.md" if sk.get("recurring") else f"{base}.md")
    if path.exists():
        raise FileExistsError(str(path))
    fm = _fm([
        ("template", sk["name"]), ("task", tid or ""), ("skeleton", sk["source"]),
        ("owner", owner), ("contributors", ", ".join(contributors)), ("approver", approver),
        ("side", side), ("customer_signoff", ""), ("status", "draft"),
        ("validation", "pending"), ("review_score", ""),
        ("bundle_version", idx.get("bundle_version", "")), ("created", today.isoformat()),
    ])
    title = re.sub(r"\s+Template$", "", sk["name"], flags=re.I).strip() or sk["name"]
    out = [fm, f"\n# {title}\n"]
    for f in data["fields"]:
        hint = (f"<!-- what: {_hint(f.get('what'))}; filled by: {_hint(f.get('filled_by'))}; "
                f"source: {_hint(f.get('source'))}; template location: {_hint(f.get('template_location'))} -->")
        out.append(f"\n## {f['section']}\n<!-- field: {f['id']} -->\n{hint}\n{FILL}\n")
    _write(path, "".join(out))
    return path


_SECTIONS = [
    ("Objectives", "When to run it"),
    ("Attendees", "Who attends"),
    ("Pre-reads and preparation", "Preparation"),
    ("Agenda", "Agenda and facilitation"),
    ("Decisions and questions to capture", "Decisions and questions to capture"),
    ("Outputs", "Outputs and follow-up"),
]


def new_workshop_brief(root, query: str, bundle, today: date) -> Path:
    root, bundle = find_root(root), Path(bundle)
    idx = load_index(bundle)
    names = [a["name"] for a in idx["assets"] if a["kind"] == "workshop"]
    name = match(query, names)[0]
    asset = parse_asset(read_note(bundle / idx["notes"][name]))
    path = root / "30-Workshops" / f"{_file_name(name)}-brief.md"
    if path.exists():
        raise FileExistsError(str(path))
    team = _team(root)
    who = asset.workshop.get("Who attends", "").lower()
    picked = [m for m in team if any(r.lower() in who for r in m["roles"])] or team
    attendees = "\n".join(f"- {m['name']} - {', '.join(m['roles'])}" for m in picked)
    out = [_fm([("workshop", name), ("asset", name), ("status", "draft"),
                ("created", today.isoformat())]), f"\n# {name} - brief\n"]
    for title, key in _SECTIONS:
        out.append(f"\n## {title}\n")
        if title == "Attendees" and attendees:
            out.append(attendees + "\n")
        out.append(f"<!-- {_hint(asset.workshop.get(key, ''))} -->\n{FILL}\n")
    _write(path, "".join(out))
    return path
