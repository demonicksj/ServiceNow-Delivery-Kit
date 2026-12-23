---
name: sn-deliverable
description: Draft a ServiceNow delivery deliverable in the project wiki from a Now Create template skeleton, validate it, and get an independent quality review. Use when the user says "draft the project charter", "write the test strategy", "create the status report", "fill the RIDAC", "prepare the deliverable for <task>", or names any Now Create template or task output.
---

# sn-deliverable

The CLI creates a fixed skeleton. You fill only its blanks from the project wiki, loop the validator, then hand the file to a fresh reviewer. A human approves. You never approve.

## Setup

Default install: `~/.sn-delivery/bundle`. Environment variables do not persist between shell calls, so chain the export with every command:

- bash: `export SN_DELIVERY_BUNDLE="$HOME/.sn-delivery/bundle" PYTHONPATH="$HOME/.sn-delivery/bundle" && py -3 -m sndelivery next <wiki>`
- PowerShell: `$env:SN_DELIVERY_BUNDLE="$HOME\.sn-delivery\bundle"; $env:PYTHONPATH=$env:SN_DELIVERY_BUNDLE; py -3 -m sndelivery next <wiki>`

Commands below show only the part after the export. To read bundle files, first resolve the bundle's absolute path (with the same export in front): `py -3 -c "from sndelivery.knowledge import bundle_root; print(bundle_root().resolve())"`. It is written `<bundle>` below; always use the absolute path, never a path that starts with `$SN_DELIVERY_BUNDLE`.

Exit codes: 0 ok; 1 validation failed, ambiguous or no match; 2 usage or setup error (`error: ...` on stderr).

## 1. Scaffold

```
py -3 -m sndelivery deliverable <wiki> "<template or task output name>"
```

- Extract the deliverable name from the request yourself. Drop verbs and filler (draft, create, write, prepare, fill, we need, the, a) and pass only the name: "draft the project charter" becomes `"project charter"`. The CLI matches the whole query against skeleton names, so a full sentence returns `no match`. It prefers a template skeleton: `project charter` gives `Project Charter Template`.
- Exit 0: stdout is the new file in `20-Deliverables/`. Recurring deliverables (status reports, RIDAC updates) get a date in the file name.
- Exit 1 `ambiguous: <query>` followed by candidate names: show the candidates and ask the user to pick one. Run again with the exact name.
- Exit 1 `no match: <query>`: search the skeleton names for a keyword from the request (with the same export in front), then offer the candidates to the user and run again with the exact name they pick. Case-insensitive; one keyword, for example `charter`:

```
py -3 -c "import json,sys; from sndelivery.knowledge import bundle_root; print(chr(10).join(sorted(s['name'] for s in json.loads((bundle_root()/'index.json').read_text(encoding='utf-8'))['skeletons'] if sys.argv[1].lower() in s['name'].lower())))" charter
```

  If nothing prints, try another keyword, then ask the user for the name or the task the deliverable belongs to.
- Exit 2 `error: not inside a project wiki`: ask for the wiki path (the folder that holds `.sn-delivery.json`).
- Exit 2 `error: <path of an existing file>`: the deliverable already exists. Do not scaffold again. Ask whether to continue filling or revise the existing file. To revise: set `status: draft`, read the latest `.review.md` next to it, re-check every customer fact in the file against the current Decision-Log (new entries may supersede or conflict with what it says), edit, and continue from step 4.

Read the new file's frontmatter. Tell the user the `owner`, `approver` and `side`. If `side: customer`, say that this is a customer-owned deliverable that the delivery team is drafting. If `skeleton: derived`, say that no template exists, so there is no Quality checklist and the structure comes from the task's outputs (lower confidence). If the user says the wrong deliverable was created, delete nothing: ask whether to keep it and which name to scaffold instead.

## 2. Read sources (only these)

