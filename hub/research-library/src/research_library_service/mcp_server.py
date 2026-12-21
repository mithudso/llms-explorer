"""Capability-separated research MCP over stdio or authenticated Streamable HTTP."""

from __future__ import annotations

import argparse
import asyncio
import inspect
import ipaddress
import os
import secrets
from contextvars import ContextVar
from dataclasses import dataclass
from functools import wraps
from typing import Any

try:
    from mcp.server import MCPServer
except ImportError:
    from mcp.server.fastmcp import FastMCP as MCPServer

from .environment import load_environment
from .models import Conflict
from .service import MAX_REQUEST_BYTES, Service, public_error
from .writers import bearer_id


@dataclass(frozen=True)
class Principal:
    role: str
    actor: str


AUTH: ContextVar[Principal | None] = ContextVar("research_library_auth", default=None)


def _remote_owner(arguments: dict) -> dict:
    """Remote holders cannot impersonate trusted local legacy reservations."""
    arguments = dict(arguments)
    if "owner" in arguments:
        owner = arguments["owner"]
        if not isinstance(owner, str) or not owner.strip() or len(owner) > 200:
            raise ValueError("A bounded research owner label is required")
        arguments["owner"] = owner if owner.startswith("mcp:") else "mcp:" + owner
    return arguments


