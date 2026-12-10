---
name: rabbithole
description: >-
  Deepen one concept through source-bound atomic claims and measured novelty passes, storing its dossier, attempts and continuation in the MongoDB research library.
  TRIGGER: "$sk rabbithole CONCEPT", "SK deepen this concept to exhaustion", "go as deep as possible using the research library".
  SKIP: family/domain gap discovery to $sk cfe; ordinary one-pass topic research to $sk dr; extraction from a supplied corpus without new research; depth work that names neither SK nor the Mongo research library, which belongs to the global rabbithole skill (local concept tree).
metadata:
  default_model: gpt-6.1-sol
  default_effort: medium
---

# SK rabbithole

Select this namespaced plugin skill through `/skills`, or use the native `$sk rabbithole <subject>` router when installed. Codex supplies its plugin display namespace; a literal `/sk:...` command is the Claude surface.

Read [mongo-protocol.md](../_shared/references/mongo-protocol.md),
[evidence.md](../_shared/references/evidence.md), and
[rabbithole.md](../_shared/references/rabbithole.md), then execute that mode. Those
contained references define the complete Mongo-native protocol; no client
checkout, shared home directory or local research files are required.

Use the connected `research_*` MCP tools and inspect their actual schemas. MongoDB
holds prompts, source snapshots, claims, attempt receipts, checkpoints and output
artifacts. Preserve exact run/concept identities, ownership and user STOP/holds.
A lookup, status request or `--dry-run` creates no run, lease or other writes.

Pass through `--resume RUN_ID`, `--continue-queue`, `--expand-frontier`,
`--research`, `--dry-run`, `--depth quick|standard|saturate`, `--threshold N`,
`--max-rounds N`, `--max-passes N`, explicit `--max-concepts N`,
`--budget-minutes N` and any option its reference defines. Use only options
relevant to the selected mode, preserving saved options on resume. Frontier
expansion plans candidates by default; `--research` or authorized full-suite scope
enables its research. Resolve the required subject or run ID before creating a
run.

Draft CRUD and caller-authored labels do not qualify claims. Use trusted
finalization and compilation, retain bound gate receipts, and report research,
question coverage, artifacts, installation and keyword/semantic coverage
separately. Resume the unfinished phase without repeating accepted paid work.
