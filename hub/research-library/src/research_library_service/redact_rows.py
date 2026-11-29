"""Owner-local masking of private phrases inside research runs; never a remote operation surface.

``purge-rows`` erases a run that holds a phrase, with its saved progress. This keeps the run and
masks the phrase where the run stores it: the run and each stored revision, its ledger items and
their revisions, the receipts kept for retried requests, each file body and the search units
made from that body.

A mask is as long as the text it replaces, in characters and in UTF-8 bytes, and it keeps white
space. So a file keeps its size, every byte offset recorded about it stays right, and its parts
and search units keep their boundaries. Only the parts and the search units that held a phrase
are written again.

A file is named by the hash of its original body, and other records refer to it by that name.
The name stays. The file's row gains ``redaction``, which holds the hash of the body now stored.
A publisher's or a compiler's own check of a masked file no longer passes, which is correct:
the file is no longer what they wrote.

What names a row stays as it is and is counted under ``left``: a ledger key, an owner label, a
file's name, kind and metadata, a field name, and every source. A receipt's copy of such a name
stays too, so that a retried request still gets an answer that works. Use ``purge-rows`` for
those.

Run it while nothing archives or publishes files. A run that is saved, or a file that is indexed,
while this reads is counted under ``changed_meanwhile`` or is put right by the next pass, so
run it until a pass masks nothing.

It reads first and reports what it would mask. It writes only with ``apply=True``, and then it
first appends each original text with its place to ``journal_file``, a private file that makes
the change reversible. The phrases are never stored in the library, logged or returned.
"""
from __future__ import annotations

import json
import os
import secrets
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from .artifact_search import UNIT_SCHEMA, ArtifactSearch
from .models import CHUNK_BYTES, MANAGED_BY, Conflict, digest
from .purge import _collection, _scan
from .purge_rows import CONCEPT_ROWS, SOURCE_OWNED, _stored
from .queries import MODEL
from .runs import ResearchRunStore
from .terms import _paths, compile_terms

SCHEMA = "research-redaction/v1"
ACTOR = "local-redaction"
# One mask letter for each UTF-8 width, so that a mask keeps both counts.
MASKS = {1: "x", 2: "×", 3: "╳", 4: "\U0001d5d1"}
# Rows that are masked whole: the collection, the paths inside a row that name or seal something
# and so stay as they are, the field that names the row's run, and whether a writer can save the
# row again, in which case a change is bound to the revision that was read.
ROWS = (
    ("runs", ("_id", "managed_by", "schema", "owner"), "_id", True),
    ("run_versions", ("_id", "managed_by", "schema", "owner", "run_id", "content_sha256"),
     "run_id", False),
    ("run_items", ("_id", "managed_by", "run_id", "key"), "run_id", True),
    ("item_versions", ("_id", "managed_by", "run_id", "item_id", "key", "content_sha256"),
     "run_id", False),
    # A receipt answers a retried request. Its copies of a lease, an owner label, a ledger key
    # and a file's name must stay equal to the rows they copy, or that answer would not work.
    ("receipts", ("_id", "managed_by", "request_sha256", "request_id", "result.request_id",
                  "result.lease", "result.run.owner", "result.item.key", "result.artifact.name",
                  "result.artifact.kind", "result.artifact.metadata",
                  "result.artifact.trusted_provenance"), None, False),
)
# A stored revision is sealed with the hash of the row it was made from.
SEALED = {"run_versions": "run_id", "item_versions": "item_id"}
# Rows whose text names a file. A file's name is part of its identity.
FILE_ROWS = ("artifacts", "artifact_heads")
LEASE_ROWS = ("run_leases", "leases")
BODY_PAGE = 8
ATTEMPTS = 4
MAX_WORKERS = 16
# How many files are handed out at a time. A file is at most 8 MB, so this bounds memory.
FILE_BATCH = 64
# The command line sets this to report how far a long run is. It is given counts only.
PROGRESS = None


def _mask(match):
    return "".join(char if char.isspace() else MASKS[len(char.encode("utf-8", "surrogatepass"))]
                   for char in match.group())


def _swap(text, matcher):
    """The text with every phrase masked, and each original text with its place, in one read."""
    found = []

    def mask(match):
        found.append({"char": match.start(), "was": match.group()})
        return _mask(match)
    return matcher.sub(mask, text), found


def _masked(value, matcher, found, path, keep=(), kept=None):
    """A copy of a stored value with every phrase masked; ``found`` gains each original text.

    A value at one of the ``keep`` paths is returned as it is, and ``kept`` gains its path when
    it holds a phrase.
    """
    if path in keep:
        if _holds(value, matcher):
            kept.append(path)
        return value
    if isinstance(value, str):
        masked, hits = _swap(value, matcher)
        found.extend({"path": path, **hit} for hit in hits)
        return masked
    if isinstance(value, dict):
        return {key: _masked(item, matcher, found, f"{path}.{key}", keep, kept)
                for key, item in value.items()}
    if isinstance(value, list):
        return [_masked(item, matcher, found, f"{path}[{index}]", keep, kept)
                for index, item in enumerate(value)]
    return value


