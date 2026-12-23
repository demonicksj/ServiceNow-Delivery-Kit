import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import bundle_dir, copy_code
REPO = bundle_dir()
INSTALLER = REPO / "tools" / "install_skills.py"
FIX = Path(__file__).parent / "fixtures" / "wiki_ok"
MARK = ".sn-delivery-installed"


def run_install(home, *args):
    return subprocess.run([sys.executable, str(INSTALLER), "--home", str(home), *args],
                          capture_output=True, text=True, encoding="utf-8")


def snapshot(home):
    return sorted((p.relative_to(home).as_posix(), p.read_bytes() if p.is_file() else None)
                  for p in home.rglob("*"))


def test_install_creates_targets(tmp_path):
    r = run_install(tmp_path)
    assert r.returncode == 0, r.stdout + r.stderr
    skills = sorted(p.name for p in (REPO / "skills").iterdir() if p.is_dir())
    for s in skills:
        assert (tmp_path / ".claude" / "skills" / s / "SKILL.md").is_file()
        assert (tmp_path / ".claude" / "skills" / s / MARK).is_file()
    agents = sorted(p.name for p in (REPO / "agents").glob("*.md"))
    for a in agents:
        assert (tmp_path / ".claude" / "agents" / a).is_file()
    manifest = (tmp_path / ".claude" / "agents" / MARK).read_text(encoding="utf-8").split()
    assert manifest == agents
    b = tmp_path / ".sn-delivery" / "bundle"
    for item in ("sndelivery", "knowledge", "skeletons", "index.json", "harness", "VERSION", "run.py", MARK):
        assert (b / item).exists(), item
    assert not list(b.rglob("__pycache__"))
    assert not (tmp_path / ".claude" / "settings.json").exists()
    snip = b / "harness" / "hooks" / "settings.snippet.json"
    assert str(snip) in r.stdout or snip.as_posix() in r.stdout.replace("\\", "/")
    text = snip.read_text(encoding="utf-8")
    assert "<BUNDLE>" not in text and b.resolve().as_posix() in text
    cmd = json.loads(text)["hooks"]["PostToolUse"][0]["hooks"][0]["command"]
    assert cmd.endswith('/run.py" hook')


def test_launcher_runs(tmp_path):
    assert run_install(tmp_path).returncode == 0
    run_py = tmp_path / ".sn-delivery" / "bundle" / "run.py"
    r = subprocess.run([sys.executable, str(run_py), "next", "--help"], capture_output=True, text=True,
                       cwd=str(tmp_path))
    assert r.returncode == 0 and "wiki" in r.stdout


def test_second_install_updates_in_place(tmp_path):
    assert run_install(tmp_path).returncode == 0
    skill = next(p for p in (tmp_path / ".claude" / "skills").iterdir() if p.is_dir())
    (skill / "stale.txt").write_text("x", encoding="utf-8")
    (tmp_path / ".claude" / "skills" / "sn-gone").mkdir()
    (tmp_path / ".claude" / "skills" / "sn-gone" / MARK).write_text("x", encoding="utf-8")
    agents = tmp_path / ".claude" / "agents"
    (agents / "sn-gone.md").write_text("x", encoding="utf-8")
    man = agents / MARK
    man.write_text(man.read_text(encoding="utf-8") + "sn-gone.md\n", encoding="utf-8")
    (tmp_path / ".sn-delivery" / "bundle" / "sndelivery" / "old.py").write_text("x", encoding="utf-8")
    assert run_install(tmp_path).returncode == 0
    assert not (skill / "stale.txt").exists()
    assert (skill / "SKILL.md").is_file()
    assert not (tmp_path / ".claude" / "skills" / "sn-gone").exists()
    assert not (agents / "sn-gone.md").exists()
    assert "sn-gone.md" not in man.read_text(encoding="utf-8")
    assert not (tmp_path / ".sn-delivery" / "bundle" / "sndelivery" / "old.py").exists()


def test_unowned_agent_blocks_everything(tmp_path):
    agents = tmp_path / ".claude" / "agents"
    agents.mkdir(parents=True)
    (agents / "sn-pm.md").write_text("mine", encoding="utf-8")
    before = snapshot(tmp_path)
    r = run_install(tmp_path)
    assert r.returncode == 1 and "sn-pm.md" in r.stdout
    assert snapshot(tmp_path) == before


