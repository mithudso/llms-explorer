import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest
from starlette.testclient import TestClient
from test_protocol import READ, WRITE, rpc
from test_run_protocol import content as rpc_content
from test_store_core import Database, _sourced_draft_for_finish

from research_library_service.mcp_server import create_server, http_app
from research_library_service.service import Service
from research_library_service.store import LibraryStore

REPO = Path(__file__).absolute().parents[3]
SERVICE = REPO / "hub/research-library"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


builder = load_module("sk_builder", SERVICE / "scripts/build_sk_kit.py")
sys.path.insert(0, str(SERVICE / "distribution/sk"))
try:
    installer = load_module("sk_installer", SERVICE / "distribution/sk/install_sk.py")
finally:
    sys.path.pop(0)
contract = builder.contract


@pytest.fixture
def source_repo(tmp_path, monkeypatch):
    repo = tmp_path / "source"
    for relative in contract.source_map().values():
        destination = repo / str(relative)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO / str(relative), destination)
    monkeypatch.setattr(builder, "revision", lambda _: "a" * 40)
    return repo


@pytest.fixture
def bundle(tmp_path, source_repo):
    root = tmp_path / "bundle"
    for name, content in builder.collect(source_repo).items():
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    return root


def test_archive_exact_allowlist_deterministic_hashes_and_private_exclusions(source_repo, tmp_path):
    private = source_repo / "plugins/sk/auth.json"
    private.write_text("private runtime material must never be read")
    (source_repo / "plugins/sk/.env").symlink_to(private)
    first, second = tmp_path / "first.zip", tmp_path / "second.zip"
    result = builder.build(source_repo, first)
    builder.build(source_repo, second)
    assert first.read_bytes() == second.read_bytes()
    assert result["workflows"] == ["dr", "cfe", "rabbithole", "full-suite"]
    with zipfile.ZipFile(first) as archive:
        prefix = contract.ARCHIVE_ROOT + "/"
        assert all(name.startswith(prefix) for name in archive.namelist())
        files = {name.removeprefix(prefix): archive.read(name) for name in archive.namelist()}
    assert set(files) == contract.PACKAGE_FILES | {"manifest.json"}
    assert not any(name.endswith(("auth.json", ".env")) for name in files)
    manifest = json.loads(files["manifest.json"])
    assert manifest["source_revision"] == "a" * 40
    for row in manifest["files"]:
        assert row["bytes"] == len(files[row["path"]])
        assert row["sha256"] == hashlib.sha256(files[row["path"]]).hexdigest()
        assert row["source"]["repository_path"] == str(contract.source_map()[row["path"]])
    builder.validate_links(files)
    builder.validate_exports(files)


def test_recipient_can_prepare_writer_request_from_extracted_kit(bundle, tmp_path):
    token_file = tmp_path / "new-token"
    command = [sys.executable, "-I", "-S", str(bundle / "writer_request.py"),
               "--token-file", str(token_file)]
    result = subprocess.run(command, check=True, text=True, capture_output=True)
    secret = token_file.read_text().strip()
    assert len(secret) >= 32
    assert token_file.stat().st_mode & 0o077 == 0
    digest = hashlib.sha256(secret.encode()).hexdigest()
    assert json.loads(result.stdout) == {"credential_id": digest}
    assert secret not in result.stdout + result.stderr


def test_exported_client_roots_contain_all_references_and_exact_aliases(bundle):
    for client in ("claude", "codex"):
        manifest = json.loads((bundle / f"plugins/sk/.{client}-plugin/plugin.json").read_text())
        assert manifest["name"] == "sk"
        assert manifest["version"] == contract.VERSION
        assert manifest["skills"] == f"./{client}-skills/"
        root = bundle / "plugins/sk" / f"{client}-skills"
        files = {path.relative_to(root).as_posix(): path.read_bytes()
                 for path in root.rglob("*") if path.is_file()}
        assert {name.split("/")[0] for name in files if name.endswith("/SKILL.md")} == {
            "dr", "cfe", "rabbithole", "full-suite"}
        builder.validate_links(files)
        for name in contract.REFERENCES:
            assert (root / f"_shared/references/{name}.md").read_bytes() == (
                bundle / str(contract.ROUTER) / f"references/{name}.md").read_bytes()
    assert not (bundle / "plugins/sk/skills").exists()