def _named(value, matcher):
    """True when a field name anywhere inside a stored value holds a phrase."""
    if isinstance(value, dict):
        return any(matcher.search(str(key)) or _named(item, matcher)
                   for key, item in value.items())
    if isinstance(value, list):
        return any(_named(item, matcher) for item in value)
    return False


def _holds(value, matcher):
    return next(_paths(value, matcher), None) is not None


def _note(text):
    if PROGRESS is not None:
        PROGRESS(text)


def _retry(work):
    """Run one bounded piece of work again after a lost connection."""
    for attempt in range(ATTEMPTS):
        try:
            return work()
        except Conflict:
            raise
        except Exception as exc:
            if not type(exc).__module__.startswith("pymongo") or attempt == ATTEMPTS - 1:
                raise
            time.sleep(5 * (attempt + 1) ** 2)


class _Journal:
    """Append-only private file of each original text and where it was."""

    def __init__(self, path):
        self.path, self.stream, self.lock = path, None, threading.Lock()
        if path is not None:
            if not isinstance(path, str) or not path or "\x00" in path:
                raise ValueError("journal_file must be a file path")
            flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0)
            descriptor = os.open(path, flags, 0o600)
            os.fchmod(descriptor, 0o600)
            self.stream = os.fdopen(descriptor, "a", encoding="utf-8")

    def write(self, collection, identity, found):
        if self.stream is None:
            return
        lines = "".join(json.dumps({"collection": collection, "id": identity, **entry},
                                   ensure_ascii=False) + "\n" for entry in found)
        # Files are masked by several workers; each file's lines stay together.
        with self.lock:
            self.stream.write(lines)
            self.stream.flush()
            os.fsync(self.stream.fileno())

    def close(self):
        if self.stream is not None:
            self.stream.close()


def _held_runs(store):
    return {row["_id"] for row in _scan(_collection(store, "run_leases"), store._owned(
        {"status": "held", "expires_at": {"$gt": store._now()}}), {"_id": 1})}


def _seal(name, row):
    """The hash of the row a stored revision was made from."""
    owner = SEALED[name]
    document = {key: value for key, value in row.items()
                if key not in {owner, "actor", "content_sha256"}}
    document["_id"] = row[owner]
    return digest(document)


def _rows(store, matcher, apply, journal, skip, state):
    """Mask the rows of every run, and the receipts."""
    names = set(store.database.list_collection_names())
    left = state["left"]
    for name, keep, owner, saved_again in ROWS:
        collection, rows = _collection(store, name), 0
        for row in _stored(store, name, names):
            rid = row.get(owner) if owner else None
            if rid in skip:
                continue
            found, kept = [], []
            masked = {key: _masked(value, matcher, found, key, keep, kept)
                      for key, value in row.items()}
            if kept:
                left["row names"] = left.get("row names", 0) + 1
            if _named(row, matcher):
                left["field names"] = left.get("field names", 0) + 1
            if not found:
                continue
            changed = {key: value for key, value in masked.items() if value != row[key]}
            if name in SEALED:
                changed["content_sha256"] = _seal(name, {**row, **changed})
            rows += 1
            state["places"] += len(found)
            if isinstance(rid, str):
                state["runs"].add(rid)
            if not apply:
                continue
            journal.write(name, row["_id"], found)
            # A writer can save the row again while this reads. Its newer row is not written
            # over: the row is counted and left for the next pass.
            guard = {"revision": row["revision"]} if saved_again else {}
            written = _retry(lambda: collection.update_one(
                store._owned({"_id": row["_id"], **guard}), {"$set": changed}))
            if written.matched_count != 1:
                rows -= 1
                state["changed_meanwhile"] += 1
        if rows:
            state["masked"][name] = rows
        _note(f"redact-rows: {name} read, {rows} rows hold a phrase")


def _unit_swaps(store, search, manifest, text, session=None):
    """The stored search units of a file that no longer match its text.

    Each comes with the unit that takes its place, or with nothing when that unit is already
    stored. A file that was never indexed gains no unit, and a unit made for another search
    model is left alone.
    """
    scope = store._owned({"run_id": manifest["run_id"], "artifact_id": manifest["_id"]})
    stored = list(search.collection.find(
        scope, {"_id": 1, "unit_index": 1, "schema": 1, "model": 1}, session=session))
    if not stored:
        return []
    present = {row["_id"] for row in stored}
    wanted = {row["unit_index"]: row for row in search._units(manifest, text)}
    swaps = []
    for row in stored:
        unit = wanted.get(row.get("unit_index"))
        if (unit is None or unit["_id"] == row["_id"] or row.get("schema") != UNIT_SCHEMA
                or row.get("model") != MODEL):
            continue
        swaps.append((row["_id"], None if unit["_id"] in present else unit))
        present.add(unit["_id"])
    return swaps


