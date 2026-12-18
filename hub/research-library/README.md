# MongoDB research library

This service gives research agents a versioned working library in an
operator-selected MongoDB database. Agents can find existing work, inspect evidence,
reserve concepts, edit drafts and family relationships, and submit work to the
repository's canonical publication process. The service serves records through
MCP; another system does not need a copied skill tree or direct MongoDB access.

Use [MCP.md](MCP.md) for client configuration and the agent workflow. The
[implementation contract](DESIGN.md) records the storage and bridge interfaces.
The agent skill is
[research-library-mongodb](../../.agents/skills/research-library-mongodb/SKILL.md).

For coworkers and command-line clients, start with the
[portable kit quickstart](distribution/QUICKSTART.md) and
[complete tool reference](distribution/TOOLS.md). The kit includes a standalone
read-only HTTPS client, portable skill files, an installer that preserves
existing skills, and a smoke test. It needs Python 3.11 and an issued MCP
capability; it does not need this server runtime or database credentials.

Build a distributable archive from the repository root:

```sh
python3 hub/research-library/scripts/build_coworker_kit.py \
  --output "$HOME/Downloads/MongoDB-Research-Coworker-Kit.zip"
```

## Install a private runtime

The standalone package requires Python 3.11 or later, MongoDB transactions, and
Atlas Search/Vector Search support for native search. It does not install the
root application's model stack, FastEmbed, or Neo4j. Run these commands from the
repository root. Keep the runtime outside a disposable worktree:

```sh
runtime="$HOME/.local/share/research-library/runtime"
mkdir -p "$runtime/wheels"
chmod 700 "$HOME/.local/share/research-library" "$runtime"
uv build --directory hub/research-library --wheel --out-dir "$runtime/wheels"
uv export --directory hub/research-library --frozen --no-dev --no-emit-project \
  --format requirements.txt --output-file "$runtime/requirements.txt"
uv venv --python 3.13 "$runtime/.venv"
uv pip sync --python "$runtime/.venv/bin/python" "$runtime/requirements.txt"
uv pip install --python "$runtime/.venv/bin/python" --no-deps \
  "$runtime/wheels/research_library_service-0.2.18-py3-none-any.whl"
```

Create an owner-only server environment file using a local secret manager or
editor, for example `~/.config/research-library/server.env`. The values below
are placeholders, not working credentials:

```dotenv
RESEARCH_LIBRARY_DATABASE=research
RESEARCH_LIBRARY_MONGODB_URI=<the owner-authorized MongoDB connection string>
RESEARCH_LIBRARY_CONFIG=/absolute/owner/path/research-library/config.json
RESEARCH_LIBRARY_READ_TOKEN=<a unique random reader token>
RESEARCH_LIBRARY_WRITE_TOKEN=<a different unique random writer token>
RESEARCH_LIBRARY_ALLOWED_HOSTS=127.0.0.1:8767,localhost:8767,research-mcp.llms-explorer.com,research-mcp.skaas.io
```

```sh
chmod 600 "$HOME/.config/research-library/server.env"
```

Use a database user with read/write access scoped to the selected database.
Set the two database variables together. An incomplete pair fails before any
connection opens. Installations with neither variable keep the original
`MONGODB_URI2` mapping. A fresh database starts empty. Retain historical
archives separately and include the active database in your backup plan.

To prepare just the transactional collections, uniqueness constraints and run
storage, send `{}` to the local administrator command `request provision_storage`.
This leaves search and automatic embeddings untouched. Use this option when
indexing is paused. It creates no research runs or leases.

Each configured HTTP token must contain 32–1024 printable ASCII characters
without spaces. Configure only the
reader token to operate a reader-only deployment. The old skill registry token
does not grant access to this service. Treat a writer token as corpus-wide write
authority and a reader token as corpus-wide read authority, including private
source snapshots. Those environment tokens continue to represent shared actors.