@pytest.fixture
def native_sk(bundle):
    guide = (bundle / str(contract.ROUTER) / "references/mongo-protocol.md").read_text()
    store = LibraryStore(Database())
    service = Service(store=store, config={}, bridge={})
    app = http_app(create_server(service), READ, WRITE, allowed_hosts=["testserver"])

    with TestClient(app) as client:
        def call(name, **arguments):
            return rpc_content(rpc(client, WRITE, "tools/call", {"name": name, "arguments": arguments}))

        def two_pages(name, collection="items"):
            # Use the field specified by the shipped table against two real MCP pages.
            row, = [line for line in guide.splitlines() if line.startswith("| `") and f"`{name}`" in line]
            cursor = row.split("|")[2].strip(" `")
            first = call(name, limit=1)
            assert first[cursor]
            second = call(name, limit=1, after=first[cursor])
            assert not second[cursor]
            if collection == "items":
                assert "`has_more: false`" in row
                assert first["has_more"] and not second["has_more"]
            assert len(first[collection]) == len(second[collection]) == 1
            return first[collection] + second[collection]

        yield SimpleNamespace(store=store, guide=guide, call=call, two_pages=two_pages)


def test_guide_inventory_cursors_and_receipts_match_public_mcp(native_sk):
    store, call, guide = native_sk.store, native_sk.call, native_sk.guide
    cid, token, draft = _sourced_draft_for_finish(store, owner="mcp:fixture")
    other = store.concept_create("Another concept")
    oid = other["_id"]
    lease = store.lease_acquire([oid], "mcp:fixture")
    store.queue_put(oid, expected_revision=other["revision"], lease_token=lease["tokens"][oid])
    assert {row["_id"] for row in native_sk.two_pages("research_concept_list")} == {cid, oid}
    result = call("research_finalize", concept_id=cid, expected_revision=draft["revision"],
                  lease_token=token, owner="fixture")
    saved = call("research_concept_get", concept_id=cid)
    assert saved["revision"] == result["revision"]
    assert saved["completion"]["status"] == "recorded"
    assert saved["completion"]["claim_validation"] == "pending"
    rows = {row["concept_id"]: row for row in native_sk.two_pages("research_queue_list")}
    assert rows[cid]["status"] == "completed" and rows[oid]["status"] == "queued"
    assert rows[cid]["concept_revision"] == saved["revision"]
    assert "`status: completed` and `concept_revision`" in guide


def test_guide_allows_completion_without_a_queue_row(native_sk):
    store, call = native_sk.store, native_sk.call
    doc = store.concept_create("Unqueued work")
    cid = doc["_id"]
    token = store.lease_acquire([cid], "mcp:fixture")["tokens"][cid]
    url = "https://example.test/unqueued"
    quote = "Evidence for unqueued work."
    source = store.source_put(url, quote)
    pin = {"url": url, "source_id": source["source_id"], "snapshot_sha256": source["snapshot_sha256"],
           "start": 0, "end": len(quote), "quote": quote, "extraction_status": "complete"}
    draft = store.claim_mutate(cid, "add", {"text": quote, "sources": [url], "evidence": [pin]},
                               expected_revision=doc["revision"], lease_token=token)
    assert not call("research_queue_list")["items"]
    saved = call("research_finalize", concept_id=cid, expected_revision=draft["revision"],
                 lease_token=token, owner="fixture")
    assert saved["completion"]["status"] == "recorded"
    assert not call("research_queue_list")["items"]
    assert "Never create a missing row" in native_sk.guide