def _file(store, runs, search, manifest, matcher, apply, journal):
    """Mask one file body, the parts of it that changed and the search units made from them.

    Returns what was done as counts, or nothing for a file that needs no change.
    """
    aid = manifest["_id"]
    try:
        manifest, body = runs._artifact_text(aid)
    except (Conflict, KeyError):
        return {"unreadable_files": 1}
    masked, found = _swap(body, matcher)
    # A file that was indexed while an earlier pass masked it can still have units of its old
    # text. They are looked for in every file that was masked before.
    if not found and "redaction" not in manifest:
        return None
    raw = masked.encode("utf-8")
    if len(raw) != manifest["byte_count"] or len(masked) != len(body):
        raise ValueError("A mask changed the length of a file")
    parts, fresh = [], {}
    for index, start in enumerate(range(0, len(raw), CHUNK_BYTES)):
        piece = raw[start:start + CHUNK_BYTES]
        cid = "chunk:" + digest(piece)
        parts.append(cid)
        if cid != manifest["chunks"][index]:
            fresh[cid] = {"_id": cid, "managed_by": MANAGED_BY, "data": piece,
                          "byte_count": len(piece), "sha256": digest(piece)}
    swaps = _unit_swaps(store, search, manifest, masked)
    if not found and not swaps:
        return None
    if apply:
        swaps = _write_file(store, runs, search, manifest, masked, raw, parts, fresh, found,
                            journal)
    done = {"units": len(swaps), "run": manifest["run_id"],
            "unit_characters": sum(unit["char_count"] for _, unit in swaps if unit)}
    if found:
        done.update(files=1, places=len(found), parts=len(fresh),
                    bytes=sum(row["byte_count"] for row in fresh.values()),
                    trusted=int(manifest.get("trusted_provenance") is not False))
    return done


def _write_file(store, runs, search, manifest, masked, raw, parts, fresh, found, journal):
    """Store a masked body and return the search units that were replaced."""
    aid = manifest["_id"]
    chunks = runs.artifact_chunks
    if found:
        journal.write("artifacts", aid, found)
        # A part is named by its content, so one written before a lost connection is found again.
        present = {row["_id"] for row in chunks.find({"_id": {"$in": sorted(fresh)}}, {"_id": 1})}
        missing = [row for cid, row in fresh.items() if cid not in present]
        if missing:
            chunks.insert_many(missing)
    previous = manifest.get("redaction") or {}
    redaction = {"schema": SCHEMA, "stored_utf8_sha256": digest(raw),
                 "places": previous.get("places", 0) + len(found), "at": store._date()}

    def swap(session):
        if runs.artifacts.find_one(store._owned({"_id": aid}), session=session) != manifest:
            raise Conflict("A file changed while it was being masked")
        if found:
            runs.artifacts.update_one(store._owned({"_id": aid}),
                {"$set": {"chunks": parts, "redaction": redaction}}, session=session)
        # Read inside the transaction, so that units indexed a moment ago are seen.
        swaps = _unit_swaps(store, search, manifest, masked, session)
        if swaps:
            search.collection.delete_many(
                store._owned({"_id": {"$in": [old for old, _ in swaps]}}), session=session)
            units = [unit for _, unit in swaps if unit]
            if units:
                search.collection.insert_many(units, session=session)
        # A part is stored once by its content: keep one that another file still lists.
        dropped = sorted(set(manifest["chunks"]) - set(parts))
        if dropped:
            kept = {cid for other in runs.artifacts.find(
                store._owned({"chunks": {"$in": dropped}}), {"chunks": 1}, session=session)
                for cid in other.get("chunks", [])}
            free = [cid for cid in dropped if cid not in kept]
            if free:
                chunks.delete_many(store._owned({"_id": {"$in": free}}), session=session)
        return swaps
    return store._tx(swap)


