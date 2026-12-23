"""Compare eval runs: fill rate, checklist pass rate, TBD count, invented facts, structure match."""
from __future__ import annotations

import re
from pathlib import Path

from .notes import read_note
from .validate import CONFIG, FIELD_RE, TBD_RE, _skeleton_fields

_COMMENT = re.compile(r"<!--.*?-->", re.S)
_SCORE = re.compile(r"^review_score:\s*(\d+)\s*/\s*(\d+)\s*$", re.M)
_HEADING = re.compile(r"^#{1,6}\s+\S")
INVENTED = "Invented-looking facts"


class EvalError(Exception):
    pass


def find_wiki(d: Path) -> Path | None:
    """The project wiki for a run folder: itself, or its single sub-wiki."""
    if (d / CONFIG).is_file():
        return d
    hits = sorted({p.parent for p in d.rglob(CONFIG)})
    return hits[0] if len(hits) == 1 else None


def filled_fields(body: str) -> dict[str, bool]:
    """Map field id -> filled, for every field marker in the body."""
    lines = body.split("\n")
    marks = [(i, m.group(1)) for i, ln in enumerate(lines) for m in FIELD_RE.finditer(ln)]
    out: dict[str, bool] = {}
    for n, (i, fid) in enumerate(marks):
        end = marks[n + 1][0] if n + 1 < len(marks) else len(lines)
        block = lines[i + 1:end]
        while block and not block[-1].strip():
            block.pop()
        if n + 1 < len(marks) and block and _HEADING.match(block[-1]):
            block.pop()
        text = "\n".join(block)
        out.setdefault(fid, "<!-- fill -->" not in text and bool(_COMMENT.sub("", text).strip()))
    return out


def review_stats(review: Path | None) -> tuple[float | None, int | None]:
    """(pass rate, invented-fact count) from a .review.md; (None, None) when absent."""
    if review is None or not review.is_file():
        return None, None
    text = review.read_bytes().decode("utf-8").lstrip("﻿").replace("\r\n", "\n")
    m = None
    for m in _SCORE.finditer(text):
        pass
    rate = (int(m.group(1)) / int(m.group(2)) if m and int(m.group(2)) else None)
    invented = 0
    sec = re.search(r"^#{2,}\s*" + re.escape(INVENTED) + r"\s*$(.*?)(?=^#{1,6}\s|\Z)", text, re.M | re.S)
    if sec:
        for ln in sec.group(1).split("\n"):
            s = ln.strip()
            if re.match(r"[-*]\s+\S", s) and not re.match(r"[-*]\s+none\b", s, re.I):
                invented += 1
    return rate, invented


def collect(runs_dir: Path) -> dict:
    """{customer: {template: {run_id: row}}}"""
    data: dict = {}
    for run in sorted(p for p in runs_dir.iterdir() if p.is_dir()):
        for cust in sorted(p for p in run.iterdir() if p.is_dir()):
            wiki = find_wiki(cust)
            if wiki is None:
                continue
            deliv = wiki / "20-Deliverables"
            if not deliv.is_dir():
                continue
            for p in sorted(deliv.glob("*.md")):
                if p.name.endswith(".review.md"):
                    continue
                note = read_note(p)
                tpl = note.fm.get("template")
                if not tpl:
                    continue
                fields = filled_fields(note.body)
                ids = _skeleton_fields(tpl) or list(fields)
                done = {f for f in ids if fields.get(f)}
                rate, invented = review_stats(p.with_name(p.stem + ".review.md"))
                data.setdefault(cust.name, {}).setdefault(tpl, {})[run.name] = {
                    "fill": len(done) / len(ids) if ids else 0.0,
                    "done": done,
                    "pass": rate,
                    "tbd": len(TBD_RE.findall(note.body)),
                    "invented": invented,
                }
    return data


def compare(runs_dir) -> str:
    runs_dir = Path(runs_dir)
    if not runs_dir.is_dir():
        raise EvalError(f"runs dir not found: {runs_dir}")
    run_ids = sorted(p.name for p in runs_dir.iterdir() if p.is_dir())
    data = collect(runs_dir)
    lines = ["| Customer | Deliverable | Run | Fill rate | Checklist pass rate | TBD | Invented facts | Structure match |",
             "|---|---|---|---|---|---|---|---|"]
    for cust in sorted(data):
        for tpl in sorted(data[cust]):
            rows = data[cust][tpl]
            sets = [rows[r]["done"] for r in run_ids if r in rows]
            match = len(rows) == len(run_ids) and all(s == sets[0] for s in sets)
            for r in run_ids:
                if r not in rows:
                    continue
                x = rows[r]
                lines.append("| {} | {} | {} | {:.2f} | {} | {} | {} | {} |".format(
                    cust, tpl, r, x["fill"],
                    "" if x["pass"] is None else f"{x['pass']:.2f}",
                    x["tbd"], "" if x["invented"] is None else x["invented"], match))
    return "\n".join(lines) + "\n"
