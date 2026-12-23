---
name: sn-next-steps
description: Tell the team what comes next on a ServiceNow delivery project - next tasks in the current phase with owners, missing deliverables, and tasks that still need a scope decision. Read-only. Use when the user asks "what's next on the project", "what are we missing in Plan", "which deliverables are still open", "what needs a scope decision", or "where are we".
---

# sn-next-steps

Read-only. Run the CLI, present the result, write nothing.

## Setup

Default install: `~/.sn-delivery/bundle`. Environment variables do not persist between shell calls, so chain the export with every command:

- bash: `export SN_DELIVERY_BUNDLE="$HOME/.sn-delivery/bundle" PYTHONPATH="$HOME/.sn-delivery/bundle" && py -3 -m sndelivery next <wiki>`
- PowerShell: `$env:SN_DELIVERY_BUNDLE="$HOME\.sn-delivery\bundle"; $env:PYTHONPATH=$env:SN_DELIVERY_BUNDLE; py -3 -m sndelivery next <wiki>`

Commands below show only the part after the export. To read bundle files, first resolve the bundle's absolute path (with the same export in front): `py -3 -c "from sndelivery.knowledge import bundle_root; print(bundle_root().resolve())"`. It is written `<bundle>` below; always use the absolute path, never a path that starts with `$SN_DELIVERY_BUNDLE`.

Exit codes: 0 ok; 2 usage or setup error (`error: ...` on stderr).

## 1. Run

```
py -3 -m sndelivery next <wiki>
py -3 -m sndelivery next <wiki> --phase Plan
```

- Without `--phase`, the CLI picks the earliest phase that still has open in-scope tasks, or else the earliest phase with candidate tasks.
- Valid phases: Get started, Initiate, Plan, Execute, Deliver, Close.
- Exit 2 `error: unknown phase: ...; valid: ...`: show the valid list and ask which phase.
- Exit 2 `error: not inside a project wiki`: ask for the wiki path (the folder holding `.sn-delivery.json`).

The output is Markdown with three sections: Next tasks (task id, name, owner), Missing deliverables (task id, skeleton name), Needs scope decision (task ids).

## 2. Present

- Show the three sections as the CLI printed them, in plain language. Group next tasks by owner if there are many.
- For missing deliverables, give the exact name to pass to `sn-deliverable`.
- For tasks that need a scope decision, explain that `candidate` means scope is not decided yet, and that scope is set in a Discovery workshop or from the SoW through `sn-project-init` update scope mode. Do not treat candidate tasks as missing work.
- `n/a` tasks never appear as missing; that is intended.

You may read `00-Project/Status.md` and the `10-Plan` notes to add context (progress, owner, phase dates). Do not invent dates or statuses that are not there.

## 3. Rules

- Write nothing: no wiki edits, no progress updates, no scope changes, no new files.
- Do not start the next task yourself.
- End with one question for the user: which item to work on next (and which skill to use for it: `sn-deliverable`, `sn-workshop-prep`, or `sn-project-init` update scope).