def _files(store, matcher, apply, journal, skip, state, workers):
    """Mask every file, several at a time: most of the time goes to waiting for the database."""
    runs = ResearchRunStore(store)
    search = ArtifactSearch(runs)

    def one(manifest):
        try:
            return _retry(lambda: _file(store, runs, search, manifest, matcher, apply, journal))
        except Conflict:
            return {"changed_meanwhile": 1}

    def count(done):
        for key, value in (done or {}).items():
            if key == "run":
                state["runs"].add(value)
            else:
                state[key] += value

    read, batch = 0, []

    def flush(pool):
        nonlocal read
        # The counts are added here, on one thread, in the order the files were read.
        for done in (pool.map(one, batch) if pool else map(one, batch)):
            count(done)
            read += 1
            if read % 100 == 0:
                _note(f"redact-rows: {read} files read, {state['files']} hold a phrase")
        batch.clear()

    pool = ThreadPoolExecutor(max_workers=workers) if workers > 1 else None
    try:
        for manifest in _scan(runs.artifacts, store._owned(), {"_id": 1, "run_id": 1}):
            if manifest.get("run_id") in skip:
                continue
            batch.append(manifest)
            if len(batch) >= FILE_BATCH:
                flush(pool)
        flush(pool)
    finally:
        if pool:
            pool.shutdown(wait=True, cancel_futures=True)
    state["files_read"] = read
    if state["files"]:
        state["masked"]["files"] = state["files"]
    if state["units"]:
        state["masked"]["search_units"] = state["units"]


def _left(store, matcher, state):
    """Count what holds a phrase and is not masked here, without changing it."""
    names = set(store.database.list_collection_names())
    left = state["left"]
    files = sum(1 for name in FILE_ROWS for row in _stored(store, name, names)
                if _holds(row, matcher))
    sources = sum(1 for name in ("sources", *SOURCE_OWNED)
                  for row in _stored(store, name, names) if _holds(row, matcher))
    concepts = sum(1 for name in CONCEPT_ROWS for row in _stored(store, name, names)
                   if _holds(row, matcher))
    leases = sum(1 for name in LEASE_ROWS for row in _stored(store, name, names)
                 if _holds(row, matcher))
    snapshots = _collection(store, "snapshot_chunks")
    bodies = (sum(1 for row in _scan(snapshots, store._owned(), None, BODY_PAGE)
                  if _holds(row, matcher)) if snapshots.name in names else 0)
    for label, count in (("file names and labels", files), ("lease rows", leases),
                         ("source rows", sources), ("source bodies", bodies),
                         ("concept rows", concepts)):
        if count:
            left[label] = count


def redact_rows(store, terms, apply=False, include_held=False, journal_file=None, workers=1,
                actor="local-admin"):
    """Mask every private phrase inside research runs in place, or report what would change."""
    matcher = compile_terms(terms)
    if not all(isinstance(flag, bool) for flag in (apply, include_held)):
        raise ValueError("Redaction switches must be true or false")
    if any(matcher.search(matcher.sub(_mask, " ".join(str(term).split()))) for term in terms):
        raise ValueError("A private phrase cannot be written with the mask letter alone")
    if type(workers) is not int or not 1 <= workers <= MAX_WORKERS:
        raise ValueError("workers must be 1..16")
    if apply and not journal_file:
        raise ValueError("Masking needs journal_file, a private file for the original text")
    skip = set() if include_held else _held_runs(store)
    state = {"masked": {}, "left": {}, "runs": set(), "places": 0, "files": 0,
             "parts": 0, "bytes": 0, "units": 0, "unit_characters": 0, "trusted": 0,
             "unreadable_files": 0, "changed_meanwhile": 0, "files_read": 0}
    journal = _Journal(journal_file if apply else None)
    try:
        _rows(store, matcher, apply, journal, skip, state)
        _files(store, matcher, apply, journal, skip, state, workers)
    finally:
        journal.close()
    _left(store, matcher, state)
    report = {"applied": apply, "terms": len(terms), "runs": len(state["runs"]),
              "masked": state["masked"], "places": state["places"],
              "files": {"read": state["files_read"], "parts_rewritten": state["parts"],
                        "bytes_rewritten": state["bytes"],
                        "search_unit_characters": state["unit_characters"],
                        "from_a_publisher_or_compiler": state["trusted"]},
              "left": state["left"],
              "skipped": {"runs_with_a_live_lease": len(skip),
                          "unreadable_files": state["unreadable_files"],
                          "changed_meanwhile": state["changed_meanwhile"]}}
    if not apply:
        return report
    if state["masked"]:
        # A listing that is being paged must notice that the runs changed.
        store.meta.update_one(store._owned({"_id": "run-catalog"}), {"$inc": {"revision": 1}})
    record = {"_id": "redact-rows:" + secrets.token_hex(16), "managed_by": MANAGED_BY,
              "kind": "redact-rows", "at": store._date(), "actor": str(actor)[:128],
              "runs": report["runs"], "masked": report["masked"], "places": report["places"],
              "files": report["files"], "left": report["left"], "skipped": report["skipped"],
              "include_held": include_held}
    store.meta.insert_one(record)
    return {**report, "audit_record": record["_id"], "journal": journal_file}
