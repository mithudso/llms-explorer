# Research-library MCP client guide

The server exposes bounded research operations over stateless Streamable HTTP
at `/mcp`, or local stdio. The canonical public route is
`https://research-mcp.skaas.io/mcp`. Existing clients can continue using
`https://research-mcp.llms-explorer.com/mcp`. The authenticated writer-management
API is served under `/v1/writers` on the canonical hostname. See [README.md](README.md) for the
server runtime, database, indexes and trusted publication configuration.

## Connect with the least capability needed

Configure an MCP client for **Streamable HTTP**, the endpoint above, and an
`Authorization: Bearer <token>` header. For clients that use a JSON server map,
the equivalent configuration is:

```json
{
  "mcpServers": {
    "research-library": {
      "url": "https://research-mcp.skaas.io/mcp",
      "headers": {"Authorization": "Bearer <reader-or-writer-token>"}
    }
  }
}
```

This is a configuration shape, not a universal client schema. Store tokens in
the client's secret mechanism or owner-only configuration; do not put them in a
repository, prompt, report or URL. A remote client receives only its research
token. It does not need `MONGODB_URI2`, the server environment file or copied
library documents.

| Capability | How granted | Operations |
| --- | --- | --- |
| Reader | `RESEARCH_LIBRARY_READ_TOKEN` on HTTP, or default stdio role | Search and read all managed concepts, history, source snapshots, queue/leases and publication status |
| Writer | Named writer bearer, shared `RESEARCH_LIBRARY_WRITE_TOKEN`, or explicit stdio `--role write` | Reader operations plus draft/claim/source/family CRUD, leases, queue changes and finalize submission |
| Writer provisioner | Distinct `RESEARCH_LIBRARY_PROVISION_TOKEN` on HTTP | Grant and revoke named writer credentials |
| Local administrator | Owner-local CLI `--role admin` (the CLI default) | Writer operations plus provisioning, import, trusted completion, legacy coordination and audited queue recovery |

All tool names are discoverable even for a reader; invoking a writer tool with a
reader token is denied before backend dispatch. Existing skill-distribution
tokens do not authorize these endpoints. The bearer roles apply to the whole
managed corpus. Named writer operations are attributed to `mcp-writer:<name>`.
There are no per-concept ACLs or tenant partitions. Source snapshots may contain private text.

For stdio, use an installed permanent Python executable and an explicitly
selected local environment:

```json
{
  "mcpServers": {
    "research-library-local": {
      "command": "/absolute/private/runtime/.venv/bin/python",
      "args": ["-m", "research_library_service.mcp_server", "--env-file",
        "/absolute/private/server.env", "--transport", "stdio", "--role", "read"]
    }
  }
}
```

Stdio relies on local process/OS access, not bearer authentication. Selecting a
writer role deliberately grants the child process writer authority. The
`research-library serve` wrapper calls this option `--stdio-role`; the direct
`research-library-mcp` entry point calls it `--role`.

## Enroll a named writer

1. On the recipient device, run `research-library writer-prepare --token-file
   /private/directory/research-writer.token` in a trusted directory. The portable
   equivalent is `python3 writer_request.py --token-file /private/directory/research-writer.token`.
   Both create a new owner-only file and print JSON containing only its
   `credential_id` (SHA-256 fingerprint). Send the fingerprint and chosen writer
   name to the operator through a channel that authenticates the requester's identity.
2. On the service host, enable named writers and restart the HTTP service as
   described in the operator README. Register the fingerprint with
   `research-library writer-grant NAME CREDENTIAL_ID --valid-days 7`. Names start
   with a lowercase ASCII letter and allow up to 64 lowercase letters, digits,
   underscores or hyphens. Use one persistent name per writer. Validity is
   1–90 days, with a seven-day default.
3. Configure the recipient's private MCP connection to send the file contents
   (without the trailing newline) as its Authorization bearer. The writer can
   now use the existing research write and finalize tools. The research service
   authenticates this credential independently of a Codex account.
4. Revoke with `research-library writer-revoke CREDENTIAL_ID`. To renew,
   generate a fresh secret. If the current grant is still active, revoke its
   public fingerprint from the enrollment receipt first. Once the current grant
   expires, the operator can enroll a new fingerprint under the same name
   immediately. The server retains retired fingerprints, so a delayed grant
   cannot reactivate one. Repeating an active grant with identical parameters
   preserves its original expiry.

