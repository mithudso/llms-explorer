## v1.0.4 - 2026-11-12

- Delta: v1.0.2 to v1.0.3 (preparation), then v1.0.3 to v1.0.4 (verification); complete source checks for the single-file canonical llms reader prerequisite for TASK-1462.
- Original trigger: the graph importer skipped a manifest-bearing pack when only llms.txt exists. Add a final fallback after llms-facts.txt and llms-full.txt, with unchanged containment, hashes and unreviewed qualification.
- Ownership: isolated fix/research-expertise-single-llms-20261111 branch. Preserve the divergent shared checkout and every other task. No database write, embedding run, installed service update or scheduler change in this source-delivery subtask.
- Completed: fallback facts/full/llms.txt with shared containment; regression tests preserve canonical Unicode/CRLF bytes, hashes, exact spans and unreviewed qualification, reject external single-file symlinks and retain facts/full priority. Package patch0.2.2.
- Verification: 21 corpus tests passed; complete standalone suite 133 passed / 1 skipped; Ruff and public privacy gate passed; diff check passed.
- Remaining: source PR/checks/merge, then parent installation/graph acceptance. No installed behavior is claimed.

## v1.0.2 - 2026-11-08

- TASK-808 publication privacy check found three operator-denylist matches in historical continuation notes. This update removes the private mounted-root spelling here and a provider identifier in the root memory. Existing operational outcomes and remaining work stay intact.
- Delta: v1.0.1 to v1.0.2; privacy-only continuation redaction. No runtime, queue or indexing service changed. The current perps research is tracked in the root workflow logs and its canonical accepted evidence cohort.

## v1.0.1 - 2026-11-06

- TASK-1184: active mounted-path repair. The live hub-daemon rejects files and index-tree roots outside HOME. The configured mounted root is private. Preserve system/vendor and configured directory exclusions.
- Work in isolated mounted-index worktrees for both repositories. The original explorer branch is diverged; the original hub has unrelated dirty research. Do not reset or synchronize those checkouts.
- Validation: 31 focused explorer tests and 50 focused hub tests pass. The live daemon restarted from PID1530 to PID24518. Its /index accepts a README under the private mounted root; /index-tree accepts that repository root and finds89 eligible files with a zero-work batch. /Applications stays rejected. Preserve the live embedding queue and port18000 differences.
- Remaining: commit/push/PR/CI/merge for both repositories. Mounted acceptance is verified; the full818-repository indexing run is not a completion claim. The unchanged standalone idle indexer remains PID1511.
- Delta: 1.0.0 to 1.0.1; prompt 3.


## 2026-09-27 — llms placement: routing block, query-first order, access ledger
- New `scripts/llms_routing.py` (`route` / `answers` / `indexes` / `install` / `reorder`) and `scripts/llms_ledger.py` (`record` / `hook` / `report` / `rank`); tests `tests/test_llms_ledger.py`, `tests/test_llms_routing.py`. Copies live in `~/.global-ai-hub/scripts` (canonical) and here; both added to `scripts/refresh_snapshot.sh`'s whitelist.
- Ledger: `~/.global-ai-hub/llms-access-ledger.jsonl` (`$LLMS_LEDGER`, `off` disables); written by `hub_llms_serve`, `hub_llms_full_read`, `hub_search_keyword` hits, `llmsx concepts serve`, and a Claude Code `PostToolUse` Read hook in `~/.claude/settings.json`. Shell `cat` is not observed.
- Every llms-writing skill (repo `.claude/skills/*` and user-level `llms-txt-tooling/references/*`, braindump, memory-central-llms) ends with a "Placement" step: `install`, `reorder`, and the placement rule.
- Status: active; version unchanged (no canonical version file in hub/).

## 2026-10-02 — MongoDB 686-label batch continuation (v1.6.0)

Version: 1.6.0
Delta: Record the first source-gate failure and continue the remaining MongoDB labels.

