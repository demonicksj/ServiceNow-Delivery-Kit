# Requirements diagnosis (fit to standard)

Use when a customer answer names a solution, is vague, reveals a constraint late, or keeps adding scope. Every diagnosis ends with the same question: can the out-of-the-box (OOB) ServiceNow process and the Now Create guidance meet the business outcome? If yes, record OOB as is or with configuration. If no, write the outcome OOB cannot meet; that outcome is the only reason for a customization.

## How to use it

1. Listen for the signs below. Start with the first set that applies.
2. Ask one or two of its questions, not the whole list.
3. Record the outcome in the customer's words (an entry in the Decision-Log, see evidence-rules.md), then compare it with the process guide in `90-Reference/process-guides/`.

## Solution first

Signs: the request names a mechanism, not a result. "Add another approval." "We need a custom field." "Make it work like our old tool."

Ask:
- What goes wrong today without it, and for whom?
- What do people do instead right now?
- If the standard process did this in its own way, would that be enough?

Then: write the outcome (for example "changes to payment systems need a second reviewer"). Change the design only if OOB cannot meet that outcome.

## Vague need

Signs: adjectives instead of conditions ("fast", "simple", "automatic"); no way to tell when it is done.

Ask:
- How would you know it works? Give one real example.
- What would a disappointing result look like?
- What is the smallest version you would accept?

Then: turn the example into a GIVEN / WHEN / THEN statement. With no example, record an Open question, not a requirement.

## Hidden constraint

Signs: "I forgot to mention..."; assumptions stated as facts; surprises about integrations, data quality, security rules or internal policy.

Ask:
- What is fixed and cannot change (contracts, other systems, security rules, approval policy)?
- What are we assuming that nobody has confirmed?
- What would stop go-live if it turned out to be true?

Then: record each as an Assumption or Dependency entry; unconfirmed items stay TBD and become RIDAC candidates.

## Scope creep

Signs: "while we are at it..."; everything is equally important; phase 1 keeps growing.

Ask:
- If only three things worked on day one, which three?
- What can wait for a later phase without hurting the business?
- What event would bring a deferred item back?

Then: mark day one versus later. Later items become Scope entries with `Status: deferred` and their trigger, not part of the current scope.

---

Adapted for ServiceNow delivery from requirements-analysis by jwynia (MIT license).