Operators using the dedicated provisioning bearer have two remote interfaces:

| Action | HTTPS API | MCP tool |
| --- | --- | --- |
| Grant | `POST /v1/writers` with JSON `{"name":"lab","credential_id":"<fingerprint>","valid_days":7}` | `research_writer_grant` with the same fields |
| Revoke | `DELETE /v1/writers/<fingerprint>` | `research_writer_revoke` with `credential_id` |

The response contains `name`, `credential_id`, `expires_at` (Unix seconds) and
`revoked`. The recipient keeps the bearer locally throughout enrollment.
The API returns 201 for enrollment, 200 for revocation, 401 for unrecognized,
revoked or expired bearers, 403 for insufficient privileges, and 409 for
conflicting enrollments. Enrolls and revocations take effect on subsequent
requests, including requests on an existing MCP connection.

## Find work before creating it

1. Run `research_search` broadly in `semantic` and `keyword` modes, then repeat
   within the relevant topic using `breadth="narrow"` and its exact `topic_id`.
   `hybrid` combines exact identity/alias matches, Atlas text search and Voyage
   semantic candidates. The CLI's `lexical` alias means keyword mode.
2. Read candidate concepts with `research_concept_get`. Search includes active
   drafts/frontier entries; a match does not mean accepted research. Keep every
   result's qualification and channel diagnostics.
3. Enumerate the family with `research_related`, then inspect
   `research_frontier`, `research_incomplete` and `research_queue_list`. Search
   returns a ranked shortlist, not an exhaustive inventory.
4. Resolve source URLs with `research_source_lookup` before acquiring or
   refreshing them. It returns the exact normalized source identity, existing
   metadata/revision, and snapshot availability without a body or mutation.
   Read an existing pinned body with `research_source_get` rather than creating
   a second source or guessing its ID.
5. Get `research_peer_seeds` for the chosen concept. Reuse the supplied wording,
   terms, aliases, open questions, exact peer revisions and pinned source leads.
   Read the source snapshots and corroborate them through external research.
   Seeds do not confer evidence support or independent-origin credit.

Example search arguments:

```json
{"query":"snapshot isolation","mode":"semantic","breadth":"broad","top":10}
```

```json
{"query":"snapshot isolation","mode":"keyword","breadth":"narrow","topic_id":"c:mongodb","top":10}
```

`topic_id` alone does not restrict a **broad** search. A narrow search requires
either a topic whose descendants define the scope or explicit `scope_ids`.
Explicit scope IDs restrict either breadth. The service bounds explicit scope
lists to 100 concepts and internal descendant expansion to 10,000 concepts.

Scoped discovery includes qualified canonical placement candidates when a hold
prevented physical reconciliation. `related` labels these `pending-parent`,
`pending-child`, or `pending-sibling`; summaries expose
`family_reconciliation_pending` and `pending_parent_id`. Actual `parent_id`
remains the physical working relationship. The incomplete view adds
`canonical-family-pending`. These are navigation leads with no factual-support
credit. A normal explicit parent/child edit overrides inherited placement; use
the existing leased relation tool rather than editing internal flags.

A full question can paraphrase a topic without sharing many of its words.
When both native indexes contribute live candidates and no exact match
exists, these questions use reciprocal rank fusion with `k=1` and semantic
weight 1.5. This gives early ranks more influence. The query needs at least
four distinct tokens and either a final question mark (including full-width
and Arabic forms) or an opening how, what, why, when, where, which or who.

Other searches retain `k=60` and semantic weight 1.2. The response reports
both parameters in `diagnostics.rrf_k` and `diagnostics.semantic_weight` when
it ranks candidates. Scores order one result list. Compare ranks across
queries. A high search score says nothing about scientific certainty.

Keyword and exact weights are 1.0. Exact identities receive a separate 1.0
boost. Overlap with query words adds up to 0.04. When both native channels
rank the same live record first, it receives the full 0.04 boost. The
`intent_overlap` count always reports observed word matches.
Candidate pools are bounded. A native text exception triggers a local keyword
scan. When the requested channels and exact lookup together yield no live
candidates, the service also checks the selected inventory. It matches whole
tokens after Unicode normalization and case folding. All tokens must occur in
one name, alias, term, description or slug. It rereads the best candidates
before returning them. This last step covers metadata only.