- Active Stele task: `TASK-333`; earlier `TASK-316` remains claimed in another worktree. Do not take over or discard its research artifacts.
- Worktree: `/Users/mitch/dev/worktrees/mongodb-frontier-batch-tui`, branch `codex/mongodb-frontier-batch-tui`, based on merged PR 137 commit `e2f007a`.
- Main checkout `/Users/mitch/dev/llms-explorer` is divergent and has unrelated dirty changes. Preserve it. `/Users/mitch/.global-ai-hub` also has unrelated dirty research and code; stage only `concept-tree/tree.json` if updating it.
- The exact source snapshot is recoverable from global-ai-hub commit `2a8fee3fc01befd8fff630aedc2d75565582c441`. It has 703 tree nodes, 120 MongoDB-family nodes, and 696 child-reference rows corresponding to 686 exact unique frontier labels / 685 case-fold unique labels. Its SHA-256 is `3fc510aeb562e43636aa81454e7693ee73dfe4ebddb67c75d43d5d646a81f922`.
- Current tree states differ: current LLMS Explorer tree has 685 exact unique MongoDB frontier labels; current hub tree has 691. Preserve a row-level historical inventory and reconcile each row against the current trees before adding research.
- Existing report `docs/research/mongodb-uncapped-frontier-batch-2026-10-02/README.md` records 20 supported and 5 partial outcomes among the 25 previously scored concepts. Those outcomes have not met the full independent-origin `/dr` gate and are not yet canonical tree nodes.
- Keep indexing, embedding/registry rebuilds, semantic routing, and Ollama paused. Tree and documentation writes are explicitly authorized. Never promote partial evidence as qualified skill coverage.
- Existing research runner is `hub/scripts/frontier_research_batch.py`; its checkpoint is `results.jsonl`. It uses four role briefs per concept and per-concept source checks. The LLMS Explorer Textual app is `llmsx/llmsx/explorer.py` with state helpers in `llmsx/llmsx/explorer_store.py` and screens in `llmsx/llmsx/explorer_screens.py`.
- Added TUI action and resumable queue/checkpoint; focused tests pass. The batch runner resolves parent facts from compiled packs or maintained skill references, batches deduplicated parent URLs through Firecrawl, excludes inherited hosts from the child gate, and uses a unique hashed run folder so case-only labels cannot collide.
- Immutable run queue is `/Users/mitch/.global-ai-hub/research-tests/mongodb-full-frontier-20261002/full-frontier-run/concepts.txt` with SHA-256 `8089d5aa1dcd4bc7dd93f66b4a20ac3383ca4a92589302ce84e1d404ef094367`. The first partial attempt was interrupted to fix Firecrawl CLI filename mapping and parent-reference inheritance; its incomplete row remains in `results.jsonl` and is safely retried.
- Parent facts now exist for 69 of the 71 parents; the unique URL set contains 588 pages. Firecrawl cached 169 page bodies and reported 425 URLs with no recognized output file, including placeholder/parameterized URLs. Raw pages and generated concept packs stay private under the research run directory.
- The same exact 686-label queue ran with one concept at a time. `AKO CRDs` passed the three-new-host gate and compiled successfully. Two intentionally interrupted attempts remain in its result history; the successful row is the authoritative outcome. Row status is mirrored in `docs/research/mongodb-frontier-labels-2026-10-02/row-status.jsonl`.
- Two exact-label pairs share normalized slugs. The runner derives unique slugs deterministically from the pinned queue and passes them into canonical pack and tree registration; the tree-sync spec preserves slug ordering for the site helper. `AKO CRDs` is complete, with source count 9 and compiled pack `ako-crds.llms`.
- `AKO Deletion Protection v2.0` failed the independent-source gate with only two new hosts after excluding inherited parent sources. It remains unresolved and was not registered. The runner is now processing `AKO Dry Run Mode`.
- The runner refreshed parent context from a 419-URL cohort, bringing the cached-page total to 216 of 588 candidate URLs. It records 380 retrieval misses. Future resumes read `failedUrls` from the Firecrawl receipt and skip known failures; newly referenced URLs still enter the batch.
- After the run pauses or completes, reconcile the append-only `results.jsonl`, update the row ledger and report, sync only completed findings to both trees, validate both trees, then commit scoped source/research changes. Do not claim completion until every exact label has a terminal outcome.


## 2026-10-22 — Cloudflare private-library build authentication
- TASK-742: restored Wrangler OAuth exposed the exact Pages failure: pip could not authenticate while cloning ollama-client. The site also needs private llms-txt for validation. The user supplied a fine-grained read-only key for both repositories. It was verified and installed as encrypted LIBS_READ_TOKEN in preview and production. Values remain out of repository files and logs.
- Bootstrap uses host- and repository-restricted Git askpass when that variable is set. Missing Pages credentials fail before installation. Credential-plumbing and CI configuration tests pass; clean bootstrap and live preview validation are in progress.


## 2026-10-22 — Validated research release refresh
- Cloudflare preview c1287f64 successfully deployed the credential repair. Clean bootstrap, dependency checks, validator import and the full local site build pass. Both private library repositories retain their visibility.
- The release snapshot now contains 1,518 reader packs and 89,213 facts from the latest validated work. All 38 cohort 23 claim IDs, evidence IDs and supported verdicts survive in the readers and canonical downloads. The operator privacy gate passes with 27 private denylist rules. Embeddings remain paused.
- Clean builds now recreate canonical research JSON downloads from committed reader data. The same projection function serves research refresh and CI. A regression verifies clean generation and retirement when a pack becomes legacy or is removed.
- Cohort 24 stopped for source review: 27 UNVERIFIED, 14 SUPPORTED and one NOT-IN-SOURCE verdict among 42 selected claims. Its unfinished results are excluded. Cohorts 25-31 remain pending. Production publication awaits final exact-head checks.

