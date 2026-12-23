"""Knowledge model: tasks from cell notes, assets from asset notes."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from .notes import Note, parse_table, sections, slug, wikilinks

PRODUCTS = [
    "Incident Management", "Major Incident Management", "Problem Management",
    "Change Management", "Release Management", "Knowledge Management",
    "Service Catalog and Request Management", "CMDB", "Discovery",
    "Employee Center", "Walk-Up Experience",
]


@dataclass
class Task:
    id: str
    phase: str
    workstream: str
    process: str
    name: str
    cell: str
    raci: dict[str, list[str]] = field(default_factory=dict)
    how: list[str] = field(default_factory=list)
    inputs: dict[str, list[str]] = field(default_factory=dict)
    outputs: list[tuple[str, str]] = field(default_factory=list)


@dataclass
class Asset:
    name: str
    path: Path
    format: str
    kind: str
    tasks: list[str] = field(default_factory=list)
    products: list[str] = field(default_factory=list)
    field_guide: list[dict] = field(default_factory=list)
    quality_checklist: list[str] = field(default_factory=list)
    workshop: dict[str, str] = field(default_factory=dict)


def _blocks(text: str) -> dict[str, list[str]]:
    """Split task text into blocks keyed by a `**Label**` line."""
    out: dict[str, list[str]] = {}
    cur = None
    for line in text.split("\n"):
        m = re.fullmatch(r"\s*\*\*(.+?)\*\*\s*", line)
        if m:
            cur = m.group(1)
            out[cur] = []
        elif cur is not None:
            out[cur].append(line)
    return out


def _split_csv(text: str) -> list[str]:
    """Split on commas outside parentheses."""
    parts, depth, buf = [], 0, []
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        if ch == "," and depth == 0:
            parts.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    parts.append("".join(buf))
    return [p.strip() for p in parts if p.strip()]


def _is_none(text: str) -> bool:
    return text.strip().lower().rstrip(".") in ("", "none", "none listed")


def _bullets(text: str) -> list[str]:
    return [m.group(1).strip() for m in re.finditer(r"^\s*[-*]\s+(.*\S)\s*$", text, re.M)]


def _parse_raci(lines: list[str]) -> dict[str, list[str]]:
    rows = parse_table("\n".join(lines))
    row = rows[0] if rows else {}
    keys = {"R": "Responsible", "A": "Accountable", "C": "Consulted", "I": "Informed"}
    return {k: ([] if _is_none(row.get(col, "")) else _split_csv(row[col])) for k, col in keys.items()}


def _parse_inputs(lines: list[str]) -> dict[str, list[str]]:
    res: dict[str, list[str]] = {"project": [], "organization": [], "assets": []}
    cur = None
    for line in lines:
        m = re.match(r"^(\s*)[-*]\s+(.*\S)\s*$", line)
        if not m:
            continue
        indent, text = len(m.group(1)), m.group(2)
        lm = re.match(r"^(Project|Organization|ServiceNow assets):\s*(.*)$", text) if indent == 0 else None
        if lm:
            cur = {"Project": "project", "Organization": "organization", "ServiceNow assets": "assets"}[lm.group(1)]
            rest = lm.group(2)
            if not _is_none(rest):
                res[cur].extend([rest] if cur == "assets" else _split_csv(rest))
        elif cur == "assets" and indent > 0:
            res["assets"].append(text)
    return res


def _parse_outputs(lines: list[str]) -> list[tuple[str, str]]:
    out = []
    for b in _bullets("\n".join(lines)):
        name, sep, desc = b.partition(": ")
        out.append((name.strip(), desc.strip()) if sep else (b, ""))
    return out


def parse_cell(note: Note) -> list[Task]:
    tasks: list[Task] = []
    preamble_and_procs = re.split(r"(?m)^(?=## )", note.body)
    for chunk in preamble_and_procs:
        m = re.match(r"## Process:\s*(.*?)\s*$", chunk.split("\n", 1)[0])
        if m:
            process = m.group(1)
        else:
            process = ""
        subs = sections(chunk, 3)
        if not subs:
            continue
        for name, text in subs.items():
            if m is None and not re.search(r"\*\*RACI\*\*", text):
                continue
            b = _blocks(text)
            tasks.append(Task(
                id=slug(note.name) + "--" + slug(name),
                phase=note.fm.get("phase", ""),
                workstream=note.fm.get("workstream", ""),
                process=process,
                name=name,
                cell=note.name,
                raci=_parse_raci(b.get("RACI", [])),
                how=_bullets("\n".join(b.get("How", []))),
                inputs=_parse_inputs(b.get("Inputs", [])),
                outputs=_parse_outputs(b.get("Outputs", [])),
            ))
    return tasks


def _products_for(name: str) -> list[str]:
    low = name.lower()
    hits = [p for p in PRODUCTS if p.lower() in low]
    # longest match wins: drop products contained within a longer matched one
    return [p for p in hits if not any(p != q and p.lower() in q.lower() for q in hits)]


def parse_asset(note: Note) -> Asset:
    fm = note.fm
    if fm.get("template_guide") == "true":
        kind = "template"
    elif fm.get("workshop_guide") == "true":
        kind = "workshop"
    elif fm.get("scoping_guide") == "true":
        kind = "scoping"
    else:
        kind = "other"
    top = sections(note.body, 2)
    tasks = []
    for row in parse_table(top.get("Used in this Success Pack", "")):
        for cell in row.values():
            for target, heading, _ in wikilinks(cell):
                if heading:
                    tasks.append(slug(target) + "--" + slug(heading))
    guide = top.get("Template usage guide") or top.get("Workshop guide") or ""
    subs = sections(guide, 3)
    return Asset(
        name=note.name,
        path=note.path,
        format=fm.get("format", ""),
        kind=kind,
        tasks=list(dict.fromkeys(tasks)),
        products=_products_for(note.name),
        field_guide=parse_table(subs.get("Field and section guide", "")),
        quality_checklist=_bullets(subs.get("Quality checklist", "")),
        workshop=subs if kind == "workshop" else {},
    )


def bundle_root() -> Path:
    import os
    env = os.environ.get("SN_DELIVERY_BUNDLE")
    return Path(env) if env else Path.home() / ".sn-delivery" / "bundle"


def load_index(bundle: Path) -> dict:
    import json
    return json.loads((Path(bundle) / "index.json").read_text(encoding="utf-8"))


def registry_path() -> Path:
    import os
    env = os.environ.get("SN_DELIVERY_HOME")
    return (Path(env) if env else Path.home() / ".sn-delivery") / "registry.json"