Hits found this way have a `metadata` channel. The response reports
`degraded: true` and `semantic: false` even when the original vector search
completed normally. Check the native counts in `diagnostics.channels`. An empty
search with no metadata match does not by itself indicate a service failure.
For coverage checks, page through the inventory. Search candidates alone
cannot establish absence or support a claim. The inventory safety limit is
100,000 rows. Scope and inventory overflow fail explicitly.

The semantic input retains its 30,000 UTF-8 byte budget. A result's
`semantic_text_truncated` is true when later text falls outside that input,
false when it fits, or null when legacy coverage is unknown. Keyword retrieval
also indexes complete active `claims.text` through Atlas embedded-document
search and omits deleted claims. Its degraded local fallback includes full
active claim text too. Run both keyword and semantic searches before judging
novelty; a semantic miss alone cannot exclude a late claim.

Frontier CVS uses five 0–5 axes:
`0.25 relevance + 0.25 usefulness + 0.20 novelty + 0.15 interest + 0.15 viability`.
The research threshold is 3.2; viability at most 1 or novelty 0 hard-gates a
candidate. Null means unscored. Requests with `scored="all"` retain unscored,
low-score, skipped and held records. A held frontier is visible work, not an
invitation to acquire it.

## Page the inventory completely

`research_concept_list`, `research_history`, `research_related`,
`research_frontier`, `research_incomplete` and `research_queue_list` accept
`after` and `limit` (1–200). Pass the returned `next_after` or `next_cursor`
unchanged as the next `after`; continue until `has_more` is false. Inventory and
history cursors use opaque record identities, not a chronological guarantee.
The graph/frontier/incomplete query cursors bind their scope and revision
census; `PAGINATION_CONFLICT` means restart enumeration against current data.
Do not synthesize cursors or reuse them with another filter/topic.

Core metadata pages are bounded to 2 MiB. A large summary may report
`details_omitted`; fetch the exact concept for details. `research_source_get`
reads current metadata or a pinned `snapshot_sha256`, with `offset` and
`max_chars` (at most 32,000 characters). Evidence offsets refer to the exact
immutable UTF-8-decoded source text and must match the supplied quote. Peer
seeding is bounded to eight peers, four claim candidates per peer and a 512 KiB
packet; it is a lead packet rather than a complete family export.

## Reserve and edit safely

Acquire all concepts affected by an edit in one `research_lease_acquire` call.
For a reparent, that includes the child, its old parent and its new parent.
Give the agent a stable owner label, for example `agent-research-42`. The server
internally namespaces it `mcp:` and returns the resulting holder. Reuse the same
owner label for acquire, renew, release and finalize. Sending `legacy:<run>`
does not bypass another research system's reservations.

```json
{
  "concept_ids":["c:child","c:old-parent","c:new-parent"],
  "owner":"agent-research-42",
  "ttl_seconds":900,
  "request_id":"research-42-acquire-1"
}
```

Keep returned `tokens` private. Renew before expiry with the exact IDs, token
map and owner. TTL is 30–3600 seconds. Expiry, changed fences, another holder,
paused/held/STOP work or a legacy reservation can block acquisition or mutation.
Read listings reveal holders and fences but never grant usable token values.
Do not clear a hold to take work. Recovery is a separately audited owner-local
operation.

Read current revisions immediately before writing. Draft concept/claim/source
link edits require `expected_revision` and the held token. Relationship edits
require `expected_revisions` and `lease_tokens` maps for every affected endpoint:

```json
{
  "concept_id":"c:child",
  "target_id":"c:new-parent",
  "relation":"parent",
  "action":"replace",
  "expected_revisions":{"c:child":7,"c:old-parent":4,"c:new-parent":3},
  "lease_tokens":{"c:child":"<private>","c:old-parent":"<private>","c:new-parent":"<private>"},
  "request_id":"research-42-reparent-1"
}
```

A `parent` or `child` edit is placement only. `research_status` says so with
`family_links_keep_completion: true`; a service that lacks the field invalidates
completion on every relation edit. It raises the revision of each
affected concept and keeps their state and completion, so a verified concept
stays verified. Every other relation invalidates completion as a draft edit does.

