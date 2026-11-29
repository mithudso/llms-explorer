"""A redaction masks a private phrase inside a research run in place and keeps the run."""
from __future__ import annotations

import json
import os
import stat

import pytest
from test_store_core import Database

from research_library_service import cli, redact_rows
from research_library_service.artifact_search import UNIT_BYTES, ArtifactSearch
from research_library_service.models import CHUNK_BYTES, Conflict, digest
from research_library_service.runs import ResearchRunStore
from research_library_service.service import Service
from research_library_service.store import LibraryStore

PHRASES = ["Acme Corp"]
BODY = "Notes.\nAcme Corp asked about sharding.\nAnother line about acme-corp."
MASKED = "Notes.\nxxxx xxxx asked about sharding.\nAnother line about xxxxxxxxx."


@pytest.fixture
def runs():
    now = [1000.0]
    result = ResearchRunStore(LibraryStore(Database(), clock=lambda: now[0]))
    result.test_clock = now
    return result


def run(runs, subject="Acme Corp rollout", body=BODY, name="report.md", index=False):
    """A run with one ledger item and one file, and no live lease."""
    made = runs.run_create("dr", subject, "Research what ACME  CORP needs", "coordinator")
    rid, token = made["run"]["_id"], made["lease_token"]
    item = runs.run_item_put(rid, "first", "question", {"label": "What did acme_corp ask?",
                                                         "tags": ["plain", "Acme\nCorp"]},
                             made["run"]["revision"], token, "coordinator",
                             request_id="item-" + rid[4:12])
    put = runs.artifact_put(rid, name, "compiled", body, item["run"]["revision"], token,
                            "coordinator")
    if index:
        ArtifactSearch(runs).index_artifacts([put["artifact"]["_id"]])
    runs.test_clock[0] += 1000
    return rid, put["artifact"]["_id"], token


def everything(runs):
    database = runs.store.database
    return json.dumps({name: list(database.raw[name].find({}))
                       for name in database.list_collection_names()}, default=str).lower()


def journal(tmp_path):
    return str(tmp_path / "journal.jsonl")


def test_a_mask_keeps_the_length_and_the_white_space():
    matcher = redact_rows.compile_terms(["Acme Corp", "Café Ⅻ 𝔘"])
    text = "a Acme\n Corp b acme-corp c ACME_CORP d café ⅻ 𝔘 e acmecorp"
    masked = matcher.sub(redact_rows._mask, text)
    assert masked == "a xxxx\n xxxx b xxxxxxxxx c xxxxxxxxx d xxx× ╳ 𝗑 e acmecorp"
    assert len(masked) == len(text)
    assert len(masked.encode()) == len(text.encode())
    assert matcher.search(masked) is None


def test_a_dry_run_reports_counts_and_changes_nothing(runs):
    rid, aid, _ = run(runs)
    before = everything(runs)
    report = runs.store.redact_rows(PHRASES)
    assert report["applied"] is False and report["runs"] == 1
    assert report["masked"] == {"runs": 1, "run_versions": 3, "run_items": 1,
                                "item_versions": 1, "receipts": 3, "files": 1}
    assert report["files"] == {"read": 1, "parts_rewritten": 1,
                               "bytes_rewritten": len(BODY.encode()),
                               "search_unit_characters": 0, "from_a_publisher_or_compiler": 0}
    # Neither a phrase nor an identity is part of the answer.
    printed = json.dumps(report)
    assert "acme" not in printed.lower() and rid not in printed and aid not in printed
    assert everything(runs) == before


