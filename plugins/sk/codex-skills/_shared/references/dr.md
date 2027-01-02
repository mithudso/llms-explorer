# DR: named-topic research

Read [mongo-protocol.md](mongo-protocol.md) and [evidence.md](evidence.md).
Research the named topic within the commissioned scope. Family gap discovery
belongs to [cfe.md](cfe.md); repeated depth inside one concept belongs to
[rabbithole.md](rabbithole.md). MongoDB holds every durable input and output.

## Scope and depth

Default to `standard`. Respect explicit options and saved plans. A dependency
foundation is researched before its siblings. Reuse an exact prior concept or
spoke as a gap-focused refresh; do not start a duplicate full research run.
An orchestrator's bounded brief already supplies confirmed scope.

| Depth | Concepts per bounded DR run | Sources per concept | Pass contract |
| --- | --- | --- | --- |
| `quick` | At most 3 | At least 2 meaningful URLs plus domain authority | One pass; no saturation loop |
| `standard` | Target 5; at most 8 | At least 3 meaningful URLs plus domain authority | One ingested-evidence analysis pass; one negation round; conditional one follow-up |
| `saturate` | At most 15 per bounded run | At least 3 meaningful source URLs plus domain authority | Two independent passes per concept, then gap-focused rounds to two empty rounds with source floors met |

These are bounded research-run sizes, not a cap on an entire CFE family or queue.
Split larger authorized queues and process every subgroup unless the user sets
an explicit budget. Saturate reserves about 20% of queries for disconfirmation.

Use the [models by stage](mongo-protocol.md#models-by-stage). Preflight and
any scout source acquisition precede analysis of those sources. The analysis
probe can supply the final
claims, so it uses the analysis model with only ingested evidence.
The existing Codex merge and scope-check route uses GPT-6.1 Sol medium.

## Execute

1. Run stored-source preflight first for the topic, then inspect prior work and complete dedup. Record full question coverage, scope,
   ordered concepts, depth contract, models, budgets and plan in one owned run.
   For `--dry-run`, present these from read tools without saving or dispatching.
2. For each concept, save a falsification statement before its first analysis
   attempt: a `question` row keyed `falsification:<concept-id>` with the
   expected conclusion, the observation that would disconfirm it, the source
   type that would carry that observation, and the concept's authoritative
   source type and volatility. The row must precede the concept's first
   `attempt:<concept-id>:<pass>` row in the run ledger. Do not rewrite it once
   an attempt exists; save a changed expectation as
   `falsification:<concept-id>:amend:<n>` with its reason. A dry run presents
   the statements unsaved. Inspect shared source snapshots, qualified parent
   facts and relevant peer/scout seeds. Preserve provenance.
3. Dispatch bounded workers with exact concept, in/out scope, source seeds,
   domain/URL floors, question coverage and output schema. Include reusable
   source pins and the evidence-only worker boundary in each brief. Workers return
   atomic structured claims and complete evidence, not free-form stitched prose. Save
   brief, worker response and attempt receipts in Mongo. Use at most four DR
   research workers in flight; nested CFE runs use its lower run concurrency.
4. In standard's first pass, apply the stored-source order in
   [evidence.md](evidence.md#readable-sources-and-independent-authority).
   Check applicable stored postmortems, engineering accounts, issues, forums,
   source code or papers for missing mechanisms and independent disconfirmation.
   Record the queries and read pins, tiers seen, candidates and remaining gaps.
   Send remaining gaps through the nonblocking scout handoff. If required
   evidence is missing, checkpoint this concept, release its concept lease and
   take the next ready concept. Complete negation against ingested evidence.
   Look for the disconfirming observation that each falsification statement
   names.
5. Run one additional seeded standard pass only when newly available ingested
   evidence can address a recorded gap or an unmet source or claim floor. The maintained adaptive probe uses eight
   normalized unique claims as its follow-up trigger; it is not permission to
   pad a narrow concept or waive whole-question coverage. Seed from the first pass, non-doc sources
   first. Already-read source tiers alone do not trigger repetition. Merge and
   scope-check the result even when the first pass stands alone; retain off-topic
   claims privately and hand adjacent concepts to CFE. Quick keeps one pass;
   saturate keeps its independent passes and measured empty-round loop.
6. Store complete canonical claims, source links, question coverage and all
   attempt references under the concept's fenced revision. Record each
   statement's outcome as `falsification:<concept-id>:outcome`: `held`,
   `disconfirmed`, `mixed` or `untested`, with the claim IDs or the open gap.
   `untested` leaves that negation gap open. A disconfirmed expectation is a
   finding: save the claims that the evidence supports. Broadening twice
   without meeting authority floors blocks that concept. Do not mark a worker
   return or successful write as researched/qualified completion.
7. Finish with `research_finalize` and verify the saved revision and any
   existing queue row. Release the lease and proceed with other work.
   Save claim validation for the
   separately invoked [agent](claim-validation.md). Save a requested skill or
   report as a Mongo artifact with the claim revisions it uses. Export files
   or install a skill only on explicit request.

On refresh, preserve accepted historical artifacts and paid attempts. Recheck
volatile claims, changed applicability and uncovered questions only. Resume from
the saved unfinished phase; a rendering, compile or website projection failure
does not restart discovery. Report actual run state, concepts/claims, authority
gaps, falsification outcomes, accepted skill/artifact IDs, gate and projection
status, cost with its basis and tokens when reported, and all remaining work.