def create_server(service=None, default_role: str = "read"):
    if default_role not in {"read", "write"}:
        raise ValueError("MCP role must be read or write")
    # Load operator settings for discovery. Database access remains lazy.
    if service is None:
        service = Service()
    publication = service.config.get("publication_enabled") is True
    review = (
        "Use research_finalize_trusted only for expressly authorized independent publication. "
        "Follow the job with research_publication_status and verify current proof before "
        "research_compile. " if publication else ""
    )
    server = MCPServer("mongodb-research-library", instructions=(
        "Search the library broadly and narrowly before new research. Read exact concepts, "
        "frontiers, sources and peer seeds; preserve their qualification and provenance. "
        "Mutations require a write capability, current revisions and owned research leases. "
        "Keep lease tokens private. Use the same owner label on acquire, renew, release and "
        "finalize. Remote owners are namespaced mcp:. research_finalize saves sourced research "
        "directly and completes its queue row. Claim validation is a separate later task. "
        f"{review}"
        "Caller-authored verdicts do not change claim qualification. "
        "Use research_run_* for durable MongoDB checkpoints, coverage and continuation; "
        "use research_artifact_* for immutable working files and compiled outputs. "
        "A run lease coordinates a run and does not replace per-concept research leases. "
        "No tool accepts shell commands, local file paths or raw MongoDB pipelines."
    ))

    def invoke(operation: str, arguments: dict) -> dict:
        principal = AUTH.get() or Principal(default_role, "stdio-" + default_role)
        return service.dispatch(operation, _remote_owner(arguments),
                                role=principal.role, actor=principal.actor)

    def tool(*, read_only=True, destructive=False):
        def register(function):
            @wraps(function)
            async def call(*args, **kwargs):
                try:
                    return await asyncio.to_thread(function, *args, **kwargs)
                except Exception as exc:
                    raise ValueError(public_error(exc)) from None
            return server.tool(structured_output=True, annotations={
                "readOnlyHint": read_only, "destructiveHint": destructive,
                "idempotentHint": read_only,
            })(call)
        return register

    @tool(read_only=False)
    def research_writer_grant(name: str, credential_id: str, valid_days: int = 7) -> dict[str, Any]:
        """Enroll a recipient's public SHA-256 fingerprint using the provisioning capability."""
        return invoke("writer_grant", {"name": name, "credential_id": credential_id,
                                       "valid_days": valid_days})

    @tool(read_only=False, destructive=True)
    def research_writer_revoke(credential_id: str) -> dict[str, Any]:
        """Revoke a single writer credential using the provisioning capability."""
        return invoke("writer_revoke", {"credential_id": credential_id})

    @tool()
    def research_status() -> dict[str, Any]:
        """Report managed corpus counts, graph revision and active lease count."""
        return invoke("status", {})

    @tool()
    def research_concept_get(concept_id: str, revision: int | None = None) -> dict[str, Any]:
        """Read one current concept or an immutable historical revision."""
        return invoke("concept_get", {"concept_id": concept_id, "revision": revision})

    @tool()
    def research_concept_list(filters: dict | None = None, after: str = "",
                              limit: int = 100) -> dict[str, Any]:
        """Page the complete concept inventory without a hidden score floor."""
        return invoke("concept_list", {"filters": filters, "after": after, "limit": limit})

    @tool()
    def research_history(concept_id: str, after: str = "", limit: int = 100) -> dict[str, Any]:
        """Page immutable concept revision metadata."""
        return invoke("concept_history", {"concept_id": concept_id, "after": after, "limit": limit})

    @tool()
    def research_search(query: str, mode: str = "hybrid", scope_ids: list[str] | None = None,
                        topic_id: str = "", breadth: str = "broad",
                        top: int = 10) -> dict[str, Any]:
        """Find duplicate/related work with broad or narrow semantic and keyword retrieval."""
        return invoke("search", {"query": query, "mode": mode, "scope_ids": scope_ids,
                                "topic_id": topic_id, "breadth": breadth, "top": top})

    @tool()
    def research_related(concept_id: str, depth: int = 2, after: str = "",
                         limit: int = 100) -> dict[str, Any]:
        """Traverse a bounded topic neighborhood with explicit pagination."""
        return invoke("related", {"concept_id": concept_id, "depth": depth,
                                 "after": after, "limit": limit})

    @tool()
    def research_frontier(topic_id: str = "", scored: str = "all", after: str = "",
                          limit: int = 100) -> dict[str, Any]:
        """Page scored, unscored, skipped and held frontier concepts."""
        return invoke("frontier", {"topic_id": topic_id, "scored": scored,
                                  "after": after, "limit": limit})

    @tool()
    def research_incomplete(topic_id: str = "", after: str = "",
                            limit: int = 100) -> dict[str, Any]:
        """Page incomplete concepts with explicit evidence/scope/projection reasons."""
        return invoke("incomplete", {"topic_id": topic_id, "after": after, "limit": limit})

    @tool()
    def research_peer_seeds(concept_id: str, limit: int = 8) -> dict[str, Any]:
        """Get terminology-rich peer leads with exact revisions and source qualification."""
        return invoke("peer_seeds", {"concept_id": concept_id, "limit": limit})

    @tool()
    def research_source_lookup(url: str) -> dict[str, Any]:
        """Resolve one exact normalized URL to source metadata/revision without a body or write."""
        return invoke("source_lookup", {"url": url})

    @tool()
    def research_source_get(source_id: str, snapshot_sha256: str = "", offset: int = 0,
                            max_chars: int = 16000) -> dict[str, Any]:
        """Read bounded source metadata or a pinned immutable text snapshot."""
        return invoke("source_get", {"source_id": source_id, "snapshot_sha256": snapshot_sha256,
                                    "offset": offset, "max_chars": max_chars})

    @tool()
    def research_queue_list(filters: dict | None = None, after: str = "",
                            limit: int = 100) -> dict[str, Any]:
        """List research queue state, including ownership, holds and continuation."""
        return invoke("queue_list", {"filters": filters, "after": after, "limit": limit})

    @tool()
    def research_lease_list() -> dict[str, Any]:
        """Inspect holders and fences without exposing lease tokens or token hashes."""
        return invoke("lease_list", {})

    @tool(read_only=False)
    def research_concept_create(name: str, slug: str | None = None, description: str = "",
                                aliases: list[str] | None = None, terms: list[str] | None = None,
                                request_id: str = "") -> dict[str, Any]:
        """Create an unverified concept/frontier record after deduplication."""
        return invoke("concept_create", {"name": name, "slug": slug, "description": description,
                                        "aliases": aliases, "terms": terms, "request_id": request_id})

    @tool(read_only=False)
    def research_concept_update(concept_id: str, patch: dict, expected_revision: int,
                                lease_token: str, request_id: str = "") -> dict[str, Any]:
        """CAS-update an owned draft; changed facts invalidate stale qualification."""
        return invoke("concept_update", {"concept_id": concept_id, "patch": patch,
                                        "expected_revision": expected_revision,
                                        "lease_token": lease_token, "request_id": request_id})

    @tool(read_only=False, destructive=True)
    def research_concept_delete(concept_id: str, expected_revision: int, lease_token: str,
                                request_id: str = "") -> dict[str, Any]:
        """Create a versioned tombstone; linked endpoints must first be safely unlinked."""
        return invoke("concept_delete", {"concept_id": concept_id,
                                        "expected_revision": expected_revision,
                                        "lease_token": lease_token, "request_id": request_id})

    @tool(read_only=False, destructive=True)
    def research_claim_mutate(concept_id: str, action: str, claim: dict | None = None,
                              lineage_id: str = "", expected_revision: int | None = None,
                              lease_token: str = "", request_id: str = "") -> dict[str, Any]:
        """Add/update/replace/remove a claim while retaining lineage and immutable versions."""
        return invoke("claim_mutate", {"concept_id": concept_id, "action": action, "claim": claim,
                                      "lineage_id": lineage_id,
                                      "expected_revision": expected_revision,
                                      "lease_token": lease_token, "request_id": request_id})

    @tool(read_only=False)
    def research_source_put(url: str, text: str | None = None, metadata: dict | None = None,
                            expected_revision: int | None = None,
                            request_id: str = "") -> dict[str, Any]:
        """Version source metadata/text; retain all pinned prior snapshots."""
        return invoke("source_put", {"url": url, "text": text, "metadata": metadata,
                                     "expected_revision": expected_revision,
                                     "request_id": request_id})

    @tool(read_only=False, destructive=True)
    def research_source_delete(source_id: str, expected_revision: int,
                               request_id: str = "") -> dict[str, Any]:
        """Retire a source without erasing evidence snapshots referenced by research."""
        return invoke("source_delete", {"source_id": source_id,
                                        "expected_revision": expected_revision,
                                        "request_id": request_id})

    @tool(read_only=False, destructive=True)
    def research_source_link(concept_id: str, action: str, source_ref: dict,
                             expected_revision: int, lease_token: str,
                             request_id: str = "") -> dict[str, Any]:
        """Add/update/remove a concept source link with claim invalidation."""
        return invoke("source_link", {"concept_id": concept_id, "action": action,
                                      "source_ref": source_ref,
                                      "expected_revision": expected_revision,
                                      "lease_token": lease_token, "request_id": request_id})

    @tool(read_only=False, destructive=True)
    def research_relation_mutate(concept_id: str, target_id: str, relation: str, action: str,
                                 expected_revisions: dict, lease_tokens: dict,
                                 request_id: str = "") -> dict[str, Any]:
        """Atomically edit reciprocal family relations under all affected leases/revisions."""
        return invoke("relation_mutate", {"concept_id": concept_id, "target_id": target_id,
                                          "relation": relation, "action": action,
                                          "expected_revisions": expected_revisions,
                                          "lease_tokens": lease_tokens, "request_id": request_id})

    @tool(read_only=False)
    def research_lease_acquire(concept_ids: list[str], owner: str, ttl_seconds: int = 900,
                               run_id: str = "", request_id: str = "") -> dict[str, Any]:
        """Atomically reserve concepts; heartbeat and preserve returned private tokens."""
        return invoke("lease_acquire", {"concept_ids": concept_ids, "owner": owner,
                                        "ttl_seconds": ttl_seconds, "run_id": run_id,
                                        "request_id": request_id})

    @tool(read_only=False)
    def research_lease_renew(concept_ids: list[str], tokens: dict, owner: str,
                             ttl_seconds: int = 900, request_id: str = "") -> dict[str, Any]:
        """Renew only matching live owners/tokens, retaining fencing checks."""
        return invoke("lease_renew", {"concept_ids": concept_ids, "tokens": tokens,
                                      "owner": owner, "ttl_seconds": ttl_seconds,
                                      "request_id": request_id})

    @tool(read_only=False)
    def research_lease_release(concept_ids: list[str], tokens: dict,
                               owner: str, request_id: str = "") -> dict[str, Any]:
        """Release only the caller's matching concept leases."""
        return invoke("lease_release", {"concept_ids": concept_ids, "tokens": tokens, "owner": owner,
                                        "request_id": request_id})

    @tool(read_only=False, destructive=True)
    def research_queue_put(concept_id: str, action: str = "enqueue",
                            metadata: dict | None = None, expected_revision: int | None = None,
                            lease_token: str = "", request_id: str = "") -> dict[str, Any]:
        """Version queue changes without dispatching research or clearing protected STOP holds."""
        return invoke("queue_put", {"concept_id": concept_id, "action": action,
                                    "metadata": metadata, "expected_revision": expected_revision,
                                    "lease_token": lease_token, "request_id": request_id})

    @tool(read_only=False)
    def research_finalize(concept_id: str, expected_revision: int, lease_token: str,
                           owner: str, request_id: str = "") -> dict[str, Any]:
        """Save already-sourced research and complete its queue row. Claim review happens separately."""
        return invoke("publish", {"concept_id": concept_id, "expected_revision": expected_revision,
                                  "lease_token": lease_token, "owner": owner,
                                  "request_id": request_id})

    if publication:
        @tool(read_only=False)
        def research_finalize_trusted(concept_id: str, expected_revision: int, lease_token: str,
                                      owner: str, request_id: str) -> dict[str, Any]:
            """Submit an owned revision for authorized independent review, which can incur cost.

            Reuse the request ID on retry. Check research_publication_status with the returned
            _id. A queued job does not confer verification. Use research_finalize for a plain save.
            """
            return invoke("publish_trusted", {"concept_id": concept_id,
                "expected_revision": expected_revision, "lease_token": lease_token,
                "owner": owner, "request_id": request_id})

    @tool()
    def research_publication_status(job_id: str) -> dict[str, Any]:
        """Read redacted status of a trusted publication job."""
        return invoke("publication_status", {"job_id": job_id})

    @tool()
    def research_run_get(run_id: str, revision: int | None = None) -> dict[str, Any]:
        """Read a Mongo research run or its immutable checkpoint version; never lease secrets."""
        return invoke("run_get", {"run_id": run_id, "revision": revision})

    @tool()
    def research_run_list(mode: str = "", status: str = "", after: str = "",
                          limit: int = 100, pipeline_run_id: str = "", stage: str = "") -> dict[str, Any]:
        """Page saved runs or a specific pipeline stage queue without starting work."""
        return invoke("run_list", {"mode": mode, "status": status, "after": after, "limit": limit,
                                   "pipeline_run_id": pipeline_run_id, "stage": stage})

    @tool()
    def research_run_ledger(run_id: str, kind: str = "", after: str = "",
                            limit: int = 100) -> dict[str, Any]:
        """Page all coverage, question, pass, round, selection and attempt records."""
        return invoke("run_ledger", {"run_id": run_id, "kind": kind, "after": after, "limit": limit})

    @tool()
    def research_artifact_get(artifact_id: str, offset: int = 0,
                              max_chars: int = 16000) -> dict[str, Any]:
        """Read immutable hash-verified artifact text using Unicode character offsets."""
        return invoke("artifact_get", {"artifact_id": artifact_id, "offset": offset,
                                       "max_chars": max_chars})

    @tool()
    def research_artifact_list(run_id: str, kind: str = "", after: str = "",
                               limit: int = 100) -> dict[str, Any]:
        """Page current artifact heads with their immutable IDs and source qualification."""
        return invoke("artifact_list", {"run_id": run_id, "kind": kind,
                                        "after": after, "limit": limit})

    @tool()
    def research_artifact_search(query: str, mode: str = "hybrid", run_id: str = "",
                                 top: int = 10) -> dict[str, Any]:
        """Search indexed artifact bodies; report actual semantic and keyword coverage."""
        return invoke("artifact_search", {"query": query, "mode": mode,
                                          "run_id": run_id, "top": top})

    @tool(read_only=False)
    def research_run_create(mode: str, subject: str, prompt: str, owner: str,
                            options: dict | None = None, scope: dict | None = None,
                            request_id: str = "") -> dict[str, Any]:
        """Create a durable Mongo-first run and return its private coordinator lease."""
        return invoke("run_create", {"mode": mode, "subject": subject, "prompt": prompt,
                                     "owner": owner, "options": options, "scope": scope,
                                     "request_id": request_id})

    @tool(read_only=False)
    def research_run_checkpoint(run_id: str, patch: dict, expected_revision: int,
                                lease_token: str, owner: str, request_id: str = "") -> dict[str, Any]:
        """CAS-save a run. Finishing owned saved_research pins also queues independent frontier expansion."""
        return invoke("run_checkpoint", {"run_id": run_id, "patch": patch,
            "expected_revision": expected_revision, "lease_token": lease_token,
            "owner": owner, "request_id": request_id})

    @tool(read_only=False)
    def research_run_item_put(run_id: str, key: str, kind: str, data: dict,
                              expected_revision: int, lease_token: str, owner: str,
                              request_id: str = "") -> dict[str, Any]:
        """Version one exhaustive ledger row; its run-local CVS never changes global eligibility."""
        return invoke("run_item_put", {"run_id": run_id, "key": key, "kind": kind, "data": data,
            "expected_revision": expected_revision, "lease_token": lease_token,
            "owner": owner, "request_id": request_id})

    @tool(read_only=False)
    def research_run_lease(run_id: str, action: str, owner: str, token: str = "",
                           ttl_seconds: int = 900, expected_revision: int | None = None,
                           request_id: str = "") -> dict[str, Any]:
        """Acquire, renew or release a run lease; concept leases remain separately required."""
        return invoke("run_lease", {"run_id": run_id, "action": action, "owner": owner,
            "token": token, "ttl_seconds": ttl_seconds, "expected_revision": expected_revision,
            "request_id": request_id})

    @tool(read_only=False)
    def research_artifact_put(run_id: str, name: str, kind: str, text: str,
                              expected_revision: int, lease_token: str, owner: str,
                              metadata: dict | None = None, request_id: str = "") -> dict[str, Any]:
        """Store an immutable draft artifact; caller labels cannot qualify its assertions."""
        return invoke("artifact_put", {"run_id": run_id, "name": name, "kind": kind,
            "text": text, "expected_revision": expected_revision, "lease_token": lease_token,
            "owner": owner, "metadata": metadata, "request_id": request_id})

    @tool(read_only=False)
    def research_artifact_index(run_id: str, artifact_ids: list[str], expected_revision: int,
                                lease_token: str, owner: str, request_id: str = "") -> dict[str, Any]:
        """Index artifact bodies and verify exact keyword/vector unit coverage without new research."""
        return invoke("artifact_index", {"run_id": run_id, "artifact_ids": artifact_ids,
            "expected_revision": expected_revision, "lease_token": lease_token,
            "owner": owner, "request_id": request_id})

    @tool(read_only=False)
    def research_compile(run_id: str, concept_ids: list[str], expected_revision: int,
                          lease_token: str, owner: str, rollup: bool = True,
                          request_id: str = "", manifest_ids: list[str] | None = None
                          ) -> dict[str, Any]:
        """Compile verified concepts, or roll up trusted manifest_ids with empty concept_ids."""
        return invoke("compile", {"run_id": run_id, "concept_ids": concept_ids,
            "expected_revision": expected_revision, "lease_token": lease_token,
            "owner": owner, "rollup": rollup, "request_id": request_id,
            **({"manifest_ids": manifest_ids} if manifest_ids is not None else {})})

    return server


