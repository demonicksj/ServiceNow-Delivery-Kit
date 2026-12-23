import json
import shutil
from pathlib import Path

import pytest

from conftest import bundle_dir
from sndelivery import cli
from sndelivery.validate import NotInWiki, find_root, validate_deliverable, validate_wiki

REPO = bundle_dir()
FIX = Path(__file__).parent / "fixtures" / "wiki_ok"


@pytest.fixture(autouse=True)
def env(monkeypatch, tmp_path):
    monkeypatch.setenv("SN_DELIVERY_BUNDLE", str(REPO))
    monkeypatch.setenv("SN_DELIVERY_HOME", str(tmp_path / "home"))


@pytest.fixture
def wiki(tmp_path):
    dest = tmp_path / "wiki"
    shutil.copytree(FIX, dest)
    return dest


def deliv(wiki):
    return wiki / "20-Deliverables" / "Project Charter.md"


def edit(p, old, new):
    t = p.read_text(encoding="utf-8")
    assert old in t
    p.write_text(t.replace(old, new), encoding="utf-8", newline="\n")


def test_fixture_passes():
    r = validate_deliverable(deliv(FIX))
    assert r.errors == [] and r.ok and r.tbd == 1
    assert validate_wiki(FIX).ok


def test_missing_field(wiki):
    edit(deliv(wiki), "<!-- field: f-scope-statement -->\n", "")
    r = validate_deliverable(deliv(wiki))
    assert not r.ok and any("f-scope-statement" in e for e in r.errors)


def test_field_without_heading(wiki):
    edit(deliv(wiki), "## Scope Statement\n\n", "")
    r = validate_deliverable(deliv(wiki))
    assert any("f-scope-statement" in e for e in r.errors)


def test_fill_left(wiki):
    edit(deliv(wiki), "<!-- field: f-budget -->\n", "<!-- field: f-budget -->\n<!-- fill -->\n")
    r = validate_deliverable(deliv(wiki))
    assert any("f-budget" in e and "fill" in e for e in r.errors)


def test_password(wiki):
    edit(deliv(wiki), "Draft content for budget", "password: hunter2 budget")
    r = validate_deliverable(deliv(wiki))
    assert not r.ok and not any("hunter2" in e for e in r.errors)


