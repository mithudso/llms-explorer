---
name: full-suite
description: >-
  Run MongoDB-backed family research through skills, five-file llms packs, atomic units, concept graph, categorical rollup and separate keyword/semantic coverage receipts.
  TRIGGER: "/sk:full-suite SUBJECT", "SK full suite", "concept map plus research skills, packs and index receipts in the Mongo research library".
  SKIP: one named topic to sk:dr; gap map without pack compilation to sk:cfe; one existing document or llms-file rewrite; a suite request that names neither SK nor the Mongo research library, which belongs to the global /full-suite (local llms files).
argument-hint: "<subject> [--no-scout] [--depth quick|standard|saturate] [--continue-queue] [--expand-frontier] [--resume RUN_ID] [--dry-run] [--threshold N] [--max-rounds N] [--max-concepts N] [--budget-minutes N]"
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
A lookup, status request or `--dry-run` creates no run, lease or other writes.

Pass through `--resume RUN_ID`, `--continue-queue`, `--expand-frontier`,
`--research`, `--dry-run`, `--depth quick|standard|saturate`, `--threshold N`,
`--max-rounds N`, `--max-passes N`, explicit `--max-concepts N`,
`--budget-minutes N`, `--no-scout` and any option its reference defines. Use only
options relevant to the selected mode, preserving saved options on resume.
Frontier expansion plans candidates by default; `--research` or authorized
full-suite scope enables its research. Resolve the required subject or run ID
before creating a run.

Draft CRUD and caller-authored labels do not qualify claims. Use trusted
finalization and compilation, retain bound gate receipts, and report research,
question coverage, artifacts, installation and keyword/semantic coverage
separately. Resume the unfinished phase without repeating accepted paid work.