def test_the_run_stays_and_no_stored_text_holds_the_phrase(runs, tmp_path):
    rid, aid, _ = run(runs)
    revisions = runs.run_get(rid)["revision"]
    original = runs.artifact_get(aid)
    report = runs.store.redact_rows(PHRASES, apply=True, journal_file=journal(tmp_path))
    assert report["applied"] is True and report["left"] == {}
    assert "acme" not in everything(runs)

    kept = runs.run_get(rid)
    assert kept["subject"] == "xxxx xxxx rollout" and kept["revision"] == revisions
    assert kept["prompt"] == "Research what xxxx  xxxx needs"
    # Every stored revision is masked and sealed with the hash of the row it now holds.
    for number in range(1, revisions + 1):
        version = runs.run_versions.find_one({"_id": f"{rid}@{number}"})
        row = {key: value for key, value in version.items()
               if key not in {"run_id", "actor", "content_sha256"}}
        assert version["subject"] == "xxxx xxxx rollout"
        assert version["content_sha256"] == digest({**row, "_id": rid})
    item = runs.run_ledger(rid)["items"][0]
    assert item["data"] == {"label": "What did xxxxxxxxx ask?", "tags": ["plain", "xxxx\nxxxx"]}
    sealed = runs.item_versions.find_one({"item_id": item["_id"]})
    row = {key: value for key, value in sealed.items()
           if key not in {"item_id", "actor", "content_sha256"}}
    assert sealed["content_sha256"] == digest({**row, "_id": item["_id"]})

    # The file keeps its name, its size and its place in the run; its text is masked.
    read = runs.artifact_get(aid)
    assert read["text"] == MASKED and read["total_chars"] == original["total_chars"]
    manifest = read["artifact"]
    assert manifest["body_utf8_sha256"] == original["artifact"]["body_utf8_sha256"]
    assert manifest["byte_count"] == original["artifact"]["byte_count"]
    assert manifest["redaction"]["stored_utf8_sha256"] == digest(MASKED.encode())
    assert manifest["redaction"]["places"] == 2
    assert [row["_id"] for row in runs.artifact_list(rid)["artifacts"]] == [aid]
    assert runs.artifact_chunks.count_documents({}) == 1

    record = runs.store.meta.find_one({"_id": report["audit_record"]})
    assert record["kind"] == "redact-rows" and record["masked"] == report["masked"]
    # Nothing is left for a second pass.
    again = runs.store.redact_rows(PHRASES, apply=True, journal_file=journal(tmp_path))
    assert again["masked"] == {} and again["places"] == 0


def test_a_retried_request_still_gets_its_answer_without_the_phrase(runs, tmp_path):
    rid, _, token = run(runs)
    runs.store.redact_rows(PHRASES, apply=True, journal_file=journal(tmp_path))
    replay = runs.run_item_put(rid, "first", "question", {
        "label": "What did acme_corp ask?", "tags": ["plain", "Acme\nCorp"]}, 1, token,
        "coordinator", request_id="item-" + rid[4:12])
    assert replay["item"]["data"]["label"] == "What did xxxxxxxxx ask?"
    assert "acme" not in everything(runs)


def test_the_journal_is_private_and_restores_the_original_text(runs, tmp_path):
    _, aid, _ = run(runs)
    path = journal(tmp_path)
    runs.store.redact_rows(PHRASES, apply=True, journal_file=path)
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600
    entries = [json.loads(line) for line in open(path, encoding="utf-8")]
    restored = list(runs.artifact_get(aid)["text"])
    for entry in entries:
        if entry["collection"] == "artifacts" and entry["id"] == aid:
            restored[entry["char"]:entry["char"] + len(entry["was"])] = entry["was"]
    assert "".join(restored) == BODY
    assert {entry["collection"] for entry in entries} == {
        "runs", "run_versions", "run_items", "item_versions", "receipts", "artifacts"}
    with pytest.raises(ValueError, match="journal_file"):
        runs.store.redact_rows(PHRASES, apply=True)


