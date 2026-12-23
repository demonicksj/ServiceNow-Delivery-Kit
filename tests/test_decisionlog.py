from pathlib import Path

from sndelivery import cli
from sndelivery.decisionlog import parse_log, render_entries, render_index

LOG = """# Decision Log

Intro text that is not an entry.

## 2026-04-16 - Older note without fields

Alex is the main contact.

## 2026-04-23 - Metric: Backlog size

ID: LOG-20260423-01
Fact: About 870 tickets.
Certainty: inferred
Quote: "650 old ones plus 220 new ones" (Northwind lead, 12:30)
Source: notes.md, session 01

## 2026-04-23 - Decision: Start with 30 users

ID: LOG-20260423-02
Fact: Rollout starts with 30 users.
Certainty: confirmed
Status: proposed
Quote: "start with 30" (delivery PM, 03:10)
Source: debrief.md, internal debrief

## 2026-04-23 - Current state: Queue status is passed by hand

ID: LOG-20260423-03
Fact: Queue status is passed by hand today.
Certainty: confirmed
Quote: "we email them" (Northwind analyst, 40:02)
Source: notes.md, session 01
"""


def write_wiki(tmp_path: Path) -> Path:
    root = tmp_path / "wiki"
    (root / "00-Project").mkdir(parents=True)
    (root / ".sn-delivery.json").write_text("{}", encoding="utf-8")
    (root / "00-Project" / "Decision-Log.md").write_text(LOG, encoding="utf-8")
    return root


def test_parse_log_reads_entries_and_legacy_notes():
    entries = parse_log(LOG)
    assert [e.id for e in entries] == ["", "LOG-20260423-01", "LOG-20260423-02", "LOG-20260423-03"]
    assert entries[0].date == "2026-04-16"
    assert entries[1].type == "Metric"
    assert entries[1].fields["Certainty"] == "inferred"
    assert entries[2].fields["Status"] == "proposed"
    assert entries[3].type == "Current state"


def test_index_has_one_line_per_entry():
    text = render_index(parse_log(LOG))
    lines = [l for l in text.splitlines() if l.startswith("| LOG-") or l.startswith("| -")]
    assert len(lines) == 4
    assert "| LOG-20260423-01 | 2026-04-23 | Metric | inferred | - |" in text
    assert "| LOG-20260423-02 | 2026-04-23 | Decision | confirmed | proposed |" in text
    assert "| - | 2026-04-16 | - | not stated | - | Older note without fields |" in text


def test_render_entries_prints_full_text():
    text = render_entries(parse_log(LOG), ["LOG-20260423-02"])
    assert "Fact: Rollout starts with 30 users." in text
    assert "Status: proposed" in text
    assert "870" not in text


def test_cli_log_filters_by_type(tmp_path, capsys):
    root = write_wiki(tmp_path)
    assert cli.main(["log", str(root), "--type", "Decision"]) == 0
    out = capsys.readouterr().out
    assert "LOG-20260423-02" in out
    assert "LOG-20260423-01" not in out


def test_cli_log_filters_by_certainty_and_text(tmp_path, capsys):
    root = write_wiki(tmp_path)
    assert cli.main(["log", str(root), "--certainty", "inferred"]) == 0
    out = capsys.readouterr().out
    assert "LOG-20260423-01" in out and "LOG-20260423-03" not in out
    assert cli.main(["log", str(root), "--grep", "queue"]) == 0
    out = capsys.readouterr().out
    assert "LOG-20260423-03" in out and "LOG-20260423-02" not in out


def test_cli_log_shows_entries_by_id(tmp_path, capsys):
    root = write_wiki(tmp_path)
    assert cli.main(["log", str(root), "--id", "LOG-20260423-01", "LOG-20260423-03"]) == 0
    out = capsys.readouterr().out
    assert "Fact: About 870 tickets." in out
    assert "Fact: Queue status" in out


def test_cli_log_unknown_id(tmp_path, capsys):
    root = write_wiki(tmp_path)
    assert cli.main(["log", str(root), "--id", "LOG-20990101-01"]) == 1
    assert "not found: LOG-20990101-01" in capsys.readouterr().out


def test_cli_log_outside_wiki(tmp_path, capsys):
    assert cli.main(["log", str(tmp_path)]) == 2
    assert "not inside a project wiki" in capsys.readouterr().err
