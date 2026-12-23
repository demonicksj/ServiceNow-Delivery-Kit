"""Deliverable skeletons: field lists from templates or derived from tasks."""
from __future__ import annotations

import re

from .knowledge import Asset, Task
from .notes import slug

_DROP = re.compile(
    r"^(instructions?|author (notes|instructions)|how to use this template|disclaimer|thank you|recap|legal)\b",
    re.I,
)
_RECURRING = re.compile(r"status report|ridac|business case", re.I)


def is_recurring(name: str) -> bool:
    return bool(_RECURRING.search(name))


def _unique(fid: str, seen: dict[str, int]) -> str:
    seen[fid] = seen.get(fid, 0) + 1
    return fid if seen[fid] == 1 else f"{fid}-{seen[fid]}"


def from_template(asset: Asset) -> dict:
    fields, seen = [], {}
    for row in asset.field_guide:
        cols = list(row.values()) + [""] * 4
        section = cols[0].strip()
        if not section or _DROP.match(section):
            continue
        fields.append({
            "id": _unique("f-" + slug(section), seen),
            "section": section,
            "what": cols[1],
            "filled_by": cols[2],
            "source": cols[3],
            "template_location": section,
        })
    return {
        "id": slug(asset.name), "name": asset.name, "source": "template",
        "asset": asset.name, "task_ids": list(asset.tasks),
        "recurring": is_recurring(asset.name), "fields": fields,
    }


def from_task(task: Task, output_name: str) -> dict:
    seen: dict[str, int] = {}
    fields = []
    for step in task.how:
        fields.append({"id": _unique("f-" + slug(step)[:40].strip("-"), seen), "section": step,
                       "what": step, "filled_by": "", "source": "derived",
                       "template_location": step})
    for fid, sec in (("f-purpose", "Purpose"), ("f-owner", "Owner"), ("f-inputs-used", "Inputs used")):
        fields.append({"id": _unique(fid, seen), "section": sec, "what": sec,
                       "filled_by": "", "source": "derived", "template_location": sec})
    return {
        "id": slug(output_name), "name": output_name, "source": "derived", "asset": None,
        "task_ids": [task.id], "recurring": is_recurring(output_name), "fields": fields,
    }
