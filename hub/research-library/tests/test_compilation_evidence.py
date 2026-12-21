"""Family verification must retain the point reader's evidence guarantees."""
import copy
from collections import Counter

import pytest
from test_compilation import qualified
from test_store_core import Database

import research_library_service.compilation_evidence as bulk
from research_library_service.compilation import ResearchCompiler
from research_library_service.models import CHUNK_BYTES, Conflict, digest, source_id
from research_library_service.store import LibraryStore


@pytest.fixture
def compiler():
    return ResearchCompiler(LibraryStore(Database(), clock=lambda: 1000), None, None)


def _watch_reads(store, monkeypatch, session):
    counts = Counter()
    for collection in (store.concepts, store.sources, store.snapshots, store.snapshot_chunks):
        def read(query, *args, current=collection, original=collection.find, **kwargs):
            assert kwargs["session"] is session
            assert query["managed_by"] == store.managed_by
            assert 0 < len(query["_id"]["$in"]) <= bulk._PAGE_IDS
            counts[current.name] += 1
            return original(query, *args, **kwargs)

        monkeypatch.setattr(collection, "find", read)
        monkeypatch.setattr(collection, "find_one", lambda *a, **kw: pytest.fail("point read"))
    return counts


def test_large_family_batches_every_collection_in_one_session(compiler, monkeypatch):
    store = compiler.store
    template = qualified(store)
    claim = template["claims"][0]
    original = claim["evidence"][0]
    snapshot = store.snapshots.find_one({})
    chunk = store.snapshot_chunks.find_one({})
    docs = [{**template, "_id": f"c:topic-{i}", "slug": f"topic-{i}", "claims": []}
            for i in range(112)]
    sources, snapshots, chunks = [], [], []
    for i in range(708):
        doc = docs[i % len(docs)]
        url = f"https://example.org/sources/{i}"
        sid = source_id(url)
        key = sid + "@" + original["snapshot_sha256"]
        sources.append({"_id": sid, "managed_by": store.managed_by, "url": url})
        snapshots.append({**snapshot, "_id": key, "source_id": sid, "url": url})
        chunks.append({**chunk, "_id": key + ":0"})
        row = {**claim, "sources": [url], "lineage_id": f"lineage:{i}",
               "evidence": [{**original, "source_id": sid, "url": url}]}
        row["identity"] = store.claim_identity(doc["slug"], row)
        row["claim_id"] = "clm:" + digest(row["identity"])
        doc["claims"].append(row)
    store.concepts.insert_many(docs)
    store.sources.insert_many(sources)
    store.snapshots.insert_many(snapshots)
    store.snapshot_chunks.insert_many(chunks)
    pins = [compiler._pin(doc) for doc in reversed(docs)]
    with store.database.start_session() as session:
        counts = _watch_reads(store, monkeypatch, session)
        assert bulk.verified_documents(compiler, pins, session) == {d["_id"]: d for d in docs}
    assert counts == {"research_concepts": 1, "research_sources": 6,
                      "research_snapshots": 6, "research_snapshot_chunks": 6}


def test_direct_and_conflict_spans_use_full_historical_snapshots(compiler, monkeypatch):
    store = compiler.store
    doc = qualified(store)
    # The quote spans the byte boundary between two chunks.
    quote = "α🐘"
    prefix = "a" * (CHUNK_BYTES - 1)
    source = store.source_put("https://example.org/other", prefix + quote)
    store.source_put(source["url"], "new", expected_revision=1)
    alternative = {"url": source["url"], "source_id": source["_id"],
                   "snapshot_sha256": source["snapshot_sha256"], "start": len(prefix),
                   "end": len(prefix) + len(quote), "quote": quote, "extraction_status": "complete"}
    row = doc["claims"][0]
    row["conflict"] = {"positions": [{"evidence": [alternative, row["evidence"][0]]}]}
    row["identity"] = store.claim_identity(doc["slug"], row)
    row["claim_id"] = "clm:" + digest(row["identity"])
    store.concepts.replace_one({"_id": doc["_id"]}, doc)
    pins = [compiler._pin(doc)]
    assert compiler._verified(doc["_id"]) == doc
    with monkeypatch.context() as page:
        page.setattr(bulk, "_PAGE_BYTES", CHUNK_BYTES + len(quote.encode()))
        counts = _watch_reads(store, page, None)
        assert bulk.verified_documents(compiler, pins) == {doc["_id"]: doc}
        assert counts["research_snapshot_chunks"] == 3
    # Even a change outside the quoted span invalidates the complete snapshot.
    store.snapshot_chunks.update_one(
        {"_id": f"{source['_id']}@{source['snapshot_sha256']}:0"},
        {"$set": {"data": b"x" * (CHUNK_BYTES - 1) + quote.encode()[:1]}})
    with pytest.raises(Conflict):
        bulk.verified_documents(compiler, pins)


@pytest.mark.parametrize("damage", ["pin", "boolean", "duplicate", "unsupported", "quote", "identity",
                                    "foreign", "url", "missing", "size", "checksum", "chunks"])
def test_rejects_changed_or_incomplete_inputs_on_fresh_transaction(compiler, damage):
    store = compiler.store
    doc = qualified(store)
    pins = [compiler._pin(doc)]
    assert store._tx(lambda s: bulk.verified_documents(compiler, pins, s)) == {doc["_id"]: doc}
    if damage == "pin":
        store.concepts.update_one({}, {"$inc": {"revision": 1}})
    elif damage == "boolean":
        pins[0]["revision"] = True
    elif damage == "duplicate":
        pins.append(copy.deepcopy(pins[0]))
    elif damage in {"unsupported", "quote", "identity"}:
        claim = doc["claims"][0]
        if damage == "unsupported":
            claim["qualification"] = "unreviewed"
        elif damage == "identity":
            claim["claim_id"] = "clm:" + "a" * 64
        else:
            claim["evidence"][0]["quote"] = "forged"
            claim["identity"] = store.claim_identity(doc["slug"], claim)
            claim["claim_id"] = "clm:" + digest(claim["identity"])
        store.concepts.replace_one({"_id": doc["_id"]}, doc)
        pins = [compiler._pin(doc)]
    elif damage == "foreign":
        store.snapshot_chunks.update_one({}, {"$set": {"managed_by": "someone-else"}})
    elif damage == "url":
        store.sources.update_one({}, {"$set": {"url": "https://example.org/unrelated"}})
    elif damage == "missing":
        store.snapshots.delete_one({})
    elif damage == "size":
        store.snapshot_chunks.update_one({}, {"$set": {"data": b"short"}})
    elif damage == "checksum":
        store.snapshots.update_one({}, {"$set": {"snapshot_sha256": "0" * 64}})
    else:
        store.snapshots.update_one({}, {"$set": {"chunks": 999999999}})
    with pytest.raises(Conflict):
        store._tx(lambda s: bulk.verified_documents(compiler, pins, s))
