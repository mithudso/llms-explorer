# Mongo-native execution and continuation

Read this before any mode. Use the tools exposed by the connected research MCP;
discover their actual schemas before calling them. Tool prefixes may vary by
client. Never infer missing tools, open a direct MongoDB connection, or require a
client file path. A missing write capability leaves a readable plan and an exact
blocker; it does not authorize a fallback to local durable files.

## Inspect, scope, then begin

For a lookup, status request, preview or `--dry-run` (`--dryRun`), use read tools
only. Skip scout requests and dispatch. Do not create a run, lease, concept,
source, queue item or artifact. Plan from current
inventory and available evidence, and label unverified discovery leads. A dry run
does not call paid research or semantic judges and is not a resumable checkpoint.

For authorized research, the first research operation for each new or resumed
question is the installed read-only script:

```sh
python3 <installed-skill-or-plugin>/scripts/library_client.py research source-preflight "exact topic or question"
```

Use `--topic-id` for a known family and repeat `--url` for known document URLs.
The script runs separate keyword and semantic lookups and resolves matching
concepts and known URLs to stored snapshot pins. It reads the connection from
`RESEARCH_MCP_TOKEN` and optional `RESEARCH_MCP_URL`, or use the global
`--codex-home DIR` option before `research` for an approved local connection.
Read matching primary passages through hash-bound `research_source_get`.
The shortlist is discovery only and cannot satisfy the later full dedup or source
coverage checks. An inconclusive channel or empty bounded result is not proof of
absence. If the script cannot run, make the two native library searches first
and read their linked source pins. Return an explicit library access gap when
neither entry point works.

Then use `research_status`, `research_run_list`,
`research_queue_list`, `research_frontier` and `research_incomplete` as appropriate
to find exact prior work, ownership, holds and continuation. Inspect candidate
runs with `research_run_get` before creating another. An explicit `--resume
RUN_ID` selects that run; the same topic alone does not authorize restarting an
abandoned or paused run. Honor user-owned STOP and hold metadata. A new skill
installation never resumes unrelated runs or clears a hold.

Find duplicates through the full concept inventory, broad semantic and keyword
searches, narrow semantic and keyword searches within the exact topic/family, and
peer/family relations. Run all four explicit search combinations; a hybrid
shortlist alone is insufficient. Use `research_concept_list`, `research_search`
(`mode` `semantic` or `keyword`, `breadth` `broad` or `narrow`, and `topic_id` or
`scope_ids` for the narrow scope), `research_related`, and `research_peer_seeds`.
Search exact names and 2–3 distinctive multiword aliases or expanded abbreviations
before declaring a gap. A short-token substring is not a match. Inspect strong
matches with `research_concept_get`; retain exact concept IDs, revisions, parent
IDs and aliases. Page the complete inventory once at run start, including a
complete stale sweep when required. Keep the same filters and scope for each
listing. Pass the opaque continuation back as `after`.

| Tools | Continuation | Stop |
| --- | --- | --- |
| `research_concept_list`, `research_history`, `research_queue_list` | `next_cursor` | `has_more: false` |
| `research_related`, `research_frontier`, `research_incomplete` | `next_cursor` | `has_more: false` |
| `research_run_list`, `research_run_ledger`, `research_artifact_list` | `next_after` | empty cursor |

Consume each page once, including the final page. A short or empty result
array can still have a continuation. If a required cursor is missing or
repeats, report the incomplete census and stop that selection. On a stale
cursor restart that listing and deduplicate by stable IDs. Never infer a
gap from incomplete results. Recheck affected candidates before dispatch.

## Worker access

