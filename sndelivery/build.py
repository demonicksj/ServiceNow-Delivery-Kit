"""Build the knowledge bundle (notes, skeletons, index.json) from the vault."""
from __future__ import annotations

import json
import shutil
import sys
from dataclasses import asdict
from pathlib import Path

from . import __version__
from .knowledge import PRODUCTS, parse_asset, parse_cell
from .notes import read_note, slug, wikilinks, parse_table, sections
from .skeleton import from_task, from_template, is_recurring


def _warn(msg: str) -> None:
    print("warning: " + msg, file=sys.stderr)


def _copy_note(src: Path, dest: Path) -> None:
    """Copy a note with BOM stripped and CRLF normalised to LF."""
    text = src.read_bytes().decode("utf-8").lstrip("﻿")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(text.encode("utf-8"))


def _write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    path.write_bytes(text.encode("utf-8"))


def _md(d: Path) -> list[Path]:
    return sorted(d.glob("*.md"), key=lambda p: p.name) if d.is_dir() else []


def _parse_roles(note) -> list[dict]:
    sec = sections(note.body, 2).get("Customer side vs delivery team", "")
    sides = {"customer": "customer", "delivery team": "delivery", "both (paired)": "both"}
    roles = []
    for row in parse_table(sec):
        cols = list(row.values())
        if len(cols) < 2:
            continue
        side = sides.get(cols[0].strip().lower())
        if side is None:
            continue
        for target, anchor, alias in wikilinks(cols[1]):
            roles.append({"name": alias or anchor or target, "side": side})
    return roles


def build(vault: Path, out: Path) -> dict:
    vault, out = Path(vault), Path(out)
    for sub in ("knowledge", "skeletons"):
        if (out / sub).exists():
            shutil.rmtree(out / sub)
    notes_map: dict[str, str] = {}

    def copy(src: Path, rel: str) -> None:
        _copy_note(src, out / rel)
        notes_map[src.stem] = rel

    # cells, phases/workstreams, roles
    cells, others = [], []
    for p in _md(vault):
        n = p.name
        if n.startswith(("Phase-", "Workstream-")):
            copy(p, f"knowledge/phases/{n}")
        elif n == "Now-Create-Roles.md":
            copy(p, "knowledge/roles.md")
        elif "_" in n:
            cells.append(p)
            copy(p, f"knowledge/cells/{n}")
        else:
            others.append(n)
    for n in others:
        _warn(f"unclassified note skipped: {n}")

    # process guides and diagrams
    pg = vault / "Process-Guides"
    for p in _md(pg):
        copy(p, f"knowledge/process-guides/{p.name}")
    diagrams = pg / "diagrams"
    if diagrams.is_dir():
        (out / "knowledge/process-guides/diagrams").mkdir(parents=True, exist_ok=True)
        for p in sorted(diagrams.glob("*.svg"), key=lambda p: p.name):
            shutil.copyfile(p, out / "knowledge/process-guides/diagrams" / p.name)

    # tasks
    tasks, seen = [], set()
    for p in cells:
        for t in parse_cell(read_note(p)):
            if t.id in seen:
                t.id = t.id + "--" + slug(t.process)
                _warn(f"duplicate task id renamed: {t.id}")
            seen.add(t.id)
            tasks.append(t)

    # assets
    assets, template_sk = [], []
    for p in _md(vault / "Assets"):
        rel = f"knowledge/assets/{p.name}"
        copy(p, rel)
        a = parse_asset(read_note(p))
        for tid in a.tasks:
            if tid not in seen:
                _warn(f"asset '{a.name}' links to unknown task '{tid}'")
        assets.append((a, rel))
        if a.kind == "template":
            template_sk.append(from_template(a))

    # derived skeletons for outputs no template covers
    covered = {s["id"] for s in template_sk}
    derived: dict[str, dict] = {}
    for t in tasks:
        for name, _ in t.outputs:
            sid = slug(name)
            if not sid or sid in covered:
                continue
            if sid in derived:
                if t.id not in derived[sid]["task_ids"]:
                    derived[sid]["task_ids"].append(t.id)
            else:
                derived[sid] = from_task(t, name)
    skeletons = template_sk + [derived[k] for k in sorted(derived)]
    for s in skeletons:
        _write_json(out / "skeletons" / f"{s['id']}.json", s)

    roles = []
    roles_path = vault / "Now-Create-Roles.md"
    if roles_path.exists():
        roles = _parse_roles(read_note(roles_path))
    else:
        _warn("Now-Create-Roles.md not found")

    index = {
        "bundle_version": __version__ or "0.1.0",
        "built_from": Path(vault).name,
        "notes": dict(sorted(notes_map.items())),
        "tasks": [asdict(t) for t in tasks],
        "assets": [
            {"name": a.name, "path": rel, "format": a.format, "kind": a.kind,
             "tasks": a.tasks, "products": a.products}
            for a, rel in assets
        ],
        "skeletons": [
            {"id": s["id"], "name": s["name"], "source": s["source"], "asset": s["asset"],
             "task_ids": s["task_ids"], "recurring": s["recurring"]}
            for s in skeletons
        ],
        "roles": roles,
        "products": list(PRODUCTS),
    }
    _write_json(out / "index.json", index)
    return {"tasks": len(tasks), "assets": len(assets),
            "template_skeletons": len(template_sk), "derived_skeletons": len(derived)}
