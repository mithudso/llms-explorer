"""Exercise cross-run compilation with real compiler receipts and an in-memory store."""
import json

import pytest
from starlette.testclient import TestClient
from test_compilation import body, compile_, qualified, render
from test_compilation import setup as setup
from test_protocol import READ, WRITE, rpc
from test_run_protocol import content

from research_library_service.mcp_server import create_server, http_app
from research_library_service.models import Conflict, LeaseConflict, digest
from research_library_service.service import Service


def source_run(setup, doc, request_id):
    store, runs, compiler, _ = setup
    made = runs.run_create("full-suite", doc["name"], "Compile one topic", "coordinator")
    result = compile_((store, runs, compiler, made), [doc], request_id=request_id, rollup=False)
    ref = next(row for row in result["artifacts"] if row["name"].endswith("--manifest.json"))
    return made, ref, result


def assemble(setup, ids):
    return compile_(setup, [], expected=1, request_id="combine", manifest_ids=ids)


def replace_head(runs, source, ref):
    rid = source["run"]["_id"]
    kind = runs._artifact_manifest(ref["artifact_id"])["kind"]
    runs.artifact_put(rid, ref["name"], kind, body(runs, ref),
                      runs.run_get(rid)["revision"], source["lease_token"], "coordinator")


def test_assembly_reuses_only_exact_members_and_replays_without_writes(setup):
    store, runs, compiler, destination = setup
    first, second = qualified(store, "Alpha"), qualified(store, "Beta")
    a, ar, _ = source_run(setup, first, "alpha")
    b, br, _ = source_run(setup, second, "beta")
    ids = [br["artifact_id"], ar["artifact_id"]]
    revisions = [runs.run_get(source["run"]["_id"])["revision"] for source in (a, b)]
    result = assemble(setup, ids)
    assert result["current"] and result["status"] == "compiled"
    assert result["compiled_concept_ids"] == []
    assert result["reused_concept_ids"] == [first["_id"], second["_id"]]
    assert result["pins"] == [compiler._pin(first), compiler._pin(second)]
    assert result["research_verdict"] == "unchanged"
    assert result["indexing"]["status"] == "pending"
    assert len(result["artifacts"]) == 9
    assert all(ref["name"].startswith("family--") for ref in result["artifacts"])
    family = json.loads(body(runs, result["family_manifest"]))
    assert family["source_pins"] == result["pins"]
    assert [(m["concept_id"], m["source_run_id"], m["manifest"]) for m in family["members"]] == [
        (first["_id"], a["run"]["_id"], ar), (second["_id"], b["run"]["_id"], br)]
    units = next(ref for ref in family["artifacts"] if ref["name"] == "family--units.jsonl")
    assert [json.loads(line) for line in body(runs, units).splitlines()] == [
        *compiler._units(first), *compiler._units(second)]
    assert assemble(setup, ids) == result
    assert runs.run_get(destination["run"]["_id"])["revision"] == result["run"]["revision"]
    assert revisions == [runs.run_get(source["run"]["_id"])["revision"] for source in (a, b)]
    with pytest.raises(Conflict):
        assemble(setup, [ids[0]])


@pytest.mark.parametrize("invalid", ["empty", "duplicate", "multiple-versions", "mixed",
                                     "no-rollup", "oversized", "wrong-kind", "untrusted"])
def test_assembly_rejects_invalid_sets_before_writing(setup, invalid):
    store, runs, _, destination = setup
    doc = qualified(store)
    source, ref, result = source_run(setup, doc, "topic")
    ids = [ref["artifact_id"]]
    if invalid == "empty":
        ids = []
    elif invalid == "duplicate":
        ids *= 2
    elif invalid == "multiple-versions":
        _, another, _ = source_run(setup, doc, "another")
        ids.append(another["artifact_id"])
    elif invalid == "oversized":
        ids = [f"art:{n:064x}" for n in range(513)]
    elif invalid == "wrong-kind":
        ids = [next(r["artifact_id"] for r in result["artifacts"] if r != ref)]
    elif invalid == "untrusted":
        replace_head(runs, source, ref)
        ids = [next(r["_id"] for r in runs.artifact_list(source["run"]["_id"])["artifacts"]
                    if r["name"] == ref["name"])]
    with pytest.raises(ValueError):
        compile_(setup, [doc] if invalid == "mixed" else [], manifest_ids=ids,
                 rollup=invalid != "no-rollup")
    assert runs.run_get(destination["run"]["_id"])["revision"] == 1