Only a designated source scout acquires external material during research.
The separately invoked [claim-validation agent](claim-validation.md) can use the web
during its later audit.
The coordinator uses the preflight pins before considering a scout. A restricted
worker receives applicable ingested passages after preflight and issues no
lookups itself. Only an unresolved material evidence gap can start a scout
handoff.
For analysis (including the first probe), merge, repair, discovery from stored
material, and writing, dispatch a worker with only ingested evidence. Run
`python3 <installed SK plugin or router>/scripts/evidence_worker.py --client codex --model MODEL --effort EFFORT`
with a JSON object on stdin containing `task` and `sources`. Each source identifies
an ingested `source_id`, `snapshot_sha256`, and half-open Unicode `start` and `end`.
Select `--client claude` for a Claude worker. Use the same model and effort policy
as for any other dispatch. The launcher reads exact spans from the library and
passes them to the child with external tools disabled. It reads the research
connection from `RESEARCH_MCP_TOKEN` and optional `RESEARCH_MCP_URL`, or from
`--codex-home DIR`. Pass only source pins and task instructions, never credentials.
A host-native worker is equivalent only when its actual tools exclude web,
shell/network access, browsers, web-capable MCP servers and delegation. Never
perform downstream research in an unrestricted coordinator or fall back to a
general agent. Record unavailable restricted dispatch and missing evidence in the
run ledger. With `--no-scout`, continue from the ingested corpus alone.
Skip the handoff below, including queueing a request. Apply the same restriction
to every delegate and report any remaining evidence gaps.

## Nonblocking scout handoff

1. Record the exact unanswered question or scope in a stable `research_run_item_put`
   coverage row, keyed `source-request:<concept-id>:<question-key>`, under the run
   lease. Include the concept revision, needed passage/version/origin, evaluated
   pins, preflight and catalog outcome, and `status: requested`. On resume,
   reread existing rows by that key and reuse the request. A detected library
   outage remains an access blocker until stored-source discovery can run.
2. Dispatch a designated scout in a separate background task when available.
   Supply the run ID and request key. Save the task/worker identifier and
   `status: dispatched` only after the launch is acknowledged. If the client
   cannot dispatch asynchronously, leave the durable request available for a
   scout to claim later. Use the ledger key as the dispatch idempotency key
   when the scheduler supports it. After an ambiguous launch, reconcile the
   existing task before initiating another one.
3. Save the researcher's partial work and next action as `awaiting_sources`.
   Release the affected concept lease and continue with the next ready concept.
   If none is ready, end the researcher turn with the saved continuation. Never
   wait on the scout, poll its task, or block other work while it sources.
   Check source-request rows at the next normal dispatch cycle and prioritize
   ready rows alongside other eligible work.
4. The scout rechecks stored snapshots before web retrieval, downloads needed
   complete originals once, ingests each retained body, and verifies its full
   hash-bound readback. It returns source IDs, URLs, and hashes to the coordinator.
   Record `status: ready` with pins or `status: insufficient` with the remaining
   gap on the same row. Only a current run-lease owner updates the ledger. A
   scout without that lease sends the result back to the coordinator or a later
   run-lease owner. A later researcher reruns preflight using returned URLs,
   reads those exact pins, rechecks ownership and the current concept revision,
   then resumes from the checkpoint. Preserve accepted work and attempts.

## Models by stage

For new dispatches use these defaults when the harness can select the exact
model and reasoning effort. Apply the model settings to the worker, not just
to this guide's frontmatter.

| Stage | Model ID | Reasoning effort |
| --- | --- | --- |
| Gap-only source scouting | `gpt-6.1-terra` | `medium` |
| Optional independent second scout | `gpt-6-luna` | `low` |
| Analysis and any adaptive probe that can produce final claims | `gpt-6.2-astra` | `high` |
| Quote binding and evidence repair | `gpt-6.1-terra` | `low` |

Scout results remain leads. Use Luna only when an additional scout would help
fill a material source gap. Keep deferred claim validation independent of research dispatch. Preserve explicit overrides
for client dispatches and reuse accepted work on resume. Record the actual
model and effort in the attempt, and report any fallback if the harness lacks
stage-level selection.

## Durable run and fenced writes

`research_run_create(mode, subject, prompt, owner, options, scope, request_id)`
creates one Mongo-backed run. Modes include `dr`, `cfe`, `rabbithole`,
`full-suite`, `queue` and `frontier`. Preserve the complete commissioned question
in `prompt`, the explicit in/out scope, dependency order, options and model
selection before paid work. Use the returned `run._id` and revision; never
construct an ID from a topic or prefix. Retain any
returned lease token privately. Otherwise acquire a run lease through
`research_run_lease(run_id, action="acquire", owner, ...)`.