def test_other_customer(wiki, tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    (home / "registry.json").write_text(json.dumps({"projects": [
        {"customer": "Contoso", "project": "X", "path": "/x"},
        {"customer": "northwind bank", "project": "Y", "path": "/y"}]}), encoding="utf-8")
    assert validate_deliverable(deliv(wiki)).ok
    edit(deliv(wiki), "Draft content for budget", "As done for contoso, budget")
    r = validate_deliverable(deliv(wiki))
    assert any("Contoso" in e for e in r.errors)


def test_bare_tbd(wiki):
    edit(deliv(wiki), "[TBD: PM sponsor name]", "[TBD]")
    r = validate_deliverable(deliv(wiki))
    assert not r.ok and r.tbd == 0


def test_unknown_template(wiki):
    edit(deliv(wiki), "template: Project Charter Template", "template: Nope")
    assert "unknown template: Nope" in validate_deliverable(deliv(wiki)).errors


def test_wiki_rules(wiki):
    (wiki / "10-Plan").mkdir()
    (wiki / "10-Plan" / "T.md").write_text("---\nscope: maybe\n---\n[[Ghost]] [[Project Charter]]\n", encoding="utf-8")
    r = validate_wiki(wiki)
    errs = " ".join(r.errors)
    assert "Ghost" in errs and "scope" in errs and "progress" in errs and "Project Charter]]" not in errs


def test_find_root(tmp_path, wiki):
    assert find_root(deliv(wiki)) == wiki.resolve()
    with pytest.raises(NotInWiki):
        find_root(tmp_path)


def test_cli(wiki, tmp_path, capsys):
    f = deliv(wiki)
    assert cli.main(["validate", str(f), "--write-status"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] and out["tbd"] == 1
    t = f.read_text(encoding="utf-8")
    assert "validation: pass" in t and "status: validated" in t
    assert cli.main(["validate", str(wiki)]) == 0
    capsys.readouterr()
    edit(f, "[TBD: PM sponsor name]", "[TBD]")
    assert cli.main(["validate", str(f), "--write-status"]) == 1
    assert "validation: fail" in f.read_text(encoding="utf-8")
    capsys.readouterr()
    stray = tmp_path / "stray.md"
    stray.write_text("x", encoding="utf-8")
    assert cli.main(["validate", str(stray)]) == 2
    assert "not inside a project wiki" in capsys.readouterr().err
    assert cli.main(["validate", str(tmp_path / "nope.md")]) == 2


def test_write_status_bom_crlf(wiki):
    f = deliv(wiki)
    t = f.read_bytes().decode("utf-8").replace("\n", "\r\n")
    f.write_bytes(b"\xef\xbb\xbf" + t.encode("utf-8"))
    assert cli.main(["validate", str(f), "--write-status"]) == 0
    out = f.read_bytes()
    assert not out.startswith(b"\xef\xbb\xbf") and b"\r" not in out
    txt = out.decode("utf-8")
    assert "validation: pass" in txt and "status: validated" in txt


def test_write_status_no_frontmatter_errors(wiki, capsys):
    f = wiki / "20-Deliverables" / "Bare.md"
    f.write_text("# no fm\n", encoding="utf-8")
    assert cli.main(["validate", str(f), "--write-status"]) == 2
    assert "error:" in capsys.readouterr().err


def _registry(tmp_path, content):
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    (home / "registry.json").write_text(content, encoding="utf-8")


def test_customer_korean_and_boundaries(wiki, tmp_path):
    _registry(tmp_path, json.dumps({"projects": [{"customer": "한빛"}, {"customer": "Contoso"}]}))
    edit(deliv(wiki), "Draft content for budget", "한빛은 budget")
    assert any("한빛" in e for e in validate_deliverable(deliv(wiki)).errors)
    edit(deliv(wiki), "한빛은 budget", "Contoso의 budget")
    assert any("Contoso" in e for e in validate_deliverable(deliv(wiki)).errors)
    edit(deliv(wiki), "Contoso의 budget", "Contosoville budget")
    assert validate_deliverable(deliv(wiki)).ok


@pytest.mark.parametrize("content", ["[1,2]", '{"projects":[1]}', "not json", '{"projects":[{"customer":3}]}'])
def test_bad_registry_warns(wiki, tmp_path, content):
    _registry(tmp_path, content)
    r = validate_deliverable(deliv(wiki))
    assert r.ok and r.warnings


def test_missing_bundle_index(wiki, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("SN_DELIVERY_BUNDLE", str(tmp_path / "nobundle"))
    assert cli.main(["validate", str(deliv(wiki))]) == 2
    assert capsys.readouterr().err.startswith("error:")


def test_corrupt_config(wiki, capsys):
    (wiki / ".sn-delivery.json").write_text("{oops", encoding="utf-8")
    assert cli.main(["validate", str(deliv(wiki))]) == 2
    assert capsys.readouterr().err.startswith("error:")
    assert cli.main(["validate", str(wiki)]) == 2
    assert capsys.readouterr().err.startswith("error:")


def test_wikilink_forms(wiki):
    (wiki / "90-Reference" / "diagrams").mkdir(parents=True)
    (wiki / "90-Reference" / "diagrams" / "flow.svg").write_text("<svg/>", encoding="utf-8")
    (wiki / "90-Reference" / "Note.md").write_text("hi\n", encoding="utf-8")
    (wiki / "90-Reference" / "Guide.md").write_text("![[flow.svg]] [[sub/Note]] [[Note.md]] [[Note#H]]\n", encoding="utf-8")
    assert validate_wiki(wiki).ok
    (wiki / "Outside.md").write_text("[[gone.svg]]\n", encoding="utf-8")
    assert any("gone.svg" in e for e in validate_wiki(wiki).errors)


def test_reference_links_are_warnings(wiki):
    (wiki / "90-Reference").mkdir(exist_ok=True)
    (wiki / "90-Reference" / "Guide.md").write_text("[[gone]] ![[gone.svg]]\n", encoding="utf-8")
    r = validate_wiki(wiki)
    assert r.ok and r.errors == []
    assert any("90-Reference" in w and "2" in w for w in r.warnings)


BRIEF = """---
workshop: Incident Workshop
asset: Incident Workshop
status: draft
created: 2026-12-04
---

# Incident Workshop - brief

## Objectives
<!-- guidance -->
{a}

## Attendees
<!-- guidance -->
{b}
"""


def brief(wiki, a="<!-- fill -->", b="<!-- fill -->"):
    d = wiki / "30-Workshops"
    d.mkdir(exist_ok=True)
    p = d / "Incident Workshop-brief.md"
    p.write_text(BRIEF.format(a=a, b=b), encoding="utf-8", newline="\n")
    return p


def test_brief_fresh_only_unfilled(wiki):
    r = validate_deliverable(brief(wiki))
    assert not r.ok
    assert sorted(r.errors) == ["unfilled field: Attendees", "unfilled field: Objectives"]


def test_brief_filled_passes_and_status(wiki, capsys):
    p = brief(wiki, "Why we meet [TBD: date]", "- Jo - PM")
    r = validate_deliverable(p)
    assert r.ok and r.tbd == 1
    assert cli.main(["validate", str(p), "--write-status"]) == 0
    t = p.read_text(encoding="utf-8")
    assert "status: validated" in t and "validation" not in t


def test_brief_still_checks_credentials(wiki):
    r = validate_deliverable(brief(wiki, "password: x", "- Jo"))
    assert any("credential" in e for e in r.errors)


def _fresh_brief(wiki):
    d = wiki / "30-Workshops"
    d.mkdir(exist_ok=True)
    p = d / "Incident Workshop-brief.md"
    p.write_text(BRIEF.format(a="<!-- fill -->", b="<!-- fill -->"), encoding="utf-8", newline="\n")
    return p


def test_validate_wiki_checks_briefs(wiki):
    p = _fresh_brief(wiki)
    r = validate_wiki(wiki)
    assert not r.ok
    assert "30-Workshops/Incident Workshop-brief.md: unfilled field: Objectives" in r.errors
    p.write_text(BRIEF.format(a="Why we meet", b="- Jo - PM"), encoding="utf-8", newline="\n")
    assert validate_wiki(wiki).ok
    (wiki / "30-Workshops" / "Incident Workshop-brief.review.md").write_text("garbage", encoding="utf-8")
    assert validate_wiki(wiki).ok


def test_cli_utf8_korean_under_cp1252(tmp_path):
    import os
    import subprocess
    import sys
    answers = json.loads((REPO / "harness" / "evals" / "customers" / "northwind-bank.json").read_text(encoding="utf-8"))
    answers["customer"] = "한빛은행"
    af = tmp_path / "a.json"
    af.write_text(json.dumps(answers, ensure_ascii=False), encoding="utf-8")
    env = {**os.environ, "SN_DELIVERY_BUNDLE": str(REPO), "SN_DELIVERY_HOME": str(tmp_path / "home"),
           "PYTHONPATH": str(REPO), "PYTHONIOENCODING": "cp1252"}
    run = lambda *a: subprocess.run([sys.executable, "-m", "sndelivery", *a], capture_output=True,
                                    env=env, cwd=str(tmp_path))
    r = run("init", "--answers", str(af), "--dest", str(tmp_path / "out"))
    assert r.returncode == 0, r.stderr
    path = Path(r.stdout.decode("utf-8").strip())
    assert "한빛은행" in str(path) and path.is_dir()
    r = run("validate", str(path))
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout.decode("utf-8"))["ok"] is True
    r = run("deliverable", str(path), "zzz-한글-없음")
    assert r.returncode == 1 and "한글".encode("utf-8") in r.stdout

