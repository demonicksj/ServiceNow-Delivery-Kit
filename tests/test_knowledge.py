from pathlib import Path

from sndelivery.knowledge import parse_asset, parse_cell
from sndelivery.notes import read_note

FIX = Path(__file__).parent / "fixtures" / "notes"


def test_parse_cell():
    tasks = parse_cell(read_note(FIX / "Plan_Project-and-Program-Management.md"))
    assert len(tasks) == 6
    t = next(t for t in tasks if t.name == "Backlog Review & Ranking")
    assert t.id == "plan-project-and-program-management--backlog-review-ranking"
    assert t.cell == "Plan_Project-and-Program-Management"
    assert t.phase == "Plan"
    assert t.workstream == "Project and program management"
    assert t.process == "Backlog Planning"
    assert t.raci["A"] == ["Project Manager"]
    assert t.raci["R"] == ["Project Manager", "Product Owner"]
    assert "Product Backlog" in [o[0] for o in t.outputs]
    assert t.outputs[0] == ("Product Backlog", "Ordered list of wanted changes")
    assert t.inputs["assets"] == []
    assert t.inputs["organization"] == []
    assert "Product Backlog" in t.inputs["project"]
    assert len(t.how) == 4


def test_parse_cell_assets_input():
    tasks = parse_cell(read_note(FIX / "Plan_Project-and-Program-Management.md"))
    t = tasks[0]
    assert len(t.inputs["assets"]) == 2
    assert t.inputs["organization"][0].startswith("Statement of Work")


def test_parse_asset_template():
    a = parse_asset(read_note(FIX / "Project Charter Template.md"))
    assert a.kind == "template"
    assert a.format == "Microsoft Word"
    assert len(a.field_guide) >= 10
    assert a.quality_checklist[0].startswith("No placeholder")
    assert a.tasks == [
        "get-started-project-and-program-management--prepare-for-project-planning",
        "initiate-project-and-program-management--establish-project-charter",
    ]
    assert a.workshop == {}


def test_parse_asset_workshop():
    a = parse_asset(read_note(FIX / "Incident Management - Process Workshop.md"))
    assert a.kind == "workshop"
    assert a.products == ["Incident Management"]
    assert a.tasks == ["plan-design-build-and-unit-test--prepare-for-process-workshop-s"]
    assert set(a.workshop) == {
        "When to run it", "Who attends", "Preparation", "Agenda and facilitation",
        "Decisions and questions to capture", "Outputs and follow-up", "Facilitation tips",
    }


def test_cell_without_process_heading_and_empty_raci():
    from sndelivery.notes import Note
    body = "## Summary\n\nx\n\n### Do thing\n**RACI**\n\n| Responsible | Accountable | Consulted | Informed |\n|---|---|---|---|\n| A, B | None |  | C |\n\n**Outputs**\n- Doc: a: b\n"
    t = parse_cell(Note("Cell One", Path("x.md"), {"phase": "P", "workstream": "W"}, body))
    assert len(t) == 1 and t[0].process == ""
    assert t[0].raci == {"R": ["A", "B"], "A": [], "C": [], "I": ["C"]}
    assert t[0].outputs == [("Doc", "a: b")]
