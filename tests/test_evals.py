import json
import shutil
from datetime import date
from pathlib import Path

import pytest

from conftest import bundle_dir
from sndelivery import cli
from sndelivery.notes import read_note
from sndelivery.evals import compare, filled_fields, review_stats
from sndelivery.validate import validate_deliverable, validate_wiki
from sndelivery.scaffold import new_deliverable, new_workshop_brief
from sndelivery.wiki import init_wiki

REPO = bundle_dir()
FIX = Path(__file__).parent / "fixtures" / "eval_runs"
CUSTOMERS = REPO / "harness" / "evals" / "customers"
DELIV = "20-Deliverables/Project Charter Template.md"


@pytest.fixture(autouse=True)
def env(monkeypatch, tmp_path):
    monkeypatch.setenv("SN_DELIVERY_BUNDLE", str(REPO))
    monkeypatch.setenv("SN_DELIVERY_HOME", str(tmp_path / "home"))


def rows(table: str, run: str):
    out = []
    for ln in table.splitlines()[2:]:
        cells = [c.strip() for c in ln.strip("|").split("|")]
        if cells[2] == run:
            out.append(cells)
    return out


def test_compare_same_structure():
    table = compare(FIX)
    a, b = rows(table, "phrasing-a")[0], rows(table, "phrasing-b")[0]
    assert a[0] == "northwind" and a[1] == "Project Charter Template"
    assert a[3] == b[3] == "1.00"
    assert a[4] == "0.75" and b[4] == ""          # review only on run a
    assert a[5] == b[5] == "0"
    assert a[6] == "2" and b[6] == ""
    assert a[7] == b[7] == "True"


def test_compare_structure_mismatch(tmp_path):
    runs = tmp_path / "runs"
    shutil.copytree(FIX, runs)
    p = runs / "phrasing-b" / "northwind" / DELIV
    t = p.read_text(encoding="utf-8")
    p.write_text(t.replace("Sample content for the eval fixture.", "<!-- fill -->", 1),
                 encoding="utf-8", newline="\n")
    table = compare(runs)
    a, b = rows(table, "phrasing-a")[0], rows(table, "phrasing-b")[0]
    assert a[3] == "1.00" and b[3] != "1.00"
    assert a[7] == b[7] == "False"


def test_compare_deliverable_missing_in_one_run(tmp_path):
    runs = tmp_path / "runs"
    shutil.copytree(FIX, runs)
    (runs / "phrasing-b" / "northwind" / DELIV).unlink()
    table = compare(runs)
    assert rows(table, "phrasing-b") == []
    assert rows(table, "phrasing-a")[0][7] == "False"


def test_compare_finds_nested_wiki(tmp_path):
    runs = tmp_path / "runs"
    shutil.copytree(FIX, runs)
    inner = runs / "phrasing-a" / "northwind"
    nested = runs / "phrasing-a" / "wrapped"
    nested.mkdir()
    shutil.move(str(inner), str(nested / "Northwind-Bank-ITSM"))
    assert rows(compare(runs), "phrasing-a")[0][0] == "wrapped"


def test_filled_fields_and_review_stats(tmp_path):
    body = "## A\n<!-- field: f-a -->\n<!-- what: x -->\ntext\n\n## B\n<!-- field: f-b -->\n<!-- what: y -->\n<!-- fill -->\n"
    assert filled_fields(body) == {"f-a": True, "f-b": False}
    assert review_stats(tmp_path / "none.review.md") == (None, None)
    r = tmp_path / "x.review.md"
    r.write_text("## Invented-looking facts\n\n- None found\n\n## Other findings\n\n- one\n\nreview_score: 2/4\n",
                 encoding="utf-8")
    assert review_stats(r) == (0.5, 0)


def test_cli_eval_compare(capsys, tmp_path):
    assert cli.main(["eval-compare", str(FIX)]) == 0
    assert "| northwind | Project Charter Template | phrasing-a |" in capsys.readouterr().out
    assert cli.main(["eval-compare", str(tmp_path / "missing")]) == 2
    assert capsys.readouterr().err.startswith("error:")


