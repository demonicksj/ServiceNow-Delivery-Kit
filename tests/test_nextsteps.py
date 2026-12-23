import json
import re
from datetime import date
from pathlib import Path

import pytest

from conftest import bundle_dir
from sndelivery import cli
from sndelivery.knowledge import load_index
from sndelivery.nextsteps import next_steps
from sndelivery.notes import read_note
from sndelivery.scaffold import new_deliverable
from sndelivery.wiki import init_wiki, update_scope

REPO = bundle_dir()
ANSWERS = REPO / "harness" / "evals" / "customers" / "northwind-bank.json"


@pytest.fixture(autouse=True)
def env(monkeypatch, tmp_path):
    monkeypatch.setenv("SN_DELIVERY_BUNDLE", str(REPO))
    monkeypatch.setenv("SN_DELIVERY_HOME", str(tmp_path / "home"))


@pytest.fixture
def wiki(tmp_path):
    return init_wiki(json.loads(ANSWERS.read_text(encoding="utf-8")), REPO, tmp_path / "out")


IDX = load_index(REPO)
TASKS = IDX["tasks"]


def tid_of(phase, with_skeleton=None):
    sk = {t for s in IDX["skeletons"] for t in s.get("task_ids") or []}
    for t in TASKS:
        if t["phase"] == phase and ((t["id"] in sk) == with_skeleton if with_skeleton is not None else True):
            return t["id"]


def note_path(root, tid):
    return next(p for p in (root / "10-Plan").rglob("*.md") if read_note(p).fm.get("task_id") == tid)


def set_progress(root, tid, value):
    p = note_path(root, tid)
    text = p.read_bytes().decode("utf-8")
    p.write_bytes(re.sub(r"(?m)^progress:.*$", f"progress: {value}", text, count=1).encode("utf-8"))


def test_fresh_wiki_defaults_to_earliest_candidate_phase(wiki):
    r = next_steps(wiki, None)
    assert r["phase"] == "Initiate"  # Get started is n/a for Northwind
    assert r["next_tasks"] == [] and r["missing_deliverables"] == []
    assert r["needs_scope_decision"]
    assert all(next(t for t in TASKS if t["id"] == i)["phase"] == "Initiate"
               for i in r["needs_scope_decision"])


def test_na_never_appears(wiki):
    gs = [t["id"] for t in TASKS if t["phase"] == "Get started"]
    r = next_steps(wiki, "Get started")
    assert r["needs_scope_decision"] == [] and r["next_tasks"] == []
    update_scope(wiki, {gs[0]: "n/a"}, "not needed")
    r = next_steps(wiki, "get started")
    assert gs[0] not in json.dumps(r)


def test_candidate_only_in_scope_decision(wiki):
    a = tid_of("Initiate")
    update_scope(wiki, {a: "in scope"}, "sow")
    r = next_steps(wiki, "Initiate")
    assert [t["task_id"] for t in r["next_tasks"]] == [a]
    assert a not in r["needs_scope_decision"]
    others = r["needs_scope_decision"]
    assert others and not set(others) & {t["task_id"] for t in r["next_tasks"]}
    assert not set(others) & {m["task_id"] for m in r["missing_deliverables"]}
    assert r["next_tasks"][0]["owner"] == read_note(note_path(wiki, a)).fm["owner"]


def test_missing_deliverable_until_scaffolded(wiki):
    sk = IDX["skeletons"][0]
    tid = sk["task_ids"][0]
    phase = next(t["phase"] for t in TASKS if t["id"] == tid)
    update_scope(wiki, {tid: "in scope"}, "sow")
    r = next_steps(wiki, phase)
    assert {"task_id": tid, "skeleton": sk["name"]} in r["missing_deliverables"]
    p = new_deliverable(wiki, sk["name"], REPO, date(2027, 3, 2))
    (wiki / "20-Deliverables" / "x.review.md").write_text("---\ntask: other\n---\n", encoding="utf-8")
    assert read_note(p).fm["task"] == tid
    r = next_steps(wiki, phase)
    assert not [m for m in r["missing_deliverables"] if m["task_id"] == tid and m["skeleton"] == sk["name"]]