On conflict, read current records and reconcile; do not guess a newer revision
or overwrite another agent. Retry a transiently interrupted exact operation with
its original unique `request_id`. Changing its arguments requires a new request
ID. Source creation/versioning uses `research_source_put`; first use
`research_source_lookup` on its exact URL. Updating an existing source requires
its returned current source revision. Source text creates a new immutable
snapshot. Link the intended `source_id` and `snapshot_sha256` explicitly with
`research_source_link`. Prior claim bindings stay pinned; changing a concept's
source link invalidates affected draft qualification rather than silently
rewriting old evidence.

For claims, `add`, `update`, `replace` and `remove` preserve immutable history.
Use the current logical `lineage_id` to target an existing claim. Bind each
evidence span to its URL, source ID, snapshot hash, start/end, exact quote and
extraction status. Recheck source and claim wording externally using the same
research methodology as `/dr`, CFE and rabbithole. A successful mutation receipt
proves persistence, not that a claim is true or independently verified.

## Finish research and review claims later

`research_finalize` saves sourced research at its exact owned concept revision,
updates the existing queue row atomically and returns the recorded concept.
It keeps claim qualifications unchanged. Its completion status is `recorded`
with claim validation `pending`. The researcher releases the lease after
readback. No provider call, regenerated evidence, canonical artifact promotion,
or queue wait occurs in this operation.

When the owner enables publication, `research_finalize_trusted` submits an
owned concept for independent review. Use it only with authorization for the
provider cost and publication. Supply the exact current revision, lease token,
owner and a distinct request ID of 1–128 characters. Retry a lost response
with the identical arguments. The publisher takes over the concept lease.
Pass the returned `_id` as `job_id` to `research_publication_status`. Wait for
completion and read the resulting concept to verify its revision and current
proof. `research_compile` needs its own run lease. A queued job or a plain
save cannot establish support for a claim.

The independent claim-validation agent may check exact saved claim revisions
against public web and stored sources later. It records findings in its own
Mongo run without changing the research queue or the saved concepts.

## Tool surface and limits

| Tools | Purpose |
| --- | --- |
| `research_status`, `research_concept_get`, `research_concept_list`, `research_history` | Inspect current coverage and immutable concept versions |
| `research_search`, `research_related`, `research_frontier`, `research_incomplete`, `research_peer_seeds` | Deduplicate, traverse and plan research |
| `research_source_lookup`, `research_source_get`, `research_queue_list`, `research_lease_list`, `research_publication_status` | Resolve exact source URLs, read evidence and inspect coordination/job state |
| `research_concept_create`, `research_concept_update`, `research_concept_delete` | Create drafts, version edits and tombstone disconnected concepts |
| `research_claim_mutate`, `research_source_put`, `research_source_delete`, `research_source_link` | Version claims, sources and their evidence bindings |
| `research_relation_mutate` | Maintain reciprocal parent/child, related/adjacent and prerequisite/dependent links |
| `research_lease_acquire`, `research_lease_renew`, `research_lease_release`, `research_queue_put` | Coordinate owned work without implicit execution |
| `research_finalize` | Record sourced work with independent claim validation pending |
| `research_finalize_trusted` | Submit a leased revision to the trusted publisher when enabled |
| `research_run_lease`, `research_compile` | Coordinate a run and compile current verified research |

Remote tools accept fixed validated operations, not raw MongoDB aggregations,
operators, caller-selected collection names, file paths or shell commands.
Query text is 1–2000 characters, ranked `top` is 1–20, relationship `depth` is
0–8, explicit concept/scope lists contain at most 100 identities, and the total
request is at most 8 MiB. Requests reject unknown options and unsafe JSON field
names. The service authenticates before reading the HTTP body and uses
constant-time bearer comparison. It is not a general MongoDB proxy.

This version has shared bearer capabilities and bounded operations; it does
not provide user federation, automatic credential rotation, a request rate
limiter, or per-user audit attribution. Operators remain responsible for
network/TLS protection, token issuance, MongoDB least-privilege credentials,
backup/restore policy and private research handling. Use live end-to-end receipts
to distinguish an installed client from a working search/publication path.


## Mongo-native research modes

