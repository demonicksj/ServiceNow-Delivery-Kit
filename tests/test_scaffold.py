import json
from datetime import date
from pathlib import Path

import pytest

from conftest import bundle_dir
from sndelivery import cli
from sndelivery.knowledge import load_index
from sndelivery.notes import read_note
from sndelivery.scaffold import AmbiguousQuery, match, new_deliverable, new_workshop_brief
from sndelivery.validate import validate_deliverable
from sndelivery.wiki import init_wiki

REPO = bundle_dir()
ANSWERS = REPO / "harness" / "evals" / "customers" / "northwind-bank.json"
TODAY = date(2027, 3, 2)


@pytest.fixture(autouse=True)
def env(monkeypatch, tmp_path):
    monkeypatch.setenv("SN_DELIVERY_BUNDLE", str(REPO))
    monkeypatch.setenv("SN_DELIVERY_HOME", str(tmp_path / "home"))


@pytest.fixture
def wiki(tmp_path):
    return init_wiki(json.loads(ANSWERS.read_text(encoding="utf-8")), REPO, tmp_path / "out")


def template_names():
    return [s["name"] for s in load_index(REPO)["skeletons"] if s["source"] == "template"]


def test_match_charter():
    assert match("charter", template_names()) == ["Project Charter Template"]


def test_match_status_ambiguous():
    with pytest.raises(AmbiguousQuery) as e:
        match("status", template_names())
    assert e.value.candidates == ["Project Status Report Template",
                                  "Project Steering Committee Status Report Template"]


def test_match_rules():
    names = ["Incident Management - Process Workshop",
             "Major Incident Management - Process Workshop Presentation"]
    assert match("incident", names) == [names[0]]
    assert match("MAJOR incident management - process workshop presentation", names) == [names[1]]
    with pytest.raises(AmbiguousQuery) as e:
        match("zzz", names)
    assert e.value.candidates == []


def test_charter(wiki):
    p = new_deliverable(wiki, "charter", REPO, TODAY)
    assert p.name == "Project Charter Template.md"
    text = p.read_text(encoding="utf-8")
    assert text.count("<!-- field:") >= 10
    fm = read_note(p).fm
    assert fm["approver"] == "Morgan Hale"
    assert fm["template"] == "Project Charter Template" and fm["skeleton"] == "template"
    assert fm["status"] == "draft" and fm["side"] == "customer"
    with pytest.raises(FileExistsError):
        new_deliverable(wiki, "charter", REPO, TODAY)


def test_fresh_fails_then_filled_passes(wiki):
    p = new_deliverable(wiki, "charter", REPO, TODAY)
    r = validate_deliverable(p)
    assert not r.ok and any(e.startswith("unfilled field: f-") for e in r.errors)
    p.write_text(p.read_text(encoding="utf-8").replace("<!-- fill -->", "Some text."),
                 encoding="utf-8", newline="\n")
    r = validate_deliverable(p)
    assert r.ok, r.errors


def test_recurring(wiki):
    p = new_deliverable(wiki, "Project Status Report Template", REPO, TODAY)
    assert p.name == "Project Status Report Template-2027-03-02.md"
    with pytest.raises(FileExistsError):
        new_deliverable(wiki, "Project Status Report Template", REPO, TODAY)
    assert new_deliverable(wiki, "Project Status Report Template", REPO, date(2027, 3, 9)).exists()


def test_ambiguous_deliverable(wiki):
    with pytest.raises(AmbiguousQuery):
        new_deliverable(wiki, "status", REPO, TODAY)


def test_derived_fallback(wiki):
    p = new_deliverable(wiki, "product backlog", REPO, TODAY)
    fm = read_note(p).fm
    assert fm["skeleton"] == "derived" and fm["template"] == "Product Backlog"


def test_hint_has_no_double_dash(wiki):
    p = new_deliverable(wiki, "charter", REPO, TODAY)
    for line in p.read_text(encoding="utf-8").split("\n"):
        if line.startswith("<!-- what:"):
            assert line.endswith(" -->") and "--" not in line[4:-4]


def test_workshop(wiki):
    p = new_workshop_brief(wiki, "incident", REPO, TODAY)
    assert p.name == "Incident Management - Process Workshop-brief.md"
    text = p.read_text(encoding="utf-8")
    for s in ("Objectives", "Attendees", "Pre-reads and preparation", "Agenda",
              "Decisions and questions to capture", "Outputs"):
        assert f"## {s}\n" in text
    assert text.count("<!-- fill -->") == 6
    assert "Casey Lin" in text
    with pytest.raises(FileExistsError):
        new_workshop_brief(wiki, "incident", REPO, TODAY)


def test_cli(wiki, capsys):
    assert cli.main(["deliverable", str(wiki), "status"]) == 1
    out = capsys.readouterr().out
    assert out.startswith("ambiguous: status") and "Project Status Report Template" in out
    assert cli.main(["deliverable", str(wiki), "zzzz"]) == 1
    assert "no match: zzzz" in capsys.readouterr().out
    assert cli.main(["deliverable", str(wiki), "charter"]) == 0
    assert capsys.readouterr().out.strip().endswith("Project Charter Template.md")
    assert cli.main(["deliverable", str(wiki), "charter"]) == 2
    assert "error:" in capsys.readouterr().err
    assert cli.main(["workshop", str(wiki), "incident"]) == 0
    assert cli.main(["deliverable", str(wiki.parent), "charter"]) == 2


def test_exact_derived_name(wiki):
    # derived name with no "<name> Template" counterpart stays reachable
    p = new_deliverable(wiki, "Adoption Measurement Plan", REPO, TODAY)
    fm = read_note(p).fm
    assert fm["skeleton"] == "derived" and fm["template"] == "Adoption Measurement Plan"


def test_exact_derived_name_prefers_template(wiki):
    p = new_deliverable(wiki, "project charter", REPO, TODAY)
    fm = read_note(p).fm
    assert p.name == "Project Charter Template.md"
    assert fm["template"] == "Project Charter Template" and fm["skeleton"] == "template"


def test_exact_derived_name_prefers_template_case_insensitive(wiki):
    p = new_deliverable(wiki, "PROJECT RIDAC", REPO, TODAY)
    assert read_note(p).fm["template"] == "Project RIDAC Template"


def test_quoted_name_roundtrip(wiki):
    name = 'Handover Note "Final Check"'
    p = new_deliverable(wiki, name, REPO, TODAY)
    assert read_note(p).fm["template"] == name
    p.write_text(p.read_text(encoding="utf-8").replace("<!-- fill -->", "Text."),
                 encoding="utf-8", newline="\n")
    r = validate_deliverable(p)
    assert r.ok, r.errors


def test_task_choice_prefers_in_scope_then_candidate(wiki):
    from sndelivery.wiki import update_scope
    gs = "get-started-project-and-program-management--prepare-for-project-planning"
    ini = "initiate-project-and-program-management--establish-project-charter"
    update_scope(wiki, {gs: "candidate", ini: "in scope"}, "test")
    p = new_deliverable(wiki, "Project Charter Template", REPO, TODAY)
    assert read_note(p).fm["task"] == ini
    p.unlink()
    update_scope(wiki, {gs: "candidate", ini: "candidate"}, "test")
    assert read_note(new_deliverable(wiki, "Project Charter Template", REPO, TODAY)).fm["task"] == gs


def test_body_title_drops_template_suffix(wiki):
    p = new_deliverable(wiki, "charter", REPO, TODAY)
    assert "\n# Project Charter\n" in p.read_text(encoding="utf-8")
    assert read_note(p).fm["template"] == "Project Charter Template"
