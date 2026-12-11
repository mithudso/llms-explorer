"""Run one planned frontier expansion in an isolated, library-only Codex session."""

from __future__ import annotations

import argparse
import fcntl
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
    "research_run_get", "research_run_lease", "research_run_checkpoint", "research_run_ledger",
    "research_run_item_put", "research_concept_get", "research_concept_list",
    "research_related", "research_frontier", "research_incomplete", "research_search",
    "research_source_lookup", "research_source_get", "research_queue_list", "research_lease_list",
    "research_concept_create",
)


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


def launch(rid, url, token, reference, model):
    with tempfile.TemporaryDirectory(prefix="sk-frontier-") as directory, codex_model_catalog("codex", model) as catalog:
        argv = command("codex", model, "medium", catalog_path=catalog)
        argv[argv.index("mcp_servers={}")] = (
            "mcp_servers={research_library={url=" + json.dumps(url)
            + ', bearer_token_env_var="' + TOKEN_ENV + '", required=true, startup_timeout_sec=30, tool_timeout_sec=120,'
            + " enabled_tools=" + json.dumps(TOOLS) + "}}"
        )
        prompt = ("Handle only frontier run " + rid + ". Acquire the exact child lease before planning, "
                  "skip the run if already leased, and keep all reports in its ledger.\n\n" + reference)
        result = subprocess.run(argv, cwd=directory, input=prompt, text=True, check=False, timeout=900,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                env={**os.environ, TOKEN_ENV: token, "ENABLE_TOOL_SEARCH": "false"})
    return result.returncode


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

        result = launch(rid, url, token, reference, model)
        status = client.call("research_run_get", {"run_id": rid})["state"]
        print(json.dumps({"run_id": rid, "agent_exit": result, "state": status, "attempt": attempts[rid]}))
        return result or (0 if status in {"finished", "blocked", "paused"} else 1)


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
