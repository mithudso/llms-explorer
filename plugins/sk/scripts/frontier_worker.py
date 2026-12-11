"""Run one planned frontier expansion in an isolated, library-only Codex session."""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import re
import subprocess
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from evidence_worker import codex_model_catalog, command
from library_client import ClientError, HostedClient, connection_settings

RUN_ID = re.compile(r"run:[0-9a-f]{64}\Z")
MODE = "frontier-expansion"
TOKEN_ENV = "SK_FRONTIER_WORKER_MCP_TOKEN"
TOOLS = (
    "research_run_get", "research_run_ledger", "research_concept_get", "research_concept_list",
    "research_related", "research_frontier", "research_incomplete", "research_search",
    "research_source_lookup", "research_source_get", "research_queue_list", "research_lease_list",
)
WRITES = frozenset({"research_run_lease", "research_run_checkpoint", "research_run_item_put",
                    "research_concept_create"})
TEXT = {"type": "string"}
PROPOSAL = {"type": "object", "additionalProperties": False,
            "properties": {"summary": TEXT, "rows": {"type": "array", "items": {
                "type": "object", "additionalProperties": False,
                "properties": {
                    "name": TEXT, "parent_id": TEXT, "description": TEXT, "rationale": TEXT,
                    "status": {"type": "string", "enum": ["candidate", "covered", "held", "source-gap"]},
                    "source_pins": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                        "properties": {"source_id": TEXT, "snapshot_sha256": TEXT},
                        "required": ["source_id", "snapshot_sha256"]}},
                }, "required": ["name", "parent_id", "description", "rationale", "status", "source_pins"],
            }}}, "required": ["summary", "rows"]}


def write(client, name, arguments):
    if name not in WRITES:
        raise ValueError("Unsupported frontier worker write")
    client.initialize()
    result = client._request("tools/call", {"name": name, "arguments": arguments})
    if result.get("isError"):
        raise ClientError("Frontier write was refused: " + name)
    return result.get("structuredContent") or json.loads(result["content"][0]["text"])


def pending_run(client, attempts):
    stale_before = (datetime.now(timezone.utc) - timedelta(minutes=15)).isoformat()
    cursor = ""
    for state in ("planned", "running"):
        while True:
            page = client.call("research_run_list", {"mode": MODE, "status": state, "after": cursor, "limit": 40})
            for row in page["runs"]:
                rid = row.get("_id", "")
                if state == "running" and row.get("updated_at", "") > stale_before:
                    continue
                if RUN_ID.fullmatch(rid) and attempts.get(rid, 0) < 2:
                    return rid
            cursor = page["next_after"]
            if not cursor:
                break
    return None


def launch(rid, url, token, reference, model, parents):
    with tempfile.TemporaryDirectory(prefix="sk-frontier-") as directory, codex_model_catalog("codex", model) as catalog:
        schema = Path(directory) / "schema.json"
        output = Path(directory) / "proposal.json"
        schema.write_text(json.dumps(PROPOSAL))
        argv = command("codex", model, "medium", catalog_path=catalog)
        argv[argv.index("mcp_servers={}")] = (
            "mcp_servers={research_library={url=" + json.dumps(url)
            + ', bearer_token_env_var="' + TOKEN_ENV + '", required=true, startup_timeout_sec=30, tool_timeout_sec=120,'
            + " enabled_tools=" + json.dumps(TOOLS) + "}}"
        )
        argv[-1:] = ["--output-schema", str(schema), "--output-last-message", str(output), "-"]
        prompt = ("Analyze only frontier run " + rid + ". The host owns its lease and all writes. "
                  "Use read-only library tools. Apply the evidence and scope method below and return the full "
                  "checked census in the JSON response schema. Allowed parent IDs: " + json.dumps(sorted(parents))
                  + ". Include pinned sources for each candidate. Do not claim to have written records. "
                  "The host will save eligible new candidates.\n\n" + reference)
        subprocess.run(argv, cwd=directory, input=prompt, text=True, check=True, timeout=900,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                env={**os.environ, TOKEN_ENV: token, "ENABLE_TOOL_SEARCH": "false"})
        if output.stat().st_size > 128 * 1024:
            raise ValueError("Frontier response exceeds its byte limit")
        return json.loads(output.read_text())


