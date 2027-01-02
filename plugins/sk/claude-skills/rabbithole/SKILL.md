---
name: rabbithole
description: >-
  Deepen one concept through source-bound atomic claims and measured novelty passes, storing its dossier, attempts and continuation in the MongoDB research library.
  TRIGGER: "/sk:rabbithole CONCEPT", "SK deepen this concept to exhaustion", "go as deep as possible using the research library".
  SKIP: family/domain gap discovery to sk:cfe; ordinary one-pass topic research to sk:dr; extraction from a supplied corpus without new research; depth work that names neither SK nor the Mongo research library, which belongs to the global /rabbithole (check its installed storage policy).
argument-hint: "<concept> [--max-passes N] [--resume RUN_ID] [--dry-run] [--budget-minutes N] [--budget-usd N]"
model: claude-sonnet-5-5
effort: max
---

# SK rabbithole

Invoke as `/sk:rabbithole <subject>` from the plugin named `sk`.

Read [mongo-protocol.md](../_shared/references/mongo-protocol.md),
[evidence.md](../_shared/references/evidence.md), and
[rabbithole.md](../_shared/references/rabbithole.md), then execute that mode. Those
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
