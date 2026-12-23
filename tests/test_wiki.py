import json
import os
from pathlib import Path

import pytest

from conftest import bundle_dir
from sndelivery import cli
from sndelivery.knowledge import load_index
from sndelivery.notes import read_note
from sndelivery.validate import validate_wiki
from sndelivery.wiki import init_wiki, update_scope

REPO = bundle_dir()
ANSWERS = REPO / "harness" / "evals" / "customers" / "northwind-bank.json"


@pytest.fixture(autouse=True)
def env(monkeypatch, tmp_path):
    monkeypatch.setenv("SN_DELIVERY_BUNDLE", str(REPO))
    monkeypatch.setenv("SN_DELIVERY_HOME", str(tmp_path / "home"))


@pytest.fixture
def answers():
    return json.loads(ANSWERS.read_text(encoding="utf-8"))


@pytest.fixture
def wiki(tmp_path, answers):
    return init_wiki(answers, REPO, tmp_path / "out")


def plan_notes(root):
    return {read_note(p).fm["task_id"]: p for p in (root / "10-Plan").rglob("*.md")}


def test_structure(wiki):
    for n in ("Overview", "Scope", "Team-and-Roles", "Timeline", "Decision-Log", "Status"):
        assert (wiki / "00-Project" / f"{n}.md").is_file()
    for d in ("10-Plan", "20-Deliverables", "30-Workshops", "90-Reference"):
        assert (wiki / d).is_dir()
    st = read_note(wiki / "00-Project" / "Status.md").fm
    assert st["signal"] == "new" and st["signal_date"]
    assert st["next_milestone_date"].startswith("[TBD: PM")
    cfg = json.loads((wiki / ".sn-delivery.json").read_text(encoding="utf-8"))
    assert list(cfg) == ["bundle_version", "customer", "project", "language", "created"]
    assert wiki.name == "Northwind-Bank-ITSM-Modernization"


def test_folder_name_capped():
    from sndelivery.wiki import FOLDER_MAX, folder_name
    name = folder_name("Metro Utilities Cooperative",
                       "Service Management and Discovery Rollout")
    assert len(name) <= FOLDER_MAX
    assert name == "Metro-Utilities-Cooperative-Service-Management"
    assert folder_name("Acme", "ITSM") == "Acme-ITSM"


def test_scopes_and_notes(wiki):
    idx = load_index(REPO)
    notes = plan_notes(wiki)
    assert len(notes) == len(idx["tasks"])
    scopes = {t["id"]: read_note(notes[t["id"]]).fm["scope"] for t in idx["tasks"]}
    for t in idx["tasks"]:
        if t["workstream"] == "Value management and analytics" or t["phase"] in ("Close", "Get started"):
            assert scopes[t["id"]] == "n/a"
        else:
            assert scopes[t["id"]] == "candidate"
    assert {"candidate", "n/a"} <= set(scopes.values())
    t = next(t for t in idx["tasks"] if scopes[t["id"]] == "candidate" and t["raci"]["R"])
    note = read_note(notes[t["id"]])
    assert note.fm["progress"] == "not started" and note.fm["owner"] and note.fm["approver"]
    assert f"[[{t['cell']}]]" in note.body and "## RACI" in note.body


def test_sow_means_in_scope(tmp_path, answers):
    answers["sow_path"] = "sow.pdf"
    root = init_wiki(answers, REPO, tmp_path / "o")
    assert "in scope" in {read_note(p).fm["scope"] for p in plan_notes(root).values()}


def test_raci_mapping(wiki):
    idx = load_index(REPO)
    t = next(t for t in idx["tasks"] if t["raci"]["R"] == ["Project Manager"])
    note = read_note(plan_notes(wiki)[t["id"]])
    assert "Avery Stone" in note.fm["owner"] and "Taylor Quinn" in note.fm["owner"]
    t2 = next(t for t in idx["tasks"] if "Training Lead" in t["raci"]["C"])
    assert "Training Lead" in read_note(plan_notes(wiki)[t2["id"]]).body