def test_unowned_skill_and_bundle_block(tmp_path):
    (tmp_path / ".claude" / "skills" / "sn-pm-skill").mkdir(parents=True)
    name = next(p.name for p in (REPO / "skills").iterdir() if p.is_dir())
    (tmp_path / ".claude" / "skills" / name).mkdir()
    (tmp_path / ".sn-delivery" / "bundle").mkdir(parents=True)
    before = snapshot(tmp_path)
    r = run_install(tmp_path)
    assert r.returncode == 1
    assert name in r.stdout and "bundle" in r.stdout
    assert snapshot(tmp_path) == before


def test_uninstall_only_owned(tmp_path):
    assert run_install(tmp_path).returncode == 0
    other_skill = tmp_path / ".claude" / "skills" / "mine"
    other_skill.mkdir()
    (other_skill / "SKILL.md").write_text("m", encoding="utf-8")
    other_agent = tmp_path / ".claude" / "agents" / "mine.md"
    other_agent.write_text("m", encoding="utf-8")
    (tmp_path / ".sn-delivery" / "registry.json").write_text("{}", encoding="utf-8")
    r = run_install(tmp_path, "--uninstall")
    assert r.returncode == 0
    assert (other_skill / "SKILL.md").is_file() and other_agent.is_file()
    assert (tmp_path / ".sn-delivery" / "registry.json").is_file()
    assert not (tmp_path / ".sn-delivery" / "bundle").exists()
    assert sorted(p.name for p in (tmp_path / ".claude" / "skills").iterdir()) == ["mine"]
    assert sorted(p.name for p in (tmp_path / ".claude" / "agents").iterdir()) == ["mine.md"]