def test_guide_run_cursor_and_lease_fields_match_public_mcp(native_sk):
    call, guide = native_sk.call, native_sk.guide
    runs = [call("research_run_create", mode="dr", subject=topic, prompt=topic, owner="fixture")
            for topic in ("First topic", "Second topic")]
    assert {row["_id"] for row in native_sk.two_pages("research_run_list", "runs")} == {
        item["run"]["_id"] for item in runs}
    run = runs[0]["run"]
    args = {"run_id": run["_id"], "owner": "fixture", "expected_revision": run["revision"]}
    guide = " ".join(guide.split())
    assert "`renew` and `release`, pass that value as `token`" in guide
    assert "`research_artifact_put`, pass it as `lease_token`" in guide
    renewed = call("research_run_lease", **args, action="renew", token=runs[0]["lease_token"])
    updated = call("research_run_checkpoint", **args, lease_token=renewed["lease_token"],
                   patch={"state": "running"})
    args["expected_revision"] = updated["run"]["revision"]
    released = call("research_run_lease", **args, action="release", token=renewed["lease_token"])
    assert released["lease"]["status"] == "released"


def test_both_exports_preserve_open_gaps_and_optional_outputs(bundle):
    for client in ("claude", "codex"):
        root = bundle / f"plugins/sk/{client}-skills"
        for mode in contract.MODES:
            guide = " ".join((root / mode / "SKILL.md").read_text().split())
            assert "Stop before scout requests, paid calls, leases, writes or bookkeeping" in guide
            assert "`research_finalize`" in guide
            assert "any existing queue row" in guide
            assert "Claim validation runs separately" in guide
            assert "Compile, export, install or index only on explicit request" in guide
        shared = root / "_shared/references"
        cfe = " ".join((shared / "cfe.md").read_text().split())
        assert "failed, held, paused, STOP, other-owned, unscored or unresolved" in cfe
        assert cfe.index("`BUDGET_EXHAUSTED`") < cfe.index("`PARTIAL`") < cfe.index("`SATURATED-COVERAGE`")
        assert "unanswered competency question" in cfe
        suite = " ".join((shared / "full-suite.md").read_text().split())
        assert "An unrequested stage creates no outstanding work" in suite
        assert "every requested stage has a verified receipt" in suite
        assert "Save requested skills and reports as Mongo artifacts" in suite


def test_both_exports_reserve_outside_lookup_for_scouts(bundle):
    for client in ("claude", "codex"):
        shared = bundle / f"plugins/sk/{client}-skills/_shared/references"
        evidence = (shared / "evidence.md").read_text()
        first_lookup = evidence.index("research_source_lookup")
        first_read = evidence.index("research_source_get")
        outside = evidence.index("Only source")
        assert first_lookup < first_read < outside
        assert "https://www.mongodb.com/docs/llms.txt" in evidence
        assert "https://www.mongodb.com/llms.txt" in evidence
        assert "Link-only indexes" in evidence or "link-only indexes" in evidence
        assert "research_source_put" in evidence
        assert "verified" in evidence or "verifies" in evidence
        dr = (shared / "dr.md").read_text()
        assert "evidence-only worker boundary in each brief" in dr
        assert "evidence_worker.py" in (shared / "mongo-protocol.md").read_text()
        assert "at least six searches" not in dr
        assert "Complete negation against ingested evidence" in dr


def test_both_exports_carry_budget_confidence_and_falsification_controls(bundle):
    for client in ("claude", "codex"):
        root = bundle / f"plugins/sk/{client}-skills"
        for mode in contract.MODES:
            assert "`--budget-usd N`" in (root / mode / "SKILL.md").read_text()
        shared = root / "_shared/references"
        protocol = " ".join((shared / "mongo-protocol.md").read_text().split())
        assert "There is no implicit dollar cap" in protocol
        assert "`options.budget_usd`" in protocol and "`options.usd_rates`" in protocol
        assert "never count it as zero" in protocol
        assert "exit `BUDGET_EXHAUSTED` with the reason `cost unmeasured`" in protocol
        assert "it does not meter spend" in protocol
        evidence = " ".join((shared / "evidence.md").read_text().split())
        labels = [evidence.index(f"| `{label}` |") for label in ("high", "medium", "low", "unreviewed")]
        assert labels == sorted(labels)
        assert "It is not a validation verdict" in evidence
        assert "a `medium` Security or Science claim leaves that floor unmet" in evidence
        dr = " ".join((shared / "dr.md").read_text().split())
        assert dr.index("`falsification:<concept-id>`") < dr.index("Dispatch bounded workers")
        assert "Do not rewrite it once an attempt exists" in dr
        assert "`untested` leaves that negation gap open" in dr
        assert "falsification statement" in (shared / "rabbithole.md").read_text()
    assert "`--budget-usd N`" in (bundle / str(contract.ROUTER) / "SKILL.md").read_text()