def test_reference_copies(wiki):
    ref = wiki / "90-Reference"
    assert (ref / "roles.md").is_file() and (ref / "phases" / "Phase-Plan.md").is_file()
    assert (ref / "process-guides" / "CMDB-Process-Guide.md").is_file()
    assert (ref / "process-guides" / "diagrams" / "cmdb-process-lifecycle.drawio.svg").is_file()
    assert not (ref / "process-guides" / "Discovery-Process-Guide.md").exists()
    assert len(list((ref / "cells").glob("*.md"))) == len(set(t["cell"] for t in load_index(REPO)["tasks"]))
    assert (ref / "assets").is_dir()


def test_validates(wiki):
    r = validate_wiki(wiki)
    assert r.ok, r.errors


MEETING_NOTES = """---
workshop: "Discovery session 1"
kind: meeting-notes
meeting_date: 2027-02-03
source: "C:/notes/discovery-1.txt"
read_in_full: true
status: draft
---

# Discovery session 1 - notes

## Attendees

- Avery Stone (Project Manager)

## Decisions

- LOG-20270203-01: Incident priority uses the standard matrix.

## Actions

- LOG-20270203-02: Riley Brooks sends the assignment group list. Due [TBD: PM confirm due date].

## Open questions

- LOG-20270203-03: Is Problem Management in phase 1?

## Facts recorded

- LOG-20270203-01, LOG-20270203-02, LOG-20270203-03
"""


def write_notes(wiki, text):
    """Write the meeting record, after logging the Decision-Log entries it cites."""
    log = wiki / "00-Project" / "Decision-Log.md"
    entries = "".join(f"\n## 2027-02-03 - Note {n}\n\nID: LOG-20270203-0{n}\nCertainty: confirmed\n"
                      for n in (1, 2, 3))
    log.write_text(log.read_text(encoding="utf-8") + entries, encoding="utf-8", newline="\n")
    (wiki / "30-Workshops" / "2027-02-03-discovery-1-notes.md").write_text(text, encoding="utf-8")


def test_meeting_notes_record_validates(wiki):
    write_notes(wiki, MEETING_NOTES)
    r = validate_wiki(wiki)
    assert r.ok, r.errors


def test_meeting_notes_record_flags_bare_tbd(wiki):
    write_notes(wiki, MEETING_NOTES.replace("[TBD: PM confirm due date]", "[TBD]"))
    r = validate_wiki(wiki)
    assert not r.ok and len(r.errors) == 1 and "malformed [TBD]" in r.errors[0]


def test_collision_names(wiki):
    stems = [p.name for p in (wiki / "10-Plan" / "Execute").glob("*.md")]
    assert "Sprint-Review.md" in stems and any(s.startswith("Sprint-Review-(") for s in stems)


def test_korean_folder(tmp_path, answers):
    answers["customer"] = "한빛 Bank/IT"
    root = init_wiki(answers, REPO, tmp_path / "o")
    assert root.name == "한빛-BankIT-ITSM-Modernization"
    assert validate_wiki(root).ok


def test_init_twice(tmp_path, answers):
    dest = tmp_path / "o"
    root = init_wiki(answers, REPO, dest)
    before = {p: p.stat().st_mtime_ns for p in root.rglob("*") if p.is_file()}
    with pytest.raises(FileExistsError):
        init_wiki(answers, REPO, dest)
    after = {p: p.stat().st_mtime_ns for p in root.rglob("*") if p.is_file()}
    assert before == after


def test_registry(tmp_path, answers):
    init_wiki(answers, REPO, tmp_path / "o")
    reg = json.loads((tmp_path / "home" / "registry.json").read_text(encoding="utf-8"))
    assert len(reg["projects"]) == 1
    e = reg["projects"][0]
    assert e["customer"] == "Northwind Bank" and e["project"] == "ITSM Modernization"
    init_wiki(answers, REPO, tmp_path / "o2")
    assert len(json.loads((tmp_path / "home" / "registry.json").read_text(encoding="utf-8"))["projects"]) == 2


def test_missing_answers_tbd(tmp_path):
    root = init_wiki({"customer": "Acme", "project": "P"}, REPO, tmp_path / "o")
    assert "[TBD: PM instance]" in (root / "00-Project" / "Overview.md").read_text(encoding="utf-8")
    assert validate_wiki(root).ok


