from pathlib import Path

from sndelivery.knowledge import Asset, parse_asset, parse_cell
from sndelivery.notes import read_note
from sndelivery.skeleton import from_task, from_template, is_recurring

FIX = Path(__file__).parent / "fixtures" / "notes"


def _asset(rows, name="X Template"):
    return Asset(name=name, path=Path("x.md"), format="Microsoft Word", kind="template",
                 tasks=["t1"], field_guide=rows)


def _row(section):
    return {"Section or field": section, "What to enter": "w", "Filled by": "PM", "Source of the information": "s"}


def test_charter_skeleton():
    sk = from_template(parse_asset(read_note(FIX / "Project Charter Template.md")))
    ids = {f["id"]: f for f in sk["fields"]}
    assert ids["f-cover"]["template_location"] == "Cover"
    assert "f-scope-statement" in ids
    assert sk["source"] == "template"
    assert sk["id"] == "project-charter-template"
    assert sk["recurring"] is False
    assert len(sk["task_ids"]) == 2


def test_drops_instructions_and_disclaimer():
    sk = from_template(_asset([_row("Instructions"), _row("Disclaimer"), _row("Scope")]))
    assert [f["section"] for f in sk["fields"]] == ["Scope"]


def test_duplicate_ids():
    sk = from_template(_asset([_row("X"), _row("X"), _row("X")]))
    assert [f["id"] for f in sk["fields"]] == ["f-x", "f-x-2", "f-x-3"]


def test_from_task():
    tasks = parse_cell(read_note(FIX / "Plan_Project-and-Program-Management.md"))
    t = next(t for t in tasks if t.name == "Backlog Review & Ranking")
    sk = from_task(t, "Product Backlog")
    assert sk["source"] == "derived"
    assert sk["asset"] is None
    assert sk["name"] == "Product Backlog"
    assert sk["task_ids"] == [t.id]
    ids = [f["id"] for f in sk["fields"]]
    assert len(ids) == len(t.how) + 3
    assert {"f-purpose", "f-owner", "f-inputs-used"} <= set(ids)


def test_is_recurring():
    assert is_recurring("Weekly Status Report Template")
    assert is_recurring("RIDAC Log")
    assert is_recurring("business case")
    assert not is_recurring("Project Charter Template")