To accept named writer credentials, set `RESEARCH_LIBRARY_NAMED_WRITERS=1` in
the server environment. An owner can then enroll and revoke individual writers
from the local administration CLI. To also enable remote enrollment, configure
a distinct random `RESEARCH_LIBRARY_PROVISION_TOKEN`. This token enables named
writers and grants the two writer-management operations. Existing readers,
shared writers and named writers cannot register a credential. A named writer's
256-bit bearer stays on the recipient device. MongoDB stores its SHA-256
fingerprint, name, issue/expiry/revocation times, and issuer. The server
checks the grant on every request. See
[enrolling a writer](MCP.md#enroll-a-named-writer) for CLI, HTTP and MCP calls.

`--env-file` or `RESEARCH_LIBRARY_ENV_FILE` chooses the file explicitly. Loading
does not discover `.env` files, interpolate variables, or evaluate shell code.
Existing process environment values take precedence. The file is limited to
1 MiB. The loader itself does not enforce file ownership; the macOS installer
requires owner-only permission bits.

Create an owner-controlled JSON configuration. Paths below are examples that
must match the maintained repository and canonical research installation:

```json
{
  "prefix": "research_",
  "repo_root": "/Users/owner/dev/llms-explorer",
  "hub_root": "/Users/owner/.global-ai-hub",
  "llmsx_root": "/Users/owner/.llmsx",
  "state_dir": "/Users/owner/.local/share/research-library",
  "legacy_reservations": true,
  "publication_enabled": false
}
```

The default config path is `~/.config/research-library/config.json`. Without an
explicit prefix, `RESEARCH_LIBRARY_PREFIX` or `research_` is used. The default
repository is `LLMS_EXPLORER_REPO` or `~/dev/llms-explorer`. Other path defaults
match the example's home-relative locations. Remote callers cannot choose these
paths, collection prefixes, Python modules, commands, or publication providers.
Do not turn off legacy reservations on a system that shares existing research.
Enable publication only after configuring and testing the trusted local bridge
and its independent judge/provider requirements.

Publication also needs this repository's **first-party `llms_txt` 0.1.1
compiler** in the same private Python runtime. Build its wheel from an
owner-controlled checkout or use an owner-verified local wheel; do not resolve
a similarly named package from PyPI. For example, after building the trusted
wheel locally:

```sh
uv pip install --python "$HOME/.local/share/research-library/runtime/.venv/bin/python" \
  --no-deps /absolute/trusted/wheels/llms_txt-0.1.1-py3-none-any.whl
```

The `uv` runtime need not contain pip; the installation command uses `uv pip`
directly. The maintained repository scripts, canonical hub/tree layout, an
available Codex executable and its provider authentication are additional local
publication dependencies. The current gate requests `gpt-6.1-sol` at `medium`
effort; `gate_timeout_seconds` is owner-configurable and bounded to 30–3600
seconds. Only an explicit `research_finalize_trusted` submission starts the
publisher. Ordinary `research_finalize` saves directly to MongoDB.

## Provision, inspect and import

The CLI connects directly to MongoDB using the selected local environment. It
is an operator interface, not an HTTP client. It defaults to local `admin`;
`--role read` and `--role write` reduce the available operations. OS access to
the CLI, configuration and database credentials is therefore a trust boundary.

```sh
python_bin="$HOME/.local/share/research-library/runtime/.venv/bin/python"
server_env="$HOME/.config/research-library/server.env"
"$python_bin" -m research_library_service.cli --env-file "$server_env" status
"$python_bin" -m research_library_service.cli --env-file "$server_env" provision --wait 120
"$python_bin" -m research_library_service.cli --env-file "$server_env" --role read \
  search 'snapshot isolation' --mode hybrid --breadth broad --top 10
```

`status` returns managed counts, graph revision and active lease coverage.
Inspect the provisioning response and search channel diagnostics for index
readiness. A non-ready index is not proof that semantic retrieval works.
Provisioning creates only this package's named collections/indexes; it does not
rewrite the existing skill distribution collection or historical vector stores.

The managed concept indexes are `research_library_voyage4_v1` (Atlas
`vectorSearch`, an `autoEmbed` text field on `search_text` with model `voyage-4`)
and `research_library_text_v1` (static text mappings for names, aliases, terms,
description, derived search text, and complete active claim text). Claim arrays
use an `embeddedDocuments` mapping and an `embeddedDocument` query that excludes
deleted claims. This follows MongoDB's [array-of-documents search contract](https://www.mongodb.com/docs/search/indexes/field-types/embedded-documents-type/).
Managed/active/slug fields support scoped
filtering. Atlas generates document and query embeddings for the native
auto-embedding path; this application does not call a Voyage SDK or require a
separate Voyage API key. The cluster must support that capability. Provisioning
also builds unique managed alias/source URL and concept-revision indexes, plus
state, claim-lineage, lease-expiry and queue indexes. Existing vector stores
remain outside this package's embedding scope.

Imports accept owner-local files only. First run the same command with
`--dry-run`, inspect its receipt/warnings, then omit that flag to ingest:

```sh
"$python_bin" -m research_library_service.cli --env-file "$server_env" import \
  --tree /absolute/path/concepts.json \
  --queue /absolute/path/queue.md \
  --scores /absolute/path/scores.json \
  --artifact /absolute/path/accepted-artifact.json \
  --repo /absolute/path/llms-explorer \
  --source-library /absolute/path/source-library --dry-run
```

The path flags can be repeated. Source-library ingestion reads only
evidence-referenced immutable UTF-8 snapshots whose hashes match. Missing or
oversized source bodies produce warnings. Import provenance uses input hashes;
ordinary imports preserve newer working edits. `--replace-import` is an explicit
owner replacement operation, not a remote tool. Import neither starts research
nor converts legacy qualification into current `SUPPORTED`/`COMPLETED` proof.

For the owner's complete maintained corpus, the dedicated runner inventories
both permanent repository/hub trees, every `RESEARCH_QUEUE*.md`, both CVS
sidecars, ranked plans, unfinished manifests, and accepted canonical artifacts:

```sh
"$python_bin" hub/research-library/scripts/import_owner_library.py --conservative
"$python_bin" hub/research-library/scripts/import_owner_library.py --apply --conservative
```

The first command prepares a dry run. Full inventories, exclusions, progress,
and receipts stay owner-only under `~/.local/share/research-library/imports`;
stdout contains counts and timings. Corrupt/non-completed artifacts are explicitly
excluded without moving their source files. Stable import ownership uses the
permanent repository and hub, while each concept fingerprint binds its own
content and relevant provenance. New simple concepts, initial reciprocal family
links, and new queue projections use bounded transactions; existing edits,
leases, holds, and STOP state remain protected. Historical artifacts retain
their original qualification and references; the runner does not rotate CURRENT
through old documents or grant inherited verification.

Other allowlisted methods are available through JSON stdin:

```sh
printf '%s\n' '{"operation":"frontier","arguments":{"scored":"unscored","limit":100}}' |
  "$python_bin" -m research_library_service.cli --env-file "$server_env" --role read request
```

Alternatively, `request frontier` accepts the arguments object alone. Errors
return JSON on stderr and exit code 2; driver error text and credentials are not
included in the public error message.

## Run the MCP service

```sh
"$python_bin" -m research_library_service.cli --env-file "$server_env" serve \
  --transport streamable-http --host 127.0.0.1 --port 8767
```

HTTP serves `/mcp`, checks bearer authorization before parsing the body, and
binds the capability to each request. Requests above 8 MiB are rejected. SDK
host/origin checks are enabled; allowed hosts are comma-separated exact host
entries, including a port where needed. The default hosts cover loopback only.
`RESEARCH_LIBRARY_ALLOWED_ORIGINS` is an optional comma-separated allowlist for
clients that send `Origin`; the default allows no such origins. A proxy must
preserve an allowed `Host` or rewrite it to loopback.

The process provides no TLS. Keep its loopback binding and use an authenticated
HTTPS reverse proxy/tunnel for remote access. The canonical SKaaS ingress
sets the origin `Host` to the allowed loopback authority. The retained legacy
ingress sends its public hostname. See the [hostname deployment runbook](deploy/README.md)
for routes, DNS records and verification. A non-loopback bind requires
`--allow-remote`; that flag does not add TLS or configure a firewall. Uvicorn
access logs are disabled. The application does not deliberately log prompts or
source bodies; operators must separately control proxy logs, process errors,
provider logs and host access.

On macOS, install just this package's persistent launchd service using the
permanent runtime's Python:

```sh
"$python_bin" hub/research-library/scripts/install_macos_services.py \
  --env-file "$server_env" --port 8767 --start
```

The installer writes `com.llms-explorer.research-library-mcp` under the current
user's `~/Library/LaunchAgents`, with a private plist and backups under
`~/.local/share/research-library/installation-backups`. The plist contains the
chosen environment file path, not secret values. `--start` replaces only this
owned launchd job. Without `--start`, it writes the definition without activating
it. It does not provision MongoDB, install the runtime, change a tunnel, register
clients, modify hooks, or restart unrelated research/skill services.

## Find private phrases

A listing shows a concept's name and description. A customer name can also sit in a claim, an
evidence quote, a queue note or a run. `find-terms` reads every stored row in full:

```sh
"$python_bin" -m research_library_service.cli --env-file "$server_env" \
  find-terms --terms-file terms.txt --out-dir "$HOME/.local/share/research-library/findings"
```

`terms.txt` holds one phrase per line. A phrase matches as a whole word or phrase, ignoring
case, and its words may be joined by a space, a hyphen or an underscore, so it is also found in
an identity. The command prints counts only. It writes `report.json` (each concept with the
fields that hold a phrase), `concept-ids.txt` (ready for `purge-concepts --ids-file`) and a full
copy of each such concept under `concepts/`, all readable by their owner only. `--bodies` also
reads source snapshot and artifact bodies. Delete the terms file afterwards.

## Erase a concept

A delete writes a tombstone and keeps every earlier revision. A concept that must not exist at
all, such as one that names a customer, is erased with a purge on the library's own machine:

```sh
"$python_bin" -m research_library_service.cli --env-file "$server_env" \
  purge-concepts --ids-file ids.txt            # reports what it would remove
"$python_bin" -m research_library_service.cli --env-file "$server_env" \
  purge-concepts --ids-file ids.txt --apply
```

`ids.txt` holds one concept identity per line, at most 100. A purge removes the concept, its
revisions, claim revisions, queue entry, lease and publication records, and the receipts that
mention it. It also takes the identity out of other concepts: a child moves to the purged
concept's parent, links are dropped, and stored revisions of other concepts are scrubbed with
their content hash recomputed. Every concept and stored revision is read once for any other
field that holds the identity, and a run on an identity that is already erased still sweeps
what is left of it. The answer lists what still mentions the identity, for example a
research run. Run artifacts, snapshot bodies and search units are not read.

A concept that a lease or a legacy reservation holds is skipped. `--include-held` erases it
anyway. The operation exists only here: no MCP tool and no remote role reaches it. Its audit
record in the metadata collection holds hashes and counts, never an identity or a name.

## Erase runs, sources and receipts that hold a phrase

A phrase can also sit in rows that belong to no concept: a research run (its subject, a
checkpoint, a ledger item, a compiled file), a source, and the receipts kept for retried
requests. `purge-rows` erases those:

```sh
"$python_bin" -m research_library_service.cli --env-file "$server_env" \
  purge-rows --terms-file terms.txt            # reports what it would remove
"$python_bin" -m research_library_service.cli --env-file "$server_env" \
  purge-rows --terms-file terms.txt --apply
```

A run is erased whole: every revision, ledger item, file, search unit and lease stored under
it. A file body is stored once by its content, so a body that another run's file still lists is
kept. A run that an owner holds a live lease on is skipped unless `--include-held` is given. A
source that a stored concept still cites is skipped and counted: purge those concepts first and
run it again. `--bodies` also reads source snapshot and file bodies. Rows that belong to a
concept are counted in `concept_rows_with_a_phrase` and left for `purge-concepts`. The answer
holds counts and the kind of each run (`run_shapes`), never a phrase, an identity or a subject,
and `still_holding` says what a second read still finds.

## Mask a phrase inside research runs and keep the runs

`purge-rows` erases a run that holds a phrase, with its saved progress. `redact-rows` keeps
the run and masks the phrase in place:

```sh
"$python_bin" -m research_library_service.cli --env-file "$server_env" \
  redact-rows --terms-file terms.txt           # reports what it would mask
"$python_bin" -m research_library_service.cli --env-file "$server_env" \
  redact-rows --terms-file terms.txt --apply --journal-file "$HOME/.local/share/research-library/redaction.jsonl"
```

It masks the run and each stored revision, its ledger items and their revisions, the receipts
kept for retried requests, each file body, and the search units made from a body. A mask is as
long as the text it replaces, in characters and in UTF-8 bytes, and keeps white space: `Acme
Corp` becomes `xxxx xxxx`. So a file keeps its size, recorded byte offsets stay right, and only
the 512 KB parts and the search units that held a phrase are written again. The search indexes
embed the replaced units again, which the database bills.

| What | After a redaction |
|---|---|
| A run, its revision numbers and its files | Unchanged. Nothing is erased. |
| A file's identity and `body_utf8_sha256` | Unchanged. They name the original body, which is no longer stored. |
| `redaction` on a file's row | New. `stored_utf8_sha256` is the hash of the body now stored. |
| A publisher's or compiler's check of a masked file | Fails, because the file is no longer what they wrote. Compile or publish it again. |
| A ledger key, an owner label, a file's name, kind and metadata, a field name, every source | Left as they are and counted under `left`. Use `purge-rows` for those. |
| A receipt's copy of a lease, an owner label, a ledger key or a file's name | Left, so that a retried request still gets an answer that works. |

`--apply` needs `--journal-file`. Each original text is appended there with its place before
the row is changed, in a file only you can read. It is the one copy of what was masked: keep it
private, or delete it once you are sure. A run that an owner holds a live lease on is skipped
unless `--include-held` is given. The command can be stopped and run again: what is already
masked no longer matches. Progress goes to the error stream, in counts only. Most of the time
goes to waiting for the database, so files are read and masked eight at a time; `--workers`
sets another number from 1 to 16.

Run it while nothing archives or publishes files. A run or a ledger item that a writer saves
while the command reads is not written over: it is counted under `changed_meanwhile`. A file
that is indexed in that moment can keep search units of its old text, which the next pass
replaces. So run it again until `masked` is empty, and then let `find-terms --bodies` confirm
that nothing is left.

A masked body keeps the length and the white space of the original, and `body_utf8_sha256`
still names the original body. Someone who can read the library could therefore test a guessed
phrase against that hash. Erase the run with `purge-rows` when that is not acceptable.

## Record suggested parent links

An import keeps where a concept belongs as a suggestion until someone records it. A client
records one through a research lease, which a paused, stopped or legacy run's reservation
refuses. `place-parents` records every open suggestion on the library's own machine:

```sh
"$python_bin" -m research_library_service.cli --env-file "$server_env" \
  place-parents                                 # reports what it would record
"$python_bin" -m research_library_service.cli --env-file "$server_env" \
  place-parents --apply --past-holds --out-file "$HOME/.local/share/research-library/links.json"
```

Without `--past-holds` a concept that such a run reserves, or whose queue entry is paused or
held, is left alone. With it the link is recorded and the reservation stays exactly as it was:
it still keeps a second researcher off the concept. A concept that a live research lease holds
is never touched, and neither is one whose placement someone chose by hand. A parent link is
placement, so a verified concept stays verified. The command prints counts; `--out-file` keeps
the outcome of each link in a file readable by its owner only.

## Storage and consistency

All application-owned rows carry `managed_by="research-library/v1"`. The
operator chooses a prefix once; the default collection names are:

| Collection | Contents |
| --- | --- |
| `research_concepts` | Current stable `c:<slug>` identities, aliases, terms, draft claims, family links, CVS and completion proof |
| `research_versions` | Immutable concept revisions, actor and content hash |
| `research_claim_versions` | Immutable claim identity/lineage history |
| `research_sources` | Current URL-qualified source metadata and snapshot identity |
| `research_source_versions` | Immutable source metadata history |
| `research_snapshots` | Immutable UTF-8 snapshot manifests keyed by SHA-256 |
| `research_snapshot_chunks` | Snapshot text chunks, at most 512 KiB per chunk |
| `research_writer_credentials` | Permanent writer fingerprints, individual names, expiry and revocation |
| `research_leases` | Holder, expiry, monotonic fence and token hash |
| `research_queue` | Queue state, holds, continuation metadata and its own revision |
| `research_receipts` | Actor-scoped idempotency receipts and request fingerprints |
| `research_meta` | Schema, graph serialization and internal coordination metadata |
| `research_publications` | Trusted bridge job state and redacted publication receipts |

Concepts and source text are each bounded to 8 MiB in storage. The 8 MiB total
JSON request cap can require a smaller source upload. Concepts contain at most
2,000 claims; derived `search_text` is at most 30,000 UTF-8 bytes. Source bodies
are read in bounded character slices, not copied into inventory responses.
`search_text_truncated` records whether the unchanged semantic input budget cut
off later material. Retrieval exposes `semantic_text_truncated`; null means an
older record has no coverage attestation. Native keyword retrieval indexes all
active claim text, including claims beyond that semantic input budget.

Mutations use MongoDB transactions with snapshot reads and majority writes.
Transactionless writes fail closed. Compare-and-swap revisions prevent lost
updates; a live token and its fence are rechecked within the committing
transaction. Multi-concept reservations and reciprocal family edits are atomic.
Reparenting requires the child's, new parent's and old parent's revisions and
leases. A serialized graph revision prevents concurrent edits creating cycles.
Deletion creates a tombstone and retains history; connected concepts must first
be unlinked. Immutable snapshots referenced by claims remain addressable after a
source update or retirement.

Canonical import placement remains a qualified navigation lead in
`metadata.owner_import.canonical_parent_id`. A protected hold can leave its
physical parent link unapplied. In that case, scoped discovery still includes
the concept through `pending-parent`/`pending-child` candidate edges and exposes
`family_reconciliation_pending` with `pending_parent_id`. Actual `parent_id`
stays unchanged, and the incomplete view reports `canonical-family-pending`.
An explicit working parent/child edit overrides the inherited placement through
an internal child flag; clients perform the ordinary leased relation operation
and never patch that flag. Trusted publication requires a reconciled placement
or that explicit working override.

An actor-scoped `request_id` binds one exact mutation body. Repeating that body
returns its receipt; reusing the ID with different content conflicts. Environment reader and writer tokens map to shared principals.
Named writer tokens use a distinct actor per registered name. Use unique
request IDs and owner labels. This is concurrency control, not per-user tenancy.
Concept lease tokens are returned only on acquisition/replay to the writer;
read/list/status outputs omit token values and hashes.

## Saving research and protecting held work

CRUD persists working drafts. Wording, evidence or source changes invalidate old
claim qualification/completion. A parent/child link only places a concept in its
family: recording, moving or removing one keeps the completion of both ends, and
its receipt reports `verification_invalidated: false`. Related, adjacent,
prerequisite and dependent links still invalidate it. Callers cannot grant themselves `SUPPORTED`,
`COMPLETED`, or a trusted gate result by editing fields. Claim lineage stays
stable across edits while exact claim identities change with the bound content.
Descriptions, aliases and other discovery metadata remain unreviewed metadata;
the independent assertion gate covers canonical claims, summaries,
disagreements and factual premises in open questions. A verified concept does
not turn arbitrary discovery metadata into supported factual assertions.

The owner-configured canonical bridge checks legacy active/paused research,
ranked STOP plans and MongoDB holds before granting a reservation. It does not
declare a legacy worker abandoned merely because time passed. New leases
default to 900 seconds and require renewal. Remote owner labels are always
namespaced `mcp:` so a caller cannot impersonate a trusted `legacy:<run>` holder.

`research_finalize` saves the current sourced concept and completes its queue
row in MongoDB, using the caller's owned concept revision and lease. Its
completion receipt is `recorded` and records separate claim validation as
`pending`. Saving does not invoke the historical publisher or build evidence
packs. The researcher releases the lease and continues with ready work.
An owner who enables `publication_enabled` also offers writers the separate
`research_finalize_trusted` operation. This may spend provider credits and
hands the lease to the publisher. Supply a unique request ID, reuse it on
retry and read the job via `research_publication_status`. Check its resulting
concept revision and proof before submitting a compilation.

A separate claim-validation agent can audit each saved claim and consult public
primary sources. It records findings against exact revisions in an independent
run. Claim review does not reopen the research queue.

The maintained Codex research adapter can join this coordination protocol using
`RESEARCH_LIBRARY_COORDINATION_CONFIG` or
`~/.config/research-library/coordination.json`. Its separate private config must
set `enabled: true` and absolute `python` and `env_file` paths. It uses local JSON
CLI requests, keeps private per-run lease bundles, and renews leases while the
worker runs. Enabling the MCP server does not enable this adapter by itself.
Existing workers are protected rather than restarted. Local-admin
`queue_recover` requires an expected **queue** revision and an audited reason;
it does not remove filesystem STOP markers or resume a researcher.

## Validate without production credentials

```sh
uv sync --directory hub/research-library --frozen --python 3.13
uv run --directory hub/research-library --frozen ruff check src tests scripts
uv run --directory hub/research-library --frozen pytest -q
uv run --directory hub/research-library --frozen python -m pytest -q \
  ../../tests/test_research_library_coordination.py
```

These focused tests use temporary roots/fake providers and include actual MCP
protocol transport, role/authentication separation, lease conflicts, rollback,
claim/source history, search degradation and import boundaries. They do not
prove live Atlas index readiness, network/proxy configuration, provider quality,
or a real production publication. Test those separately with explicit receipts.


## Provision Mongo-native SK runs and artifacts

After installing the updated wheel, explicitly provision the new run namespaces
and native artifact indexes with the owner-local CLI. This operation does not
rebuild historical vectors or launch research:

```sh
printf '{}\n' | "$HOME/.local/share/research-library/runtime/.venv/bin/research-library" \
  --env-file "$HOME/.config/research-library/server.env" --role admin request run_provision
```

The operation provisions versioned runs/items, separate fenced run leases,
immutable artifact chunks and heads, and new artifact units. It creates native
`research_artifact_voyage4_v1` and `research_artifact_text_v1` indexes. Prefixes
follow the existing operator configuration. Provision before enabling new
publication workers because Mongo transactions cannot create missing namespaces.
Native index propagation may remain pending after provisioning; artifact indexing
returns exact coverage for each unit and can refresh the same request later.

The maintained first-party `llms_txt` wheel documented above supplies trusted
compilation. Do not substitute a similarly named third-party package. Compilation
runs without a provider, but it accepts only current trusted v4 research proof.
The SK methods store output packs, prompts, ledgers, continuation and trusted
publication archives in Mongo. Server scratch is a derived adapter workspace.
The [MCP guide](MCP.md) explains the separate run and concept authorities.

## Reconcile owner-local research archives

`scripts/reconcile_local_research.py` retains existing research without starting
research or paid judges. Run `prepare --inventory FILE --denylist FILE` with a
private `--receipt-dir`. Preparation reads the supplied complete JSONL census,
screens content locally, preserves originals, and creates a hash-bound plan. It
does not connect to MongoDB or acquire leases. Review its exclusions and conflicts
before `apply`. Use all configured research roots when building the census;
preparation cannot discover a root omitted by its caller.

`--parent-run RUN_ID apply` uses the existing commissioned prompt and creates its
own fenced child run. Put `--parent-run` before the subcommand. It retains exact
text or base64 binary bytes in content-addressed bundles of at most 7 MiB, with
per-source hashes and Unicode/byte ranges. Deduplication includes the provenance
domain, so private originals and sanitized copies remain distinct. Every alias
retains a mapping. Changed sources become explicit conflicts. Private receipts
and resumable lease state use owner-only permissions; never commit this directory.

Preparation records explicit structured identities and preserves their original
files. Application maps only identities and claim bindings already available
through the maintained library. Missing evidence or lineage remains an explicit
unverified artifact; generated prose and imported verdicts do not qualify facts.
The owner importer remains responsible for converting supported canonical inputs.

`verify --current-inventory FILE` reads every stored artifact through hash-checked
retrieval and verifies every source mapping and reconstructed original hash. Its
fresh inventory must enumerate the full root set again to detect newly added or
removed paths. Omitting this inventory, disabling source rechecks, or finding any
set/hash difference prevents a successful exhaustive reconciliation exit status.
`index` and `verify-index` inspect exact native keyword and Voyage unit coverage
for every retained text bundle. `index` submits all bounded units without waiting
for each artifact's native propagation. It reports completed writes separately
from pending coverage. `verify-index` polls only pending, hash-bound unit censuses
and reuses accepted coverage without reinserting units. A written index with
pending native coverage returns an incomplete exit status. Both phases bind
their proof to the current plan, archive receipt and index contract.
They report binary and administrative census
artifacts outside search scope separately. They never provision index definitions
or alter historical vectors. `finish` releases the owned lease only after complete
storage reconciliation and native search coverage receipts exist.

For interrupted application, use `apply --resume`. It validates a frozen source
check receipt, checks current file identity/stat pins, and rechecks changed
sources. Older owned full-hash checks require matching fenced run-history
checkpoints and exact complete source rows before adoption. Accepted immutable
payload heads avoid reconstruction and upload; the subsequent `verify` still
reads back their bytes. The writer retries only the specific exhausted
concurrent-transaction error, at most three times with one unchanged request,
revision and lease. Progress records count source checks and bounded bundles.

To reconcile later changes, keep the base directory intact. First run its
`verify --no-source-recheck` to obtain artifact readback proof; its incomplete
exit status preserves unresolved current-source gaps. Then run `prepare-delta`
in a new receipt directory with `--layer BASE --current-inventory FULL_CENSUS`
and the supplied `--scope-receipt` enumeration evidence. This local phase selects
only new, changed or unverified identities. Apply, verify and index that delta;
pass its generated `delta-inventory.jsonl` to the delta's storage verification.
Use `compose` in another receipt directory with both `--layer BASE --layer DELTA`,
the full current census, and the root-enumeration receipts. Composition checks the
full current union and reuses accepted base mappings, artifacts and native proof.
Each layer must preserve the full frozen source and verification identity sets,
including rows with storage conflicts. A missing historical row rejects reuse.
It does not upload source bundles or insert native units. Removed sources and
superseded versions stay explicit. An old conflict whose bytes were never
retained remains a separate historical retention gap and prevents overall
completion, even when current-source coverage passes. A verified exclusion for
the exact original identity, hash, size and provenance accounts for that version
as an exclusion; it never claims recovered bytes. Native coverage includes every
referenced historical and recovered artifact, including removed sources.
`finish` also rejects
changed proof files and absent root-enumeration receipts. The caller separately
audits those receipts; composition records that it did not enumerate the roots.

An owner-reviewed privacy recovery uses `prepare-delta --admission-ledger FILE
--admission-sha256 SHA256` with the exact single private denylist. The sealed
ledger must bind each source identity, provenance domain, original hash and
complete review evidence. Current bytes are rehashed. Admission retries only
named sources; unknown sources, changed bytes, denylist matches, private-key
headers and provider-key patterns retain their exclusions. The ledger is retained
as an immutable administrative artifact. This narrow privacy decision never
qualifies factual research or changes the default scanner rules.
