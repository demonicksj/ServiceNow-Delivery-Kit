---
name: sn-workshop-prep
description: Prepare a ServiceNow workshop brief in the project wiki - objectives, named attendees, pre-reads, agenda and the decisions and questions to capture - from the Now Create workshop guide. Use when the user says "prepare the incident workshop", "get ready for the CMDB workshop", "draft the Discovery workshop brief", "who should attend the change workshop", or "what do we need to decide in the process workshop".
---

# sn-workshop-prep

The CLI creates a fixed brief from the workshop guide. You fill its blanks from the workshop guide and the project wiki, check it, and stop for human review.

## Setup

Default install: `~/.sn-delivery/bundle`. Environment variables do not persist between shell calls, so chain the export with every command:

- bash: `export SN_DELIVERY_BUNDLE="$HOME/.sn-delivery/bundle" PYTHONPATH="$HOME/.sn-delivery/bundle" && py -3 -m sndelivery next <wiki>`
- PowerShell: `$env:SN_DELIVERY_BUNDLE="$HOME\.sn-delivery\bundle"; $env:PYTHONPATH=$env:SN_DELIVERY_BUNDLE; py -3 -m sndelivery next <wiki>`

Commands below show only the part after the export. To read bundle files, first resolve the bundle's absolute path (with the same export in front): `py -3 -c "from sndelivery.knowledge import bundle_root; print(bundle_root().resolve())"`. It is written `<bundle>` below; always use the absolute path, never a path that starts with `$SN_DELIVERY_BUNDLE`.

Exit codes: 0 ok; 1 ambiguous, no match or validation failed; 2 usage or setup error (`error: ...` on stderr).

## 1. Scaffold

```
py -3 -m sndelivery workshop <wiki> "<workshop name or process>"
```

- Exit 0: stdout is the new brief in `30-Workshops/<workshop>-brief.md`.
- Extract the workshop or process name from the request yourself (drop verbs and filler such as prepare, get ready for, draft, the, brief): "prepare the incident workshop" becomes `"incident"`. The CLI matches the whole query against workshop names, so a full sentence returns `no match`.
- Exit 1 `ambiguous: <query>` followed by candidate names: show them and ask the user to pick one. Run again with the exact name.
- Exit 1 `no match: <query>`: search the workshop names for a keyword from the request (with the same export in front), offer the candidates and run again with the exact name the user picks. Case-insensitive; one keyword, for example `incident`:

```
py -3 -c "import json,sys; from sndelivery.knowledge import bundle_root; print(chr(10).join(sorted(a['name'] for a in json.loads((bundle_root()/'index.json').read_text(encoding='utf-8'))['assets'] if a['kind']=='workshop' and sys.argv[1].lower() in a['name'].lower())))" incident
```

  If nothing prints, try another keyword, then ask the user for the workshop name.
- Exit 2 `error: not inside a project wiki`: ask for the wiki path (the folder holding `.sn-delivery.json`).
- Exit 2 `error: <path of an existing file>`: the brief already exists. Do not scaffold again; ask whether to continue or revise it.

## 2. Read sources (only these)

- The workshop guide: `90-Reference/assets/<workshop>.md` (or `<bundle>/knowledge/assets/<workshop>.md` if not copied), and the process guide in `90-Reference/process-guides/` for that product.
- `00-Project/`: Overview, Scope, Team-and-Roles, Timeline, Decision-Log.
- Earlier meeting records in `30-Workshops/*-notes.md` (written by `sn-meeting-notes`): their open questions and actions carry into this brief.
- The related task notes in `10-Plan/` (prepare and conduct workshop tasks) for RACI and outputs.
- `<bundle>/harness/reference/requirements-diagnosis.md` for probe questions.

Never read another project's wiki and never copy text from one.

## 3. Fill the brief

Each section has a guidance comment from the workshop guide and a `<!-- fill -->` line. Replace every `<!-- fill -->` line; keep the guidance comments.

- **Objectives**: why this workshop, for this customer, and where it sits in the plan. Use the phase dates from Timeline.
- **Attendees**: the CLI pre-lists team members whose roles match. Keep only those who should attend, give each a role in the session, and add `[TBD: <who> <what>]` for roles the guide expects but the team list lacks (for example `[TBD: Process Owner name the Service Desk lead]`).
- **Pre-reads and preparation**: concrete requests, each with who prepares it and for whom.
- **Agenda**: numbered items with rough timing. Plan more than one session if the guide says so.
- **Decisions and questions to capture**: a must-ask checklist, as a table with columns #, Question, Priority (`must` or `should`), Why it matters (what it decides), Probe (one question from the requirements diagnosis that fits the likely answer), Status (`open`). Put `must` first and aim for at most 10 rows; if more than 10 `must` questions are open, keep them all and tell the user the session may need to be split. Include the open questions carried from earlier meeting records, citing their Decision-Log IDs. Do not re-ask what the Decision-Log already answers; list those below the table as answered, with the entry ID.
- **Outputs**: what the session produces and who turns it into stories or deliverables.

Rules:

- Use only facts from the sources above. Unknown: `[TBD: <who> <what>]`. Never a bare `[TBD]`.
- New facts from the user in chat go into `00-Project` first, then into the brief.
- Never write passwords, tokens or keys. Use `[credential omitted]`.
- If the wiki `language` in `.sn-delivery.json` is not `en`, write the content in that language; keep the section headings recognizable.

## 4. Validate (max 3 rounds)

```
py -3 -m sndelivery validate "<brief file>" --write-status
```

Output is JSON: `ok`, `errors`, `warnings`, `tbd`. On pass the CLI sets `validation: pass` and moves `status` from `draft` to `validated`. Errors you can get: `unfilled field: <section>` (a `<!-- fill -->` is left under that heading), `malformed [TBD] (use [TBD: what is missing])`, `credential pattern found: ...` (rephrase ordinary prose such as "password: reset" to "password reset"; replace a real secret with `[credential omitted]`) and `other customer name in deliverable: <name>` (remove it).

Fix the errors and run again. After 3 failed rounds, stop and report what is left. Optionally run `py -3 -m sndelivery validate <wiki>` to also resolve the brief's wikilinks; fix errors that start with `30-Workshops/` and report other errors to the user without fixing them.

## 5. Report and stop

Report the brief path, attendees, the number of TBDs and the open decisions. Leave `status` as the validator set it (`validated`); never set `approved`. Ask the user one thing: send the pre-read requests as written, or revise the brief first. Do not send anything to the customer yourself.

After the session, the transcript or notes go to `sn-meeting-notes`, which records the answers and the open questions for the next brief.