def test_update_scope(wiki):
    notes = plan_notes(wiki)
    tid = next(t for t, p in notes.items() if read_note(p).fm["scope"] == "candidate")
    before = {p: p.read_bytes() for p in wiki.rglob("*") if p.is_file()}
    update_scope(wiki, {tid: "in scope"}, "Workshop outcome")
    changed = [p for p in before if p.read_bytes() != before[p]]
    assert sorted(p.name for p in changed) == sorted([notes[tid].name, "Decision-Log.md"])
    assert read_note(notes[tid]).fm["scope"] == "in scope"
    log = (wiki / "00-Project" / "Decision-Log.md").read_text(encoding="utf-8")
    assert log.count("Scope update") == 1 and "Workshop outcome" in log and tid in log
    assert validate_wiki(wiki).ok


def test_update_scope_invalid(wiki):
    notes = plan_notes(wiki)
    tid = next(iter(notes))
    before = {p: p.read_bytes() for p in wiki.rglob("*") if p.is_file()}
    with pytest.raises(ValueError):
        update_scope(wiki, {tid: "maybe"}, "x")
    with pytest.raises(ValueError):
        update_scope(wiki, {tid: "in scope", "no-such-task": "n/a"}, "x")
    assert before == {p: p.read_bytes() for p in wiki.rglob("*") if p.is_file()}


def test_cli(tmp_path, capsys):
    dest = tmp_path / "o"
    assert cli.main(["init", "--answers", str(ANSWERS), "--dest", str(dest)]) == 0
    root = Path(capsys.readouterr().out.strip())
    assert cli.main(["validate", str(root)]) == 0
    tid = next(iter(plan_notes(root)))
    ch = tmp_path / "c.json"
    ch.write_text(json.dumps({tid: "in scope"}), encoding="utf-8")
    assert cli.main(["update-scope", str(root), "--changes", str(ch), "--reason", "r"]) == 0
    capsys.readouterr()
    assert cli.main(["init", "--answers", str(ANSWERS), "--dest", str(dest)]) == 2
    assert capsys.readouterr().err.startswith("error:")
    ch.write_text(json.dumps({"nope": "n/a"}), encoding="utf-8")
    assert cli.main(["update-scope", str(root), "--changes", str(ch), "--reason", "r"]) == 2
    assert capsys.readouterr().err.startswith("error:")


def test_missing_phases_no_filter(tmp_path, answers):
    del answers["phases"]
    answers["workstreams_out"] = []
    root = init_wiki(answers, REPO, tmp_path / "o")
    assert {read_note(p).fm["scope"] for p in plan_notes(root).values()} == {"candidate"}
    assert "[TBD: PM phases]" in (root / "00-Project" / "Scope.md").read_text(encoding="utf-8")
    assert validate_wiki(root).ok


def test_bad_phase_or_workstream(tmp_path, answers, capsys):
    answers["phases"] = ["Plann"]
    dest = tmp_path / "o"
    with pytest.raises(ValueError, match="Plann"):
        init_wiki(answers, REPO, dest)
    assert not dest.exists()
    answers["phases"] = ["Plan"]
    answers["workstreams_out"] = ["Nope"]
    with pytest.raises(ValueError, match="Nope"):
        init_wiki(answers, REPO, dest)
    assert not dest.exists()
    f = tmp_path / "a.json"
    f.write_text(json.dumps(answers), encoding="utf-8")
    assert cli.main(["init", "--answers", str(f), "--dest", str(dest)]) == 2
    assert capsys.readouterr().err.startswith("error:")


def test_reason_sanitised(wiki):
    tid = next(iter(plan_notes(wiki)))
    update_scope(wiki, {tid: "in scope"}, "line1\n## Fake heading\n- [[bad]]")
    log = (wiki / "00-Project" / "Decision-Log.md").read_text(encoding="utf-8")
    line = next(ln for ln in log.split("\n") if ln.startswith("Reason:"))
    assert "[[" not in log and "## Fake" not in log.replace(line, "")
    assert line == "Reason: line1 ## Fake heading - [bad]"
    assert validate_wiki(wiki).ok
    with pytest.raises(ValueError):
        update_scope(wiki, {tid: "n/a"}, " \n ")


def test_reason_nested_brackets(wiki):
    tid = next(iter(plan_notes(wiki)))
    update_scope(wiki, {tid: "in scope"}, "a [[[x]]] b [[[[y]]]]")
    log = (wiki / "00-Project" / "Decision-Log.md").read_text(encoding="utf-8")
    assert "[[" not in log and "]]" not in log
    assert validate_wiki(wiki).ok
