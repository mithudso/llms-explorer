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

What names a row stays as it is and is counted under ``left``: a ledger key, a file's name, kind
and metadata, a field name, and every source. Use ``purge-rows`` for those.

It reads first and reports what it would mask. It writes only with ``apply=True``, and then it
first appends each original text with its place to ``journal_file``, a private file that makes
the change reversible. The phrases are never stored in the library, logged or returned.
"""
from __future__ import annotations

import json
import os
import secrets
import time

from .artifact_search import ArtifactSearch
from .models import CHUNK_BYTES, MANAGED_BY, Conflict, digest
from .purge import _collection, _scan
from .purge_rows import CONCEPT_ROWS, SOURCE_OWNED, _stored
from .runs import ResearchRunStore
from .terms import _paths, compile_terms

SCHEMA = "research-redaction/v1"
ACTOR = "local-redaction"
# One mask letter for each UTF-8 width, so that a mask keeps both counts.
MASKS = {1: "x", 2: "×", 3: "╳", 4: "\U0001d5d1"}
# Rows that are masked whole, with the fields that name or seal a row and so stay as they are,
# and the field that names the row's run.
ROWS = (
    ("runs", ("_id", "managed_by", "schema"), "_id"),
    ("run_versions", ("_id", "managed_by", "schema", "run_id", "content_sha256"), "run_id"),
    ("run_items", ("_id", "managed_by", "run_id", "key"), "run_id"),
    ("item_versions", ("_id", "managed_by", "run_id", "item_id", "key", "content_sha256"),
     "run_id"),
    ("receipts", ("_id", "managed_by", "request_sha256"), None),
)
# A stored revision is sealed with the hash of the row it was made from.
SEALED = {"run_versions": "run_id", "item_versions": "item_id"}
# Rows whose text names a file. A file's name is part of its identity.
FILE_ROWS = ("artifacts", "artifact_heads")
BODY_PAGE = 8
ATTEMPTS = 4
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


def _masked(value, matcher, found, path=""):
    """A copy of a stored value with every phrase masked; ``found`` gains each original text."""
    if isinstance(value, str):
        masked, hits = _swap(value, matcher)
        found.extend({"path": path or ".", **hit} for hit in hits)
        return masked
    if isinstance(value, dict):
        return {key: _masked(item, matcher, found, f"{path}.{key}" if path else str(key))
                for key, item in value.items()}
    if isinstance(value, list):
        return [_masked(item, matcher, found, f"{path}[{index}]")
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
        self.path, self.stream = path, None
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
        for entry in found:
            self.stream.write(json.dumps({"collection": collection, "id": identity, **entry},
                                         ensure_ascii=False) + "\n")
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
    for name, fixed, owner in ROWS:
        collection, rows = _collection(store, name), 0
        for row in _stored(store, name, names):
            rid = row.get(owner) if owner else None
            if rid in skip:
                continue
            if _holds({key: row[key] for key in fixed if key in row}, matcher):
                state["left"]["ledger keys"] = state["left"].get("ledger keys", 0) + 1
            if _named(row, matcher):
                state["left"]["field names"] = state["left"].get("field names", 0) + 1
            found = []
            masked = {key: _masked(value, matcher, found, key)
                      for key, value in row.items() if key not in fixed}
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
            # A run can be saved again while this reads; such a run is left for the next pass.
            guard = {"revision": row["revision"]} if name == "runs" else {}
            written = _retry(lambda: collection.update_one(
                store._owned({"_id": row["_id"], **guard}), {"$set": changed}))
            if written.matched_count != 1:
                rows -= 1
                state["changed_meanwhile"] += 1
        if rows:
            state["masked"][name] = rows
        _note(f"redact-rows: {name} read, {rows} rows hold a phrase")


def _file(store, runs, search, manifest, matcher, apply, journal, state):
    """Mask one file body, the parts of it that changed and the search units made from them."""
    aid = manifest["_id"]
    try:
        manifest, body = runs._artifact_text(aid)
    except (Conflict, KeyError):
        state["unreadable_files"] += 1
        return
    masked, found = _swap(body, matcher)
    if not found:
        return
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
    # Replace exactly the search units whose text changed, and only where the file was indexed.
    scope = store._owned({"run_id": manifest["run_id"], "artifact_id": aid})
    indexed = {row["_id"] for row in search.collection.find(scope, {"_id": 1})}
    before = {row["unit_index"]: row["_id"] for row in search._units(manifest, body)}
    after = {row["unit_index"]: row for row in search._units(manifest, masked)}
    swaps = [(before[index], row) for index, row in after.items()
             if before[index] != row["_id"] and before[index] in indexed]
    if apply:
        _write_file(store, runs, search, manifest, raw, parts, fresh, swaps, found, journal)
    # Counted once the file is written, so that a repeated attempt is not counted twice.
    state["files"] += 1
    state["places"] += len(found)
    state["parts"] += len(fresh)
    state["bytes"] += sum(row["byte_count"] for row in fresh.values())
    state["units"] += len(swaps)
    state["unit_characters"] += sum(row["char_count"] for _, row in swaps)
    state["trusted"] += manifest.get("trusted_provenance") is not False
    state["runs"].add(manifest["run_id"])


def _write_file(store, runs, search, manifest, raw, parts, fresh, swaps, found, journal):
    aid = manifest["_id"]
    journal.write("artifacts", aid, found)
    chunks = runs.artifact_chunks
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
        runs.artifacts.update_one(store._owned({"_id": aid}),
            {"$set": {"chunks": parts, "redaction": redaction}}, session=session)
        if swaps:
            search.collection.delete_many(
                store._owned({"_id": {"$in": [old for old, _ in swaps]}}), session=session)
            search.collection.insert_many([row for _, row in swaps], session=session)
        # A part is stored once by its content: keep one that another file still lists.
        dropped = sorted(set(manifest["chunks"]) - set(parts))
        kept = {cid for other in runs.artifacts.find(
            store._owned({"chunks": {"$in": dropped}}), {"chunks": 1}, session=session)
            for cid in other.get("chunks", [])}
        free = [cid for cid in dropped if cid not in kept]
        if free:
            chunks.delete_many(store._owned({"_id": {"$in": free}}), session=session)
    store._tx(swap)


def _files(store, matcher, apply, journal, skip, state):
    runs = ResearchRunStore(store)
    search = ArtifactSearch(runs)
    read = 0
    for manifest in _scan(runs.artifacts, store._owned(), {"_id": 1, "run_id": 1}):
        if manifest.get("run_id") in skip:
            continue
        try:
            _retry(lambda: _file(store, runs, search, manifest, matcher, apply, journal, state))
        except Conflict:
            state["changed_meanwhile"] += 1
        read += 1
        if read % 100 == 0:
            _note(f"redact-rows: {read} files read, {state['files']} hold a phrase")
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
    snapshots = _collection(store, "snapshot_chunks")
    bodies = (sum(1 for row in _scan(snapshots, store._owned(), None, BODY_PAGE)
                  if _holds(row, matcher)) if snapshots.name in names else 0)
    for label, count in (("file names and labels", files), ("source rows", sources),
                         ("source bodies", bodies), ("concept rows", concepts)):
        if count:
            left[label] = count


def redact_rows(store, terms, apply=False, include_held=False, journal_file=None,
                actor="local-admin"):
    """Mask every private phrase inside research runs in place, or report what would change."""
    matcher = compile_terms(terms)
    if not all(isinstance(flag, bool) for flag in (apply, include_held)):
        raise ValueError("Redaction switches must be true or false")
    if any(matcher.search(matcher.sub(_mask, " ".join(str(term).split()))) for term in terms):
        raise ValueError("A private phrase cannot be written with the mask letter alone")
    if apply and not journal_file:
        raise ValueError("Masking needs journal_file, a private file for the original text")
    skip = set() if include_held else _held_runs(store)
    state = {"masked": {}, "left": {}, "runs": set(), "places": 0, "files": 0,
             "parts": 0, "bytes": 0, "units": 0, "unit_characters": 0, "trusted": 0,
             "unreadable_files": 0, "changed_meanwhile": 0, "files_read": 0}
    journal = _Journal(journal_file if apply else None)
    try:
        _rows(store, matcher, apply, journal, skip, state)
        _files(store, matcher, apply, journal, skip, state)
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