def test_only_the_search_units_that_held_a_phrase_are_replaced(runs, tmp_path):
    filler = "word " * (UNIT_BYTES // 5)
    body = filler + "Acme Corp " + filler + filler
    search = ArtifactSearch(runs)
    rid, aid, _ = run(runs, subject="Sharding", body=body, index=True)
    plain_rid, plain_aid, _ = run(runs, subject="Replication", body=body, name="plain.md")
    before = {row["unit_index"]: row for row in search.collection.find({"artifact_id": aid})}
    assert len(before) == 4

    report = runs.store.redact_rows(PHRASES, apply=True, journal_file=journal(tmp_path))
    assert report["masked"]["search_units"] == 1 and report["masked"]["files"] == 2
    assert report["files"]["search_unit_characters"] == UNIT_BYTES
    after = {row["unit_index"]: row for row in search.collection.find({"artifact_id": aid})}
    assert {index for index in after if after[index] != before[index]} == {1}
    assert "xxxx xxxx" in after[1]["search_text"] and after[1]["_id"] != before[1]["_id"]
    # A search hit is checked against the stored file, so every unit must still be exact.
    cache = {"artifacts": {}, "bytes": 0, "budget_skips": 0}
    assert all(search._fresh(unit, cache) is not None for unit in after.values())
    # A file that was never indexed gains no search unit.
    assert search.collection.count_documents({"artifact_id": plain_aid}) == 0
    assert runs.artifact_get(plain_aid, offset=UNIT_BYTES, max_chars=9)["text"] == "xxxx xxxx"


def test_only_the_part_of_a_file_that_held_a_phrase_is_written_again(runs, tmp_path):
    body = "a" * (CHUNK_BYTES - 1) + " Acme Corp " + "b" * CHUNK_BYTES
    _, aid, _ = run(runs, subject="Sharding", body=body)
    parts = runs.artifacts.find_one({"_id": aid})["chunks"]
    report = runs.store.redact_rows(PHRASES, apply=True, journal_file=journal(tmp_path))
    assert report["files"]["parts_rewritten"] == 1
    assert report["files"]["bytes_rewritten"] == CHUNK_BYTES
    now = runs.artifacts.find_one({"_id": aid})["chunks"]
    assert [old == new for old, new in zip(parts, now, strict=True)] == [True, False, True]
    assert runs.artifact_chunks.count_documents({}) == 3
    assert runs.artifact_get(aid, offset=CHUNK_BYTES, max_chars=9)["text"] == "xxxx xxxx"


def test_a_part_two_files_share_is_masked_in_both(runs, tmp_path):
    _, first, _ = run(runs, subject="Sharding")
    _, second, _ = run(runs, subject="Replication")
    assert runs.artifact_chunks.count_documents({}) == 1
    runs.store.redact_rows(PHRASES, apply=True, journal_file=journal(tmp_path))
    assert runs.artifact_get(first)["text"] == runs.artifact_get(second)["text"] == MASKED
    assert runs.artifact_chunks.count_documents({}) == 1


def test_a_run_with_a_live_lease_waits_unless_told(runs, tmp_path):
    rid, aid, _ = run(runs)
    runs.run_lease(rid, "acquire", "coordinator")
    waiting = runs.store.redact_rows(PHRASES, apply=True, journal_file=journal(tmp_path))
    assert waiting["runs"] == 0 and waiting["skipped"]["runs_with_a_live_lease"] == 1
    assert runs.run_get(rid)["subject"] == "Acme Corp rollout"
    assert runs.artifact_get(aid)["text"] == BODY
    masked = runs.store.redact_rows(PHRASES, apply=True, include_held=True,
                                    journal_file=journal(tmp_path))
    assert masked["runs"] == 1 and runs.run_get(rid)["subject"] == "xxxx xxxx rollout"


def test_what_names_a_row_is_left_and_counted(runs, tmp_path):
    made = runs.run_create("dr", "Sharding", "Research the exact requested scope", "coordinator")
    rid, token = made["run"]["_id"], made["lease_token"]
    item = runs.run_item_put(rid, "acme-corp", "question", {"Acme Corp": "a field name"},
                             made["run"]["revision"], token, "coordinator")
    put = runs.artifact_put(rid, "acme-corp.md", "compiled", "Nothing private.",
                            item["run"]["revision"], token, "coordinator")
    source = runs.store.source_put("https://example.org/acme-corp", "Acme Corp signed.")
    runs.test_clock[0] += 1000
    report = runs.store.redact_rows(PHRASES, apply=True, journal_file=journal(tmp_path))
    # A row holds the phrase in its key and in a field name; so do its revision and receipts.
    assert report["left"]["row names"] >= 2 and report["left"]["field names"] >= 2
    assert report["left"]["file names and labels"] == 2
    assert report["left"]["source rows"] >= 1 and report["left"]["source bodies"] == 1
    assert runs.run_ledger(rid)["items"][0]["key"] == "acme-corp"
    assert runs.artifact_get(put["artifact"]["_id"])["artifact"]["name"] == "acme-corp.md"
    assert runs.store.source_get(source["_id"])["text"] == "Acme Corp signed."


def test_the_original_body_cannot_be_stored_under_a_masked_file_again(runs, tmp_path):
    rid, aid, _ = run(runs)
    runs.store.redact_rows(PHRASES, apply=True, journal_file=journal(tmp_path))
    lease = runs.run_lease(rid, "acquire", "coordinator")
    with pytest.raises(Conflict):
        runs.artifact_put(rid, "report.md", "compiled", BODY, lease["run"]["revision"],
                          lease["lease_token"], "coordinator")
    assert runs.artifact_get(aid)["text"] == MASKED
    assert runs.artifact_chunks.count_documents({}) == 1


def test_a_masked_file_is_read_only_with_a_valid_record_of_its_body(runs, tmp_path):
    _, aid, _ = run(runs)
    runs.store.redact_rows(PHRASES, apply=True, journal_file=journal(tmp_path))
    for wrong in ({"stored_utf8_sha256": "0" * 64}, {"stored_utf8_sha256": "short"}, "masked"):
        runs.artifacts.update_one({"_id": aid}, {"$set": {"redaction": wrong}})
        with pytest.raises(Conflict):
            runs.artifact_get(aid)


def test_a_phrase_written_with_the_mask_letter_is_refused(runs):
    for phrases in (["xxx"], ["Acme Corp", "x x"]):
        with pytest.raises(ValueError, match="mask letter"):
            runs.store.redact_rows(phrases)
    with pytest.raises(ValueError):
        runs.store.redact_rows(PHRASES, apply="yes")


def test_the_redaction_is_owner_local_and_the_command_prints_counts(runs, tmp_path, capsys):
    rid, _, _ = run(runs)
    service = Service(store=runs.store)
    for role, actor in (("write", "mcp-writer"), ("admin", "mcp-admin")):
        with pytest.raises(PermissionError):
            service.dispatch("redact_rows", {"terms": PHRASES, "apply": True,
                                             "journal_file": journal(tmp_path)},
                             role=role, actor=actor)
    assert runs.run_get(rid)["subject"] == "Acme Corp rollout"
    phrases = tmp_path / "terms.txt"
    phrases.write_text("Acme Corp\n\n")
    assert cli.main(["redact-rows", "--terms-file", str(phrases)], service=service) == 0
    printed = capsys.readouterr()
    assert json.loads(printed.out)["applied"] is False
    assert "acme" not in (printed.out + printed.err).lower() and rid not in printed.err
    assert "files read" not in printed.err and "runs read" in printed.err
    # Without the journal nothing is written, and the command says why.
    assert cli.main(["redact-rows", "--terms-file", str(phrases), "--apply"],
                    service=service) == 2
    assert runs.run_get(rid)["subject"] == "Acme Corp rollout"
    capsys.readouterr()
    assert cli.main(["redact-rows", "--terms-file", str(phrases), "--apply",
                     "--journal-file", journal(tmp_path)], service=service) == 0
    applied = json.loads(capsys.readouterr().out)
    assert applied["applied"] is True and applied["journal"] == journal(tmp_path)
    assert runs.run_get(rid)["subject"] == "xxxx xxxx rollout"


def test_a_retried_request_gets_a_lease_token_that_still_works(runs, tmp_path):
    made = runs.run_create("dr", "Acme Corp rollout", "Research the exact requested scope",
                           "Acme Corp agent", request_id="create-1")
    rid = made["run"]["_id"]
    report = runs.store.redact_rows(PHRASES, apply=True, include_held=True,
                                    journal_file=journal(tmp_path))
    # An owner label names who holds a lease, so it stays, also in the receipt's copies.
    assert report["left"]["row names"] >= 3 and report["left"]["lease rows"] == 1
    assert runs.run_get(rid)["owner"] == "Acme Corp agent"
    replay = runs.run_create("dr", "Acme Corp rollout", "Research the exact requested scope",
                             "Acme Corp agent", request_id="create-1")
    assert replay["lease_token"] == made["lease_token"]
    assert replay["run"]["subject"] == "xxxx xxxx rollout"
    saved = runs.run_checkpoint(rid, {"state": "running"}, 1, replay["lease_token"],
                                "Acme Corp agent")
    assert saved["run"]["state"] == "running" and saved["run"]["subject"] == "xxxx xxxx rollout"


def interleave(runs, collection, method, change):
    """Run ``change`` once, just before the first such call on a collection."""
    database, done = runs.store.database, []

    def hook(name, called):
        if not done and name.endswith(collection) and called == method:
            done.append(True)
            change(database.raw)
        return False
    database.fail = hook


def test_a_ledger_item_saved_again_meanwhile_is_not_written_over(runs, tmp_path):
    rid, _, _ = run(runs)
    items = runs.run_items.name
    interleave(runs, "run_items", "update_one", lambda raw: raw[items].update_one(
        {"run_id": rid}, {"$set": {"data": {"label": "a newer answer"}, "revision": 2}}))
    report = runs.store.redact_rows(PHRASES, apply=True, journal_file=journal(tmp_path))
    assert report["skipped"]["changed_meanwhile"] == 1 and "run_items" not in report["masked"]
    assert runs.run_ledger(rid)["items"][0]["data"] == {"label": "a newer answer"}


def test_a_file_that_changed_meanwhile_waits_for_the_next_pass(runs, tmp_path):
    _, aid, _ = run(runs)
    files = runs.artifacts.name
    interleave(runs, "artifact_chunks", "insert_many", lambda raw: raw[files].update_one(
        {"_id": aid}, {"$set": {"seen_by": "another writer"}}))
    first = runs.store.redact_rows(PHRASES, apply=True, journal_file=journal(tmp_path))
    assert first["skipped"]["changed_meanwhile"] == 1 and "files" not in first["masked"]
    assert runs.artifact_get(aid)["text"] == BODY
    # The masked part of the first attempt is stored already; the next pass uses it.
    assert runs.artifact_chunks.count_documents({}) == 2
    second = runs.store.redact_rows(PHRASES, apply=True, journal_file=journal(tmp_path))
    assert second["masked"] == {"files": 1} and second["skipped"]["changed_meanwhile"] == 0
    assert runs.artifact_get(aid)["text"] == MASKED
    assert runs.artifact_chunks.count_documents({}) == 1


def test_units_indexed_from_the_old_text_meanwhile_go_on_the_next_pass(runs, tmp_path):
    search = ArtifactSearch(runs)
    _, aid, _ = run(runs, index=True)
    old = search.collection.find_one({"artifact_id": aid})
    runs.store.redact_rows(PHRASES, apply=True, journal_file=journal(tmp_path))
    masked = search.collection.find_one({"artifact_id": aid})
    assert masked["_id"] != old["_id"] and "acme" not in masked["search_text"].lower()
    # An indexing run that read the file before it was masked stores its units afterwards.
    search.collection.insert_one(old)
    report = runs.store.redact_rows(PHRASES, apply=True, journal_file=journal(tmp_path))
    assert report["masked"] == {"search_units": 1} and report["places"] == 0
    assert [row["_id"] for row in search.collection.find({"artifact_id": aid})] == [masked["_id"]]
    assert "acme" not in everything(runs)
    assert runs.store.redact_rows(PHRASES, apply=True,
                                  journal_file=journal(tmp_path))["masked"] == {}


def test_several_workers_mask_the_same_as_one(runs, tmp_path):
    made = [run(runs, subject=f"Topic {number}", name=f"notes-{number}.md", index=number % 2 == 0,
                body=f"File {number}.\n" + BODY + f"\nEnd of {number}, says Acme Corp.")
            for number in range(12)]
    plan = runs.store.redact_rows(PHRASES)
    report = runs.store.redact_rows(PHRASES, apply=True, workers=4,
                                    journal_file=journal(tmp_path))
    assert report["masked"] == plan["masked"] and report["places"] == plan["places"]
    assert report["masked"]["files"] == 12 and report["masked"]["search_units"] == 6
    assert report["files"]["read"] == 12 and report["skipped"]["changed_meanwhile"] == 0
    for number, (_, aid, _) in enumerate(made):
        assert runs.artifact_get(aid)["text"] == (
            f"File {number}.\n" + MASKED + f"\nEnd of {number}, says xxxx xxxx.")
    assert "acme" not in everything(runs)
    # Each file's journal lines stay whole, whichever worker wrote them.
    entries = [json.loads(line) for line in open(journal(tmp_path), encoding="utf-8")]
    assert sum(1 for entry in entries if entry["collection"] == "artifacts") == 36
    for workers in (0, 17, "4", True):
        with pytest.raises(ValueError, match="workers"):
            runs.store.redact_rows(PHRASES, workers=workers)
