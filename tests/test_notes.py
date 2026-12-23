from pathlib import Path

from sndelivery.notes import parse_table, read_note, sections, slug, wikilinks

FIX = Path(__file__).parent / "fixtures" / "notes"
CHARTER = FIX / "Project Charter Template.md"
CHARTER_CRLF = FIX / "charter_crlf.md"


def test_frontmatter():
    note = read_note(CHARTER)
    assert note.fm["title"] == "Project Charter Template"
    assert note.name == "Project Charter Template"
    assert note.fm["template_guide"] == "true"


def test_crlf_bom_same():
    a, b = read_note(CHARTER), read_note(CHARTER_CRLF)
    assert b.body == a.body
    assert b.fm == a.fm
    assert "\r" not in b.body


def test_sections():
    note = read_note(CHARTER)
    secs = sections(note.body, 2)
    assert "Template usage guide" in secs
    usage = secs["Template usage guide"]
    subs = sections(usage, 3)
    assert list(subs) == [
        "When to use",
        "Who is involved",
        "Inputs needed before you start",
        "How to fill it in",
        "Field and section guide",
        "Review, approval and distribution",
        "Quality checklist",
        "Common mistakes",
    ]
    assert not usage.startswith("## ")


def test_parse_table():
    note = read_note(CHARTER)
    guide = sections(sections(note.body, 2)["Template usage guide"], 3)["Field and section guide"]
    rows = parse_table(guide)
    assert rows[0]["Section or field"] == "Cover"
    assert rows[0]["Filled by"] == "Project Manager"
    used = sections(note.body, 2)["Used in this Success Pack"]
    rows = parse_table(used)
    assert rows[0]["Phase - Workstream"] == "[[Get-Started_Project-and-Program-Management|Get started - Project and program management]]"
    assert parse_table("| A | B |\n|---|---|\n| [[A\\|B]] | x |") == [{"A": "[[A|B]]", "B": "x"}]


def test_wikilinks():
    assert wikilinks("[[Plan_X#Do Y\\|Do Y]]") == [("Plan_X", "Do Y", "Do Y")]
    assert wikilinks("a [[Foo]] b [[Bar|Baz]]") == [("Foo", None, None), ("Bar", None, "Baz")]


def test_slug():
    assert slug("Prepare for Process Workshop(s)") == "prepare-for-process-workshop-s"
    assert slug("Go-Live  Approach Planning") == "go-live-approach-planning"


def test_fm_quote_roundtrip(tmp_path):
    from sndelivery.notes import read_note
    from sndelivery.wiki import _fm
    vals = ['a "b" c', 'back\\slash', 'x: y', 'mix \\\" "q": z', "it's"]
    p = tmp_path / "n.md"
    p.write_bytes((_fm([(f"k{i}", v) for i, v in enumerate(vals)]) + "\nbody\n").encode("utf-8"))
    fm = read_note(p).fm
    assert [fm[f"k{i}"] for i in range(len(vals))] == vals