- Full release CI found one helper-documentation failure (`git_askpass.py lacks a Usage section`). Added the missing invocation documentation; credential and script-discovery regressions pass. Other release API, privacy, lint, site-build, CodeQL and Cloudflare checks passed. The updated release will be checked again before production.

- Final review fixes (TASK-805): native finish and standalone site sync recover all registered shared projection journals under the global lock. Cross-checkout interrupted writes roll back before new publication, so a later resume cannot erase another run's updates. Legacy journals in all nine local checkouts are complete. Failed or malformed benchmark stages preserve raw attempts and retry independently; successful stages remain cached. Isolated research regressions pass 143 tests plus two subtests. No paid model calls or research-content changes were needed.

- Subsequent final-review fixes (TASK-805): benchmark receipts require exact prompt/model/effort/retrieval fingerprints and bind downstream judges to generation inputs. Explicit name-and-slug merge aliases retire absorbed nodes and preserve canonical reader routes. Artifact enrichment uses full claim identities, retaining equal text with different sources, confidence or verification metadata. All 150 research tests plus four subtests pass. The full site build also passes under upgraded Node.js 26.7.0; cf CLI 1.0.0-beta.19 works.

- Further release review fixes (TASK-805): cancelling the ranked parent now stops and waits for its detached phase and isolated workers, with bounded escalation. Immutable evidence writes flush a complete temporary file before atomic installation, so disk failures remain retryable. Canonical concept IDs freeze collision-free hub slugs before projection and verify the actual hub allocation. Canonical serialization is deterministic. All 154 research tests plus four subtests pass; no paid research or content refresh was repeated.

- Completion edge cases (TASK-805): alias/case variants normalize to canonical owner titles before tree upsert, retaining original requested titles for privacy checks and grouping all contributing documents. Existing routes and curated parent placement remain intact. Cancellation transitions batch reservations to cancelled, preserves pending work and checkpoints, and re-raises the original exit status. All 159 research tests plus four subtests pass.

- Reader/checkpoint review fixes (TASK-805): canonical readers project structured units directly, preserving equal-worded claims with distinct IDs and evidence. Fresh worker attempts archive previous output and must write a new claims file before checkpoint success. Exact checkpoint reuse remains available. All six existing canonical readers rebuild without changes; the isolated research suite passes 162 tests plus four subtests.

## 2026-10-22 — Cloudflare production research release completed

PR 214 merged as 7bb689556a6a8368288f9e42df935b261e3157ec. Cloudflare production deployment fcbf9538-d75b-4095-bdf3-2f095182ea94 succeeded at 13:22:06 UTC. The original blocker was private ollama-client clone authentication in hub/bootstrap.sh. Encrypted LIBS_READ_TOKEN and restricted Git askpass fixed it while both dependencies remain private. Actual llms-explorer.com verification passes current totals (1,518 readers and 89,213 facts), all 93 selected downloads, three reader routes, four llms files and six retired-route 404 responses. No additional Node compatibility tests were run after the user redirected work to Cloudflare logs. Research release and final review tasks TASK-742/TASK-805 are complete. Cohort 24 remains withheld for source review; cohorts 25–31 remain pending.

## 2026-11-13 — Conservative skill synchronization v1.0.0

Delta: add `mongo ingest --preserve-states` for authorized reconciliation. Changed guides and supporting resources still receive immutable releases. Existing inactive state and disabled markers survive ingestion. Preserved inactive/disabled records omit search text. Ordinary source reappearance behavior remains available without the flag. The source suite passes 255 tests, including inactive/disabled updates, old release retention and repeat-ingest idempotency. Private corpus reconciliation continues separately; this code change does not establish corpus storage, evidence qualification or search coverage.

Delivery correction v1.0.1: align the API dependency pin and lock entry with skill-registry 0.1.1. CI caught the stale 0.1.0 pin during the vendored hub bootstrap.

## 2026-11-13 — Owner import family guard v1.0.1

Delta: filter family reservation requests to eligible, existing, nondeleted endpoints. Record missing endpoints and reservation-discovery errors without writing their relationships. The trigger was KeyError("A reserved research concept is unavailable") after source and concept imports had already succeeded. Private continuation reuses the frozen inventory and verifies existing source snapshots; it does not restart research or judges.

## 2026-11-13 — Artifact catalog write ordering v1.0.0

Delta: save the run revision and shared catalog before transferring artifact chunks, within the same MongoDB transaction. Concurrent activity on run-catalog previously invalidated an entire upload near its end. The change keeps one catalog increment and one run version per artifact, and rollback covers early revision/catalog writes when any later artifact write fails. Private synchronization receipts remain outside Git.

