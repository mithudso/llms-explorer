---
name: full-suite
description: >-
  Run MongoDB-backed family research. Track requested skill artifacts, pack exports, rollups and index coverage separately.
  TRIGGER: "/sk:full-suite SUBJECT", "SK full suite", "concept map plus research skills, packs and index receipts in the Mongo research library".
  SKIP: one named topic to sk:dr; family mapping alone to sk:cfe; one existing document or llms-file rewrite; a suite request that names neither SK nor the Mongo research library, which belongs to the global /full-suite (check its installed storage policy).
argument-hint: "<subject> [--no-scout] [--depth quick|standard|saturate] [--continue-queue] [--expand-frontier] [--resume RUN_ID] [--dry-run] [--threshold N] [--max-rounds N] [--max-concepts N] [--budget-minutes N] [--budget-usd N]"
model: claude-sonnet-5-5
effort: max
---

# SK full-suite

Invoke as `/sk:full-suite <subject>` from the plugin named `sk`.

Read [mongo-protocol.md](../_shared/references/mongo-protocol.md),
[evidence.md](../_shared/references/evidence.md), and
[full-suite.md](../_shared/references/full-suite.md), then execute that mode. Those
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
`--budget-minutes N`, `--budget-usd N`, `--no-scout` and any option its reference
defines. Use only
options relevant to the selected mode, preserving saved options on resume.
Frontier expansion plans candidates by default; `--research` or authorized
full-suite scope enables its research. Resolve the required subject or run ID
before creating a run.

Save sourced research through `research_finalize` and verify the concept
and any existing queue row. Claim validation runs separately. Save requested
artifacts in MongoDB. Compile, export, install or index only on explicit
request. Report those outcomes separately from question coverage. Resume
the unfinished phase without repeating accepted paid work.