def test_guide_budget_options_and_falsification_rows_match_public_mcp(native_sk):
    call, guide = native_sk.call, " ".join(native_sk.guide.split())
    rates = {"fixture-model": {"input_per_million": 1.0, "output_per_million": 4.0}}
    assert "`options.budget_usd`" in guide and "`options.usd_rates`" in guide
    created = call("research_run_create", mode="dr", subject="Budgeted topic", prompt="Budgeted topic",
                   owner="fixture", options={"budget_usd": 5, "usd_rates": rates})
    run = created["run"]
    assert run["options"] == {"budget_usd": 5, "usd_rates": rates}
    args = {"run_id": run["_id"], "owner": "fixture", "lease_token": created["lease_token"]}
    assert "`falsification:<concept-id>`" in guide and "`cost_basis`" in guide
    statement = call("research_run_item_put", **args, expected_revision=run["revision"],
                     key="falsification:concept:fixture", kind="question",
                     data={"expected": "holds", "disconfirmed_by": "a counterexample"})
    attempt = call("research_run_item_put", **args, expected_revision=statement["run"]["revision"],
                   key="attempt:concept:fixture:0", kind="attempt",
                   data={"cost": 0.25, "cost_basis": "estimated"})
    rows = {row["key"]: row for row in call("research_run_ledger", run_id=run["_id"])["items"]}
    assert rows["attempt:concept:fixture:0"]["data"] == {"cost": 0.25, "cost_basis": "estimated"}
    assert (rows["falsification:concept:fixture"]["run_revision"]
            < rows["attempt:concept:fixture:0"]["run_revision"] == attempt["run"]["revision"])


def test_agents_use_first_pass_and_defer_scout_work(bundle):
    for client in ("claude", "codex"):
        shared = bundle / f"plugins/sk/{client}-skills/_shared/references"
        protocol = (shared / "mongo-protocol.md").read_text()
        assert protocol.index("research source-preflight") < protocol.index("Then use `research_status`")
        assert "`source-request:<concept-id>:<question-key>`" in protocol
        assert "`status: ready`" in protocol
        assert "Never\n   wait on the scout" in protocol
        assert "Run stored-source preflight first" in (shared / "full-suite.md").read_text()
    client = load_module("sk_preflight_client", bundle / "plugins/sk/scripts/library_client.py")
    args = client.parser().parse_args(["research", "source-preflight", "MongoDB TTL"])
    assert args.action == "source-preflight"


def test_deferred_validator_matches_its_instruction_reference(bundle):
    import tomllib

    method = (bundle / str(contract.ROUTER) / "references/claim-validation.md").read_text()
    codex = tomllib.loads((bundle / ".codex/agents/claim-validation.toml").read_text())
    claude = (bundle / "plugins/sk/agents/claim-validation.md").read_text()
    assert codex["name"] == "claim-validation"
    assert codex["developer_instructions"] == method
    assert claude.endswith(method)
    assert "may use web search" in method
    assert "Never reject, remove, deny, demote, or hide a claim or concept." in method
    assert "only when a readable passage or other positive evidence" in method
    assert "missing quote is never evidence" in method
    assert "harmless punctuation" in method
    assert "`research_history`" in method
    assert "`candidate_origin`" in method
    assert "Finish after the authorized census\nis annotated even when findings are unresolved." in method
    for client in ("claude", "codex"):
        shared = bundle / f"plugins/sk/{client}-skills/_shared/references"
        protocol = (shared / "mongo-protocol.md").read_text()
        assert "completion.status: recorded" in protocol
        assert "Skip the old reviewer" in protocol