- `00-Project/` notes: Overview, Scope, Team-and-Roles, Timeline, Decision-Log, Status. If the Decision-Log has more than about 150 entries, do not read it whole: use `py -3 -m sndelivery log <wiki>` with `--type`, `--certainty` or `--grep` to find entries, and `--id` to read each one in full before you use it (evidence-rules.md, "Reading a long log").
- The task note in `10-Plan/` whose `task_id` equals the deliverable's `task` frontmatter.
- Earlier deliverables in `20-Deliverables/` that a field's `source` hint names.
- `90-Reference/` (Now Create guidance, assets, process guides) for how to fill, never for customer facts.
- `.sn-delivery.json` for `language`.

Never read another project's wiki and never copy text from one. The validator fails the file if any other registered customer's name appears in the body.

## 3. Fill the blanks

Each field looks like:

```
## <Section>
<!-- field: f-... -->
<!-- what: ...; filled by: ...; source: ...; template location: ... -->
<!-- fill -->
```

- Replace every `<!-- fill -->` line with content. Keep the heading, the `<!-- field: ... -->` comment and the hint comment.
- Use only facts found in the sources above. Never invent customer names, dates, numbers, budgets or decisions.
- Unknown: write `[TBD: <who> <what>]`, for example `[TBD: Project Manager confirm go-live date]`. A bare `[TBD]` is an error.
- Cite the Decision-Log ID after every customer fact, for example `(LOG-20260423-02)`. An older entry with no ID is cited by its heading: `(Decision-Log 2026-08-11 "<heading title>")`. A fact without either needs another source in `00-Project`; otherwise it is invented.
- Do not expand abbreviations, product names or roles beyond what the source says. If the source writes "TEM provider", write that; do not spell out TEM.
- A Decision-Log entry with `Certainty: inferred` goes into the deliverable as `Unverified: <fact>`. A decision with `Status: proposed`, `conditional` or `deferred` is written as such ("proposed: ..."), never as agreed or as the plan. Entries without a `Certainty` line: follow evidence-rules.md.
- These markers stay when the fact is part of a conflict. Write each conflicting fact with its own marker, then the conflict TBD. Mark the fact everywhere it appears in the deliverable, not only in the first section. In the conflict TBD, an entry with no ID is named by its date and heading.
- If you find a conflict that has no `Open question` entry in the log yet, add one to `00-Project/Decision-Log.md` (evidence-rules.md format, naming both entries), then write the TBD.
- The entry's `Certainty` line decides the marker. If an entry marked `confirmed` looks relayed (its source is an internal debrief, or the fact says someone reported it), write it as `Unverified:` and list it in your report so a person can correct the entry.
- Conflicting sources (two entries or documents that disagree, and no later entry that supersedes one with a reason): stop before writing that part. Tell the user both facts and their sources and ask which is correct. If the user cannot answer now, write `[TBD: <owner> resolve conflict between <ID> and <ID>]`.
- Do not write summaries that combine several facts into a new claim (a cause, a trend, a total) unless an entry states it. Do not link two entries with "so", "because", "therefore" or "as a result" unless one entry states that link. Write the facts separately instead, one fact and its ID per sentence.
- New facts from the user in chat: first write them into the right `00-Project` note (and a Decision-Log entry if it is a decision), then use them in the deliverable.
- Meeting transcripts or raw meeting notes: do not read them for the deliverable. Use the `sn-meeting-notes` skill first; it reads them completely and writes sourced Decision-Log entries. Then draft from the Decision-Log.
- Facts from a document the user points to outside the wiki (a decision log, a requirements list, a SOW): read it, but never cite it from the deliverable directly. Before you use any fact from it, add that fact to `00-Project/Decision-Log.md` as its own entry in the format of `<bundle>/harness/reference/evidence-rules.md`, with its date and its source (the document path, plus the meeting or section it names). Import every fact you will use, not a sample: a fact in the deliverable that has no entry in `00-Project` will be flagged by the reviewer as invented. Write nothing in the deliverable that the source does not state, such as a department, an organization, a person's role or a reason; if the deliverable needs it and the source does not give it, write a TBD.
- Credentials: never write passwords, tokens or keys. Replace any that appear with `[credential omitted]`.
- If `language` is not `en`, translate headings and content into that language, but keep every `<!-- field: ... -->` comment exactly as it is.
- Do not change frontmatter except as described in steps 4 and 5. Never set `status: approved` and never fill `customer_signoff`; those are human actions.