class BearerAuth:
    """Authenticate before body parsing; bind each request's read/write context."""

    def __init__(self, app, read_token: str = "", write_token: str = "", *,
                 provision_token: str = "", resolve_writer=None):
        pairs = [(read_token, Principal("read", "mcp-reader")),
                 (write_token, Principal("write", "mcp-writer")),
                 (provision_token, Principal("provision", "mcp-provisioner"))]
        if not any(token for token, _ in pairs) and resolve_writer is None:
            raise ValueError("HTTP requires research-library capability tokens")
        self.tokens = []
        for token, principal in pairs:
            if not token:
                continue
            if (not isinstance(token, str) or not 32 <= len(token) <= 1024
                    or any(not 33 <= ord(c) <= 126 for c in token)):
                raise ValueError("Capability tokens must contain 32..1024 printable ASCII characters")
            self.tokens.append((("Bearer " + token).encode(), principal))
        if len({value for value, _ in self.tokens}) != len(self.tokens):
            raise ValueError("Research-library capability tokens must differ")
        self.resolve_writer = resolve_writer
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = {}
        for name, value in scope.get("headers", []):
            name = name.lower()
            if name in {b"authorization", b"host", b"origin"} and name in headers:
                await self._reject(send, 400, b'{"error":"ambiguous security header"}')
                return
            headers[name] = value
        supplied = headers.get(b"authorization", b"")
        principal = None
        for expected, candidate in self.tokens:
            if secrets.compare_digest(supplied, expected):
                principal = candidate
        if principal is None and self.resolve_writer is not None:
            credential_id = bearer_id(supplied)
            if credential_id:
                try:
                    actor = await asyncio.to_thread(self.resolve_writer, credential_id)
                except Exception:
                    await self._reject(send, 503, b'{"error":"writer verification unavailable"}')
                    return
                if actor is not None:
                    principal = Principal("write", actor)
        if principal is None:
            await self._reject(send, 401, b'{"error":"unauthorized"}')
            return
        # Authenticate before reading and cap memory before MCP JSON decoding.
        body, total = [], 0
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            value = message.get("body", b"")
            total += len(value)
            if total > MAX_REQUEST_BYTES:
                await self._reject(send, 413, b'{"error":"request too large"}')
                return
            body.append(value)
            if not message.get("more_body", False):
                break
        delivered = False

        async def bounded_receive():
            nonlocal delivered
            if delivered:
                return await receive()
            delivered = True
            return {"type": "http.request", "body": b"".join(body), "more_body": False}

        async def protected_send(message):
            if message["type"] == "http.response.start":
                message = {**message, "headers": [*message.get("headers", []),
                    (b"cache-control", b"no-store"), (b"x-content-type-options", b"nosniff")]}
            await send(message)

        context = AUTH.set(principal)
        try:
            await self.app(scope, bounded_receive, protected_send)
        finally:
            AUTH.reset(context)

    @staticmethod
    async def _reject(send, status, body):
        await send({"type": "http.response.start", "status": status, "headers": [
            (b"content-type", b"application/json"), (b"www-authenticate", b"Bearer"),
            (b"cache-control", b"no-store"), (b"x-content-type-options", b"nosniff"),
        ]})
        await send({"type": "http.response.body", "body": body})


