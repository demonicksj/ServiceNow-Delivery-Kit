"""Create a per-customer project wiki and update its task scope."""
from __future__ import annotations

import json
import os
import re
import shutil
from datetime import date
from pathlib import Path

from .knowledge import load_index, registry_path
from .notes import read_note
from .validate import CONFIG, SCOPES

_BAD = re.compile(r'[/\\:*?"<>|]')
_EMBED = re.compile(r"!\[\[([^\]|#]+\.svg)\]\]")


def sanitize(text: str) -> str:
    return re.sub(r"\s+", "-", _BAD.sub("", text).strip())


FOLDER_MAX = 48  # keeps 10-Plan paths under the Windows 260-character limit


def folder_name(customer: str, project: str) -> str:
    name = sanitize(f"{customer}-{project}")
    if len(name) > FOLDER_MAX:
        cut = name[:FOLDER_MAX]
        name = cut.rsplit("-", 1)[0] if "-" in cut else cut
    return name.rstrip("-.")


def _tbd(key: str) -> str:
    return f"[TBD: PM {key}]"


def _get(answers: dict, key: str) -> str:
    v = answers.get(key)
    return str(v) if v not in (None, "", []) else _tbd(key)


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.replace("\r\n", "\n").encode("utf-8"))


def _q(v: str) -> str:
    return '"' + str(v).replace("\\", "\\\\").replace('"', '\\"') + '"'


def _fm(pairs: list[tuple[str, str]]) -> str:
    lines = []
    for k, v in pairs:
        v = str(v)
        plain = v and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._/-]*", v) and not v.endswith(" ")
        lines.append(f"{k}: {v if plain else _q(v)}")
    return "---\n" + "\n".join(lines) + "\n---\n"


def _lc(items) -> set[str]:
    return {str(i).strip().lower() for i in (items or [])}


def _scope(task: dict, answers: dict) -> str:
    phases = _lc(answers.get("phases"))
    if phases and task["phase"].lower() not in phases:
        return "n/a"
    if task["workstream"].lower() in _lc(answers.get("workstreams_out")):
        return "n/a"
    return "in scope" if answers.get("sow_path") else "candidate"


def _people(answers: dict) -> dict[str, list[str]]:
    m: dict[str, list[str]] = {}
    for member in answers.get("team") or []:
        for role in member.get("roles") or []:
            names = m.setdefault(role.lower(), [])
            if member.get("name") and member["name"] not in names:
                names.append(member["name"])
    return m


def _assigned(roles: list[str], people: dict[str, list[str]]) -> list[str]:
    out: list[str] = []
    for r in roles:
        for n in people.get(r.lower()) or [r]:
            if n not in out:
                out.append(n)
    return out


def _lead(roles: list[str], people: dict[str, list[str]]) -> str:
    for r in roles:
        if people.get(r.lower()):
            return ", ".join(people[r.lower()])
    return roles[0] if roles else _tbd("owner")


def _copy(bundle: Path, rel: str, dest_root: Path, done: set[str]) -> None:
    """Copy bundle/<rel> (knowledge/...) to 90-Reference/<rel without knowledge/>."""
    if rel in done:
        return
    src = bundle / rel
    if not src.is_file():
        return
    sub = rel.split("/", 1)[1] if rel.startswith("knowledge/") else rel
    dst = dest_root / "90-Reference" / sub
    dst.parent.mkdir(parents=True, exist_ok=True)
    if src.suffix == ".md":
        _write(dst, src.read_bytes().decode("utf-8").lstrip("﻿"))
    else:
        shutil.copyfile(src, dst)
    done.add(rel)


def _task_note(t: dict, scope: str, answers: dict, people, copied_assets: dict[str, list[str]]) -> str:
    owner = _lead(t["raci"].get("R", []), people)
    approver = _lead(t["raci"].get("A", []), people)
    out = [_fm([("task_id", t["id"]), ("scope", scope), ("progress", "not started"),
                ("owner", owner), ("approver", approver)])]
    out.append(f"\n# {t['name']}\n\n")
    out.append(f"Source: [[{t['cell']}]] | Workstream: {t['workstream']} | Process: {t['process'] or 'n/a'}\n\n")
    out.append("## RACI\n\n| Role | Assigned |\n|---|---|\n")
    labels = {"R": "Responsible", "A": "Accountable", "C": "Consulted", "I": "Informed"}
    for k, label in labels.items():
        names = _assigned(t["raci"].get(k, []), people)
        out.append(f"| {label} | {', '.join(names) if names else 'None'} |\n")
    out.append("\n## Outputs\n\n")
    if t["outputs"]:
        for name, desc in t["outputs"]:
            out.append(f"- {name}" + (f": {desc}" if desc else "") + "\n")
    else:
        out.append("- None listed\n")
    assets = copied_assets.get(t["id"], [])
    out.append("\n## Assets\n\n")
    if assets:
        for a, linked in assets:
            out.append(f"- [[{a}]]\n" if linked else f"- {a}\n")
    else:
        out.append("- None\n")
    return "".join(out)