@pytest.mark.parametrize("missing", ["all", "knowledge", "skeletons", "index.json"])
def test_install_refuses_unbuilt_bundle(tmp_path, missing):
    src, home = tmp_path / "src", tmp_path / "home"
    copy_code(src)
    home.mkdir()
    if missing != "all":
        for item in ("knowledge", "skeletons"):
            if item != missing:
                (src / item).mkdir()
        if missing != "index.json":
            (src / "index.json").write_text("{}", encoding="utf-8")
    r = subprocess.run([sys.executable, str(src / "tools" / "install_skills.py"), "--home", str(home)],
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 1, r.stdout + r.stderr
    assert "sndelivery build --vault" in r.stdout
    assert (missing if missing != "all" else "knowledge, skeletons, index.json") in r.stdout
    assert snapshot(home) == []


# ---- hook ----

def run_hook(stdin, tmp_path):
    env = {**__import__("os").environ, "SN_DELIVERY_BUNDLE": str(REPO),
           "SN_DELIVERY_HOME": str(tmp_path / "home"), "PYTHONPATH": str(REPO)}
    return subprocess.run([sys.executable, "-m", "sndelivery", "hook"], input=stdin, capture_output=True,
                          text=True, encoding="utf-8", env=env, cwd=str(tmp_path))


def payload(p):
    return json.dumps({"tool_input": {"file_path": str(p)}})


@pytest.fixture
def wiki(tmp_path):
    dest = tmp_path / "wiki"
    shutil.copytree(FIX, dest)
    return dest


def test_hook_non_wiki_silent(tmp_path):
    f = tmp_path / "notes.md"
    f.write_text("x", encoding="utf-8")
    r = run_hook(payload(f), tmp_path)
    assert r.returncode == 0 and r.stdout == "" and r.stderr == ""


def test_hook_ignores_review_and_other_folders(wiki, tmp_path):
    f = wiki / "20-Deliverables" / "Project Charter.review.md"
    f.write_text("garbage", encoding="utf-8")
    assert run_hook(payload(f), tmp_path).returncode == 0
    g = wiki / "10-Plan"
    g.mkdir()
    (g / "x.md").write_text("garbage", encoding="utf-8")
    r = run_hook(payload(g / "x.md"), tmp_path)
    assert r.returncode == 0 and r.stderr == ""


def test_hook_malformed_stdin(tmp_path):
    for s in ("", "not json", "[]", '{"tool_input": 3}'):
        r = run_hook(s, tmp_path)
        assert r.returncode == 0 and r.stderr == ""


def test_hook_invalid_deliverable(wiki, tmp_path):
    f = wiki / "20-Deliverables" / "Project Charter.md"
    f.write_text(f.read_text(encoding="utf-8").replace("[TBD: PM sponsor name]", "[TBD]"),
                 encoding="utf-8", newline="\n")
    r = run_hook(payload(f), tmp_path)
    assert r.returncode == 2
    assert "malformed [TBD]" in r.stderr
    assert "validation: fail" in f.read_text(encoding="utf-8")


def test_hook_valid_deliverable(wiki, tmp_path):
    f = wiki / "20-Deliverables" / "Project Charter.md"
    r = run_hook(payload(f), tmp_path)
    assert r.returncode == 0 and r.stderr == ""
    assert "validation: pass" in f.read_text(encoding="utf-8")


def test_hook_brief(wiki, tmp_path):
    d = wiki / "30-Workshops"
    d.mkdir()
    f = d / "Incident-brief.md"
    f.write_text("---\nworkshop: W\nasset: W\nstatus: draft\ncreated: 2026-12-04\n---\n\n## Objectives\n<!-- fill -->\n",
                 encoding="utf-8", newline="\n")
    r = run_hook(payload(f), tmp_path)
    assert r.returncode == 2 and "unfilled field: Objectives" in r.stderr
    f.write_text(f.read_text(encoding="utf-8").replace("<!-- fill -->", "Done."), encoding="utf-8", newline="\n")
    assert run_hook(payload(f), tmp_path).returncode == 0
    assert "status: validated" in f.read_text(encoding="utf-8")


def test_hook_setup_failure_exits_zero(wiki, tmp_path):
    f = wiki / "20-Deliverables" / "Project Charter.md"
    env = {**__import__("os").environ, "SN_DELIVERY_BUNDLE": str(tmp_path / "nobundle"),
           "SN_DELIVERY_HOME": str(tmp_path / "home"), "PYTHONPATH": str(REPO)}
    r = subprocess.run([sys.executable, "-m", "sndelivery", "hook"], input=payload(f), capture_output=True,
                       text=True, encoding="utf-8", env=env, cwd=str(tmp_path))
    assert r.returncode == 0 and "skipped" in r.stderr


def _clean_env(decoy_home):
    env = {k: v for k, v in __import__("os").environ.items()
           if k not in ("SN_DELIVERY_BUNDLE", "SN_DELIVERY_HOME", "PYTHONPATH")}
    env["USERPROFILE"] = env["HOME"] = str(decoy_home)  # a stray write would land here, not in the real home
    return env


def test_launcher_sets_bundle_and_home_for_hook(wiki, tmp_path):
    home, decoy = tmp_path / "h", tmp_path / "decoy"
    decoy.mkdir()
    assert run_install(home).returncode == 0
    run_py = home / ".sn-delivery" / "bundle" / "run.py"
    f = wiki / "20-Deliverables" / "Project Charter.md"
    f.write_text(f.read_text(encoding="utf-8").replace("[TBD: PM sponsor name]", "[TBD]"),
                 encoding="utf-8", newline="\n")
    r = subprocess.run([sys.executable, str(run_py), "hook"], input=payload(f), capture_output=True,
                       text=True, encoding="utf-8", env=_clean_env(decoy), cwd=str(tmp_path))
    assert r.returncode == 2, r.stderr
    assert "malformed [TBD]" in r.stderr and "skipped" not in r.stderr


def test_launcher_init_registers_in_bundle_home(tmp_path):
    home, decoy = tmp_path / "h", tmp_path / "decoy"
    decoy.mkdir()
    assert run_install(home).returncode == 0
    run_py = home / ".sn-delivery" / "bundle" / "run.py"
    answers = REPO / "harness" / "evals" / "customers" / "coastal-health.json"
    r = subprocess.run([sys.executable, str(run_py), "init", "--answers", str(answers), "--dest",
                        str(tmp_path / "out")], capture_output=True, text=True, encoding="utf-8",
                       env=_clean_env(decoy), cwd=str(tmp_path))
    assert r.returncode == 0, r.stderr
    reg = home / ".sn-delivery" / "registry.json"
    assert reg.is_file() and "Coastal" in reg.read_text(encoding="utf-8")
    assert not (decoy / ".sn-delivery").exists()
