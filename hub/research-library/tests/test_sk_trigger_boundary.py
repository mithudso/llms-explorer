"""Deterministic routing-boundary checks for the four SK skills.

This module makes no model call. It checks the trigger corpus in
``sk_trigger_corpus.json`` and the text of each skill description: the TRIGGER and
SKIP clauses exist, the description names the Mongo research library boundary and
the global twin, and the Claude and Codex guides of one skill draw the same
boundary. It cannot show that a router picks the right skill. Measured routing
needs a description-only reader run over the corpus (one fresh-context read of
the descriptions plus each query, graded against ``should_trigger`` and
``route_to``). The corpus keeps the trigger-eval shape (``query`` and
``should_trigger``) so each per-skill list can be exported as ``trigger-eval.json``.
"""

import importlib.util
import json
import re
from pathlib import Path

import pytest

REPO = Path(__file__).absolute().parents[3]
CORPUS = Path(__file__).with_name("sk_trigger_corpus.json")


def _contract():
    spec = importlib.util.spec_from_file_location(
        "sk_package_contract", REPO / "hub/research-library/distribution/sk/package_contract.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


contract = _contract()
MODES = contract.MODES
BOUNDARY = "names neither SK nor the Mongo research library"
SK_MARKER = re.compile(r"\bSK\b|/sk:|mongo|research library", re.IGNORECASE)


def description(path: Path) -> str:
    """Return the folded frontmatter description without needing a YAML parser."""
    lines = path.read_text().split("\n")
    assert lines[0] == "---", f"No frontmatter: {path}"
    start = lines.index("description: >-") + 1
    body = []
    for line in lines[start:]:
        if not line.startswith("  "):
            break
        body.append(line.strip())
    return " ".join(body)


def clause(text: str, label: str) -> str:
    match = re.search(rf"{label}: (.*?)(?= (?:TRIGGER|SKIP): |$)", text)
    assert match, f"Missing {label} clause"
    return match.group(1)


def guide(client: str, mode: str) -> Path:
    return REPO / f"plugins/sk/{client}-skills/{mode}/SKILL.md"


def global_twin(client: str, mode: str) -> str:
    return f"global /{mode} " if client == "claude" else f"global {mode} skill "


def sibling(client: str, mode: str) -> str:
    return f"sk:{mode}" if client == "claude" else f"$sk {mode}"


@pytest.fixture(scope="module")
def corpus():
    return json.loads(CORPUS.read_text())["skills"]


def test_corpus_parses_and_meets_the_per_skill_minimum(corpus):
    assert set(corpus) == set(MODES), "Corpus skills must be exactly the kit's skills"
    for mode, rows in corpus.items():
        assert isinstance(rows, list)
        queries = []
        for row in rows:
            assert isinstance(row["query"], str) and 8 <= len(row["query"]) <= 400
            assert type(row["should_trigger"]) is bool
            queries.append(row["query"])
        assert len(queries) == len(set(queries)), f"Duplicate queries for {mode}"
        positives = [row for row in rows if row["should_trigger"]]
        negatives = [row for row in rows if not row["should_trigger"]]
        assert len(positives) >= 5 and len(negatives) >= 5, mode
        routes = {row.get("route_to") for row in negatives}
        assert f"global:{mode}" in routes, f"{mode} needs a plain global-twin request"
        assert any(route and route.startswith("sk:") for route in routes), (
            f"{mode} needs a sibling-skill request"
        )


def test_corpus_skill_names_and_routes_are_known(corpus):
    allowed = {"none", *(f"global:{mode}" for mode in MODES), *(f"sk:{mode}" for mode in MODES)}
    for mode, rows in corpus.items():
        for row in rows:
            if row["should_trigger"]:
                assert "route_to" not in row, row["query"]
                assert SK_MARKER.search(row["query"]), (
                    f"Positive lacks an SK marker: {row['query']}"
                )
                continue
            route = row["route_to"]
            assert route in allowed, row["query"]
            assert route != f"sk:{mode}", (
                f"A should-not query routes to its own skill: {row['query']}"
            )
            if route.startswith("global:"):
                assert route == f"global:{mode}", f"Global twin of another skill: {row['query']}"
                assert not SK_MARKER.search(row["query"]), (
                    f"A plain global request must not name SK or Mongo: {row['query']}"
                )


@pytest.mark.parametrize("client", ["claude", "codex"])
@pytest.mark.parametrize("mode", MODES)
def test_description_keeps_trigger_skip_and_the_global_twin_boundary(client, mode, corpus):
    text = description(guide(client, mode))
    assert f"\nname: {mode}\n" in guide(client, mode).read_text()
    assert "MongoDB" in text.split("TRIGGER:")[0], "The lead clause must name MongoDB"
    trigger, skip = clause(text, "TRIGGER"), clause(text, "SKIP")
    assert trigger.strip() and skip.strip()
    assert BOUNDARY in skip, "SKIP must send requests that name neither SK nor Mongo elsewhere"
    assert global_twin(client, mode) in skip + " ", "SKIP must name the global twin"
    for row in corpus[mode]:
        route = row.get("route_to", "")
        if route.startswith("sk:"):
            assert sibling(client, route[3:]) in skip, (
                f"SKIP does not route {row['query']!r} to {route}"
            )


@pytest.mark.parametrize("mode", MODES)
def test_claude_and_codex_descriptions_draw_the_same_boundary(mode):
    def normal(text: str) -> str:
        text = re.sub(r"\$sk ([a-z-]+)", r"sk:\1", text)
        return re.sub(
            r"global (?:/([a-z-]+)|([a-z-]+) skill)",
            lambda m: f"global {m.group(1) or m.group(2)}",
            text,
        )

    claude, codex = description(guide("claude", mode)), description(guide("codex", mode))
    assert claude.split("TRIGGER:")[0] == codex.split("TRIGGER:")[0]
    assert normal(clause(claude, "SKIP")) == normal(clause(codex, "SKIP"))

    # Only the first quoted trigger phrase is client specific (`/sk:dr` against `$sk dr`).
    def rest(text: str) -> str:
        return clause(text, "TRIGGER").split('", ', 1)[1]

    assert rest(claude) == rest(codex)


def test_router_description_keeps_its_boundary():
    text = description(REPO / contract.ROUTER / "SKILL.md")
    assert "TRIGGER:" in text and BOUNDARY in clause(text, "SKIP")
    assert all(mode in clause(text, "SKIP") for mode in MODES)


def test_corpus_is_not_part_of_the_exported_kit():
    exported = {str(path) for path in contract.source_map().values()}
    assert not any("sk_trigger_corpus" in name or "test_sk_trigger" in name for name in exported)
    assert not any(name.startswith("hub/research-library/tests/") for name in exported)


def test_global_storage_depends_on_the_installed_skill():
    paths = [REPO / ".agents/skills/sk/SKILL.md", REPO / "plugins/sk/README.md"]
    paths.extend(guide(client, mode) for client in ("claude", "codex") for mode in MODES)
    for path in paths:
        text = path.read_text()
        assert "installed storage policy" in text, path
        assert not re.search(r"\(local (?:concept trees?|(?:llms )?files)\)", text), path