def http_app(server, read_token="", write_token="", host="127.0.0.1",
             allowed_hosts=None, allowed_origins=None, *, provision_token="",
             named_writers=False, service=None):
    from mcp.server.transport_security import TransportSecurityMiddleware, TransportSecuritySettings
    from starlette.responses import JSONResponse
    from starlette.routing import Route
    security = TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=allowed_hosts or ["127.0.0.1", "localhost", "[::1]",
                                       "127.0.0.1:*", "localhost:*", "[::1]:*"],
        allowed_origins=allowed_origins or [],
    )
    if "stateless_http" in inspect.signature(server.streamable_http_app).parameters:
        app = server.streamable_http_app(stateless_http=True, json_response=True,
                                         host=host, transport_security=security)
    else:
        server.settings.stateless_http = True
        server.settings.json_response = True
        server.settings.transport_security = security
        app = server.streamable_http_app()
    if service is None and (named_writers or provision_token):
        raise ValueError("Named writer verification requires the serving research service")

    request_security = TransportSecurityMiddleware(security)

    async def manage_writer(request):
        principal = AUTH.get()
        if principal is None or principal.role != "provision":
            return JSONResponse({"error": "writer provisioning capability required"}, status_code=403)
        is_grant = request.method == "POST"
        invalid = await request_security.validate_request(request, is_post=is_grant)
        if invalid is not None:
            return invalid
        try:
            if is_grant:
                arguments = await request.json()
                if not isinstance(arguments, dict) or set(arguments) - {
                        "name", "credential_id", "valid_days"}:
                    raise ValueError("Unexpected enrollment fields")
                operation = "writer_grant"
            else:
                operation, arguments = "writer_revoke", dict(request.path_params)
            result = await asyncio.to_thread(service.dispatch, operation, arguments,
                                             role=principal.role, actor=principal.actor)
            return JSONResponse(result, status_code=201 if is_grant else 200)
        except Conflict as exc:
            return JSONResponse({"error": public_error(exc)}, status_code=409)
        except KeyError as exc:
            return JSONResponse({"error": public_error(exc)}, status_code=404)
        except (TypeError, ValueError) as exc:
            return JSONResponse({"error": public_error(exc)}, status_code=400)
        except Exception:
            return JSONResponse({"error": "writer registry unavailable"}, status_code=503)

    app.routes.extend([
        Route("/v1/writers", manage_writer, methods=["POST"]),
        Route("/v1/writers/{credential_id}", manage_writer, methods=["DELETE"]),
    ])

    def resolve_writer(credential_id):
        return service.writers.authenticate(credential_id)

    return BearerAuth(app, read_token, write_token, provision_token=provision_token,
                      resolve_writer=resolve_writer if named_writers or provision_token else None)


