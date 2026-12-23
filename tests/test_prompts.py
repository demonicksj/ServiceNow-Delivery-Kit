"""Checks on the prompt layer: skills, reviewer rubric and persona agents."""
import re
from pathlib import Path

import pytest

from sndelivery import cli
from sndelivery.notes import read_note

REPO = Path(__file__).resolve().parent.parent
SKILLS = ["sn-project-init", "sn-deliverable", "sn-workshop-prep", "sn-next-steps",
          "sn-meeting-notes"]
AGENTS = ["sn-pm", "sn-process-consultant", "sn-platform-architect", "sn-developer",
          "sn-test-lead", "sn-ocm-lead"]
SKILL_FILES = [REPO / "skills" / s / "SKILL.md" for s in SKILLS]
AGENT_FILES = [REPO / "agents" / f"{a}.md" for a in AGENTS]
RUBRIC = REPO / "harness" / "review-rubric" / "reviewer.md"
REFERENCES = sorted((REPO / "harness" / "reference").glob("*.md"))
ALL_FILES = SKILL_FILES + AGENT_FILES + [RUBRIC] + REFERENCES
BUNDLE_REF = re.compile(r"<bundle>/(harness/[\w./-]+\.md)")

CMD_RE = re.compile(r"py -3 -m sndelivery\s+([A-Za-z][\w-]*)")
HANGUL = re.compile(r"[ᄀ-ᇿ㄰-㆏ꥠ-꥿가-힯ힰ-퟿]")
EMOJI = re.compile(r"[\U0001F000-\U0001FAFF☀-➿⬀-⯿️‍]")


def _id(p: Path) -> str:
    return p.relative_to(REPO).as_posix()


@pytest.mark.parametrize("path", SKILL_FILES + AGENT_FILES, ids=_id)
def test_frontmatter_has_name_and_description(path):
    fm = read_note(path).fm
    assert fm.get("name"), f"{path} lacks frontmatter name"
    assert fm.get("description"), f"{path} lacks frontmatter description"


@pytest.mark.parametrize("path", SKILL_FILES, ids=_id)
def test_skill_name_matches_folder(path):
    assert read_note(path).fm["name"] == path.parent.name


@pytest.mark.parametrize("path", AGENT_FILES, ids=_id)
def test_agent_name_matches_file_and_has_tools(path):
    fm = read_note(path).fm
    assert fm["name"] == path.stem
    assert fm.get("tools")


@pytest.mark.parametrize("path", ALL_FILES, ids=_id)
def test_cli_commands_exist(path):
    text = path.read_text(encoding="utf-8")
    for cmd in CMD_RE.findall(text):
        assert cmd in cli.COMMANDS, f"{path.name} mentions unknown command: {cmd}"


@pytest.mark.parametrize("path", SKILL_FILES, ids=_id)
def test_skills_call_the_cli(path):
    assert CMD_RE.search(path.read_text(encoding="utf-8"))


@pytest.mark.parametrize("path", AGENT_FILES, ids=_id)
def test_agent_names_a_skill(path):
    text = path.read_text(encoding="utf-8")
    assert any(s in text for s in SKILLS), f"{path.name} names none of the four skills"


@pytest.mark.parametrize("path", SKILL_FILES + AGENT_FILES, ids=_id)
def test_skill_and_agent_reference_paths_exist(path):
    for rel in BUNDLE_REF.findall(path.read_text(encoding="utf-8")):
        assert (REPO / rel).is_file(), f"{path.name} points to missing bundle file: {rel}"


@pytest.mark.parametrize("path", AGENT_FILES, ids=_id)
def test_agent_lists_every_skill(path):
    text = path.read_text(encoding="utf-8")
    missing = [s for s in SKILLS if f"`{s}`" not in text]
    assert not missing, f"{path.name} does not list {missing}"


def test_reference_files_present():
    names = {p.name for p in REFERENCES}
    assert {"evidence-rules.md", "requirements-diagnosis.md"} <= names


@pytest.mark.parametrize("path", ALL_FILES, ids=_id)
def test_no_korean_or_emoji(path):
    text = path.read_text(encoding="utf-8")
    assert not HANGUL.search(text), f"{path.name} contains Korean characters"
    assert not EMOJI.search(text), f"{path.name} contains emoji"


def test_long_log_rules_present():
    rules = (REPO / "harness" / "reference" / "evidence-rules.md").read_text(encoding="utf-8")
    deliverable = (REPO / "skills" / "sn-deliverable" / "SKILL.md").read_text(encoding="utf-8")
    reviewer = (REPO / "harness" / "review-rubric" / "reviewer.md").read_text(encoding="utf-8")
    assert "Current state" in rules and "Relayed statements are `inferred`" in rules
    assert "sndelivery log <wiki>" in rules and "sndelivery log <wiki>" in deliverable
    assert "These markers stay when the fact is part of a conflict" in deliverable
    assert "lost its `Unverified:` or \"proposed\" marker" in reviewer
