"""Machine check for deliverables and project wikis."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from .knowledge import bundle_root, load_index, registry_path
from .notes import read_note, wikilinks

CONFIG = ".sn-delivery.json"
REQUIRED_FM = ("template", "task", "skeleton", "owner", "approver", "side",
               "status", "validation", "review_score", "bundle_version")
CREDENTIALS = [
    ("password", re.compile(r"password\s*[:=]", re.I)),
    ("api key", re.compile(r"api[_-]?key\s*[:=]", re.I)),
    ("private key block", re.compile(r"-----BEGIN")),
    ("bearer token", re.compile(r"Bearer [A-Za-z0-9._-]{20,}")),
]
FIELD_RE = re.compile(r"<!--\s*field:\s*(f-[A-Za-z0-9-]+)\s*-->")
HEADING_RE = re.compile(r"^#{1,6}\s+\S")
TBD_RE = re.compile(r"\[TBD:[^\]]*\]")
SCOPES = {"candidate", "in scope", "n/a"}
PROGRESS = {"not started", "in progress", "done"}


class NotInWiki(Exception):
    pass


class ValidationSetupError(Exception):
    """Environment problem (bad bundle or config), not a deliverable defect."""


@dataclass
class Report:
    ok: bool = True
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    tbd: int = 0

    def error(self, msg: str) -> None:
        self.errors.append(msg)
        self.ok = False

    def merge(self, other: "Report") -> None:
        self.errors += other.errors
        self.warnings += other.warnings
        self.tbd += other.tbd
        self.ok = self.ok and other.ok


def find_root(path) -> Path:
    p = Path(path).resolve()
    for d in [p, *p.parents]:
        if d.is_dir() and (d / CONFIG).is_file():
            return d
    raise NotInWiki(str(path))


def _config(root: Path) -> dict:
    try:
        data = json.loads((root / CONFIG).read_text(encoding="utf-8-sig"))
    except (ValueError, OSError) as e:
        raise ValidationSetupError(f"cannot read {root / CONFIG}: {e}")
    if not isinstance(data, dict):
        raise ValidationSetupError(f"{root / CONFIG} is not a JSON object")
    return data


def _skeleton_fields(template: str) -> list[str] | None:
    bundle = bundle_root()
    try:
        skeletons = load_index(bundle)["skeletons"]
        for s in skeletons:
            if s["name"].lower() == template.lower():
                data = json.loads((bundle / "skeletons" / f"{s['id']}.json").read_text(encoding="utf-8"))
                return [f["id"] for f in data["fields"]]
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise ValidationSetupError(f"cannot read bundle at {bundle}: {e!r}")
    return None


def _other_customers(own: str, rep: Report) -> list[str]:
    reg = registry_path()
    if not reg.is_file():
        return []
    try:
        projects = json.loads(reg.read_text(encoding="utf-8-sig"))["projects"]
        names = {p["customer"] for p in projects}
        if not all(isinstance(n, str) for n in names):
            raise TypeError("customer must be a string")
    except (ValueError, OSError, KeyError, TypeError) as e:
        rep.warnings.append(f"registry unreadable, customer check skipped: {e!r}")
        return []
    return sorted(n for n in names if n and n.lower() != own.lower())


def validate_deliverable(path) -> Report:
    path = Path(path)
    rep = Report()
    root = find_root(path.parent)
    note = read_note(path)
    fm, body = note.fm, note.body
    brief = "workshop" in fm
    for k in () if brief else REQUIRED_FM:
        if k not in fm:
            rep.error(f"missing frontmatter key: {k}")

    ids = None
    if "template" in fm and not brief:
        ids = _skeleton_fields(fm["template"])
        if ids is None:
            rep.error(f"unknown template: {fm['template']}")
    lines = body.split("\n")
    # locate field comments
    found: dict[str, int] = {}
    for i, line in enumerate(lines):
        for m in FIELD_RE.finditer(line):
            found.setdefault(m.group(1), i)
    marks = sorted(found.values())

    def under_heading(i: int) -> bool:
        for j in range(i - 1, -1, -1):
            if lines[j].strip():
                return bool(HEADING_RE.match(lines[j]))
        return False

    for fid in [] if brief else ids or []:
        if fid not in found:
            rep.error(f"missing field: {fid}")
        elif not under_heading(found[fid]):
            rep.error(f"field not under a heading: {fid}")

    fill_lines = [i for i, ln in enumerate(lines) if "<!-- fill -->" in ln]
    by_id = {i: fid for fid, i in found.items()}
    for i in fill_lines:
        owner = None
        if brief:
            for j in range(i, -1, -1):
                if HEADING_RE.match(lines[j]):
                    owner = lines[j].lstrip("#").strip()
                    break
        for m in [] if brief else reversed(marks):
            if m <= i:
                owner = by_id[m]
                break
        rep.error(f"unfilled field: {owner}" if owner else "unfilled field")

    rep.tbd = len(TBD_RE.findall(body))
    if re.search(r"\[TBD\]", body):
        rep.error("malformed [TBD] (use [TBD: what is missing])")

    for kind, rx in CREDENTIALS:
        if rx.search(body):
            rep.error(f"credential pattern found: {kind}")

    own = _config(root).get("customer", "")
    for cust in _other_customers(own, rep):
        if re.search(r"(?<![A-Za-z0-9_])" + re.escape(cust) + r"(?![A-Za-z0-9_])", body, re.I):
            rep.error(f"other customer name in deliverable: {cust}")
    return rep


def validate_wiki(root) -> Report:
    root = Path(root)
    rep = Report()
    if not (root / CONFIG).is_file():
        rep.error(f"missing {CONFIG}")
        return rep
    files = [p for p in root.rglob("*") if p.is_file()]
    stems = {p.stem for p in files if p.suffix == ".md"}
    names = {p.name for p in files}

    def resolves(target: str) -> bool:
        last = target.replace("\\", "/").rstrip("/").split("/")[-1]
        if last.lower().endswith(".md"):
            last = last[:-3]
        return last in stems or last in names
    ref_unresolved = 0
    for p in sorted(root.rglob("*.md")):
        rel = p.relative_to(root).as_posix()
        note = read_note(p)
        for target, _, _ in wikilinks(note.body):
            if target and not resolves(target):
                if rel.startswith("90-Reference/"):
                    ref_unresolved += 1
                else:
                    rep.error(f"{rel}: unresolved wikilink [[{target}]]")
        if rel.startswith("10-Plan/"):
            if note.fm.get("scope") not in SCOPES:
                rep.error(f"{rel}: invalid scope: {note.fm.get('scope')!r}")
            if note.fm.get("progress") not in PROGRESS:
                rep.error(f"{rel}: invalid progress: {note.fm.get('progress')!r}")
    if ref_unresolved:
        rep.warnings.append(
            f"90-Reference: {ref_unresolved} wikilink(s) point to bundle notes not copied into this wiki")
    deliv = root / "20-Deliverables"
    if deliv.is_dir():
        for p in sorted(deliv.rglob("*.md")):
            if p.name.endswith(".review.md"):
                continue
            sub = validate_deliverable(p)
            sub.errors = [f"{p.relative_to(root).as_posix()}: {e}" for e in sub.errors]
            rep.merge(sub)
    briefs = root / "30-Workshops"
    if briefs.is_dir():
        for p in sorted(briefs.rglob("*.md")):
            if p.name.endswith(".review.md"):
                continue
            sub = validate_deliverable(p)
            sub.errors = [f"{p.relative_to(root).as_posix()}: {e}" for e in sub.errors]
            rep.merge(sub)
    return rep


def write_status(path, rep: Report) -> None:
    path = Path(path)
    text = path.read_bytes().decode("utf-8").lstrip("\ufeff").replace("\r\n", "\n")
    lines = text.split("\n")
    end = None
    if lines and lines[0].strip() == "---":
        end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end is None:
        raise ValidationSetupError(f"{path}: no frontmatter found; cannot write status")
    val = "pass" if rep.ok else "fail"
    draft = any(re.fullmatch(r"status:\s*[\"']?draft[\"']?\s*", ln) for ln in lines[1:end])
    for i in range(1, end):
        if re.match(r"validation:", lines[i]):
            lines[i] = f"validation: {val}"
        elif rep.ok and draft and re.match(r"status:", lines[i]):
            lines[i] = "status: validated"
    path.write_bytes("\n".join(lines).encode("utf-8"))
