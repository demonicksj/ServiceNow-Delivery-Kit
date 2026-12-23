"""Command line entry point."""
from __future__ import annotations

import argparse
from pathlib import Path

COMMANDS = ("build", "validate", "init", "update-scope", "deliverable", "workshop", "next", "log", "hook", "eval-compare")


def _build(args) -> int:
    from .build import build
    counts = build(Path(args.vault), Path(args.out))
    for k, v in counts.items():
        print(f"{k}: {v}")
    return 0


def _validate(args) -> int:
    import json
    import sys
    from . import validate as v
    target = Path(args.path)
    if not target.exists():
        print(f"error: path not found: {target}", file=sys.stderr)
        return 2
    try:
        if target.is_dir():
            rep = v.validate_wiki(v.find_root(target))
        else:
            rep = v.validate_deliverable(target)
            if args.write_status:
                v.write_status(target, rep)
    except v.ValidationSetupError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except v.NotInWiki:
        print("error: not inside a project wiki", file=sys.stderr)
        return 2
    print(json.dumps({"ok": rep.ok, "errors": rep.errors, "warnings": rep.warnings,
                      "tbd": rep.tbd}, ensure_ascii=False))
    return 0 if rep.ok else 1


def _load_json(path):
    return __import__("json").loads(Path(path).read_text(encoding="utf-8-sig"))


def _init(args) -> int:
    import sys
    from .knowledge import bundle_root
    from .wiki import init_wiki
    try:
        root = init_wiki(_load_json(args.answers), bundle_root(), Path(args.dest))
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(root)
    return 0


def _update_scope(args) -> int:
    import sys
    from .validate import find_root, NotInWiki
    from .wiki import update_scope
    try:
        update_scope(find_root(args.wiki), _load_json(args.changes), args.reason)
    except NotInWiki:
        print("error: not inside a project wiki", file=sys.stderr)
        return 2
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    return 0


def _scaffold(args, which: str) -> int:
    import sys
    from datetime import date
    from . import scaffold
    from .knowledge import bundle_root
    from .validate import NotInWiki, find_root
    fn = scaffold.new_deliverable if which == "deliverable" else scaffold.new_workshop_brief
    try:
        path = fn(find_root(args.wiki), args.query, bundle_root(), date.today())
    except scaffold.AmbiguousQuery as e:
        if e.candidates:
            print(f"ambiguous: {args.query}")
            for c in e.candidates:
                print(c)
        else:
            print(f"no match: {args.query}")
        return 1
    except NotInWiki:
        print("error: not inside a project wiki", file=sys.stderr)
        return 2
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(path)
    return 0


def _next(args) -> int:
    import sys
    from .nextsteps import next_steps, render
    from .validate import NotInWiki, find_root
    try:
        res = next_steps(find_root(args.wiki), args.phase)
    except NotInWiki:
        print("error: not inside a project wiki", file=sys.stderr)
        return 2
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    sys.stdout.write(render(res))
    return 0


def _log(args) -> int:
    import sys
    from . import decisionlog as dl
    from .validate import NotInWiki, find_root
    try:
        path = find_root(args.wiki) / "00-Project" / "Decision-Log.md"
        entries = dl.parse_log(path.read_bytes().decode("utf-8"))
    except NotInWiki:
        print("error: not inside a project wiki", file=sys.stderr)
        return 2
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if args.id:
        sys.stdout.write(dl.render_entries(entries, args.id))
        known = {e.id for e in entries}
        return 0 if all(i in known for i in args.id) else 1
    sys.stdout.write(dl.render_index(dl.filter_entries(entries, args.type, args.certainty, args.grep)))
    return 0


def _hook(args) -> int:
    from .hook import main as hook_main
    return hook_main()


def _eval_compare(args) -> int:
    import sys
    from .evals import EvalError, compare
    from .validate import ValidationSetupError
    try:
        text = compare(args.runs_dir)
    except (EvalError, ValidationSetupError, OSError, ValueError, KeyError, TypeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    sys.stdout.write(text)
    return 0


def _utf8_streams() -> None:
    import sys
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def main(argv: list[str] | None = None) -> int:
    _utf8_streams()
    parser = argparse.ArgumentParser(prog="sndelivery")
    sub = parser.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build", help="build the knowledge bundle from a vault")
    b.add_argument("--vault", required=True)
    b.add_argument("--out", required=True)
    b.set_defaults(func=_build)
    v = sub.add_parser("validate", help="validate a deliverable file or a project wiki")
    v.add_argument("path")
    v.add_argument("--write-status", action="store_true")
    v.set_defaults(func=_validate)
    i = sub.add_parser("init", help="create a project wiki from questionnaire answers")
    i.add_argument("--answers", required=True)
    i.add_argument("--dest", required=True)
    i.set_defaults(func=_init)
    u = sub.add_parser("update-scope", help="change task scope after a workshop")
    u.add_argument("wiki")
    u.add_argument("--changes", required=True)
    u.add_argument("--reason", required=True)
    u.set_defaults(func=_update_scope)
    for cmd, text in (("deliverable", "scaffold a deliverable from a skeleton"),
                      ("workshop", "scaffold a workshop brief")):
        c = sub.add_parser(cmd, help=text)
        c.add_argument("wiki")
        c.add_argument("query")
        c.set_defaults(func=lambda a, cmd=cmd: _scaffold(a, cmd))
    n = sub.add_parser("next", help="show next tasks, missing deliverables and scope decisions")
    n.add_argument("wiki")
    n.add_argument("--phase")
    n.set_defaults(func=_next)
    lg = sub.add_parser("log", help="Decision-Log: one-line index, filters, or full entries by ID")
    lg.add_argument("wiki")
    lg.add_argument("--type", nargs="+", help="entry types, for example Decision Scope")
    lg.add_argument("--certainty", help="confirmed, inferred or 'not stated'")
    lg.add_argument("--grep", help="text to look for (case-insensitive)")
    lg.add_argument("--id", nargs="+", help="print these entries in full")
    lg.set_defaults(func=_log)
    h = sub.add_parser("hook", help="PostToolUse hook: validate the file named on stdin")
    h.set_defaults(func=_hook)
    ec = sub.add_parser("eval-compare", help="compare eval runs: fill rate, review score, TBD, structure match")
    ec.add_argument("runs_dir")
    ec.set_defaults(func=_eval_compare)
    try:
        args = parser.parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0
    return args.func(args)
