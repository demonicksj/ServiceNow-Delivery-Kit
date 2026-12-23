---
name: sn-project-init
description: Create a per-customer ServiceNow project wiki from the Now Create methodology, or update task scope after Discovery workshops. Use when the user says "start a new ServiceNow project wiki", "set up the project wiki for <customer>", "initialize the delivery wiki", "update scope", "the Discovery workshop decided scope", or "mark these tasks in scope / n/a".
---

# sn-project-init

Two modes: **init** (create a new project wiki) and **update scope** (change task scope after a decision). The CLI does all file writing. You collect answers, run it, and stop for human review.

## Setup

Default install: `~/.sn-delivery/bundle`. Environment variables do not persist between shell calls, so chain the export with every command:

- bash: `export SN_DELIVERY_BUNDLE="$HOME/.sn-delivery/bundle" PYTHONPATH="$HOME/.sn-delivery/bundle" && py -3 -m sndelivery next <wiki>`
- PowerShell: `$env:SN_DELIVERY_BUNDLE="$HOME\.sn-delivery\bundle"; $env:PYTHONPATH=$env:SN_DELIVERY_BUNDLE; py -3 -m sndelivery next <wiki>`

Commands below show only the part after the export. To read bundle files, first resolve the bundle's absolute path (with the same export in front): `py -3 -c "from sndelivery.knowledge import bundle_root; print(bundle_root().resolve())"`. It is written `<bundle>` below; always use the absolute path, never a path that starts with `$SN_DELIVERY_BUNDLE`.

Exit codes: 0 ok; 1 validation failed or no match; 2 usage or setup error (message starts with `error:` on stderr).

## Mode: init

### 1. Fill from what the user already has, then ask

If the user gives files (a SoW, a proposal, an answers file, meeting notes, an org chart), read them first and fill every questionnaire key they answer. Show the filled keys in one table with the source of each value and ask the user to confirm them all at once. If two files disagree, show both values and ask which is correct. Then ask only the keys still missing, one block at a time, at most five questions per message.

Without files, ask the questionnaire one block at a time.

Ask one block, wait for the answer, then ask the next. Unknown answers are fine: leave the key empty or null and the CLI writes `[TBD: PM <key>]`. Never ask for or record passwords, tokens or keys.

1. **Customer** - customer name (`customer`), industry (`industry`), project name (`project`).
2. **Products** - products in scope, using Now Create process names, for example Incident Management, Change Management, CMDB (`products`).
3. **Phases** - phases the delivery team delivers (`phases`). Valid names: Get started, Initiate, Plan, Execute, Deliver, Close. Omit the key to keep all phases.
4. **Workstreams** - in scope (`workstreams_in`) and out of scope (`workstreams_out`). Valid names: Project and program management; Architecture and technical governance; Design, build and unit test; Testing; Organizational change management; Support; Value management and analytics.
5. **Delivery model and SoW** - `delivery_model` is `partner-led` or `co-delivery`. Is there a pre-sales SoW? If yes, its path (`sow_path`); if no, `null`.
6. **Platform** - ServiceNow instance name (`instance`) and release (`release`). Names only, never credentials.
7. **Schedule** - start date (`start_date`, YYYY-MM-DD) and target date per phase (`phase_dates`, object keyed by phase name).
8. **Team** - both sides. For each person: name, side (`delivery` for the delivery team, `customer` for the customer) and Now Create roles, for example Project Manager, Platform Architect, Business Process Analyst, Developer, Test Manager, Change Enablement Lead, Process Owner, Platform Owner, Business Sponsor.
9. **Language and location** - deliverable language (`language`, default `en`) and the folder where the wiki is created (`wiki_location`).

### 2. Explain scope before running

Tell the user how scope is set at init:

- Tasks in phases not chosen, or in workstreams out of scope, become `n/a`.
- With a SoW, every other task becomes `in scope`. Without a SoW, every other task becomes `candidate` (scope not decided yet).
- Scope is decided in Discovery workshops or comes from the pre-sales SoW. Use the update scope mode below once it is decided.

### 3. Write the answers JSON

Write it outside the bundle, next to the planned wiki, for example `<wiki_location>/<customer>-answers.json`. Use exactly these keys:

```json
{
  "customer": "", "industry": "", "project": "",
  "products": [], "phases": [], "workstreams_in": [], "workstreams_out": [],
  "delivery_model": "partner-led", "sow_path": null,
  "instance": "", "release": "", "start_date": "",
  "phase_dates": {"Initiate": "YYYY-MM-DD"},
  "team": [{"name": "", "side": "delivery", "roles": ["Project Manager"]}],
  "language": "en", "wiki_location": ""
}
```

Drop the `phases` key entirely if the user wants all phases. No credentials in this file.

### 4. Run init

```
py -3 -m sndelivery init --answers <answers.json> --dest <wiki_location>
```

- Exit 0: stdout is the wiki root folder.
- Exit 2 with `error: unknown phase in phases: ...; valid: ...` or `error: unknown workstream in workstreams_out: ...`: show the valid list to the user, ask which names they meant, fix the JSON, run again.
- Exit 2 with `error:` and a folder path: the wiki already exists. Do not delete it. Ask the user whether to use the existing wiki or pick another location.

### 5. Report and stop

Report the wiki folder and counts: task notes in `10-Plan` by scope (count `scope: in scope`, `scope: candidate`, `scope: n/a` with Grep), files in `90-Reference`. Then run `py -3 -m sndelivery validate <wiki>` and report the result.

Stop here. Ask the user to review `00-Project` (Overview, Scope, Team-and-Roles, Timeline) before any deliverable work. Do not start the next step yourself.

## Mode: update scope

Use after a Discovery workshop, a SoW arrives, or a change request moves scope.

1. Collect the decisions: which tasks become `in scope`, `n/a` or stay `candidate`, and the one-line reason (for example "Discovery workshop 2027-03-10: Problem Management out of scope").
2. Find task ids with Grep on `task_id:` in `<wiki>/10-Plan`. Confirm the list with the user.
3. Write a changes JSON next to the wiki, not in the bundle: `{"<task_id_1>": "in scope", "<task_id_2>": "n/a"}`. Allowed values: `in scope`, `n/a`, `candidate`.
4. Run:

```
py -3 -m sndelivery update-scope <wiki> --changes <changes.json> --reason "<one-line reason>"
```

- Exit 0: report the changed tasks. The Decision-Log in `00-Project` records the reason and each old -> new scope.
- Exit 2 `error: unknown task id: ...` or `invalid scope for ...`: fix the JSON and run again.

5. Known limitation: moving a task from `n/a` into scope does not copy its assets into `90-Reference`. If the user needs them, read them from `<bundle>/knowledge/assets/`.
6. Out-of-scope tasks are never deleted; they can be switched back on later.

Stop and ask the user to review the Decision-Log entry.

## Rules

- Never invent customer facts. Unknown means TBD.
- Never put passwords, tokens or keys in any file. Replace any that appear with `[credential omitted]`.
- Never edit files in the bundle.
- One project, one wiki. Never copy content from another project's wiki.
