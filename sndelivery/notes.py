"""Parse Obsidian vault notes: frontmatter, sections, tables, wikilinks."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Note:
    name: str
    path: Path
    fm: dict[str, str] = field(default_factory=dict)
    body: str = ""


def _unquote(v: str) -> str:
    v = v.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        inner = v[1:-1]
        if v[0] == '"':
            return re.sub(r'\\(["\\])', lambda m: m.group(1), inner)
        return inner.replace("''", "'")
    return v


def read_note(path) -> Note:
    path = Path(path)
    text = path.read_bytes().decode("utf-8")
    text = text.lstrip("﻿").replace("\r\n", "\n").replace("\r", "\n")
    fm: dict[str, str] = {}
    body = text
    lines = text.split("\n")
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                for line in lines[1:i]:
                    if ":" in line and not line.startswith((" ", "\t", "#")):
                        k, _, v = line.partition(":")
                        fm[k.strip()] = _unquote(v)
                body = "\n".join(lines[i + 1:])
                break
    return Note(name=path.stem, path=path, fm=fm, body=body)


_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")


def sections(body: str, level: int) -> dict[str, str]:
    """Map heading text -> content for headings of `level`.

    Content excludes the heading line and stops at the next heading of the
    same or higher level. Headings inside code fences are ignored.
    """
    result: dict[str, str] = {}
    current: str | None = None
    buf: list[str] = []
    in_fence = False

    def flush():
        if current is not None:
            result[current] = "\n".join(buf).strip("\n")

    for line in body.split("\n"):
        if line.lstrip().startswith(("```", "~~~")):
            in_fence = not in_fence
        m = None if in_fence else _HEADING.match(line)
        if m and len(m.group(1)) <= level:
            flush()
            buf = []
            current = m.group(2) if len(m.group(1)) == level else None
            continue
        if current is not None:
            buf.append(line)
    flush()
    return result


def _split_row(line: str) -> list[str]:
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|") and not line.endswith("\\|"):
        line = line[:-1]
    cells = re.split(r"(?<!\\)\|", line)
    return [c.strip().replace("\\|", "|") for c in cells]


_SEP = re.compile(r"^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?\s*$")


def parse_table(text: str) -> list[dict[str, str]]:
    """Parse the first pipe table in `text` into a list of row dicts."""
    lines = [ln.lstrip("> ").rstrip() if ln.lstrip().startswith(">") else ln for ln in text.split("\n")]
    for i in range(len(lines) - 1):
        if lines[i].strip().startswith("|") and _SEP.match(lines[i + 1]):
            header = _split_row(lines[i])
            rows = []
            for ln in lines[i + 2:]:
                if not ln.strip().startswith("|"):
                    break
                cells = _split_row(ln)
                cells += [""] * (len(header) - len(cells))
                rows.append(dict(zip(header, cells)))
            return rows
    return []


_WIKILINK = re.compile(r"\[\[((?:[^\]\\|]|\\(?!\|))*?)(?:\\?\|([^\]]*))?\]\]")


def wikilinks(text: str) -> list[tuple[str, str | None, str | None]]:
    """Return (target, anchor, alias) for each [[...]] link; None when absent."""
    out = []
    for m in _WIKILINK.finditer(text):
        target, _, anchor = m.group(1).partition("#")
        out.append((target.strip(), anchor.strip() or None, (m.group(2) or "").strip() or None))
    return out


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
