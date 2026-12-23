"""Read 00-Project/Decision-Log.md: one-line index, filters and full entries by ID."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

_HEAD = re.compile(r"^## (\d{4}-\d{2}-\d{2})\s*-\s*(.*?)\s*$")
_FIELD = re.compile(r"^([A-Z][A-Za-z ]{1,20}):\s*(.*)$")
TYPES = ("Decision", "Scope", "Requirement", "Metric", "Risk", "Issue", "Assumption",
         "Dependency", "Action", "Open question", "Current state")


@dataclass
class Entry:
    date: str
    title: str
    type: str = ""
    id: str = ""
    fields: dict[str, str] = field(default_factory=dict)
    text: str = ""


def _split_title(rest: str) -> tuple[str, str]:
    for t in TYPES:
        if rest.lower().startswith(t.lower() + ":"):
            return t, rest[len(t) + 1:].strip()
    return "", rest


def parse_log(text: str) -> list[Entry]:
    """Split the log at `## <date> - ...` headings. Text before the first heading is ignored."""
    text = text.lstrip("﻿").replace("\r\n", "\n")
    entries: list[Entry] = []
    current: Entry | None = None
    buf: list[str] = []

    def close():
        if current is not None:
            current.text = "\n".join(buf).rstrip()
            entries.append(current)

    for line in text.split("\n"):
        m = _HEAD.match(line)
        if m:
            close()
            typ, title = _split_title(m.group(2))
            current, buf = Entry(date=m.group(1), title=title, type=typ), [line]
            continue
        if current is None:
            continue
        buf.append(line)
        f = _FIELD.match(line)
        if f and f.group(1) not in current.fields:
            current.fields[f.group(1)] = f.group(2).strip()
            if f.group(1) == "ID":
                current.id = f.group(2).strip()
    close()
    return entries


def _cell(v: str) -> str:
    return v.replace("|", "\\|")


def render_index(entries: list[Entry]) -> str:
    rows = ["| ID | Date | Type | Certainty | Status | Title |", "|---|---|---|---|---|---|"]
    for e in entries:
        rows.append("| " + " | ".join([
            e.id or "-", e.date, e.type or "-",
            e.fields.get("Certainty", "not stated"), e.fields.get("Status", "-"),
            _cell(e.title)]) + " |")
    return "\n".join(rows) + f"\n\n{len(entries)} entries\n"


def render_entries(entries: list[Entry], ids: list[str]) -> str:
    by_id = {e.id: e for e in entries if e.id}
    out = []
    for i in ids:
        out.append(by_id[i].text if i in by_id else f"not found: {i}")
    return "\n\n".join(out) + "\n"


def filter_entries(entries: list[Entry], types=None, certainty=None, grep=None) -> list[Entry]:
    res = entries
    if types:
        want = {t.lower() for t in types}
        res = [e for e in res if e.type.lower() in want]
    if certainty:
        res = [e for e in res if e.fields.get("Certainty", "not stated").lower() == certainty.lower()]
    if grep:
        g = grep.lower()
        res = [e for e in res if g in e.text.lower()]
    return res