def init_wiki(answers: dict, bundle: Path, dest: Path) -> Path:
    bundle, dest = Path(bundle), Path(dest)
    customer, project = answers.get("customer"), answers.get("project")
    if not customer or not project:
        raise ValueError("answers need customer and project")
    root = dest / folder_name(customer, project)
    if root.exists():
        raise FileExistsError(str(root))
    idx = load_index(bundle)
    today = date.today().isoformat()
    for key, field in (("phases", "phase"), ("workstreams_out", "workstream")):
        valid = sorted({t[field] for t in idx["tasks"]})
        for v in answers.get(key) or []:
            if str(v).strip().lower() not in {x.lower() for x in valid}:
                raise ValueError(f"unknown {field} in {key}: {v!r}; valid: {', '.join(valid)}")
    products = answers.get("products") or []
    people = _people(answers)
    tasks = idx["tasks"]
    scopes = {t["id"]: _scope(t, answers) for t in tasks}

    # --- 90-Reference selection
    keys: list[str] = []
    notes = idx["notes"]
    for name, rel in notes.items():
        if rel.startswith(("knowledge/cells/", "knowledge/phases/")) or rel == "knowledge/roles.md":
            keys.append(rel)
    for name, rel in notes.items():
        if rel.startswith("knowledge/process-guides/") and rel.endswith(".md"):
            for p in products:
                if name.lower() == f"{p}-Process-Guide".replace(" ", "-").lower():
                    keys.append(rel)
                    for svg in _EMBED.findall((bundle / rel).read_text(encoding="utf-8")):
                        keys.append(f"knowledge/process-guides/diagrams/{svg}")
    asset_by_name = {a["name"]: a for a in idx["assets"]}
    active = {t["id"] for t in tasks if scopes[t["id"]] != "n/a"}
    selected_assets: set[str] = set()
    for a in idx["assets"]:
        if any(tid in active for tid in a["tasks"]):
            selected_assets.add(a["name"])
        elif a["kind"] == "workshop" and set(a["products"]) & set(products):
            selected_assets.add(a["name"])
    keys += [asset_by_name[n]["path"] for n in selected_assets]

    # --- write (root must not exist yet)
    root.mkdir(parents=True)
    done: set[str] = set()
    for rel in keys:
        _copy(bundle, rel, root, done)
    copied_names = {asset_by_name[n]["name"] for n in selected_assets
                    if asset_by_name[n]["path"] in done
                    and not re.search(r"[\]|#\\]", n)}

    by_task: dict[str, list] = {}
    for a in idx["assets"]:
        for tid in a["tasks"]:
            by_task.setdefault(tid, []).append((a["name"], a["name"] in copied_names))

    used: dict[str, set[str]] = {}
    for t in tasks:
        folder = sanitize(t["phase"])
        stem = sanitize(t["name"])
        taken = used.setdefault(folder, set())
        if stem.lower() in taken:
            stem = sanitize(f"{t['name']} ({t['process']})")
            n = 2
            base = stem
            while stem.lower() in taken:
                stem, n = f"{base}-{n}", n + 1
        taken.add(stem.lower())
        _write(root / "10-Plan" / folder / f"{stem}.md",
               _task_note(t, scopes[t["id"]], answers, people, by_task))

    for d in ("20-Deliverables", "30-Workshops"):
        (root / d).mkdir(exist_ok=True)
        _write(root / d / ".gitkeep", "")

    _project_notes(root, answers, today, scopes)
    _write(root / CONFIG, json.dumps({
        "bundle_version": idx.get("bundle_version", ""),
        "customer": customer, "project": project,
        "language": answers.get("language") or "en", "created": today,
    }, ensure_ascii=False, indent=2) + "\n")
    _register(customer, project, root)
    return root


