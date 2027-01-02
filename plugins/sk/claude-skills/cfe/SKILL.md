---
name: cfe
description: >-
  Map a subject's five concept neighborhoods, retain and score every candidate, and research the viable MongoDB-backed gap queue with measured frontier and coverage gates.
  TRIGGER: "/sk:cfe SUBJECT", "map the SK concept family", "continue the SK research queue", "expand the SK frontier".
  SKIP: one ordinary named-topic research to sk:dr; measured single-concept depth to sk:rabbithole; existing tree reorganization without research; mapping that names neither SK nor the Mongo research library, which belongs to the global /cfe (check its installed storage policy).
argument-hint: "<subject> [--continue-queue] [--expand-frontier [--research]] [--resume RUN_ID] [--dry-run] [--threshold N] [--max-rounds N] [--max-concepts N] [--budget-minutes N] [--budget-usd N]"
model: claude-sonnet-5-5
effort: max
---

# SK cfe

Invoke as `/sk:cfe <subject>` from the plugin named `sk`.

Read [mongo-protocol.md](../_shared/references/mongo-protocol.md),
[evidence.md](../_shared/references/evidence.md), and
[cfe.md](../_shared/references/cfe.md), then execute that mode. Those
contained references define the complete Mongo-native protocol; no client
checkout, shared home directory or local research files are required.

Use the connected `research_*` MCP tools and inspect their actual schemas. MongoDB
holds prompts, source snapshots, claims, attempt receipts, checkpoints and output
artifacts. Preserve exact run/concept identities, ownership and user STOP/holds.
A lookup, status request or `--dry-run` (`--dryRun`) uses stored evidence only.
Stop before scout requests, paid calls, leases, writes or bookkeeping.

Pass through `--resume RUN_ID`, `--continue-queue`, `--expand-frontier`,
`--research`, `--dry-run`, `--depth quick|standard|saturate`, `--threshold N`,
`--max-rounds N`, `--max-passes N`, explicit `--max-concepts N`,
`--budget-minutes N`, `--budget-usd N` and any option its reference defines.
Use only options
relevant to the selected mode, preserving saved options on resume. Frontier
expansion plans candidates by default; `--research` or authorized full-suite scope
enables its research. Resolve the required subject or run ID before creating a
run.

Save sourced research through `research_finalize` and verify the concept
and any existing queue row. Claim validation runs separately. Save requested
artifacts in MongoDB. Compile, export, install or index only on explicit
request. Report those outcomes separately from question coverage. Resume
the unfinished phase without repeating accepted paid work.
