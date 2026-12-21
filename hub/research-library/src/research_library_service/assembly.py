"""Read-only inputs for a family assembled from existing compiler archives."""
from __future__ import annotations

import json

from .compilation_evidence import verified_documents
from .models import Conflict, concept_id, digest
from .runs import _identity


def _reference(artifact):
    return {"artifact_id": artifact["_id"], "name": artifact["name"],
            "body_utf8_sha256": artifact["body_utf8_sha256"],
            "byte_count": artifact["byte_count"]}


def manifest_scope(values):
    if not isinstance(values, list) or not 1 <= len(values) <= 512:
        raise ValueError("Assembly requires 1..512 concept manifest IDs")
    ids = sorted(_identity(value, "art:") for value in values)
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate concept manifest")
    return ids


def check_heads(runs, heads, session=None):
    """Compare the exact owning run, name and immutable identity in the write snapshot."""
    run_ids = {h["run_id"] for h in heads.values()}
    owners = {r["_id"]: r["revision"] for r in runs.runs.find(
        runs._owned({"_id": {"$in": sorted(run_ids)}}), {"revision": 1}, session=session)}
    if owners.keys() != run_ids:
        raise Conflict("A linked compiler run is no longer available")
    keys = list(heads)
    for offset in range(0, len(keys), 512):
        group = keys[offset:offset + 512]
        found = {h["_id"]: h for h in runs.artifact_heads.find(
            runs._owned({"_id": {"$in": group}}), session=session)}
        for key in group:
            actual = found.get(key)
            if (not actual or any(actual.get(k) != v for k, v in heads[key].items())
                    or type(actual.get("run_revision")) is not int
                    or not 1 <= actual["run_revision"] <= owners[actual["run_id"]]):
                raise Conflict("A linked compiler artifact is no longer the current trusted head")


def _remember(heads, item):
    rid, name = item["run_id"], item["name"]
    if item.get("redaction") is not None:
        raise Conflict("A redacted body cannot be reused as the original compiler input")
    key = "head:" + digest([rid, name])
    heads[key] = {"run_id": rid, "name": name, "artifact_id": item["_id"],
                  "body_utf8_sha256": item["body_utf8_sha256"], "kind": item["kind"]}


def check_outputs(runs, rid, refs, input_sha, session):
    """Refuse changed destination bodies, including masks which preserve original IDs."""
    heads = {}
    ids = [ref["artifact_id"] for ref in refs]
    for ref, (item, _) in zip(refs, runs._artifact_texts(ids, session), strict=True):
        if (item["run_id"] != rid or _reference(item) != ref
                or item.get("qualification", {}).get("status") != "trusted-archive"
                or item["trusted_provenance"].get("input_sha256") != input_sha):
            raise Conflict("A combined output has changed")
        _remember(heads, item)
    check_heads(runs, heads, session)


def read_inputs(compiler, manifest_ids, session=None):
    """Resolve only trusted concept packs. No caller-provided claims or qualifications."""
    runs = compiler.runs
    members, heads, outputs, units = {}, {}, {}, {}

    for item, body in runs._artifact_texts(manifest_ids, session):
        if item["kind"] != "compiled_manifest":
            raise Conflict("A concept manifest is required for family assembly")
        _, value = compiler._decode_manifest(item, body, session)
        provenance = item["trusted_provenance"]
        pin = provenance.get("source_pin")
        if (provenance.get("scope") != "concept" or not isinstance(pin, dict)
                or value.get("scope") != "concept" or value.get("status") != "compiled"
                or value.get("compiler") != provenance["compiler"]
                or value.get("source_pins") != [pin]
                or provenance.get("source_pins_sha256") != digest([pin])
                or not value.get("artifacts")):
            raise Conflict("Invalid trusted concept manifest or source pin")
        cid = concept_id(pin["concept_id"])
        if (cid in members or value.get("concept_id") != cid
                or item["name"] != compiler._prefix(cid) + "--manifest.json"):
            raise Conflict("Duplicate topic or mismatched concept identity")
        _remember(heads, item)
        members[cid] = {"concept_id": cid, "pin": pin, "source_run_id": item["run_id"],
                        "manifest": _reference(item), "previous_manifests": [],
                        "disposition": "included"}
        units[cid] = digest(value["claim_units"])
        # The index of a partitioned manifest is its head. Check its pieces too.
        envelope = json.loads(body)
        for ref in value["artifacts"] + envelope.get("partitions", []):
            aid = ref["artifact_id"]
            if aid in outputs:
                raise Conflict("Duplicate compiled output reference")
            outputs[aid] = (ref, item["run_id"], provenance)

    for item, _ in runs._artifact_texts(list(outputs), session):
        ref, rid, provenance = outputs[item["_id"]]
        if (item["run_id"] != rid or item["kind"] != "compiled"
                or item["trusted_provenance"] != provenance or _reference(item) != ref
                or item.get("qualification", {}).get("status") != "trusted-archive"):
            raise Conflict("Compiled output does not match its trusted concept manifest")
        _remember(heads, item)
    check_heads(runs, heads, session)
    pins = [members[cid]["pin"] for cid in sorted(members)]
    docs = verified_documents(compiler, pins, session)
    for cid, doc in docs.items():
        if digest(compiler._units(doc)) != units[cid]:
            raise Conflict("Current claim units differ from their trusted manifest")
    return members, docs, heads
