---
name: cfe
description: Alias for concept-family-explorer. Use /cfe to map, deduplicate, score,
  and research a topic family through the shared MongoDB library.
metadata:
  version: 1.0.3
  delta: Look up stored primary evidence first and hand off source gaps asynchronously
---

# CFE alias

Only designated source scouts may search the web, download and ingest source
bodies. All other workers operate on pinned ingested passages using the core
skill's restricted evidence worker or an equivalent host-enforced tool allowlist.
First run the core skill's `library_client.py research source-preflight`
for each new or resumed question. Read matching ingested primary text.
Queue only unresolved gaps for a scout, save the continuation and move to ready
work without waiting. A later researcher resumes when verified pins arrive.


For authorized persisted research, save the commissioned prompt, scope, coverage ledger, and resumable continuation in MongoDB concept scope/metadata and queue continuation metadata through owned leases and current revisions. Merge existing metadata deliberately before replacement. Read-only requests do not create bookkeeping writes. Client prompt, memory, and research files are not prerequisites.

Follow [concept-family-explorer](../concept-family-explorer/SKILL.md) for this task.
It uses the shared `research-library` MCP server for all library inventory, source
cache reads, leases, family changes, queue state, claims, and continuation. Begin
with stored-source preflight, then call `research_status` and keep the same external evidence, scoring, and honest
coverage gates. Local files or a copied research corpus are not prerequisites.