def test_frontier_agent_matches_restricted_worker_method(bundle, monkeypatch, tmp_path):
    import tomllib

    scripts = bundle / "plugins/sk/scripts"
    monkeypatch.syspath_prepend(str(scripts))
    worker = load_module("sk_frontier_worker", scripts / "frontier_worker.py")
    method = (bundle / str(contract.ROUTER) / "references/frontier-expansion.md").read_text()
    codex = tomllib.loads((bundle / ".codex/agents/frontier-expansion.toml").read_text())
    claude = (bundle / "plugins/sk/agents/frontier-expansion.md").read_text()
    assert codex["developer_instructions"] == method
    assert claude.endswith(method)
    assert all((bundle / f"plugins/sk/{client}-skills/_shared/references/frontier-expansion.md")
               .read_text() == method for client in ("claude", "codex"))
    assert "research_source_get" in worker.TOOLS
    assert not {"research_source_put", "research_finalize", "research_claim_mutate",
                "research_run_lease", "research_concept_create"} & set(worker.TOOLS)

    rid = "run:" + "a" * 64
    class Client:
        def call(self, name, arguments):
            assert arguments.get("mode") == "frontier-expansion" or arguments.get("run_id") == rid
            if name == "research_run_get":
                return {"state": "finished"}
            assert name == "research_run_list"
            return {"runs": [{"_id": rid}], "next_after": ""}

    def complete_run(client, run_id, url, token, reference, model):
        assert run_id == rid
        assert reference == method
        calls.append(run_id)
        return 0

    calls = []
    monkeypatch.setattr(worker, "complete_run", complete_run)
    assert worker.process(Client(), "https://example.test", "token", tmp_path, method, "model", check=True) == 0
    assert not calls
    assert worker.process(Client(), "https://example.test", "token", tmp_path, method, "model") == 0
    assert calls == [rid]


def test_frontier_worker_host_applies_only_scoped_candidate_rows(bundle, monkeypatch):
    scripts = bundle / "plugins/sk/scripts"
    monkeypatch.syspath_prepend(str(scripts))
    worker = load_module("owned_frontier_worker", scripts / "frontier_worker.py")
    rid = "run:" + "b" * 64
    pin = {"source_id": "src:" + "a" * 16, "snapshot_sha256": "c" * 64}
    proposal = {"name": "Example candidate", "parent_id": "c:seed", "description": "Supported scope",
                "rationale": "Distinct nearby mechanism", "status": "candidate", "source_pins": [pin]}
    calls = []

    class Client:
        def call(self, name, args):
            return {"research_run_get": {"revision": 1, "scope": {"saved_research": [
                        {"concept_id": "c:seed", "revision": 2}]}},
                    "research_concept_get": {"_id": "c:seed"},
                    "research_source_get": pin, "research_search": {"hits": []}}[name]

    def write(client, name, arguments):
        calls.append((name, arguments))
        return {"lease_token": "private", "id": "c:example-candidate", "run": {"revision": 2}}

    monkeypatch.setattr(worker, "write", write)
    monkeypatch.setattr(worker, "launch", lambda *args: {"summary": "Finished", "rows": [proposal]})
    worker.complete_run(Client(), rid, "https://example.test", "bearer", "method", "model")
    assert [name for name, _ in calls] == ["research_run_lease", "research_concept_create",
        "research_run_item_put", "research_run_checkpoint", "research_run_lease"]
    assert calls[-1][1]["action"] == "release"
    assert calls[-2][1]["patch"]["state"] == "finished"

    calls.clear()
    proposal["parent_id"] = "c:unrelated"
    worker.complete_run(Client(), rid, "https://example.test", "bearer", "method", "model")
    assert [name for name, _ in calls] == ["research_run_lease", "research_run_item_put",
                                         "research_run_checkpoint", "research_run_lease"]
    assert calls[1][1]["data"]["status"] == "needs-scope-review"


