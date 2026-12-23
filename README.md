# ServiceNow Delivery Kit

A Claude Code bundle that helps a ServiceNow delivery team create a per-customer project wiki from the Now Create methodology and draft deliverables with low quality variance.

The bundle does not rely on the model to remember the method. A command line tool creates fixed scaffolds, a validator loop checks every draft, an independent reviewer scores it against the template's quality checklist, and a human approves.

## What it is and is not

- It is a set of Claude Code skills, thin persona agents, a reviewer rubric, a Python command line tool (`sndelivery`, standard library only) and a validation hook.
- It contains no ServiceNow material. You build the Now Create knowledge from your own notes (see Build the knowledge first).
- It is not affiliated with or endorsed by ServiceNow. ServiceNow and Now Create are trademarks of ServiceNow, Inc.
- It is not an autonomous agent. No agent calls another agent for you, nothing is approved automatically, and customer sign-off is always a separate human step.
- Output is Markdown in a project wiki. It does not produce docx, pptx or xlsx files.
- Customer data stays inside that customer's project wiki. Tests and eval fixtures use fictional customers only.

## Flow

1. Init: answer the project questionnaire and create the project wiki (`sn-project-init`). Tasks start as `candidate`, or `in scope` when a SOW is given.
2. Workshops and scope update: prepare workshop briefs (`sn-workshop-prep`), record each meeting from its transcript (`sn-meeting-notes`), then update task scope after Discovery (`sn-project-init`, `update-scope`).
3. Deliverable: scaffold a deliverable from a Now Create skeleton and fill only its blanks from the wiki (`sn-deliverable`). Unknown facts become `[TBD: <who> <what>]`.
4. Validate loop: the validator checks structure, unfilled fields, credential patterns and other customers' names; the skill fixes errors and re-runs (at most 3 rounds).
5. Review: a fresh reviewer scores the draft against the template's Quality checklist and lists invented-looking facts. The result is saved as `<deliverable>.review.md`.
6. Human approval: a person sets `status: approved`. Customer sign-off goes in `customer_signoff`.

Use `sn-next-steps` at any time to see the next tasks, missing deliverables and scope decisions.

## Build the knowledge first

This repository contains no ServiceNow material. The Now Create knowledge notes, deliverable skeletons and `index.json` are not included. Build them from your own copy of the Now Create notes, which you must be entitled to use:

```
py -3 -m sndelivery build --vault <path to your Now Create notes> --out .
```

The vault must have the note shape described in `AGENTS.md`. To try the tool without one, build from the small fictional fixture: `py -3 -m sndelivery build --vault tests/fixtures/minivault --out .`

The built `knowledge/`, `skeletons/` and `index.json` are git-ignored. Do not publish them.

## Quick start

Prerequisites: Python 3.10+ and, on Windows, the `py` launcher. Details are in `INSTALL.md`.

```
.\install.ps1
```

Then in Claude Code:

- "Set up the project wiki for this customer" (give a questionnaire answers file, for example `harness/evals/customers/northwind-bank.json`).
- "Draft the project charter."
- "Prepare the incident workshop."
- "What is next on the project?"

## Skills

| Skill | Use it to |
|---|---|
| `sn-project-init` | Create a project wiki from questionnaire answers, or update task scope after workshops |
| `sn-deliverable` | Draft a deliverable from a template skeleton, run the validator loop and the independent review |
| `sn-workshop-prep` | Prepare a workshop brief with named attendees, pre-reads, agenda and a must-ask checklist |
| `sn-meeting-notes` | Turn transcripts or notes into sourced Decision-Log entries (quote, speaker, time, certainty) and a meeting record with open items |
| `sn-next-steps` | Read-only: next tasks with owners, missing deliverables and tasks needing a scope decision |

## Agents

Personas that scope work to the Now Create tasks where a role is Responsible or Accountable. They do all work through the skills above.

| Agent | Persona |
|---|---|
| `sn-pm` | Project Manager |
| `sn-process-consultant` | Business Process Analyst |
| `sn-platform-architect` | Platform Architect (with a Security Architect view) |
| `sn-developer` | Developer |
| `sn-test-lead` | Test Manager |
| `sn-ocm-lead` | Change Enablement Lead (with Training Lead and Communications Lead views) |

## Known limitations

- Credential-pattern false positives: the validator rejects text that looks like a credential (for example a word followed by `password:` or `api key=`). Rephrase the sentence.
- The other-customer check matches whole words, so a customer whose name is a common word can be flagged in unrelated text.
- Changing a task from `n/a` to `in scope` does not copy its assets into `90-Reference`.
- The validation hook runs `py -3`, so it needs the `py` launcher (Windows).
- The reviewer is read-only by instruction only; no tool restriction enforces it.
- Wikilinks stay Obsidian-style. This deviates from the design spec, which rewrites them to relative paths, because `90-Reference` holds only part of the knowledge and rewritten paths would break for notes that are not copied.

## More

- `harness/reference/`: evidence rules (Decision-Log entry format, certainty, conflicts) and the requirements diagnosis.
- `USAGE.md` (English) and `USAGE.ko.md` (Korean): step-by-step use on a project.
- `INSTALL.md`: install, verify, uninstall, upgrade.
- `AGENTS.md`: map of the repository, commands, approval rule, rebuild procedure.
- `harness/evals/scenarios.md`: how to measure output variance across phrasings.
