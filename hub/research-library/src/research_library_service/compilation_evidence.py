"""Bulk verification scoped to one compiler check and its MongoDB snapshot."""
from __future__ import annotations

import re
from collections import deque

from .models import CHUNK_BYTES, MAX_SOURCE_BYTES, Conflict, canonical, concept_id, source_id

_PAGE_IDS = 128
_PAGE_BYTES = 8 * 1024 * 1024


def _fetch(store, collection, keys, session, projection=None, chunk_sizes=None):
    """Read each requested identity once and fail closed on incomplete pages."""
    keys = list(dict.fromkeys(keys))
    found = {}
    for start in range(0, len(keys), _PAGE_IDS):
        page = keys[start:start + _PAGE_IDS]
        query = store._owned({"_id": {"$in": page}})
        for row in collection.find(query, projection, session=session):
            key = row["_id"]
            if key not in page or key in found:
                raise Conflict("Unexpected bulk verification identity")
            if chunk_sizes is not None and (not isinstance(row["data"], bytes)
                                            or len(row["data"]) != chunk_sizes[key]):
                raise Conflict("Invalid source snapshot chunk")
            found[key] = row
    if len(found) != len(keys):
        raise Conflict("A required compiler input is missing or no longer managed")
    return found


def _spans(documents):
    for doc in documents:
        for claim in doc["claims"]:
            if not claim.get("deleted"):
                yield from claim["evidence"]
                for position in (claim.get("conflict") or {}).get("positions", []):
                    yield from position.get("evidence", [])


class _Evidence:
    """Read-only view for the existing claim and conflict-position validators."""

    def __init__(self, store, documents, session):
        self.store, self.session = store, session
        self.pending = deque()
        self.bodies = {}
        sources = set()
        for span in _spans(documents):
            sid, sha = span["source_id"], span["snapshot_sha256"]
            if sid != source_id(span["url"]) or not re.fullmatch(r"[0-9a-f]{64}", sha):
                raise Conflict("Invalid evidence source or snapshot identity")
            sources.add(sid)
            self.pending.append(f"{sid}@{sha}")
        self.sources = _fetch(store, store.sources, sources, session, {"url": 1, "deleted": 1})
        self.snapshots = _fetch(store, store.snapshots, self.pending, session, {
            "source_id": 1, "snapshot_sha256": 1, "url": 1, "bytes": 1, "chunks": 1})
        for key, snap in self.snapshots.items():
            size = snap["bytes"]
            if (type(size) is not int or not 0 <= size <= MAX_SOURCE_BYTES
                    or type(snap["chunks"]) is not int
                    or snap["chunks"] != max(1, (size + CHUNK_BYTES - 1) // CHUNK_BYTES)
                    or key != snap["source_id"] + "@" + snap["snapshot_sha256"]
                    or source_id(snap["url"]) != snap["source_id"]):
                raise Conflict("Invalid source snapshot metadata")

    def _load(self, key):
        # Look ahead in claim order, including repeated references across pages.
        # Always load the requested key even if validation order changes.
        self.bodies.clear()
        page = {key}
        size = self.snapshots[key]["bytes"]
        while self.pending:
            next_key = self.pending[0]
            if next_key not in page:
                extra = self.snapshots[next_key]["bytes"]
                if len(page) >= _PAGE_IDS or size + extra > _PAGE_BYTES:
                    break
                page.add(next_key)
                size += extra
            self.pending.popleft()
        sizes = {}
        for identity in page:
            snap = self.snapshots[identity]
            for number in range(snap["chunks"]):
                sizes[f"{identity}:{number}"] = min(CHUNK_BYTES, snap["bytes"] - number * CHUNK_BYTES)
        chunks = _fetch(self.store, self.store.snapshot_chunks, sizes, self.session,
                        {"data": 1}, chunk_sizes=sizes)
        for identity in page:
            snap = self.snapshots[identity]
            parts = (chunks[f"{identity}:{i}"]["data"] for i in range(snap["chunks"]))
            self.bodies[identity] = self.store._decode_snapshot(snap, snap["snapshot_sha256"], parts)

    def _source(self, sid, session=None, *, deleted=False):
        doc = self.sources[sid]
        if session is not self.session or (doc.get("deleted") and not deleted):
            raise Conflict("Compiler source is unavailable in this session")
        return doc

    def _snapshot_text(self, sid, checksum, session=None):
        if session is not self.session:
            raise Conflict("Compiler evidence must use the same session")
        key = f"{sid}@{checksum}"
        if key not in self.bodies:
            self._load(key)
        return self.bodies[key], self.snapshots[key]

    def _claim(self, slug, supplied, session, lineage):
        return self.store._claim(slug, supplied, session, lineage, reader=self)


def verified_documents(compiler, pins, session=None):
    """Return exactly the pinned full concepts after rechecking every evidence span."""
    try:
        ids = [concept_id(pin["concept_id"]) for pin in pins]
        if len(ids) != len(set(ids)):
            raise Conflict("Duplicate compiled concept pin")
        store = compiler.store
        docs = _fetch(store, store.concepts, ids, session)
        for pin in pins:
            if canonical(compiler._pin(docs[pin["concept_id"]])) != canonical(pin):
                raise Conflict("Compiled concept revision changed; start a new compilation request")
        evidence = _Evidence(store, docs.values(), session)
        for doc in docs.values():
            compiler._verify_document(doc, session, evidence=evidence)
        return docs
    except Conflict:
        raise
    except (KeyError, ValueError, TypeError, AttributeError) as exc:
        raise Conflict("Compiled concept or supporting evidence is invalid") from exc