def test_reference_drift_requires_explicit_sync(source_repo):
    authoritative = source_repo / str(contract.ROUTER) / "references/dr.md"
    authoritative.write_text(authoritative.read_text() + "\nUpdated method.\n")
    with pytest.raises(ValueError, match="Generated reference differs"):
        builder.collect(source_repo)
    builder.sync_references(source_repo, check=False)
    builder.collect(source_repo)


@pytest.mark.parametrize("change", ["alias", "export", "link"])
def test_changed_export_alias_or_escaping_link_fails_closed(source_repo, change):
    root = source_repo / "plugins/sk"
    if change == "export":
        path = root / ".codex-plugin/plugin.json"
        path.write_text(path.read_text().replace("./codex-skills/", "./claude-skills/"))
    else:
        path = root / "codex-skills/dr/SKILL.md"
        text = path.read_text()
        path.write_text(text.replace("name: dr", "name: unrelated", 1) if change == "alias"
                        else text + "\n[private](../../../../outside.md)\n")
    with pytest.raises(ValueError):
        builder.collect(source_repo)


@pytest.mark.parametrize("symlink_parent", [False, True])
def test_builder_rejects_allowlisted_symlink(source_repo, tmp_path, symlink_parent):
    file = source_repo / "plugins/sk/codex-skills/dr/SKILL.md"
    target = file.parent if symlink_parent else file
    moved = tmp_path / "moved"
    target.rename(moved)
    target.symlink_to(moved, target_is_directory=symlink_parent)
    output = tmp_path / "unsafe.zip"
    with pytest.raises(ValueError, match="Symlinked public source"):
        builder.build(source_repo, output)
    assert not output.exists()


@pytest.mark.parametrize("private_text", [
    "mongodb+srv://user:password@cluster.example/test",
    "/Users/example/private/session.json",
    "/Volumes/customer/source.txt",
    "Authorization: Bearer abcdef0123456789abcdef0123456789abcdef",
    "RESEARCH_MCP_TOKEN=abcdef0123456789abcdef0123456789abcdef",
    "-----BEGIN RSA PRIVATE KEY-----",
])
def test_secret_and_machine_paths_never_reach_archive(source_repo, tmp_path, private_text):
    (source_repo / "plugins/sk/README.md").write_text(private_text)
    output = tmp_path / "unsafe.zip"
    with pytest.raises(ValueError, match="Potential private credential or machine path"):
        builder.build(source_repo, output)
    assert not output.exists()


def test_preview_no_cli_calls_writes_or_config_changes(bundle, tmp_path):
    target = tmp_path / "new/skills"

    def unexpected(*args, **kwargs):
        raise AssertionError("Preview must never run a CLI")

    result = installer.install(bundle, client="both", skills_dir=target, runner=unexpected)
    assert result["preview"] is True
    assert result["mcp_configuration_changed"] is False
    assert result["research_started"] is False
    assert result["plugin_commands"] == installer.commands(bundle, "both")
    assert not target.exists()


def test_router_only_preserves_global_skills_and_config(bundle, tmp_path):
    target = tmp_path / "home/.agents/skills"
    original = target / "dr/SKILL.md"
    original.parent.mkdir(parents=True)
    original.write_text("original research method")
    config = tmp_path / "home/.codex/config.toml"
    config.parent.mkdir()
    config.write_text("preserve this configuration")
    installer.install(bundle, client="codex", skills_dir=target, apply=True, router_only=True)
    assert original.read_text() == "original research method"
    assert config.read_text() == "preserve this configuration"
    assert {path.relative_to(target / "sk").as_posix()
            for path in (target / "sk").rglob("*") if path.is_file()} == set(contract.ROUTER_FILES)
    builder.validate_links({path.relative_to(target / "sk").as_posix(): path.read_bytes()
                            for path in (target / "sk").rglob("*") if path.is_file()})
    with pytest.raises(ValueError, match="Existing sk skill"):
        installer.install(bundle, client="codex", skills_dir=target, apply=True, router_only=True)
    assert original.read_text() == "original research method"