The SK plugin provides DR, CFE, rabbithole and full-suite methods, with saved
queue continuation and frontier expansion. See [SK Research](../../docs/sk-research.md).
The base inventory includes 20 reads, 20 research writes and two writer-management
tools. Enabling trusted publication adds one writer tool. The
[tool inventory](distribution/TOOLS.md) documents every signature.

`research_run_create` records the commissioned prompt, mode, scope and options.
Run leases fence orchestration independently of concept leases. Checkpoint,
ledger and artifact writes require the current run revision and private token.
`research_run_get`, `research_run_list` and `research_run_ledger` recover saved
phases without local research files. Runs and client-authored artifacts are
unverified even when their labels say complete or supported.

`research_artifact_put` versions immutable UTF-8 text in hash-verified chunks.
Historical publisher runs retain their bound inputs, attempts and outputs; `research_publication_status` exposes `archive_run_id`. Temporary
server scratch supports the existing gated adapter and is recoverable from the
trusted archive. Configuration, credentials, private leases and raw provider
logs are excluded. A failed archive prevents successful publication reporting.

`research_compile` accepts only current v4-qualified concepts with supported
active claims, exact pinned evidence and verified projections. It writes
revision-pinned concept packs and cumulative family rollups to MongoDB. A later
source/claim/family edit makes an old pack historical; replay rechecks its pins.
Compilation does not confer research support or install a native skill.

To combine completed packs from separate runs, create and lease a dedicated
destination run. Save the exact source manifest IDs and proof pins before calling
`research_compile` with `concept_ids=[]`, `rollup=true` and `manifest_ids`
containing 1–512 distinct current concept manifest IDs. The ordinary concept
batch limit remains 100. The compiler rejects overlapping topics, changed
heads, untrusted files and stale evidence. It checks the complete snapshots
and Unicode quotations again in each write transaction. Source runs stay
unchanged. The new family manifest records each member’s `source_run_id` and
original manifest reference. The receipt lists `reused_concept_ids` separately
from `compiled_concept_ids`. Verify exact membership, a current terminal receipt
and the two index counts for all combined outputs. For an interrupted call, read
the current run before replaying the identical request under its original fence.
Use a fresh destination for a different assembly.

`research_artifact_index` separately indexes up to 16 artifacts and 8 MiB per
batch through new native Voyage autoEmbed and text indexes. Its coverage receipt
checks every expected unit in both channels. Native index readiness alone does
not establish coverage. Retry an identical request during indexing lag; this
refreshes coverage without rewriting units. `research_artifact_search` returns
only validated current heads, with channel diagnostics. Historical vectors are
unchanged. Required paused or unavailable stages leave a suite partial.

Run, ledger and artifact lists use at most 100 rows per page. Ledger/artifact
cursors bind to a run revision; restart a stale listing before further edits.
Artifact reads use Unicode character offsets and return `next_offset` and `done`.
Queue lists support status/stop filters only; topic selection requires an exact
concept-ID join against the paged topic/family inventory.


## Independent research stage queues

A research pipeline uses one `queue` run for the frozen census and separate
leased runs for each wave. Link a wave with `scope.pipeline_run_id` and
`scope.pipeline_stage`. Use `research_run_list` with that pipeline ID, a
stage and `status="planned"` to take work. Read the exact run and acquire its
lease before starting. Continue with other available work after saving each
handoff.

- For an evidence gap, write a `source-request:<concept-id>:<question-key>`
  ledger row with `handoff="source-scout"`, the exact `concept_id`,
  `concept_revision`, and the evidence `question`. The returned
  `source_run_id` queues independent sourcing.
- The scout alone looks up missing public sources. Ingest the entire readable
  document once, verify the snapshot readback, and finish the scout run with
  `checkpoint.source_pins` containing `source_id` and `snapshot_sha256`.
  Its `research_run_id` queues worker research with those exact pins. A
  scoped research worker rereads the current concept and queue controls.
- Research finishes by directly saving owned, source-backed claims and
  checkpointing `saved_research` revision pins. The finish transaction queues
  both independent claim validation and frontier planning. The result gives
  their run IDs. The researcher moves on while both stages run.
- Claim validation can consult public sources and saves its verdicts in its
  own ledger. Frontier planning uses ingested sources. Neither changes the
  saved research or starts any new research by itself.
