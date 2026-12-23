# Install

## Prerequisites

- Python 3.10 or newer.
- Windows: the `py` launcher (installed with Python from python.org). The validation hook calls `py -3`.
- Claude Code.
- No third-party Python packages are needed to run the bundle. Running the tests needs `pytest`.

## Build the knowledge

The installer needs `knowledge/`, `skeletons/` and `index.json`, which are not in the repository. Build them first:

```
py -3 -m sndelivery build --vault <path to your Now Create notes> --out .
```

To try it without your own notes, use `--vault tests/fixtures/minivault` (small and fictional).

## Install

From the repository root, either:

```
.\install.ps1
```

or:

```
py -3 tools/install_skills.py
```

Options (both forms): `--home <dir>` installs under another home directory (useful for a trial), `--uninstall` removes what the installer put there.

The installer never edits `settings.json`, and it only replaces or removes items that carry its marker file `.sn-delivery-installed`. If a folder or file with the same name exists and is not ours, it stops and changes nothing.

## What goes where

| Item | Location (default home is your user profile) |
|---|---|
| 4 skills (`sn-*`) | `~/.claude/skills/<skill>/` |
| 6 persona agents | `~/.claude/agents/sn-*.md` |
| Bundle (CLI, knowledge, skeletons, `index.json`, reviewer rubric, `run.py`, `VERSION`) | `~/.sn-delivery/bundle/` |
| Hook snippet with the bundle path filled in | `~/.sn-delivery/bundle/harness/hooks/settings.snippet.json` |
| Project registry (created by `init`) | `~/.sn-delivery/registry.json` |

## Turn on the validation hook (by hand)

The hook validates a deliverable or workshop brief after every Write or Edit in `20-Deliverables/` or `30-Workshops/`, and writes `validation` and `status` into the file.

1. Open `~/.sn-delivery/bundle/harness/hooks/settings.snippet.json`.
2. Merge its `hooks` entry into `~/.claude/settings.json` (or a project's `.claude/settings.json`). If `settings.json` already has a `PostToolUse` list, add the entry to that list.
3. Restart Claude Code.

## Verify

The commands below set `SN_DELIVERY_HOME` to a temporary folder, so the fictional verification customer is not added to your real registry at `~/.sn-delivery/registry.json`. Use one shell for all steps.

1. Run the bundle's launcher:

   - bash:

     ```
     export SN_DELIVERY_HOME="$(mktemp -d)"
     py -3 "$HOME/.sn-delivery/bundle/run.py" init --answers <repo>/harness/evals/customers/coastal-health.json --dest <empty folder>
     ```

   - PowerShell:

     ```
     $env:SN_DELIVERY_HOME = Join-Path $env:TEMP "sn-verify"
     py -3 "$HOME\.sn-delivery\bundle\run.py" init --answers <repo>\harness\evals\customers\coastal-health.json --dest <empty folder>
     ```

   It prints the new project wiki path.
2. Validate the wiki: `py -3 "$HOME/.sn-delivery/bundle/run.py" validate <wiki path>` prints `"ok": true`.
3. In Claude Code, ask "draft the project charter" inside that wiki. Check that a file appears in `20-Deliverables/`, that the validator loop runs, and that a `.review.md` file is written. (Claude Code does not see the temporary `SN_DELIVERY_HOME`, so the other-customer check uses your real registry; that is fine for this test.)
4. Check that the five `sn-*` skills and six `sn-*` agents are listed in Claude Code.
5. Clean up: delete the temporary registry folder (`$SN_DELIVERY_HOME` in bash, `$env:TEMP\sn-verify` in PowerShell) and the verification wiki.

Set `SN_DELIVERY_BUNDLE` to the bundle folder when you run `py -3 -m sndelivery` yourself; the skills do this for you. The bundle's `run.py` sets both `SN_DELIVERY_BUNDLE` and `SN_DELIVERY_HOME` for itself unless they are already set.

## Uninstall

```
.\install.ps1 --uninstall
```

or `py -3 tools/install_skills.py --uninstall`. This removes the marked skills, agents and bundle. Project wikis and `~/.sn-delivery/registry.json` are left in place. Remove the hook entry from `settings.json` by hand.

## Upgrade

Pull the new version of the repository and run the installer again. It replaces the skills, agents and bundle it owns, removes owned items that no longer exist, and leaves project wikis untouched. Check `VERSION` in the bundle. Existing wikis keep the `bundle_version` they were created with; re-run `validate` on them after an upgrade.