## 2026-11-13 — Catalog reservation ordering v1.0.1

Delta: reserve the shared catalog before run/version writes in all run saves. The earlier artifact-transfer reorder leaves two additional network round trips before this contested write. This follow-up shortens that window and retains atomic rollback. Snapshot transactions can still conflict after earlier receipt or lease reads; this is a contention reduction, not a claim that concurrent writes can never fail.


## 2026-11-24 — Research writer enrollment v0.2.1

Delta from v0.2.0: the owner can grant an individual writer by fingerprint through the CLI, the HTTP API or a provisioning-only MCP method. Both research kits ship the same standard-library recipient script. The private bearer stays with the recipient. Enrollment records include the named actor, expiry and revocation. The existing reader and writer capabilities continue to work.

An isolated HTTP service backed by a MongoDB replica set accepted the named writer's research run, recorded its actor and denied the credential on its first request after revocation. The reader, legacy writer and enrolled writer could not grant writers. An independent test exercised the exact expiry boundary. The DNS migration adds SKaaS hostnames to the existing tunnel while retaining the original hosts. Release acceptance covers the installed wheel, the public endpoints and a configuration read-back on each client selected for the change.

## 2026-11-24 — Guarded compiler archive v0.2.2

Delta from v0.2.1. The archive transaction now reserves the shared run catalog immediately after checking the run revision and lease, before reading pinned evidence. A regression test reproduced the old ordering and checks that a rejected evidence precondition rolls back the catalog reservation and artifact writes. The compiler still verifies all source pins and coverage.

On a local MongoDB replica set, a competing catalog update during the precondition caused v0.2.1 to exhaust eight retries. Version 0.2.2 committed the manifest on its first attempt and both catalog increments committed. The package suite passed 558 tests with one skip, the coordination suite passed 57, and Ruff passed.

Live acceptance requires the running package revision, the saved study's trusted concept and family manifest, and a current compiler receipt. The organization role and service authentication are checked separately during that acceptance.

## 2026-12-18 — Research service 0.2.18

Delta from 0.2.17. Operators can select an isolated database and provision the transactional collections without starting search or embeddings. Incomplete database settings fail before a connection opens. Clients need the research MCP service for concept and run leases, publisher status and compilation.

The owner can enable research_finalize_trusted to hand an exact, leased revision to the existing publisher. Ordinary saves keep claim validation pending. An independent review can incur provider costs. Verify completion and revision-bound proof before compiling. The protocol tests exercise denied readers, stale submissions, lease transfer, retry and status. The package suite with the maintained renderer passed 665 tests and the coordination suite passed 57. Operators still need to verify their selected connection and real publication receipts when they authorize a job.

## 2026-12-21 — Research service 0.2.19

Delta from 0.2.18. A large family could time out while reading each source repeatedly. A dedicated assembly run now takes exact manifest IDs from existing runs. It checks source heads and full evidence in batches under the destination lease, then produces only the combined files. Ordinary compilation retains its existing inputs.

Use the saved request and run revision for recovery. Check for progress before replaying an interruption. The test suite covers multiple source runs, stale proof, replaced outputs, interrupted writes and writer authorization. Verify the installed schema, terminal receipt, member hashes and both index counts in the research library after deployment. Keep private run IDs and research outside this repository.

## 2026-12-31 — Research service 0.2.20

Delta from 0.2.19. Successful empty native searches could miss terms in active records. The concept search now checks scoped metadata after an empty result and rereads bounded candidates. Clients can identify fallback results in the metadata channel. The response withholds semantic credit for these matches. No search indexes or source records change.

Check live searches against a known acronym, an unrelated term and a restricted scope after loading the wheel. Keep native index readiness separate from metadata recovery.

## 2026-12-31 — Research service 0.2.21

Delta from 0.2.20. Word overlap could displace a concept ranked first by both native search channels. Joint native leaders now receive the full bounded relevance boost. Exact matches retain priority and clients still see the observed word count.

Check the installed wheel with a paraphrase and a known exact lookup. Regression tests include split rankings, each channel alone, keyword fallback and top-one truncation. No index or evidence updates are needed.

## 2026-12-31 — Research service 0.2.22

Delta from 0.2.21. Word matches could displace a high semantic result on a full question. A steeper reciprocal rank curve now applies when both native channels contribute live candidates and there is no exact lookup. The response reports both rank parameters. No source, index or qualification changes are required.

The standalone tests and the coordination suite passed locally with the maintained renderer. Read-only comparisons on a fixed question set and a separate paraphrase set improved first-place and top-five retrieval. Individual questions can still fall in rank. After activation, compare exact lookups, ordinary questions and fallback behavior on the installed version.