@pytest.mark.parametrize("existing_pack", ["concept", "family"])
def test_assembly_requires_separate_destination(setup, existing_pack):
    store, runs, _, destination = setup
    _, ref, _ = source_run(setup, qualified(store, "Selected"), "selected")
    unrelated = qualified(store, "Unrelated")
    if existing_pack == "concept":
        existing = compile_(setup, [unrelated], rollup=False)
    else:
        _, prior, _ = source_run(setup, unrelated, "prior")
        existing = assemble(setup, [prior["artifact_id"]])
    with pytest.raises(ValueError):
        compile_(setup, [], manifest_ids=[ref["artifact_id"]], request_id="combine")
    assert runs.run_get(destination["run"]["_id"]) == existing["run"]


def test_assembly_requires_destination_lease(setup):
    store, _, compiler, destination = setup
    _, ref, _ = source_run(setup, qualified(store), "topic")
    with pytest.raises(LeaseConflict):
        compiler.compile(destination["run"]["_id"], [], 1, "wrong", "coordinator",
                         manifest_ids=[ref["artifact_id"]])


@pytest.mark.parametrize("change", ["proof", "replaced", "corrupt-body", "during-render"])
def test_assembly_rechecks_input_before_writing(setup, change):
    store, runs, compiler, destination = setup
    doc = qualified(store)
    source, ref, _ = source_run(setup, doc, "topic")
    if change == "proof":
        store.concepts.update_one({"_id": doc["_id"]},
                                  {"$set": {"completion.artifact_sha256": "1" * 64}})
    elif change == "replaced":
        replace_head(runs, source, ref)
    elif change == "corrupt-body":
        chunk = runs._artifact_manifest(ref["artifact_id"])["chunks"][0]
        runs.artifact_chunks.update_one({"_id": chunk}, {"$set": {"data": b"changed"}})
    else:
        def changing_renderer(**kwargs):
            replace_head(runs, source, ref)
            return render(**kwargs)
        compiler.renderer = changing_renderer
    with pytest.raises(ValueError):
        assemble(setup, [ref["artifact_id"]])
    assert runs.run_get(destination["run"]["_id"])["revision"] == 1


@pytest.mark.parametrize("change", ["proof", "replaced", "source-file", "family-file"])
def test_completed_assembly_replay_detects_stale_input(setup, change):
    store, runs, _, destination = setup
    doc = qualified(store)
    source, ref, _ = source_run(setup, doc, "topic")
    ids = [ref["artifact_id"]]
    assembled = assemble(setup, ids)
    assert assembled["current"]
    if change == "proof":
        store.concepts.update_one({"_id": doc["_id"]}, {"$inc": {"revision": 1}})
    elif change == "replaced":
        replace_head(runs, source, ref)
    else:
        owner, manifest = ((source, ref) if change == "source-file"
                           else (destination, assembled["family_manifest"]))
        replace_head(runs, owner, json.loads(body(runs, manifest))["artifacts"][0])
    result = assemble(setup, ids)
    assert not result["current"] and result["status"] == "stale"


