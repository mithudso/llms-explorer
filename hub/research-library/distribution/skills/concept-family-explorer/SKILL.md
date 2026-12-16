---
name: concept-family-explorer
description: Explore a topic family through the shared MongoDB research library. Use
  for /cfe, concept-family-explorer, missing knowledge, scored and unscored frontier
  planning, and breadth across parents, siblings, children, adjacent domains, and
  emerging concepts.
metadata:
  version: 1.0.5
  delta: Preserve open gaps and preview without dispatch or writes
---

# Concept family exploration through MongoDB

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

Read [the MongoDB library skill](../research-library-mongodb/SKILL.md) and its
[discovery and coverage contract](../research-library-mongodb/references/discovery.md).
Use the `research-library` MCP server for inventory, search, peer wording, sources,
leases, family edits, queue state, and versioned persistence. This route replaces
local-tree orchestration while preserving external research and coverage gates.

1. Define the subject, exclusions, competency questions, and user-supplied limits.
   Map five neighborhoods: parents/prerequisites, siblings, children/subconcepts,
   adjacent/crossover domains, and frontier/emerging ideas. Start with five to twelve
   candidate names per neighborhood when evidence supports them; retain unknowns
   and map limits. Record five to ten competency questions in MongoDB scope metadata.
2. Page the full active inventory once, plus relevant `research_related`,
   `research_frontier` scored/unscored/all, `research_incomplete`, queue, and leases.
   Continue until terminal pages. Alias-expand each candidate with two or three
   distinctive variants and all four broad/narrow semantic/keyword searches before
   labeling a gap. A strong existing match becomes HAVE or STALE. Unavailable search
   channels leave novelty provisional. Pending canonical family links remain labeled
   candidates; they do not authorize bypassing holds or editing internal flags.
3. Use stored evidence and ask scouts to fill gaps in the map. Inspect primary
   documents, code, standards, research, issues, postmortems, and competing accounts.
   Harvest neighbors from readable evidence and findings from this run. Memory-only
   guesses or an empty top-k result cannot establish a completed discovery round.
4. Retain every candidate: HAVE, STALE, GAP, incomplete, unscored, low score, SKIP,
   held, failed, and ambiguous. Use relevance/usefulness/novelty/interest/viability
   axes, each zero to five. Save `cvs_axes` and rationale with a lease/CAS edit; the
   backend recomputes CVS with weights 0.25/0.25/0.20/0.15/0.15. Viability at most one
   or novelty zero hard-gates SKIP. Default threshold is 3.2. Scalar scores without
   axes remain REVIEW; null is unscored and zero is an actual score. Near ties favor
   viability, then relevance, then interest. Preserve a user-specified threshold in
   the scope ledger rather than rewriting the server default.
5. Group authorized above-threshold work by shared primary sources and dependency.
   Research the foundation first, then each child's distinct delta through
   [dr](../dr/SKILL.md). Reuse peer wording and relevant pinned sources without
   multiplying independent origins or inheriting claim qualification. Recheck live
   dedup and acquire leases immediately before dispatch. Queue writes do not dispatch
   research, and high CVS does not override STOP, pause, or another owner.
6. Persist every returning concept through the library tools. Family mutations use
   `research_relation_mutate` with all endpoint revisions and owned tokens, including
   the old parent for reparenting. Research may run independently, but reciprocal
   edits are one atomic operation. Read results and update the revision map.
7. Re-expand only newly discovered candidates after each productive batch. Keep an
   append-only competency and coverage record in the run ledger. Before either
   saturation verdict, require evidence for every competency question. Account
   for each mapped candidate as HAVE, researched with a saved receipt, or
   explicitly skipped under a scoring rule. A skip supplies no evidence.
   Frontier saturation also needs two consecutive evidence-grounded empty
   rounds, a productive prior round, adequate neighborhood coverage and
   independent blind corroboration. Limit coverage claims to the mapped family.
   Preserve `SATURATION-DISSENT` for unresolved corroborated dissent, then
   `BUDGET_EXHAUSTED` at an explicit cap. Otherwise, when no eligible work
   remains, report `PARTIAL` for any failed, held, paused, STOP, other-owned,
   unscored or unresolved in-scope gap. Include its ID, reason and next action.

Use [direct research completion](../research-library-mongodb/references/research-and-completion.md)
for each ready concept. Later claim validation runs independently. Report the family map, scored and
unscored frontier, held/skipped/failed rows, competency coverage, saved research receipts, and the continuation. No local research files are required.