def test_phase_advances_when_done(wiki):
    a = tid_of("Initiate")
    b = tid_of("Plan")
    update_scope(wiki, {a: "in scope", b: "in scope"}, "sow")
    assert next_steps(wiki, None)["phase"] == "Initiate"
    set_progress(wiki, a, "done")
    r = next_steps(wiki, None)
    assert r["phase"] == "Plan"
    assert [t["task_id"] for t in r["next_tasks"]] == [b]


def test_done_task_still_missing_deliverable(wiki):
    sk = IDX["skeletons"][0]
    tid = sk["task_ids"][0]
    phase = next(t["phase"] for t in TASKS if t["id"] == tid)
    update_scope(wiki, {tid: "in scope"}, "sow")
    set_progress(wiki, tid, "done")
    r = next_steps(wiki, phase)
    assert r["next_tasks"] == []
    assert any(m["task_id"] == tid for m in r["missing_deliverables"])


def test_unknown_phase(wiki):
    with pytest.raises(ValueError):
        next_steps(wiki, "Bogus")


def test_cli(wiki, capsys, tmp_path):
    a = tid_of("Initiate")
    update_scope(wiki, {a: "in scope"}, "sow")
    assert cli.main(["next", str(wiki)]) == 0
    out = capsys.readouterr().out
    assert out.startswith("# Next steps — Initiate\n")
    for h in ("## Next tasks", "## Missing deliverables", "## Needs scope decision"):
        assert h in out
    assert f"- {a}:" in out
    assert cli.main(["next", str(wiki), "--phase", "Close"]) == 0
    assert "- None" in capsys.readouterr().out
    assert cli.main(["next", str(wiki), "--phase", "zzz"]) == 2
    assert "error:" in capsys.readouterr().err
    assert cli.main(["next", str(tmp_path)]) == 2
    assert "error: not inside a project wiki" in capsys.readouterr().err


CHARTER_TASK = "initiate-project-and-program-management--establish-project-charter"


def _missing_for(r, tid):
    return sorted(m["skeleton"] for m in r["missing_deliverables"] if m["task_id"] == tid)


def test_template_and_derived_pair_listed_once(wiki):
    update_scope(wiki, {CHARTER_TASK: "in scope"}, "sow")
    names = _missing_for(next_steps(wiki, "Initiate"), CHARTER_TASK)
    assert "Project Charter Template" in names and "Project Charter" not in names
    new_deliverable(wiki, "Project Charter Template", REPO, date(2027, 3, 2))
    assert "Project Charter Template" not in _missing_for(next_steps(wiki, "Initiate"), CHARTER_TASK)


def test_one_deliverable_does_not_hide_other_skeletons(wiki):
    multi = None
    for t in TASKS:
        sks = [s for s in IDX["skeletons"] if t["id"] in (s.get("task_ids") or [])]
        tpl = {s["name"].lower() for s in sks if s["source"] == "template"}
        keep = [s for s in sks if not (s["source"] == "derived" and f"{s['name'].lower()} template" in tpl)]
        if len(keep) >= 2:
            multi = (t, keep)
            break
    assert multi, "bundle has no task with two skeletons"
    t, keep = multi
    update_scope(wiki, {t["id"]: "in scope"}, "sow")
    first, rest = keep[0], keep[1:]
    new_deliverable(wiki, first["name"], REPO, date(2027, 3, 2))
    # the scaffold may pick another task for a shared skeleton; pin the task so the test is exact
    p = next((wiki / "20-Deliverables").glob("*.md"))
    text = p.read_text(encoding="utf-8")
    p.write_text(re.sub(r"(?m)^task:.*$", f"task: {t['id']}", text, count=1), encoding="utf-8", newline="\n")
    names = _missing_for(next_steps(wiki, t["phase"]), t["id"])
    assert first["name"] not in names
    for s in rest:
        assert s["name"] in names


def test_delivered_is_recursive(wiki):
    update_scope(wiki, {CHARTER_TASK: "in scope"}, "sow")
    p = new_deliverable(wiki, "Project Charter Template", REPO, date(2027, 3, 2))
    sub = wiki / "20-Deliverables" / "sub"
    sub.mkdir()
    p.rename(sub / p.name)
    assert "Project Charter Template" not in _missing_for(next_steps(wiki, "Initiate"), CHARTER_TASK)