def _project_notes(root: Path, a: dict, today: str, scopes: dict) -> None:
    p = root / "00-Project"
    fm = lambda title: _fm([("title", title), ("customer", a["customer"]), ("project", a["project"])])
    lst = lambda key: ("\n".join(f"- {x}" for x in a[key]) if a.get(key) else f"- {_tbd(key)}")
    _write(p / "Overview.md", fm("Overview") + f"""
# {a['customer']} - {a['project']}

| Field | Value |
|---|---|
| Customer | {a['customer']} |
| Industry | {_get(a, 'industry')} |
| Project | {a['project']} |
| Delivery model | {_get(a, 'delivery_model')} |
| SOW | {a.get('sow_path') or _tbd('sow_path')} |
| ServiceNow instance | {_get(a, 'instance')} |
| Release | {_get(a, 'release')} |
| Start date | {_get(a, 'start_date')} |
| Language | {a.get('language') or 'en'} |

See [[Scope]], [[Team-and-Roles]], [[Timeline]], [[Status]] and [[Decision-Log]].
""")
    _write(p / "Scope.md", fm("Scope") + f"""
# Scope

## Products

{lst('products')}

## Phases

{lst('phases')}

## Workstreams in scope

{lst('workstreams_in')}

## Workstreams out of scope

{lst('workstreams_out')}

Task scope is tracked per task note in `10-Plan`.
""")
    rows = "".join(f"| {m.get('name', _tbd('team name'))} | {m.get('side', _tbd('team side'))} | "
                   f"{', '.join(m.get('roles') or []) or _tbd('team roles')} |\n"
                   for m in a.get("team") or [])
    _write(p / "Team-and-Roles.md", fm("Team and Roles") + f"""
# Team and Roles

| Name | Side | Roles |
|---|---|---|
{rows or f"| {_tbd('team')} | | |" + chr(10)}""")
    pd = a.get("phase_dates") or {}
    trows = "".join(f"| {ph} | {pd.get(ph) or _tbd('phase date ' + ph)} |\n" for ph in a.get("phases") or [])
    _write(p / "Timeline.md", fm("Timeline") + f"""
# Timeline

Start date: {_get(a, 'start_date')}

| Phase | Date |
|---|---|
{trows or f"| {_tbd('phases')} | |" + chr(10)}""")
    _write(p / "Decision-Log.md", fm("Decision Log") + f"""
# Decision Log

## {today} - Wiki initialized

Project wiki created from the questionnaire answers.
""")
    phase = (a.get("phases") or [None])[0] or _tbd("phase")
    _write(p / "Status.md", _fm([
        ("title", "Status"), ("phase", phase), ("signal", "new"), ("signal_date", today),
        ("next_milestone_date", _tbd("next milestone date")),
        ("open_risks", _tbd("open risk count")), ("high_risks", _tbd("high risk count")),
        ("open_change_requests", _tbd("open CR count")),
        ("open_decisions", _tbd("open decision count")),
        ("next_action", _tbd("next action yes/no")), ("last_updated", today),
        ("loe_planned_hours", _tbd("LoE planned hours")), ("loe_actual_hours", _tbd("LoE actual hours")),
        ("acceptance_accepted", _tbd("acceptance accepted count")),
        ("acceptance_pending", _tbd("acceptance pending count")),
        ("gap_types", _tbd("gap types")),
    ]) + f"\n# Status\n\nSignal: new (since {today}). Update the fields above at each status review.\n")


def _register(customer: str, project: str, root: Path) -> None:
    reg = registry_path()
    data: dict = {"projects": []}
    try:
        loaded = json.loads(reg.read_text(encoding="utf-8-sig"))
        if isinstance(loaded, dict) and isinstance(loaded.get("projects"), list):
            data = loaded
    except (OSError, ValueError):
        pass
    path = str(root.resolve())
    data["projects"] = [e for e in data["projects"]
                        if not (isinstance(e, dict) and e.get("path") == path)]
    data["projects"].append({"customer": customer, "project": project, "path": path})
    reg.parent.mkdir(parents=True, exist_ok=True)
    tmp = reg.with_name(reg.name + ".tmp")
    tmp.write_bytes((json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    os.replace(tmp, reg)


def update_scope(root: Path, changes: dict, reason: str) -> None:
    root = Path(root)
    reason = re.sub(r"\s+", " ", str(reason or "")).strip()
    reason = re.sub(r"\[{2,}", "[", reason)
    reason = re.sub(r"\]{2,}", "]", reason)
    if not reason:
        raise ValueError("reason must not be empty")
    notes = {}
    for p in (root / "10-Plan").rglob("*.md"):
        tid = read_note(p).fm.get("task_id")
        if tid:
            notes[tid] = p
    for tid, scope in changes.items():
        if tid not in notes:
            raise ValueError(f"unknown task id: {tid}")
        if scope not in SCOPES:
            raise ValueError(f"invalid scope for {tid}: {scope!r}")
    log = root / "00-Project" / "Decision-Log.md"
    entries = []
    for tid, scope in changes.items():
        p = notes[tid]
        lines = p.read_bytes().decode("utf-8").replace("\r\n", "\n").split("\n")
        end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), len(lines))
        for i in range(1, end):
            if lines[i].startswith("scope:"):
                old = lines[i][len("scope:"):].strip().strip('"')
                lines[i] = f"scope: {scope}"
                break
        else:
            raise ValueError(f"no scope field in {p.name}")
        p.write_bytes("\n".join(lines).encode("utf-8"))
        entries.append(f"- {tid}: {old} -> {scope}")
    text = log.read_bytes().decode("utf-8").replace("\r\n", "\n") if log.exists() else "# Decision Log\n"
    text = text.rstrip("\n") + (
        f"\n\n## {date.today().isoformat()} - Scope update\n\nReason: {reason}\n\n"
        + "\n".join(entries) + "\n")
    _write(log, text)
