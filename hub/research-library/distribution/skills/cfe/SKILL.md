---
name: cfe
description: Alias for concept-family-explorer. Use /cfe to map, deduplicate, score,
  and research a topic family through the shared MongoDB library.
metadata:
  version: 1.0.4
  delta: Stop previews before handoffs and use the shared run ledger
---

# CFE alias

For `--dry-run` or a read-only request, return a plan from stored evidence.
Stop before scout handoffs, paid calls, leases, writes or bookkeeping.
Otherwise follow the core skill's run checkpoint and coverage ledger rules.

Only designated source scouts may search the web, download and ingest source
bodies. All other workers operate on pinned ingested passages using the core
skill's restricted evidence worker or an equivalent host-enforced tool allowlist.
First run the core skill's `library_client.py research source-preflight`
for each new or resumed question. Read matching ingested primary text.
Queue only unresolved gaps for a scout, save the continuation and move to ready
work without waiting. A later researcher resumes when verified pins arrive.

Follow [concept-family-explorer](../concept-family-explorer/SKILL.md) for this task.
It uses the shared `research-library` MCP server for all library inventory, source
cache reads, leases, family changes, queue state, claims, and continuation. Begin
with stored-source preflight, then call `research_status` and keep the same external evidence, scoring, and honest
coverage gates. Local files or a copied research corpus are not prerequisites.
