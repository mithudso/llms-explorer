# Mongo-native execution and continuation

Read this before any mode. Use the tools exposed by the connected research MCP;
discover their actual schemas before calling them. Tool prefixes may vary by
client. Never infer missing tools, open a direct MongoDB connection, or require a
client file path. A missing write capability leaves a readable plan and an exact
blocker; it does not authorize a fallback to local durable files.

## Inspect, scope, then begin

For a lookup, status request, preview or `--dry-run`, use read tools only. Do not
create a run, lease, concept, source, queue item or artifact. Plan from current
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
complete stale sweep when required. Follow every `next_after` cursor until it is
empty. Frontier re-expansion and pre-dispatch checks recheck only affected
candidates. An unavailable channel is a recorded dedup gap, not evidence of
novelty.

## Worker access

Only a designated source scout can discover, download and ingest external sources.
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
| Trusted independent semantic verification | `gpt-6.1-sol` | `medium` |

Scout results remain leads. Use Luna only when an additional scout would help
fill a material source gap. Keep the trusted gate on the server; client model
selection cannot set its judge or qualify a claim. Preserve explicit overrides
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

Use the exact same owner on acquire, renew, checkpoint and release. Renew before
expiry. Run mutations require `expected_revision`, the live `lease_token`, owner
and an idempotent `request_id`. A successful mutation returns the new `run`
document; advance to its revision before the next mutation. Reuse a request ID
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
  labels remain unverified; they do not replace trusted gate receipts.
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
  trusted compile/finalize receipts alone establish accepted provenance. Never
  substitute a local path receipt.

Use stable keys such as `candidate:<concept-id>`, `attempt:<concept-id>:<pass>`
and `coverage:<question-id>`. Record requested and actual model/effort, prompt,
input/output hashes, start/end time, tokens, provider attempt ID and cost when
reported. Unknown cost remains unknown. Reuse successful paid work only when
the exact brief, model/effort, source snapshots and input/output bindings match.
No provider credentials, bearer tokens or private lease tokens enter artifacts.

## Sources, claims and trusted completion

Before a scout fetches an exact URL, it calls `research_source_lookup`; read reusable pinned
bodies with `research_source_get(source_id, snapshot_sha256, offset, max_chars)`.
Page to acquire the needed complete text. Reuse a recent applicable readable
snapshot; scouts reacquire volatile or incomplete evidence. Scouts put each retained fresh body
through `research_source_put`, record its immutable snapshot hash, then link it to
each relevant concept. A shared scrape earns credit only where its passage is
relevant. Scout and peer seeds remain leads with original qualification.

Store atomic claims with `research_claim_mutate` (`action` `add`, `update`,
`replace` or `remove`, with a `lineage_id` for any existing claim) and preserve
immutable identity and lineage. Link a stored source to a concept with
`research_source_link` (`source_ref` holds `source_id`, `snapshot_sha256` and an
optional `rationale`). Follow [evidence.md](evidence.md). Submit each completed
draft with `research_finalize(concept_id, expected_revision, lease_token, owner,
request_id)`; read `research_publication_status(job_id)` to the actual terminal
result. The trusted server runs the maintained evidence/gate/projection path and
archives private attempt inputs/outputs to Mongo. It may materialize derived
server scratch for legacy adapters. The client neither supplies a local run
directory nor declares its own `SUPPORTED`, `COMPLETED` or index qualification
authoritative.

After successful qualification, `research_compile(run_id, concept_ids,
expected_revision, lease_token, owner, rollup=True, request_id)` produces the
exact qualified current claim projections and Mongo artifact receipts. Send
batches of at most 100 concept IDs while processing the whole selected family;
record explicit partial membership across batches. This batch bound is not a
family cap. Compilation
withholds unqualified concepts and reports blocked members. Inspect receipt
details and artifact hashes; a queued job or saved skill alone is not completion.
Compilation, publication, keyword coverage and semantic coverage are separate
outcomes. No ordinary concept search establishes index coverage of generated
artifacts. Preserve historical vectors and any standing embedding/service pause;
report semantic coverage deferred when it cannot run within authorization.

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

## Stops and reporting

At each phase boundary check explicit time, count and round/pass budgets. Stop
new dispatch on expiry; finish persistence for all in-flight returns and preserve
the exact next action before releasing owned leases. A user STOP or hold takes
precedence. Retry recognized transient transport failures at most twice within
the original deadline. Keep all failed and successful attempts.

Report the run ID, actual phase/state, scope and budgets, researched/qualified/
withheld counts, every remaining/excluded category, stop reason, exact artifact
IDs and separate gate/compile/index outcomes. Link to service-provided artifact
URLs when available. Missing required stages mean partial or blocked completion.
Do not report a bounded queue, productive budget stop, or proposed frontier as
universal saturation.