def test_partial_assembly_resumes_exact_request_without_rewriting(setup, monkeypatch):
    store, runs, _, destination = setup
    _, ref, _ = source_run(setup, qualified(store), "topic")
    ids = [ref["artifact_id"]]
    archive = runs._archive_artifact

    def interrupt(*args, **kwargs):
        if runs.run_get(destination["run"]["_id"])["revision"] == 4:
            raise RuntimeError("interrupted")
        return archive(*args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(runs, "_archive_artifact", interrupt)
        partial = assemble(setup, ids)
    assert partial["status"] == "partial" and not partial["current"]
    assert len(partial["artifacts"]) == 3
    resumed = assemble(setup, ids)
    assert resumed["current"] and resumed["status"] == "compiled"
    assert resumed["artifacts"][:3] == partial["artifacts"]
    assert resumed["run"]["revision"] == 10


def test_assembly_can_exceed_the_concept_batch_limit(setup, monkeypatch):
    store, runs, compiler, _ = setup
    expected, ids = [], []

    def seed(session):
        # Seed all source packs in one fixture transaction. Otherwise the in-memory
        # database deep-copies the entire growing archive for every source file.
        with monkeypatch.context() as patch:
            patch.setattr(store, "_tx", lambda callback: callback(session))
            for n in range(14):
                source = runs.run_create("full-suite", f"Batch {n}", "Compile topics", "coordinator")
                docs = [qualified(store, f"Topic {n}-{i}") for i in range(8)]
                result = compile_((store, runs, compiler, source), docs, rollup=False,
                                  request_id=f"batch-{n}")
                ids.extend(r["artifact_id"] for r in result["artifacts"]
                           if r["name"].endswith("--manifest.json"))
                expected.extend(doc["_id"] for doc in docs)

    store._tx(seed)
    assert len(ids) == 112
    result = assemble(setup, ids)
    family = json.loads(body(runs, result["family_manifest"]))
    assert result["current"] and result["reused_concept_ids"] == sorted(expected)
    assert {m["concept_id"] for m in family["members"]} == set(expected)
    assert len({m["source_run_id"] for m in family["members"]}) == 14
    assert len(result["artifacts"]) == 9


def test_assembly_is_available_only_to_mcp_writers(setup):
    store, runs, _, _ = setup
    doc = qualified(store)
    _, ref, _ = source_run(setup, doc, "topic")
    destination = runs.run_create("full-suite", "Combined", "Combine topics", "mcp:coordinator")
    service = Service(store=store, config={}, bridge={})
    service.compiler.renderer = render
    app = http_app(create_server(service), READ, WRITE, allowed_hosts=["testserver"])
    payload = {"name": "research_compile", "arguments": {
        "run_id": destination["run"]["_id"], "concept_ids": [],
        "manifest_ids": [ref["artifact_id"]], "owner": "coordinator",
        "lease_token": destination["lease_token"], "expected_revision": 1,
        "request_id": "assemble-mcp"}}
    with TestClient(app) as client:
        definitions = rpc(client, WRITE, "tools/list").json()["result"]["tools"]
        tool = next(t for t in definitions if t["name"] == "research_compile")
        assert "manifest_ids" in tool["inputSchema"]["properties"]
        assert rpc(client, READ, "tools/call", payload).json()["result"]["isError"]
        result = content(rpc(client, WRITE, "tools/call", payload))
        assert result["current"] and result["reused_concept_ids"] == [doc["_id"]]
        assert destination["lease_token"] not in json.dumps(result)


@pytest.mark.parametrize("interrupt", [False, True])
def test_redacted_output_cannot_receive_a_terminal_receipt(setup, monkeypatch, interrupt):
    store, runs, _, _ = setup
    _, ref, _ = source_run(setup, qualified(store), "topic")
    ids = [ref["artifact_id"]]
    archive = runs._archive_artifact
    first = []

    def mask_output(*args, **kwargs):
        if first and interrupt:
            raise RuntimeError("interrupted")
        saved = archive(*args, **kwargs)
        if not first:
            first.append(saved["artifact"]["_id"])
            raw = b"x" * saved["artifact"]["byte_count"]
            sha = digest(raw)
            runs.artifact_chunks.insert_one({"_id": "chunk:" + sha, "data": raw,
                "managed_by": store.managed_by, "byte_count": len(raw), "sha256": sha})
            runs.artifacts.update_one({"_id": first[0]}, {"$set": {
                "chunks": ["chunk:" + sha], "redaction": {"stored_utf8_sha256": sha}}})
        return saved

    with monkeypatch.context() as patch:
        patch.setattr(runs, "_archive_artifact", mask_output)
        if interrupt:
            assert assemble(setup, ids)["status"] == "partial"
        else:
            with pytest.raises(Conflict):
                assemble(setup, ids)
    if interrupt:
        with pytest.raises(Conflict):
            assemble(setup, ids)
    assert store.receipts.count_documents({"operation": "research_compile_result"}) == 1