Keep the same owner throughout. The private response field is `lease_token`.
For `research_run_lease` actions `renew` and `release`, pass that value as
`token`, with the current `expected_revision`. Renew before expiry. For
`research_run_checkpoint`, `research_run_item_put` and `research_artifact_put`,
pass it as `lease_token` with `expected_revision`, owner and an idempotent
`request_id`. Advance to the returned `run.revision` before the next write.
Reuse a request ID
only to retry the identical request after an uncertain transport outcome. A
revision conflict or expired lease stops writes: reread, reconcile current work,
and reacquire only when no other owner or hold prevents it. Never steal a lease,
blindly replay stale mutations, or print tokens in a report or artifact.

Run and concept leases are separate. Before editing a concept, acquire its lease
with `research_lease_acquire(concept_ids, owner, run_id, ...)` and use that
concept's current revision and returned private token for concept, claim, source
link, queue and finalization changes (`research_concept_update`,
`research_claim_mutate`, `research_source_link`, `research_queue_put`,
`research_finalize`). Keep each concept lease alive with `research_lease_renew` (a
`tokens` map and the same owner; the default `ttl_seconds` is 900) and return it
with `research_lease_release` when that concept's work ends or the run stops.
`research_lease_list` shows holders and fences without tokens. Reciprocal family
edits use `research_relation_mutate` with every affected endpoint's lease and
revision. Source snapshot writes use `research_source_put` with the current source
revision when updating an existing URL. Draft persistence does not qualify facts.

Checkpoint before dispatch and after each bounded return:

- `research_run_checkpoint(run_id, patch, ...)` accepts only `prompt`, `scope`,
  `options`, `checkpoint` and `state` at the patch root. Put phase, counters,
  next action, cursors and continuation inside the `checkpoint` object. States
  are `planned`, `running`, `paused`, `blocked`, `finished` and `failed`.
  `finished` records orchestration state and remains unverified. It does not
  establish qualification or indexing. Save threshold in `options.threshold`
  (or `options.cvs_threshold`); never encode client paths or shell commands in
  options.
- `research_run_item_put(run_id, key, kind, data, ...)` stores stable keyed
  ledger entries. Allowed kinds are `coverage`, `pass`, `round`, `attempt`,
  `question`, `deliverable` and `selection`. Use coverage for census/source
  applicability rows, selection for candidate scores/dispatch decisions,
  question for competency/commissioned questions, attempt for briefs and
  worker/provider receipts, pass/round for measured loops, and deliverable for
  artifact/audit receipts. A stable key cannot change kind. Each `data` value
  is an object. Keep prior attempts and supersession references. Client ledger
  labels remain observations; they do not change saved claims or historical proof.
- `research_run_ledger(run_id, kind, after, limit)` pages those items;
  `research_artifact_list` pages generated artifacts. Their cursors bind to the
  run revision. New run/item/artifact listings have a maximum page size of 100.
  Drain a snapshot before mutating; if a cursor is stale, restart
  that listing and deduplicate by stable item/artifact IDs.
- `research_artifact_put(run_id, name, kind, text, metadata, ...)` stores exact
  UTF-8 text and provenance. Names have no slash/backslash and are at most 200
  characters; kinds are lowercase identifiers with hyphens/underscores. Read
  through `research_artifact_get` in windows of at most 16,000 characters until
  `done`; follow `next_offset` without rewriting text. Artifacts accept at most
  8 MiB of UTF-8 text and 32 KiB of metadata. Split large authored artifacts into
  explicitly ordered parts and retain a manifest. Store briefs,
  raw worker responses, attempt inputs/outputs, canonical JSON, skill text and
  reports in Mongo before marking their phase done. Record byte hashes, schema
  versions and input artifact references. Use returned artifact IDs. Client
  artifact kinds, hashes and manifests remain unverified draft provenance;
  Historical trusted compile receipts establish canonical artifact provenance. Never
  substitute a local path receipt.

