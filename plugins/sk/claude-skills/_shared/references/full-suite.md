# Full suite: completed family research

Read [mongo-protocol.md](mongo-protocol.md), [evidence.md](evidence.md) and
[cfe.md](cfe.md); CFE delegates research through [dr.md](dr.md). This orchestrator
owns stage sequencing and receipts. It does not replace those research methods.
Use the same current client research defaults and preserved saved overrides.

Accept the CFE budgets/threshold, `--resume`, `--continue-queue`,
`--expand-frontier`, `--depth` and `--no-scout`. There is no implicit concept cap.
Full-suite scope authorizes its selected family research; it does not unpause
held runs, embedding services or historical vector rebuilds. A dry run is a
read-only plan. Present it from existing evidence and stop before dispatch,
scouting, leases, writes, paid research, judgments or index calls.

## Stages

1. **Plan once.** Run stored-source preflight first. Frame and score through CFE,
   then freeze the complete candidate ledger, questions, queue and stage plan in one owned run. Preserve every
   existing/low/unscored/held/failed row. Reuse this plan for subsequent stages;
   do not rerun discovery simply to move from plan to execution.
2. **Use stored primary sources.** Read applicable hash-bound snapshots and
   relevant ingested publisher catalogs. Queue only unresolved evidence gaps through the
   [nonblocking scout handoff](mongo-protocol.md#nonblocking-scout-handoff).
   Continue with ready concepts immediately. With `--no-scout`, leave gaps
   explicit and continue from stored evidence alone.
3. **Research the complete selected family.** Execute CFE's bounded fan-out,
   source-sharing cohorts, scoped alias rechecks, re-expansion and stop gates.
   Save completed concepts directly with `research_finalize`. Preserve the
   cohort census, claims, gaps, scores, stop verdict and recorded revisions.
4. **Finish the run.** Reconcile the queue and report saved concepts and
   separately deferred validation. Save requested skills and reports as Mongo
   artifacts with their evidence pins. Release owned leases after the final
   checkpoint. Local exports, host installation, pack compilation, rollups and
   new indexing each require explicit scope. An unrequested stage creates
   no outstanding work.

## Compiler recovery for a commissioned export

Use this section only for an explicitly requested compile or export. The
historical compiler requires verified canonical artifacts. A recorded concept
alone supports library retrieval but cannot supply a missing compiler proof.

Before dispatch, checkpoint the run ID, owner, `request_id`, expected run
revision, `rollup` flag, exact concept IDs, revisions and canonical proof hashes,
and an observation and retry bound within the remaining suite budget. Keep the
lease token private.

- **Read before retrying.** HTTP 524 or a transport disconnect can leave the
  compiler writing. Read `research_run_get` and fetch known manifest IDs with
  `research_artifact_get`. Use `research_artifact_list` to resolve current heads
  once the run is stable. Verify trusted archive provenance, the run and current
  head identities, exact concept revisions and canonical proof hashes, and each
  referenced output's ID and body hash. For a rollup, check the exact intended
  membership. Reuse verified packs and record any missing terminal compiler
  receipt separately. A terminal receipt requires its own server readback.
- **Wait for progress, then reconcile.** While matching artifacts or run
  revisions advance, observe within the saved bound and renew the owned lease as
  needed. Wait for writes to settle before starting another compile. Once
  progress stops, replay the identical request at most once within the bound to
  recover its receipt or unfinished writes. Use the original caller, request ID,
  inputs and lease fence. Read the run and manifests again after the replay.
  Apply this recovery only to compilation. If the lease changed or the cursor
  conflicts, reconcile before making another mutation.
- **Fence a confirmed stall.** If the bounded check still shows no progress and
  qualified packs are missing, checkpoint the attempt and exact observed
  boundary at the latest revision under the parent run lease. Read back the
  new revision before dispatching another compile. If the fence cannot be
  verified or the budget has expired, save the unresolved phase for resume.
- **Continue only the missing packs.** Create a linked compile-only run with a
  separate run lease, the parent run ID and the still-current missing concept
  pins. Use a stable creation request ID for that scope and save the linked run
  ID on the parent checkpoint. Reuse existing trusted research and preserve
  accepted output IDs, holds and pauses. Save the linked manifests
  and hashes in the parent ledger so resume can reuse them. Audit and, when
  authorized, index each artifact under its owning run. Report a same-run native
  family rollup as pending or partial until the compiler verifies exact unified
  membership. The linked packs count toward topic coverage.

## Completion

Report the full suite complete only when the requested scope is covered and
every requested stage has a verified receipt. Separate the research verdict
from any qualification, compilation, rollup, graph, audit or index receipt.
A deferred required stage leaves the suite partial even when research is accepted.
Call graph registration verified only from the actual relation/compile receipt.
Report host skill installation separately from a Mongo skill artifact.

On stage failure, checkpoint its exact inputs and unfinished action, preserving
accepted artifacts and all paid attempts. Resume compile, rollup, audit or index
coverage directly; do not rerun paid research because a downstream stage failed.
After a budget, dissent or partial stop, preserve the queue and original
verdict. Compile only explicitly commissioned, eligible concepts within the
remaining budget. Remote deployment needs its own authorization.
