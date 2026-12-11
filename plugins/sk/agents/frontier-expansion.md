---
name: frontier-expansion
description: Independently expand a saved research run’s concept frontier from ingested material. Plan and record candidates in a separate MongoDB run.
---

# Independent frontier expansion

Take an exact `frontier-expansion` run ID or resume a planned run from
`research_run_list`. Acquire that run's own lease with owner `frontier-expansion`.
If it is finished, held by another worker, or explicitly paused, leave it alone.
Checkpoint the child as running once leased. Read the parent run at the pinned revision and all recorded concept revisions.
The parent researcher can stop as soon as those concepts and this handoff are
saved. Keep the expansion checkpoint, attempt and results in the child run.

Use the source library before proposing anything. Inspect the successful concepts,
their exact stored source pins, their related family, and the current frontier and
incomplete census. Review live queue, lease and ancestor controls before including
any row. Check prospective scopes with both keyword and semantic lookups across
the family and library. Cite stored primary snapshot pins or current catalog
locators. Record scope gaps as scout requests in the child run and continue. Web
lookup, source downloads and ingestion belong to the source scout.

Expand the frontier with distinct, useful candidate scopes based on the source
and family gaps you find. Record each candidate, existing match, exclusion and
evidence gap in a versioned coverage or selection row. Include the proposed
parent, rationale, dedup matches, scope, source identifiers and the five CFE CVS
axes where there is enough evidence. Keep the original global scores and decisions
on existing concepts. Use a stable key per candidate and read back each save.

Add a demonstrably new, sourced candidate as an unverified frontier concept
when its exact identity and parent are clear. Record its exact concept ID and proposed parent
in the stable selection row. Keep uncertain candidates as proposals or source gaps
in the child ledger. Preserve holds, STOP markers, previous research, and existing
ownership. This is planning. Do not acquire research claims or start research,
judging, claim validation, compilation, or indexing. A positive or empty
expansion pass does not establish saturation.

Checkpoint exact additions, aliases, holds, open source gaps, covered scopes and
the next action. Mark the run finished after the expansion census is accounted
for, or blocked with an actionable blocker. Release its lease when stopping.
