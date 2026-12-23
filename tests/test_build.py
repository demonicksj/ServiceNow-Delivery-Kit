import json
from pathlib import Path

from sndelivery import cli
from sndelivery.build import build
from sndelivery.knowledge import load_index
from sndelivery.notes import read_note

MINI = Path(__file__).parent / "fixtures" / "minivault"


def _build(tmp_path):
    counts = build(MINI, tmp_path)
    return counts, load_index(tmp_path)


def test_index(tmp_path):
    counts, idx = _build(tmp_path)
    assert len(idx["tasks"]) == 13 == counts["tasks"]
    assert idx["notes"]["Project Charter Template"] == "knowledge/assets/Project Charter Template.md"
    assert (tmp_path / idx["notes"]["Now-Create-Roles"]).exists()
    assert len(idx["products"]) == 11
    assert {"name": "Project Manager", "side": "both"} in idx["roles"]
    assert {"name": "Business Sponsor", "side": "customer"} in idx["roles"]
    assert {"name": "Developer", "side": "delivery"} in idx["roles"]
    assert idx["built_from"] == MINI.name
    assert counts["assets"] == len(idx["assets"]) == 6


def test_skeletons(tmp_path):
    counts, idx = _build(tmp_path)
    sk = json.loads((tmp_path / "skeletons" / "project-charter-template.json").read_text(encoding="utf-8"))
    assert sk["source"] == "template"
    entry = next(s for s in idx["skeletons"] if s["id"] == "project-charter-template")
    assert entry["asset"] == "Project Charter Template"
    pb = next(s for s in idx["skeletons"] if s["name"] == "Product Backlog")
    assert pb["source"] == "derived" and (tmp_path / "skeletons" / f"{pb['id']}.json").exists()
    assert next(s for s in idx["skeletons"] if s["id"] == "project-ridac-template")["recurring"]
    assert counts["template_skeletons"] == 5
    assert counts["derived_skeletons"] > 0


def test_notes_lf_and_wikilinks_kept(tmp_path):
    build(MINI, tmp_path)
    src = (MINI / "Now-Create-Roles.md").read_bytes().decode("utf-8").lstrip("﻿").replace("\r\n", "\n")
    assert (tmp_path / "knowledge/roles.md").read_bytes().decode("utf-8") == src
    assert b"\r" not in (tmp_path / "knowledge/roles.md").read_bytes()
    assert "[[" in src


def test_unresolved_links_tolerated(tmp_path, capsys):
    # charter links to a task that no cell in the minivault defines
    _, idx = _build(tmp_path)
    ids = {t["id"] for t in idx["tasks"]}
    charter = next(a for a in idx["assets"] if a["name"] == "Project Charter Template")
    assert any(t not in ids for t in charter["tasks"])
    assert "unknown task" in capsys.readouterr().err


def test_deterministic(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    build(MINI, a)
    build(MINI, b)
    files = lambda r: sorted(p.relative_to(r).as_posix() for p in r.rglob("*") if p.is_file())
    assert files(a) == files(b)
    assert (a / "index.json").read_bytes().replace(str(a).encode(), b"") == (b / "index.json").read_bytes()
    assert (a / "index.json").read_bytes().endswith(b"\n")


def test_duplicate_task_ids(tmp_path):
    vault = tmp_path / "v"
    (vault / "Assets").mkdir(parents=True)
    src = (MINI / "Plan_Project-and-Program-Management.md").read_text(encoding="utf-8")
    name = read_note(MINI / "Plan_Project-and-Program-Management.md").body
    # duplicate the whole process block under a second process name
    import re
    m = re.search(r"(?ms)^## Process:.*?(?=^## |\Z)", src)
    block = m.group(0)
    first = re.match(r"## Process:\s*(.*)", block).group(1)
    dup = block.replace(first, first + " Again", 1)
    (vault / "Plan_Project-and-Program-Management.md").write_text(src.rstrip("\n") + "\n\n" + dup, encoding="utf-8", newline="\n")
    out = tmp_path / "o"
    build(vault, out)
    ids = [t["id"] for t in load_index(out)["tasks"]]
    assert len(ids) == len(set(ids))
    base = [i for i in ids if "--" in i and i.count("--") == 2]
    assert base, ids
    assert all(i.endswith("again") or "again" in i for i in base)


def test_cli(tmp_path, capsys):
    assert cli.COMMANDS == ("build", "validate", "init", "update-scope", "deliverable", "workshop", "next", "log", "hook", "eval-compare")
    assert cli.main(["build", "--vault", str(MINI), "--out", str(tmp_path)]) == 0
    assert "tasks: 13" in capsys.readouterr().out