## 4. Validate (max 3 rounds)

```
py -3 -m sndelivery validate "<deliverable file>" --write-status
```

Output is JSON: `ok`, `errors`, `warnings`, `tbd`. On pass the CLI sets `validation: pass` and moves `status` from `draft` to `validated`.

Fix errors and run again. Common errors:

- `unfilled field: <id>`: a `<!-- fill -->` is left under that field. Fill it or write a TBD.
- `missing field: <id>` or `field not under a heading: <id>`: you removed or moved a field comment. Restore it directly under its heading.
- `malformed [TBD] (use [TBD: what is missing])`: add who and what.
- `credential pattern found: password` (or `api key`, `private key block`, `bearer token`): if it is ordinary prose such as "password: reset via self-service", rephrase to "password reset via self-service". If it is a real secret, replace it with `[credential omitted]`.
- `other customer name in deliverable: <name>`: remove the text; it came from outside this project.

After 3 failed rounds, stop. Report the remaining errors to the user and do not review.

## 5. Independent review

Only after validation passes. Do not review your own draft.

First resolve absolute paths yourself. The reviewer has no environment variables and no `<bundle>` or `<wiki>` shorthand.

- `<bundle>`: run the bundle_root command from Setup (or use the known install path `~/.sn-delivery/bundle`, expanded to an absolute path).
- Reviewer instructions: `<bundle>/harness/review-rubric/reviewer.md`.
- Deliverable: the absolute path the scaffold printed.
- Wiki root: the folder holding `.sn-delivery.json`.
- Checklist: for `skeleton: template`, the asset has the same name as the frontmatter `template`; use `<wiki>/90-Reference/assets/<asset>.md` if it exists, else `<bundle>/knowledge/assets/<asset>.md`. Check with Glob that the file exists. For `skeleton: derived` there is no checklist.

Then dispatch a fresh reviewer subagent (Agent tool, general-purpose) with a prompt that contains these absolute paths written out in full: "Read and follow <absolute reviewer.md path>. Deliverable: <absolute path>. Wiki root: <absolute path>. Skeleton: <name> (<template|derived>). Checklist: <absolute asset path, or 'none: derived skeleton'>. Return only the report."

Write the reviewer's output unchanged to `20-Deliverables/<deliverable file name without .md>.review.md`: copy the reviewer's full final message character for character. Do not summarize, shorten, reformat or drop the quoted evidence, even if the report is long. The saved file must start with `# Review:`, contain one table row per checklist item with a quoted evidence line (or `none found`), the `## Invented-looking facts` and `## Other findings` sections, and end with the `review_score:` line. If the reviewer's message is missing any of these, send it back to the same reviewer once and ask for the report in the exact format from reviewer.md; never fill the gaps yourself.

Then set in the deliverable's frontmatter `review_score: <passed>/<total>` (from the report's last line) and `status: reviewed`.

If you cannot dispatch a subagent, stop after validation and tell the user the review is pending.

## 6. Update the task note

Open the `10-Plan` task note whose `task_id` equals the deliverable's `task` frontmatter. If its `progress` is `not started`, set it to `in progress`. Change nothing else in that note. Never set `progress: done`: a person does that after approval.

## 7. Report and stop

Report: file path, owner, approver, side, validation result, TBD count, review score, the insufficient checklist items and any invented-looking facts the reviewer listed. Do not fix the invented-looking facts on your own; list them. Ask the user one thing: approve as-is (a human sets `status: approved`), or revise. If the user asks for revisions, set `status: draft`, edit, and repeat steps 4 and 5.