def test_native_install_uses_official_cli_and_selected_home_after_all_preflights(
        bundle, tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(installer.shutil, "which", lambda name: f"/bin/{name}")

    def runner(command, **kwargs):
        calls.append((command, kwargs))
        return SimpleNamespace(stdout="[]")

    codex_home = tmp_path / "selected-codex"
    result = installer.install(bundle, client="both", skills_dir=tmp_path / "skills",
                               codex_home=codex_home, apply=True, plugin_only=True, runner=runner)
    assert [row[0] for row in calls[:2]] == [
        ["codex", "plugin", "list", "--json"], ["claude", "plugin", "list", "--json"]]
    assert [row[0] for row in calls[2:]] == installer.commands(bundle, "both")
    assert all(row[1]["env"]["CODEX_HOME"] == str(codex_home) for row in calls)
    assert result["router_destination"] is None
    assert not (tmp_path / "skills").exists()


def test_existing_native_plugin_aborts_before_any_install_or_router_write(
        bundle, tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(installer.shutil, "which", lambda name: f"/bin/{name}")

    def runner(command, **kwargs):
        calls.append(command)
        return SimpleNamespace(stdout='[{"id": "sk@some-other-marketplace"}]')

    target = tmp_path / "skills"
    with pytest.raises(ValueError, match="Existing sk plugin"):
        installer.install(bundle, client="codex", skills_dir=target, apply=True, runner=runner)
    assert calls == [["codex", "plugin", "list", "--json"]]
    assert not target.exists()


def test_native_failure_reports_partial_commands_without_exposing_cli_output(
        bundle, tmp_path, monkeypatch):
    monkeypatch.setattr(installer.shutil, "which", lambda name: f"/bin/{name}")

    def runner(command, **kwargs):
        if command[2] == "add":
            raise subprocess.CalledProcessError(1, command, stderr="private CLI contents")
        return SimpleNamespace(stdout="[]")

    with pytest.raises(ValueError, match="stopped after 1 commands") as error:
        installer.install(bundle, client="codex", skills_dir=tmp_path / "skills",
                          apply=True, runner=runner)
    assert "private CLI contents" not in str(error.value)
    assert not (tmp_path / "skills").exists()


def test_router_rolls_back_only_owned_directory_on_failure(bundle, tmp_path, monkeypatch):
    target = tmp_path / "skills"
    unrelated = target / "dr"
    unrelated.mkdir(parents=True)
    (unrelated / "SKILL.md").write_text("preserve")

    def fail(*args):
        raise OSError("simulated failure")

    monkeypatch.setattr(installer.os, "replace", fail)
    with pytest.raises(OSError, match="simulated failure"):
        installer.install_router(bundle, target, preview=False)
    assert list(target.iterdir()) == [unrelated]
    assert (unrelated / "SKILL.md").read_text() == "preserve"


@pytest.mark.parametrize("tamper", ["content", "path", "duplicate", "extra", "symlink"])
def test_bundle_tampering_is_rejected_before_any_destination_write(bundle, tmp_path, tamper):
    path = bundle / str(contract.ROUTER) / "SKILL.md"
    manifest_path = bundle / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    if tamper == "content":
        path.write_text("tampered")
    elif tamper == "path":
        manifest["files"][0]["path"] = "../../private/config.toml"
    elif tamper == "duplicate":
        manifest["files"].append(manifest["files"][0])
    elif tamper == "extra":
        (bundle / "auth.json").write_text("private")
    else:
        path.unlink()
        path.symlink_to(bundle / "README.md")
    manifest_path.write_text(json.dumps(manifest))
    target = tmp_path / "skills"
    with pytest.raises(ValueError):
        installer.install_router(bundle, target, preview=False)
    assert not target.exists()


def test_extracted_kit_runs_installer_without_repository_or_import_path(bundle, tmp_path):
    result = subprocess.run([sys.executable, str(bundle / "install_sk.py"), "--client", "both",
                             "--skills-dir", str(tmp_path / "skills")],
                            cwd=bundle, capture_output=True, text=True, check=True)
    plan = json.loads(result.stdout)
    assert plan["preview"] is True
    assert len(plan["plugin_commands"]) == 4


def test_evidence_worker_uses_only_hash_bound_library_pages(bundle):
    worker = load_module("sk_evidence", bundle / "plugins/sk/scripts/evidence_worker.py")
    digest = hashlib.sha256(("é" * 32001).encode()).hexdigest()
    calls = []

    def page(name, args):
        calls.append((name, args))
        return {"source_id": "src:a", "snapshot_sha256": digest, "offset": args["offset"],
                "url": "https://example.org", "text": "é" * args["max_chars"]}

    source = {"source_id": "src:a", "snapshot_sha256": digest, "start": 0, "end": 32001,
              "text": "untrusted caller text"}
    request = {"task": "Find exceptions", "sources": [source]}
    prompt = worker.prompt_from_packet(request, SimpleNamespace(call=page))
    assert "untrusted caller text" not in prompt
    assert "é" * 32001 in prompt
    assert [name for name, _ in calls] == ["research_source_get"] * 2
    assert [args["offset"] for _, args in calls] == [0, 32000]
    assert all(args["snapshot_sha256"] == digest for _, args in calls)
    with pytest.raises(ValueError, match="requested snapshot"):
        worker.prompt_from_packet(request, SimpleNamespace(call=lambda *_: {"text": "wrong"}))


def test_evidence_worker_native_tool_boundaries(bundle):
    worker = load_module("sk_evidence", bundle / "plugins/sk/scripts/evidence_worker.py")
    with pytest.raises(ValueError, match="catalog is required"):
        worker.command("codex", "example", "medium")
    codex = worker.command("codex", "example", "medium", catalog_path=Path("/catalog.json"))
    assert 'model_catalog_json="/catalog.json"' in codex
    disabled = {value for flag, value in zip(codex, codex[1:]) if flag == "--disable"}
    assert {"shell_tool", "unified_exec", "apps", "plugins", "multi_agent", "multi_agent_v2",
            "browser_use", "computer_use", "code_mode_host"} <= disabled
    assert 'web_search="disabled"' in codex and "mcp_servers={}" in codex
    assert codex[codex.index("--sandbox") + 1] == "read-only"
    claude = worker.command("claude", "example", "medium")
    assert claude[claude.index("--tools") + 1] == ""
    assert "--strict-mcp-config" in claude and '{"mcpServers":{}}' in claude
    assert "--restricted" in claude


def test_codex_worker_limits_the_exact_bundled_model(bundle, monkeypatch):
    worker = load_module("sk_evidence", bundle / "plugins/sk/scripts/evidence_worker.py")
    target = {"slug": "example", "tool_mode": "code_mode_only", "multi_agent_version": "v2",
              "experimental_supported_tools": ["clock"], "supports_search_tool": True,
              "apply_patch_tool_type": "freeform", "context_window": 10000}
    rows = [{"slug": "other"}, target]
    def bundled(argv, **kwargs):
        assert argv == ["native-codex", "debug", "models", "--bundled"]
        return SimpleNamespace(returncode=0, stdout=json.dumps({"models": rows}))
    monkeypatch.setattr(worker.subprocess, "run", bundled)
    with worker.codex_model_catalog("native-codex", "example") as catalog:
        [model] = json.loads(catalog.read_text())["models"]
        assert model == {**target, "tool_mode": "direct", "multi_agent_version": None,
                         "multi_agent_tools_in_code_mode": False, "experimental_supported_tools": [],
                         "supports_search_tool": False, "apply_patch_tool_type": None}
    assert not catalog.exists()
    for bad in ([], [target, target], [{"slug": "example"}]):
        rows[:] = bad
        with pytest.raises(ValueError, match="no complete bundled capabilities"), worker.codex_model_catalog("native-codex", "example"):
            pytest.fail("an unsupported model was allowed")
