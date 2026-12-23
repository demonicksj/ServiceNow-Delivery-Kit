# Usage guide

How a delivery team member uses the bundle on a real project, from an empty folder to an approved deliverable. Install first (`INSTALL.md`). A Korean version of this guide is in `USAGE.ko.md`.

## Where things live after install

| Item | Location |
|---|---|
| Skills | `~/.claude/skills/sn-project-init`, `sn-deliverable`, `sn-workshop-prep`, `sn-next-steps` |
| Persona agents | `~/.claude/agents/sn-*.md` |
| Bundle (CLI, knowledge, skeletons) | `~/.sn-delivery/bundle/` |
| Project registry | `~/.sn-delivery/registry.json` |
| Source of the skills (this repository) | `skills/`, `agents/`, `sndelivery/` |

Edit skills in this repository and run the installer again; do not edit the installed copies.

## 1. Create the project wiki

1. Copy `harness/evals/customers/northwind-bank.json` as a starting point and fill in your project: `customer`, `project`, `products`, `phases`, `workstreams_in`, `workstreams_out`, `delivery_model`, `sow_path` (if a SOW exists), `instance`, `release`, `start_date`, `phase_dates`, `team` (name, side `delivery` or `customer`, Now Create roles) and `language`.
2. In Claude Code, open the folder where project wikis should live and say:
   "Set up the project wiki for this customer using `<answers file>`."
3. The `sn-project-init` skill runs `init`, which creates:
   - `00-Project/`: Overview, Scope, Team-and-Roles, Timeline, Decision-Log, Status
   - `10-Plan/<phase>/<task>.md`: one note per Now Create task, with owner and approver from your team
   - `20-Deliverables/`, `30-Workshops/`, `90-Reference/`
4. Tasks start as `candidate`. If `sow_path` is given, tasks in the chosen phases and workstreams start as `in scope`.

Missing answers become `[TBD: PM <field>]`. Fill them in the wiki later rather than guessing.

## 2. Prepare workshops

Say, for example: "Prepare the incident workshop."

`sn-workshop-prep` writes a brief to `30-Workshops/` with named attendees from your team, pre-reads, an agenda and a must-ask checklist (at most 10 questions, `must` first, each with why it matters and a probe question). Open questions from earlier meetings are carried in. The validator checks the brief for blanks, credentials and other customers' names.

## 2b. Record meetings

After a meeting, give Claude the transcript or notes, for example:
"Process the meeting notes in `<folder>` for this wiki."

`sn-meeting-notes` reads every transcript to the end (one reader subagent per meeting when there are many), then:

- shows conflicts with what is already recorded, and inferred facts, and asks you to settle them in one go;
- appends each fact to `00-Project/Decision-Log.md` with an ID, a short quote, the speaker, the time, its certainty (`confirmed` or `inferred`) and the source file;
- writes one meeting record per meeting to `30-Workshops/<date>-<meeting>-notes.md` with decisions, actions and open questions.

Deliverables then use the Decision-Log, not the transcript. An inferred fact appears in a deliverable as `Unverified: ...` until you confirm it. The entry format is in `harness/reference/evidence-rules.md`.

## 3. Update scope after Discovery

After the workshops, tell Claude which tasks are in or out and why, for example:
"Mark the Problem Management tasks n/a; the customer moved them to phase 2."

The skill runs `update-scope` with a JSON map of task id to `in scope`, `candidate` or `n/a`, and appends the reason to `00-Project/Decision-Log.md`. Every scope change has a reason in the log.

## 4. Draft a deliverable

Say, for example: "Draft the project charter."

`sn-deliverable` then:

1. Finds the Now Create template (exact name first, then a search of the index). If several match, it shows them and asks.
2. Scaffolds the file in `20-Deliverables/` with every field marked `<!-- fill -->`.
3. Fills fields only from the project wiki. Anything not in the wiki becomes `[TBD: <who> <what>]`. If you point it at an outside document (a decision log, a requirements list), it first copies each fact it will use into `00-Project/Decision-Log.md` with its source, then uses it. Transcripts go through `sn-meeting-notes` first. When two sources disagree, it stops and asks which is correct.
4. Runs the validator and fixes errors, at most 3 rounds.
5. Asks a fresh reviewer to score the draft against the template's quality checklist and to list facts that look invented. The result is saved unchanged next to the draft as `<deliverable>.review.md`.
6. Sets the matching `10-Plan` task note from `not started` to `in progress`. A person sets `done` after approval.

Status moves `draft` -> `validated` -> `reviewed`. Only a person sets `approved`, and customer sign-off is recorded separately in `customer_signoff`.

## 5. Approve

Read the draft and its `.review.md`, resolve each `[TBD]`, then set `status: approved` and `approver` yourself. The bundle never approves anything.

## 6. Ask what is next

Say: "What is next on the project?"

`sn-next-steps` is read-only. It lists the next tasks with owners, deliverables that are still missing, and tasks still waiting for a scope decision. Add a phase to narrow it: "What is next in Plan?"

## Using the persona agents

Ask for a persona when you want work framed by a role, for example "Use sn-pm to plan this week" or "Ask sn-test-lead which test deliverables are missing." Each agent only works on tasks where its role is Responsible or Accountable, and does all work through the sn-* skills.

## Command line (without Claude)

Run every command through the launcher, which sets the bundle and registry paths:

```
py -3 "$HOME\.sn-delivery\bundle\run.py" <command> ...
```

| Command | Does |
|---|---|
| `init --answers <file> --dest <folder>` | Create a project wiki |
| `validate <file or wiki> [--write-status]` | Validate a deliverable, a brief or a whole wiki |
| `update-scope <wiki> --changes <json file> --reason "<text>"` | Change task scope and log the reason |
| `deliverable <wiki> "<name>"` | Scaffold a deliverable |
| `workshop <wiki> "<name>"` | Scaffold a workshop brief |
| `next <wiki> [--phase <phase>]` | Show next tasks and gaps |
| `log <wiki> [--type ...] [--certainty ...] [--grep <text>] [--id <ID> ...]` | Read a long Decision-Log: one line per entry, filtered, or full entries by ID |

Exit codes: 0 ok, 1 validation failed or no unique match, 2 usage or setup error.

## Rules to keep

- One wiki per customer project. Never copy text between customers' wikis; the validator flags other registered customers' names.
- No passwords, keys or tokens in any file. The validator rejects text that looks like a credential.
- Do not invent facts. Leave `[TBD: <who> <what>]` and resolve it with the person named.
- The knowledge comes from your own Now Create notes. Do not publish the built `knowledge/`, `skeletons/` or `index.json`.