Use stable keys such as `candidate:<concept-id>`, `attempt:<concept-id>:<pass>`,
`coverage:<question-id>` and `falsification:<concept-id>`. Record requested and
actual model/effort, prompt, input/output hashes, start/end time, tokens,
provider attempt ID, and cost with its `cost_basis` (see
[Dollar budget](#dollar-budget)). Unknown cost remains unknown. Reuse successful paid work only when
the exact brief, model/effort, source snapshots and input/output bindings match.
No provider credentials, bearer tokens or private lease tokens enter artifacts.

## Save research

Read applicable stored passages and preserve provenance in structured claims.
Check known URLs before dispatching a scout. Use source IDs, immutable hashes
and exact spans when available. Keep unresolved scope and evidence gaps visible.
Existing sourced claims can be reused as stored. Creating or editing a claim
still checks any exact span supplied with that edit.

Call `research_finalize(concept_id, expected_revision, lease_token, owner,
request_id)` to save an authored concept and complete any existing queue row
in one transaction. Read back the same ID and saved revision with
`research_concept_get`. Check `state: complete` and `completion.status: recorded`
for new research. Preserve an existing `verified` receipt on an idempotent
return. If a queue row existed, page `research_queue_list` and match the exact
`concept_id`, `status: completed` and `concept_revision` to the saved revision.
Record a mismatch for reconciliation. Never create a missing row for this check.

`claim_validation: pending` allows separate review. Save any commissioned
deliverable as a Mongo artifact. A local export, host installation or new
index requires explicit scope. Release the concept lease and take the next
ready concept. Skip the old reviewer, pack construction and publication-job
polling during finalization. Legacy
`research_publication_status` is for reading old jobs.

Keep [claim validation](claim-validation.md) a separate activity. A later agent
may check saved claims without reopening the research queue. Preserve all
existing holds, STOP markers, canonical artifacts and index vectors.

## Queue continuation

`--continue-queue` means process the existing eligible queue, not rediscover a
fresh family. Resolve the exact topic/run. `research_queue_list` supports only
`status` and `stop` filters, not topic filters: page the complete queue through its
final cursor, then join exact concept IDs against the fully paged selected topic
and family inventory. Save the topic ID, resolved membership IDs, queue census
revision and join exclusions. Never use name matching to widen membership.
Freeze all selected row IDs, revisions,
labels, aliases, decisions, scores, ownership, holds and ordering in this run's
ledger before dispatch. Preserve low, unscored, skipped, failed and held rows in
the census; exclude held/STOP/other-owned rows from dispatch. Pending work and
excluded work must reconcile to the complete census. A new topic filter must not
silently widen the queue. New arrivals after the census belong to a later census.

Select under this run's threshold, hard gates and explicit budgets. Preserve the
stored global/default decision and server `eligible` flag. Do not discard a row
solely because global `eligible=false`: recompute the run-local CVS/hard gates.
A lower threshold may make a row eligible for
this run without overwriting its original decision or score. Unscored rows need
scoring or an explicit review reason; do not hide them behind a score floor.
Recheck aliases, qualification and ownership immediately before dispatch. Retain
rows already covered by another return as accounted skips. Group source-sharing
cohorts of at most eight concepts; use CFE's bounded fan-out. Queue updates use
`research_queue_put` under concept fencing and cannot clear protected holds. Its
`action` is `enqueue`, `pause`, `hold`, `resume`, `cancel`, `remove` or `stop`;
its `metadata` accepts only `priority`, `reason`, `provenance`, `continuation`,
`scope` and `requested_by`.

On `--resume RUN_ID`, reload the saved census, selection, counters, remaining
budgets, prompts, source/attempt receipts and unfinished phase. Retry only that
phase. Compilation or projection retries reuse accepted research and paid gate
attempts. A saved `optimizing` phase resumes changed-skill work; a saved budget
stop does not silently restore skipped optional work. State a new wall-clock
budget explicitly instead of counting time spent between sessions as research.

## Frontier expansion

A successful research run checkpoints `state="finished"` with
`checkpoint.saved_research`, an array of exact `{"concept_id": ..., "revision": ...}`
pins returned by `research_finalize` under concept leases bound to that run ID.
Preserve the rest of the checkpoint in that write. The server creates one
independent `frontier-expansion` run in the same transaction and returns
`frontier_run_id`. Empty/no-op, failed and still-in-progress research does not
trigger expansion. This is separate from claim validation.

The installed worker claims the durable planned child on its own. A client
without a worker can hand the ID to the frontier-expansion agent asynchronously.
In either case, the child run lease prevents concurrent expansion. The parent
researcher reports the handoff and continues with other work. For a resumed or
unclaimed handoff, read the active child instead of making another one. See
[frontier-expansion.md](frontier-expansion.md).

`--expand-frontier` maps and scores new candidates from the exact selected family
and current evidence. It is planning by default: it can save authorized unverified
candidate, relationship and queue records in Mongo (`research_concept_create`,
`research_relation_mutate`, `research_queue_put`), but calls no paid research.
Combine with `--dry-run` for zero writes. Apply the full CFE taxonomy, dedup and
CVS rubric. Keep each proposal's source, parent ID, original label, aliases,
rationale and unverified status. Do not label proposed concepts researched.
`--research` (or already authorized full-suite research) dispatches selected
viable candidates through the same fenced `/dr` protocol. Planning output alone
cannot establish frontier saturation.

## Dollar budget

`--budget-usd N` is an optional hard cap on what one run spends on paid
attempts. There is no implicit dollar cap. Save it as `options.budget_usd`
before paid work and preserve it on resume. The client that dispatches the
attempts enforces the cap from the run ledger. The server stores the option
and the attempt rows; it does not meter spend.

Give each attempt row a `cost` and a `cost_basis`:

| `cost_basis` | Source of the amount |
| --- | --- |
| `reported` | The cost that the provider or harness returned for this attempt |
| `estimated` | Reported tokens multiplied by a per-model rate saved as `options.usd_rates` before paid work. The user or the harness supplies the rates; never take one from memory |
| `unknown` | Neither is available. Record no amount, and never count it as zero |

Before each paid dispatch, page this run's `attempt` rows and add every
recorded cost, failed attempts included. Dispatch only when that spend, plus a
reservation for each attempt in flight, leaves room for the next attempt.
Reserve the largest cost this run has recorded for the same stage. A stage
with no recorded cost yet runs one attempt alone, so its first cost is known
before any fan-out. A nested run or background delegate, a scout included,
receives an explicit share of the remaining budget: state the share in its
brief, save it as the nested run's own `budget_usd`, and hold it as a
reservation until the recorded cost replaces it. A delegate that never reports
its cost keeps its share reserved.

When the next attempt does not fit, stop new paid dispatch, finish persistence
for in-flight returns and exit `BUDGET_EXHAUSTED` with the spend and the cap. An
attempt already in flight can pass the cap by at most its own cost; report any
overshoot. Under a cap, an attempt that returns with `unknown` cost leaves the
cap unverifiable: stop new paid dispatch and exit `BUDGET_EXHAUSTED` with the
reason `cost unmeasured`. If a planned stage has neither a reported cost nor a
saved rate for its model, say so and ask for rates or another budget before
creating the run.

Reused accepted work adds no new cost. On resume, recorded spend still counts;
continuing after a dollar stop needs an explicitly raised cap. Claim-validation
and frontier-expansion runs are separate runs with their own options: this cap
does not cover them. Without a cap, still record `cost` and `cost_basis` per
attempt, and report the total with the count of unknown-cost attempts.

## Stops and reporting

At each phase boundary check explicit time, count, round/pass and dollar budgets. Stop
new dispatch on expiry; finish persistence for all in-flight returns and preserve
the exact next action before releasing owned leases. A user STOP or hold takes
precedence. Retry recognized transient transport failures at most twice within
the original deadline. Keep all failed and successful attempts.

Report the run ID, actual phase/state, scope and budgets, spend by cost basis,
researched/qualified/withheld counts, every remaining/excluded category, stop reason, exact artifact
IDs and separate gate/compile/index outcomes. Link to service-provided artifact
URLs when available. Missing required stages mean partial or blocked completion.
Do not report a bounded queue, productive budget stop, or proposed frontier as
universal saturation.