def test_cli_eval_compare_without_bundle(capsys, monkeypatch, tmp_path):
    monkeypatch.setenv("SN_DELIVERY_BUNDLE", str(tmp_path / "no-bundle"))
    assert cli.main(["eval-compare", str(FIX)]) == 2
    assert capsys.readouterr().err.startswith("error:")


@pytest.mark.parametrize("name", ["northwind-bank", "coastal-health", "metro-utilities"])
def test_customer_files_init(tmp_path, name):
    answers = json.loads((CUSTOMERS / f"{name}.json").read_text(encoding="utf-8"))
    root = init_wiki(answers, REPO, tmp_path / "out")
    assert validate_wiki(root).ok


def test_coastal_tasks_start_in_scope(tmp_path):
    answers = json.loads((CUSTOMERS / "coastal-health.json").read_text(encoding="utf-8"))
    root = init_wiki(answers, REPO, tmp_path / "out")
    assert "scope: in scope" in next((root / "10-Plan" / "Initiate").glob("Establish-Project-Charter*.md")).read_text(encoding="utf-8")


REVIEWED = {
    "charter": "Project Charter Template.md",
    "kickoff": "Project Team Kickoff Presentation Template.md",
    "status": "Project Status Report Template-2027-02-19.md",
}
BRIEF = "Incident Management - Process Workshop-brief.md"
EXAMPLE_FILES = [f"20-Deliverables/{n}" for n in REVIEWED.values()] + [f"30-Workshops/{BRIEF}"]


def _finish(path: Path, score: str | None) -> None:
    """Fill every field, approve, and add a review when a score is given."""
    text = path.read_text(encoding="utf-8").replace("<!-- fill -->", "Invented text about a fictional bank.")
    text = text.replace("status: draft", "status: approved")
    if score:
        text = text.replace('review_score: ""', f"review_score: {score}")
        path.with_name(path.stem + ".review.md").write_text(
            f"# Review: {path.name}\n\n## Invented-looking facts\n\n- None found\n\nreview_score: {score}\n",
            encoding="utf-8", newline="\n")
    path.write_text(text, encoding="utf-8", newline="\n")


@pytest.fixture(scope="module")
def example(tmp_path_factory):
    """A fictional finished project wiki, generated with the package."""
    tmp = tmp_path_factory.mktemp("example")
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("SN_DELIVERY_BUNDLE", str(REPO))
        mp.setenv("SN_DELIVERY_HOME", str(tmp / "home"))
        answers = json.loads((CUSTOMERS / "northwind-bank.json").read_text(encoding="utf-8"))
        root = init_wiki(answers, REPO, tmp / "out")
        day = date(2027, 2, 19)
        for query, score in (("Project Charter Template", "3/4"),
                             ("Project Team Kickoff Presentation Template", "2/2"),
                             ("Project Status Report Template", "1/2")):
            _finish(new_deliverable(root, query, REPO, day), score)
        _finish(new_workshop_brief(root, "incident", REPO, day), None)
    return root


def test_example_has_four_exemplars(example):
    found = sorted(p.relative_to(example).as_posix()
                   for d in ("20-Deliverables", "30-Workshops") for p in (example / d).glob("*.md")
                   if not p.name.endswith(".review.md"))
    assert found == sorted(EXAMPLE_FILES)
    assert (example / "20-Deliverables" / "Project Charter Template.review.md").is_file()


@pytest.mark.parametrize("rel", EXAMPLE_FILES, ids=lambda r: r.split("/")[-1])
def test_example_deliverable_passes(example, rel):
    path = example / rel
    rep = validate_deliverable(path)
    assert rep.ok, rep.errors
    text = path.read_text(encoding="utf-8")
    assert "status: approved" in text
    assert "fictional" in text


def test_example_wiki_passes(example):
    rep = validate_wiki(example)
    assert rep.ok, rep.errors


@pytest.mark.parametrize("name", list(REVIEWED.values()))
def test_example_review_matches_score(example, name):
    d = example / "20-Deliverables"
    fm_score = read_note(d / name).fm["review_score"]
    review = (d / name.replace(".md", ".review.md")).read_text(encoding="utf-8")
    assert review.rstrip().endswith(f"review_score: {fm_score}")
    rate, invented = review_stats(d / name.replace(".md", ".review.md"))
    assert rate is not None and invented == 0
