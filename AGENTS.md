# Repository map

Contains no ServiceNow material. `knowledge/`, `skeletons/` and `index.json` are built locally from the user's own Now Create notes and are git-ignored: never commit them. Customers in tests and evals are fictional.

## Folders

| Path | Purpose |
|---|---|
| `sndelivery/` | Python command line tool (standard library only, Python 3.10+) |
| `knowledge/` | Now Create knowledge notes copied from the vault by `build` (assets, cells, phases, process guides, roles). Replaceable; code reads it only through `index.json` |
| `skeletons/` | One JSON per deliverable skeleton (template or derived), created by `build` |
| `index.json` | Index of tasks, assets, skeletons, roles, products and note paths |
| `skills/` | The five Claude Code skills (`sn-project-init`, `sn-deliverable`, `sn-workshop-prep`, `sn-meeting-notes`, `sn-next-steps`) |
| `agents/` | Six thin persona agents (`sn-pm`, `sn-process-consultant`, `sn-platform-architect`, `sn-developer`, `sn-test-lead`, `sn-ocm-lead`) |
| `harness/reference/` | `evidence-rules.md` (Decision-Log entry format, certainty, conflicts) and `requirements-diagnosis.md` (fit-to-standard probes), read by the skills and the reviewer |
| `harness/review-rubric/` | `reviewer.md`: instructions and exact output format for the independent reviewer |
| `harness/hooks/` | `settings.snippet.json`: PostToolUse hook to merge into `settings.json` by hand |
| `harness/evals/` | `customers/` (fictional questionnaire answers), `scenarios.md`, and git-ignored `runs/` |
| `tools/` | `install_skills.py` installer |
| `tests/` | pytest suite and fixtures |
| `install.ps1` | PowerShell entry for the installer |
| `VERSION` | Bundle version (keep equal to `pyproject.toml`) |

## Commands

Run as `py -3 -m sndelivery <command>` from the repository root. Commands other than `build` read `index.json` and `skeletons/` from the bundle, found through `SN_DELIVERY_BUNDLE` (default: `~/.sn-delivery/bundle`). From the repository root set it to the repository:

- bash: `SN_DELIVERY_BUNDLE="$PWD" py -3 -m sndelivery next <wiki>`
- PowerShell: `$env:SN_DELIVERY_BUNDLE = (Get-Location).Path; py -3 -m sndelivery next <wiki>`

With an installed bundle, use its `run.py` (`py -3 ~/.sn-delivery/bundle/run.py <command>`) or set `SN_DELIVERY_BUNDLE` and `PYTHONPATH` to the bundle folder. `SN_DELIVERY_HOME` (default `~/.sn-delivery`) holds the project registry.

| Command | Usage |
|---|---|
| `build` | `build --vault <Now-Create path> --out <dir>`: build `knowledge/`, `skeletons/` and `index.json` from the vault |
| `validate` | `validate <deliverable.md or wiki folder> [--write-status]`: JSON report; exit 0 ok, 1 failed, 2 setup error |
| `init` | `init --answers <answers.json> --dest <dir>`: create a project wiki and register it |
| `update-scope` | `update-scope <wiki> --changes <json of task id to scope> --reason "<why>"`: change task scope and log the decision |
| `deliverable` | `deliverable <wiki> "<template or output name>"`: scaffold a deliverable; exit 1 prints `ambiguous:` candidates or `no match:` |
| `workshop` | `workshop <wiki> "<workshop name>"`: scaffold a workshop brief |
| `next` | `next <wiki> [--phase <phase>]`: next tasks, missing deliverables, tasks needing a scope decision |
| `log` | `log <wiki> [--type <types>] [--certainty <c>] [--grep <text>] [--id <IDs>]`: read-only; one line per Decision-Log entry, filtered, or full entries by ID |
| `hook` | `hook`: PostToolUse hook; reads the tool event JSON from stdin and validates the file |
| `eval-compare` | `eval-compare <runs-dir>`: Markdown table of fill rate, checklist pass rate, TBD count, invented facts and structure match across eval runs |

Exit code 2 means a usage or setup error; the message starts with `error:` on stderr.

## Project wiki layout

`00-Project/` (Overview, Scope, Team-and-Roles, Timeline, Decision-Log, Status), `10-Plan/<phase>/` (one note per task with scope and progress), `20-Deliverables/`, `30-Workshops/`, `90-Reference/` (copied knowledge). `.sn-delivery.json` marks the wiki root.

## Human approval rule

AI drafts; a human approves. Neither the skills, the agents nor the reviewer ever set `status: approved`.

Deliverable `status` flow: `draft` (scaffolded or being revised) -> `validated` (validator passes, set by the tool) -> `reviewed` (independent review saved, `review_score` set) -> `approved` (a person approves; the delivery team's internal approval). Customer sign-off is recorded separately in `customer_signoff`. A revision sets `status` back to `draft`.

Other rules: unknown facts are written as `[TBD: <who> <what>]`, never invented. Credentials are written as `[credential omitted]`. Task scope values are `candidate`, `in scope`, `n/a`; progress values are `not started`, `in progress`, `done`.

## Rebuild the knowledge bundle

When the Now Create vault changes:

1. `py -3 -m sndelivery build --vault <Now-Create path> --out .`
2. Bump `VERSION` and the `version` in `pyproject.toml` (keep them equal).
3. Run `py -3 -m pytest -q`.
4. Commit, then re-run the installer on each machine.

The build reads the vault and never writes to it.

## Tests

```
py -3 -m pytest -q
```

Needs `pytest`. Tests set `SN_DELIVERY_BUNDLE` and `SN_DELIVERY_HOME` themselves, so they do not touch your real registry.