def complete_run(client, rid, url, token, reference, model):
    run = client.call("research_run_get", {"run_id": rid})
    parents = set()
    for pin in run["scope"]["saved_research"]:
        node = client.call("research_concept_get", pin)
        parents.update(filter(None, (node["_id"], node.get("parent_id"))))
    owner = "frontier-expansion"
    lease = write(client, "research_run_lease", {"run_id": rid, "owner": owner, "action": "acquire",
                   "expected_revision": run["revision"], "ttl_seconds": 1200})
    fence = {"run_id": rid, "owner": owner, "lease_token": lease["lease_token"]}
    try:
        draft = launch(rid, url, token, reference, model, parents)
        rows = draft["rows"]
        if not isinstance(rows, list) or not isinstance(draft["summary"], str) or len(rows) > 64:
            raise ValueError("Nonconforming frontier response")
        rev = run["revision"]
        for position, row in enumerate(rows):
            fields = ("name", "description", "rationale")
            if (not isinstance(row, dict) or any(not isinstance(row.get(k), str) or len(row[k]) > 2000 for k in fields)
                    or row.get("parent_id") not in parents or row.get("status") not in {"candidate", "covered", "held", "source-gap"}
                    or not isinstance(row.get("source_pins"), list) or len(row["source_pins"]) > 12):
                match = row if isinstance(row, dict) else {}
                row = {"name": str(match.get("name", ""))[:500], "parent_id": str(match.get("parent_id", ""))[:180],
                       "description": str(match.get("description", ""))[:2000], "ordinal": position,
                       "status": "needs-scope-review", "rationale": "Candidate falls outside the fenced scope or response limits"}
            key = hashlib.sha256(f"{position}:{row['name'].casefold().strip()}".encode()).hexdigest()[:24]
            if row["status"] == "candidate" and (not row["name"].strip() or len(row["name"]) > 500
                                                    or not readable_pins(client, row["source_pins"])):
                row.update(status="source-gap", rationale="Candidate needs a bounded name and readable exact source pins")
            if row["status"] == "candidate":
                exact = client.call("research_search", {"query": row["name"], "mode": "keyword", "top": 8})
                match = next((hit for hit in exact["hits"] if hit["name"].casefold() == row["name"].casefold()), None)
                if match:
                    row.update(status="covered", concept_id=match["concept_id"])
                else:
                    created = write(client, "research_concept_create", {
                        "name": row["name"], "description": row["description"], "request_id": f"frontier-{rid}-{key}"})
                    row["concept_id"] = created["id"]
            receipt = write(client, "research_run_item_put", {**fence, "expected_revision": rev,
                            "key": "frontier:" + key, "kind": "selection", "data": row})
            rev = receipt["run"]["revision"]
        write(client, "research_run_checkpoint", {**fence, "expected_revision": rev,
              "patch": {"state": "finished", "checkpoint": {"summary": draft["summary"][:8000], "rows": len(rows)}}})
    finally:
        write(client, "research_run_lease", {"run_id": rid, "owner": owner, "action": "release",
                                            "token": lease["lease_token"]})


def readable_pins(client, pins):
    if not pins:
        return False
    for pin in pins:
        if (not isinstance(pin, dict) or set(pin) != {"source_id", "snapshot_sha256"}
                or not isinstance(pin["source_id"], str) or not re.fullmatch(r"src:[0-9a-f]{16}", pin["source_id"])
                or not isinstance(pin["snapshot_sha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", pin["snapshot_sha256"])):
            return False
        try:
            source = client.call("research_source_get", {**pin, "max_chars": 1})
        except ClientError:
            return False
        if source.get("snapshot_sha256") != pin["snapshot_sha256"]:
            return False
    return True


def process(client, url, token, state_dir, reference, model, *, check=False):
    if check:
        print(json.dumps({"pending_run": pending_run(client, {}), "started": False}))
        return 0
    state_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (state_dir / "worker.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return 0
        state = state_dir / "attempts.json"
        attempts = json.loads(state.read_text()) if state.exists() else {}
        rid = pending_run(client, attempts)
        if not rid:
            return 0
        attempts[rid] = attempts.get(rid, 0) + 1
        with tempfile.NamedTemporaryFile(dir=state_dir, mode="w", delete=False) as out:
            json.dump(attempts, out)
        os.replace(out.name, state)

        complete_run(client, rid, url, token, reference, model)
        status = client.call("research_run_get", {"run_id": rid})["state"]
        print(json.dumps({"run_id": rid, "state": status, "attempt": attempts[rid]}))
        return 0 if status == "finished" else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codex-home", required=True, type=Path)
    parser.add_argument("--state-dir", required=True, type=Path)
    parser.add_argument("--model", default="gpt-6.1-sol")
    parser.add_argument("--loopback", action="store_true", help="Use the research MCP hosted on this Mac")
    parser.add_argument("--check", action="store_true", help="Discover one pending run without starting the agent")
    args = parser.parse_args()
    try:
        url, headers = connection_settings("research", args.codex_home)
        if args.loopback:
            url = "http://127.0.0.1:8767/mcp"
        authorization = headers.get("authorization", "")
        if set(headers) != {"authorization"} or not authorization.startswith("Bearer "):
            raise ValueError("The frontier worker needs the configured research bearer connection")
        client = HostedClient("research", url, headers, timeout=45)
        reference = (Path(__file__).resolve().parents[1] /
                     "codex-skills/_shared/references/frontier-expansion.md").read_text()
        return process(client, url, authorization[7:], args.state_dir, reference, args.model, check=args.check)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError, ClientError):
        parser.exit(1, "Frontier worker could not read, launch, or confirm the exact run.\n")


if __name__ == "__main__":
    raise SystemExit(main())
