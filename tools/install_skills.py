#!/usr/bin/env python3
"""Install or uninstall the ServiceNow delivery skills, agents and bundle.

Usage: install_skills.py [--home <dir>] [--uninstall]

Never edits settings.json. Only touches items it owns (marker file).
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
MARKER = ".sn-delivery-installed"
BUNDLE_ITEMS = ("sndelivery", "knowledge", "skeletons", "harness", "index.json", "VERSION")
BUILT_ITEMS = ("knowledge", "skeletons", "index.json")
LAUNCHER = '''import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)
os.environ.setdefault("SN_DELIVERY_BUNDLE", _HERE)
os.environ.setdefault("SN_DELIVERY_HOME", os.path.dirname(_HERE))

from sndelivery.cli import main

sys.exit(main())
'''


def _ignore(_dir, names):
    return [n for n in names if n == "__pycache__" or n.endswith(".pyc")]


def _rm(p: Path) -> None:
    if p.is_dir():
        shutil.rmtree(p)
    elif p.exists():
        p.unlink()


def _paths(home: Path):
    claude = home / ".claude"
    return claude / "skills", claude / "agents", home / ".sn-delivery" / "bundle"


def _manifest(agents_dir: Path) -> list[str]:
    f = agents_dir / MARKER
    if not f.is_file():
        return []
    return [ln.strip() for ln in f.read_text(encoding="utf-8").splitlines() if ln.strip()]


def _repo_skills() -> list[Path]:
    d = REPO / "skills"
    return sorted(p for p in d.iterdir() if p.is_dir()) if d.is_dir() else []


def _repo_agents() -> list[Path]:
    d = REPO / "agents"
    return sorted(d.glob("*.md")) if d.is_dir() else []


def install(home: Path) -> int:
    missing = [n for n in BUILT_ITEMS if not (REPO / n).exists()]
    if missing:
        print(f"The knowledge bundle is not built. Missing in {REPO}: {', '.join(missing)}")
        print("Build it from your own vault first, then re-run:")
        print(f'  cd "{REPO}"')
        print("  py -3 -m sndelivery build --vault <your vault folder> --out .")
        print("Nothing was changed.")
        return 1
    skills_dir, agents_dir, bundle = _paths(home)
    skills, agents = _repo_skills(), _repo_agents()
    owned_agents = set(_manifest(agents_dir))
    conflicts = []
    for s in skills:
        t = skills_dir / s.name
        if t.exists() and not (t / MARKER).is_file():
            conflicts.append(f"skill folder exists and is not ours: {t}")
    for a in agents:
        t = agents_dir / a.name
        if t.exists() and a.name not in owned_agents:
            conflicts.append(f"agent file exists and is not ours: {t}")
    if bundle.exists() and not (bundle / MARKER).is_file():
        conflicts.append(f"bundle folder exists and is not ours: {bundle}")
    if conflicts:
        for c in conflicts:
            print(c)
        print("Nothing was changed. Rename or remove the items above, then re-run.")
        return 1

    skills_dir.mkdir(parents=True, exist_ok=True)
    agents_dir.mkdir(parents=True, exist_ok=True)
    keep = {s.name for s in skills}
    for t in skills_dir.iterdir():
        if t.is_dir() and (t / MARKER).is_file() and t.name not in keep:
            shutil.rmtree(t)
    for s in skills:
        t = skills_dir / s.name
        _rm(t)
        shutil.copytree(s, t, ignore=_ignore)
        (t / MARKER).write_text("sn-delivery\n", encoding="utf-8")

    names = [a.name for a in agents]
    for old in owned_agents - set(names):
        _rm(agents_dir / old)
    for a in agents:
        shutil.copy2(a, agents_dir / a.name)
    (agents_dir / MARKER).write_text("\n".join(names) + "\n", encoding="utf-8")

    _rm(bundle)
    bundle.mkdir(parents=True)
    for item in BUNDLE_ITEMS:
        src = REPO / item
        if src.is_dir():
            shutil.copytree(src, bundle / item, ignore=_ignore)
        elif src.is_file():
            shutil.copy2(src, bundle / item)
    (bundle / "run.py").write_text(LAUNCHER, encoding="utf-8", newline="\n")
    (bundle / MARKER).write_text("sn-delivery\n", encoding="utf-8")

    snippet_src = REPO / "harness" / "hooks" / "settings.snippet.json"
    snippet = bundle / "harness" / "hooks" / "settings.snippet.json"
    if snippet_src.is_file():
        text = snippet_src.read_text(encoding="utf-8")
        snippet.parent.mkdir(parents=True, exist_ok=True)
        snippet.write_text(text.replace("<BUNDLE>", bundle.resolve().as_posix()),
                           encoding="utf-8", newline="\n")
    print(f"Installed {len(skills)} skills to {skills_dir}")
    print(f"Installed {len(agents)} agents to {agents_dir}")
    print(f"Installed bundle to {bundle}")
    print()
    print(f"Hook snippet: {snippet}")
    print("To turn on automatic validation, merge the \"hooks\" entry from that file into")
    print("~/.claude/settings.json (or a project's .claude/settings.json) by hand.")
    print("This installer does not edit settings.json.")
    return 0


def uninstall(home: Path) -> int:
    skills_dir, agents_dir, bundle = _paths(home)
    removed = []
    if skills_dir.is_dir():
        for t in sorted(skills_dir.iterdir()):
            if t.is_dir() and (t / MARKER).is_file():
                shutil.rmtree(t)
                removed.append(str(t))
    for name in _manifest(agents_dir):
        t = agents_dir / name
        if t.exists():
            t.unlink()
            removed.append(str(t))
    if (agents_dir / MARKER).is_file():
        (agents_dir / MARKER).unlink()
    if bundle.is_dir() and (bundle / MARKER).is_file():
        shutil.rmtree(bundle)
        removed.append(str(bundle))
    for r in removed:
        print(f"removed {r}")
    if not removed:
        print("nothing to remove")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--home", default=None)
    ap.add_argument("--uninstall", action="store_true")
    args = ap.parse_args(argv)
    home = Path(args.home) if args.home else Path.home()
    return uninstall(home) if args.uninstall else install(home)


if __name__ == "__main__":
    sys.exit(main())
