"""PostToolUse hook: validate deliverables and workshop briefs after Write/Edit."""
from __future__ import annotations

import json
import sys
from pathlib import Path

WATCHED = ("20-Deliverables", "30-Workshops")


def _target(raw: str) -> Path | None:
    try:
        data = json.loads(raw)
        fp = data["tool_input"]["file_path"]
    except (ValueError, KeyError, TypeError):
        return None
    if not isinstance(fp, str) or not fp:
        return None
    p = Path(fp)
    if p.suffix.lower() != ".md" or p.name.lower().endswith(".review.md"):
        return None
    if not any(part in WATCHED for part in p.parts[:-1]):
        return None
    return p


def run(raw: str) -> int:
    p = _target(raw)
    if p is None or not p.is_file():
        return 0
    from . import validate as v
    try:
        v.find_root(p.parent)
    except v.NotInWiki:
        return 0
    try:
        rep = v.validate_deliverable(p)
        v.write_status(p, rep)
    except Exception as e:  # never block editing because of the hook itself
        print(f"sndelivery hook skipped: {e!r}", file=sys.stderr)
        return 0
    if rep.ok:
        print(f"validated {p.name}: ok ({rep.tbd} TBD)")
        return 0
    print(f"{p.name} failed validation, fix these:", file=sys.stderr)
    for e in rep.errors:
        print(f"- {e}", file=sys.stderr)
    return 2


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    try:
        raw = sys.stdin.buffer.read().decode("utf-8-sig", errors="replace")
        return run(raw)
    except Exception as e:
        print(f"sndelivery hook skipped: {e!r}", file=sys.stderr)
        return 0