def run_server(*, env_file=None, transport="stdio", host="127.0.0.1", port=8767,
               allow_remote=False, role="read"):
    load_environment(env_file)
    if transport == "stdio":
        create_server(default_role=role).run(transport="stdio")
        return
    try:
        loopback = host == "localhost" or ipaddress.ip_address(host).is_loopback
    except ValueError:
        loopback = False
    if not loopback and not allow_remote:
        raise ValueError("Non-loopback binding requires --allow-remote and a protected TLS endpoint")
    hosts = [x.strip() for x in os.environ.get("RESEARCH_LIBRARY_ALLOWED_HOSTS", "").split(",")
             if x.strip()]
    origins = [x.strip() for x in os.environ.get("RESEARCH_LIBRARY_ALLOWED_ORIGINS", "").split(",")
               if x.strip()]
    service = Service()
    app = http_app(create_server(service), os.environ.get("RESEARCH_LIBRARY_READ_TOKEN", ""),
                   os.environ.get("RESEARCH_LIBRARY_WRITE_TOKEN", ""), host,
                   hosts or None, origins, service=service,
                   provision_token=os.environ.get("RESEARCH_LIBRARY_PROVISION_TOKEN", ""),
                   named_writers=os.environ.get("RESEARCH_LIBRARY_NAMED_WRITERS") == "1")
    import uvicorn
    uvicorn.run(app, host=host, port=port, log_level="warning", access_log=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file")
    parser.add_argument("--transport", choices=("stdio", "streamable-http"), default="stdio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8767)
    parser.add_argument("--allow-remote", action="store_true")
    parser.add_argument("--role", choices=("read", "write"), default="read",
                        help="Stdio capability only; HTTP capability comes from its token")
    args = parser.parse_args()
    try:
        run_server(**vars(args))
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
