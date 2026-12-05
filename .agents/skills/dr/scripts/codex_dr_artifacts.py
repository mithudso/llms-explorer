#!/usr/bin/env python3
"""Compile recorded DR claims and merge both local concept trees before finish."""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import io
import json
import os
import re
import shutil
import sys
import tempfile
from contextlib import nullcontext, redirect_stdout
from datetime import UTC, datetime
from pathlib import Path

PACK_FILES = ("llms.txt", "llms-full.txt", "llms-small.txt", "llms-facts.txt",
              "llms-vocabulary.txt", "units.jsonl", "concept-graph.json", "manifest.json")


def resolve_parent(nodes: list[dict], requested: str | None, queue_rows: list[dict]) -> str | None:
    """Find an existing ancestor without promoting a frontier-only parent."""
    if not requested:
        return None
    known = {node["concept"].casefold(): node["concept"] for node in nodes}
    for node in nodes:
        for alias in node.get("aliases", []):
            known.setdefault(alias.casefold(), node["concept"])
    edges = {}

    def add_edge(child, parent):
        if parent:
            canonical = known.get(parent.casefold(), parent)
            edges.setdefault(child.casefold(), {})[canonical.casefold()] = canonical

    for node in nodes:
        for child in node.get("childConcepts", []):
            add_edge(child, node["concept"])
    for row in queue_rows:
        add_edge(row["concept"], row.get("parentConcept") or row.get("parent"))
    current, seen = requested, set()
    while current.casefold() not in known:
        key = current.casefold()
        if key in seen:
            raise ValueError(f"research parent ancestry has a cycle: {requested}")
        seen.add(key)
        parents = edges.get(key, {})
        if len(parents) != 1:
            reason = "ambiguous" if parents else "unanchored"
            raise ValueError(f"research parent ancestry is {reason}: {requested}")
        current = next(iter(parents.values()))
    return known[current.casefold()]


def resolve_mongo_parent(nodes: list[dict], ancestors: list[dict],
                         projected_ids: dict[str, str] | None = None) -> str | None:
    """Resolve each projected ancestor by stable ID, then legacy title, then alias."""
    by_id: dict[str, set[str]] = {}
    legacy_titles: dict[str, set[str]] = {}
    legacy_aliases: dict[str, set[str]] = {}
    for node in nodes:
        title = node["concept"]
        canonical_id = node.get("canonicalConceptId")
        if canonical_id is not None:
            by_id.setdefault(canonical_id, set()).add(title)
            continue
        legacy_titles.setdefault(title.casefold(), set()).add(title)
        for alias in node.get("aliases") or ():
            legacy_aliases.setdefault(alias.casefold(), set()).add(title)
    for ancestor in ancestors:
        name = ancestor["name"].casefold()
        native_id = ancestor["id"]
        matches = by_id.get(native_id, set())
        if projected_ids and native_id in projected_ids:
            matches = matches | by_id.get(projected_ids[native_id], set())
        matches = matches or legacy_titles.get(name) or legacy_aliases.get(name)
        if not matches:
            continue
        if len(matches) > 1:
            raise ValueError(f"Mongo projection ancestry is ambiguous: {ancestor['name']}")
        return next(iter(matches))
    # The trusted lineage reached an explicit Mongo root, and every ancestor
    # is still absent from this legacy tree. Project the child at this root.
    return None


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ValueError(f"cannot load DR artifact dependency: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def repository() -> Path:
    configured = os.environ.get("LLMS_EXPLORER_REPO")
    if configured:
        return Path(configured).expanduser().resolve()
    for parent in Path(__file__).resolve().parents:
        if (parent / "scripts/sync_codex_research_skills.py").is_file():
            return parent
    return Path.home() / "dev/llms-explorer"


def pack_identity_matches(old_name, name: str, slug: str, nodes: list[dict]) -> bool:
    """An explicit alias on the stable-slug owner establishes rename identity."""
    if not isinstance(old_name, str):
        return False
    if old_name.casefold() == name.casefold():
        return True
    return any(node.get("slug") == slug and node["concept"].casefold() == name.casefold()
               and old_name.casefold() in {alias.casefold() for alias in (node.get("aliases") or []) if isinstance(alias, str)}
               for node in nodes)


def canonical_narrative(doc: dict) -> list[dict]:
    """Project all bound auxiliary rows, without qualifying producer prose."""
    if "auxiliary_assertions" not in doc:
        return []  # Legacy documents may contain unjudged summary text.
    assertions = doc["auxiliary_assertions"]
    if not isinstance(assertions, list):
        raise TypeError("compiled narrative lacks its canonical auxiliary judgments")
    if not assertions:
        if doc.get("summary", "").strip() or doc.get("disagreements") or doc.get("open_questions"):
            raise ValueError("compiled narrative lacks its canonical auxiliary judgments")
        return []
    if (not isinstance(assertions[0], dict) or not isinstance(assertions[0].get("concept_slug"), str)
            or not assertions[0]["concept_slug"]):
        raise ValueError("compiled narrative differs from its canonical auxiliary judgment")
    gate = load_module("compiled_auxiliary_contract", Path(__file__).with_name("research_gate.py"))
    expected = gate.auxiliary_rows(assertions[0]["concept_slug"], doc)
    if len(assertions) != len(expected):
        raise ValueError("compiled narrative lacks complete canonical auxiliary coverage")
    narrative = []
    for assertion, row in zip(assertions, expected):
        if (not isinstance(assertion, dict) or type(assertion.get("index")) is not int
                or any(assertion.get(key) != value for key, value in row.items())
                or assertion.get("validation_status") not in ("SUPPORTED", "NO-FACTUAL-ASSERTION")
                or not isinstance(assertion.get("evidence_ids"), list)
                or any(not isinstance(value, str) or not value for value in assertion["evidence_ids"])
                or len(set(assertion["evidence_ids"])) != len(assertion["evidence_ids"])
                or (assertion["validation_status"] == "SUPPORTED" and not assertion["evidence_ids"])
                or (assertion["validation_status"] == "NO-FACTUAL-ASSERTION" and assertion["evidence_ids"])):
            raise ValueError("compiled narrative differs from its canonical auxiliary judgment")
        if not row["sources"] or any(not url.startswith(("https://", "http://")) for url in row["sources"]):
            raise ValueError("compiled narrative requires original HTTP source URLs")
        narrative.append({
            "assertionId": assertion["claim_id"], "statementSha256": assertion["claim_sha256"],
            "assertionKind": assertion["assertion_kind"], "index": assertion["index"],
            "documentSlug": assertion["concept_slug"], "documentConcept": doc["concept"],
            "canonicalConceptId": doc.get("canonical_concept_id"),
            "text": assertion["text"], "sources": list(assertion["sources"]),
            "validationStatus": assertion["validation_status"], "evidenceIds": list(assertion["evidence_ids"]),
        })
    return narrative


def compile_claims(lca, out: Path, name: str, slug: str, docs: list[dict], status: str,
                   artifact_sha: str | None = None, concept_id: str | None = None) -> None:
    """Use the existing compiler with trusted rows; no lossy text re-harvest."""
    out.mkdir(parents=True, exist_ok=True)
    rows, narrative = [], []
    for doc in docs:
        # Only the auxiliary assertions from the verified canonical artifact
        # qualify prose. A summary or producer-supplied proposal flag alone does not.
        if artifact_sha:
            narrative.extend(canonical_narrative(doc))
    identities = [row["assertionId"] for row in narrative]
    if len(identities) != len(set(identities)):
        raise ValueError("compiled narrative contains duplicate canonical auxiliary identities")
    for doc in docs:
        for claim in doc["claims"]:
            if claim.get("validation_status") == "NO-FACTUAL-ASSERTION":
                raise ValueError("nonfactual auxiliary prose cannot be compiled as a claim")
            urls = claim["sources"]
            if not urls or any(not url.startswith(("https://", "http://")) for url in urls):
                raise ValueError(f"{doc['concept']}: llms claims require original HTTP source URLs")
            text = f"{claim['text']} ({claim['confidence']} confidence)"
            if claim.get("verified_as_of"):
                text += f" (verified as of {claim['verified_as_of']})"
            row = lca._unit(claim.get("canonical_claim_id", f"dr{len(rows) + 1:06d}"), "statement", text, urls[0],
                            heading=f"{doc['concept']} > {claim.get('section', 'core')}",
                            keywords=[doc["concept"]], origin="dr", also=urls[1:])
            row.update(matched=[name], relations=["about"], relation="about", score=1.0,
                       facet=lca.heuristic_facet(row), keep=True)
            row.update({key: claim[key] for key in ("validation_status", "origin_validation_status", "evidence_ids", "origin_evidence_ids", "remediation", "publication_redacted", "temporal") if key in claim})
            if doc.get("canonical_concept_id"):
                row["canonical_concept_id"] = doc["canonical_concept_id"]
            rows.append(row)
    compile_rows(lca, out, name, slug, rows,
                 {"summary": f"Source-anchored research for {name}. Run status: {status}.", "research_status": status,
                  **({"narrative": narrative} if narrative else {}),
                  **({"canonical_artifact_sha256": artifact_sha,
                      "canonical_concept_id": concept_id or next((d["canonical_concept_id"] for d in docs if d["concept"] == name),
                                                   "concept:" + hashlib.sha256(slug.encode()).hexdigest())} if artifact_sha else {})})


def compile_rows(lca, out: Path, name: str, slug: str, rows: list[dict], metadata: dict) -> None:
    """Compile authored synthesis, preserving statements and research dates."""
    from llms_txt import Document, IndexEntry, render_full, render_index
    from llms_txt.lint import parse_index, parse_vocab_line
    from llms_txt.split import heading_slug

    out.mkdir(parents=True, exist_ok=True)
    rows = [dict(row, matched=[name], relations=[row.get("relation", "about")],
                 facet=row.get("facet", row.get("section", "facts")), keep=True) for row in rows]
    (out / "pool.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    lexicon = {"concept": name, "slug": slug,
               "terms": [{"term": name, "relation": "self"}], "exclude": []}
    lexicon_path = out / "lexicon.json"
    lexicon_path.write_text(json.dumps(lexicon), encoding="utf-8")
    with redirect_stdout(io.StringIO()):
        lca.main(["compile", "--out", str(out), "--concept", name,
                  "--lexicon", str(lexicon_path), "--keep-lead-ins",
                  "--rights", "quote", "--budget-tokens", str(metadata.get("budget_tokens", 8000)),
                  "--summary", metadata.get("summary", f"Source-anchored research for {name}.")])
    manifest_path = out / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest["kept_units"] != len(rows):
        raise ValueError(f"{name}: llms compilation lost claims ({len(rows)} -> {manifest['kept_units']})")
    full = (out / "llms-full.txt").read_text(encoding="utf-8")
    for row in rows:
        if re.sub(r"\s+", " ", row["text"]).strip() not in full:
            raise ValueError(f"{name}: llms compilation clipped claim {row['id']}")
    by_id = {row["id"]: row for row in rows}
    units_path = out / "units.jsonl"
    with units_path.open(encoding="utf-8") as source:
        compiled_units = [json.loads(line) for line in source if line.strip()]
    if {row["id"] for row in compiled_units} != set(by_id):
        raise ValueError(f"{name}: llms compilation changed canonical identities")
    for unit in compiled_units:
        source = by_id[unit["id"]]
        if any(unit.get(key) != source.get(key) for key in ("text", "source_url", "also", "anchor")):
            raise ValueError(f"{name}: llms compilation changed canonical text or citations for {unit['id']}")
        unit.update({key: source[key] for key in ("canonical_concept_id", "validation_status", "origin_validation_status", "evidence_ids", "origin_evidence_ids", "remediation", "publication_redacted", "temporal") if key in source})
    # Older readers call splitlines(), which also treats these JSON string characters as newlines.
    escapes = str.maketrans({"\u0085": r"\u0085", "\u2028": r"\u2028", "\u2029": r"\u2029"})
    with units_path.open("w", encoding="utf-8") as destination:
        for unit in compiled_units:
            destination.write(json.dumps(unit, ensure_ascii=False).translate(escapes) + "\n")
    # The compiler lists undefined terms twice: as unsourced bold entries and
    # in its explicit research-gap section. Keep the gap section, so a missing
    # definition never masquerades as a sourced vocabulary entry (lint C6).
    vocabulary_path = out / "llms-vocabulary.txt"
    vocabulary = "\n".join(line for line in vocabulary_path.read_text(encoding="utf-8").splitlines()
                           if not (line.startswith("- **") and not re.search(r"https?://", line))) + "\n"
    vocabulary_path.write_text(vocabulary, encoding="utf-8")
    manifest["files"]["llms-vocabulary.txt"] = {"bytes": len(vocabulary.encode()),
                                                 "tokens": lca._tokens_of(vocabulary)}
    generated = metadata.get("generated", manifest["generated"])
    for filename in PACK_FILES:
        if filename.endswith(".txt"):
            path = out / filename
            catalogue = path.read_text(encoding="utf-8")
            catalogue = catalogue.replace("· generated " + manifest["generated"], "· generated " + generated)
            path.write_text(catalogue, encoding="utf-8")
    graph = json.loads((out / "concept-graph.json").read_text(encoding="utf-8"))
    graph["generated"] = generated
    (out / "concept-graph.json").write_text(json.dumps(graph, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    # These catalogues synthesize multiple sources. Their document owner is the
    # concept reader, while each unchanged unit retains its external citation.
    site = load_module("codex_pack_site_urls", repository() / "site/tools/gen_concept_facts.py")
    reader_url = f"{site.default_site_url()}/tree/{slug}/"
    for filename in ("llms-full.txt", "llms-small.txt"):
        path = out / filename
        catalogue = path.read_text(encoding="utf-8")
        if filename == "llms-full.txt" and metadata.get("narrative"):
            # Keep complete authored prose outside units and the short index
            # summary. Recompiling a scrubbed public pack follows this same path.
            catalogue = catalogue.rstrip() + "\n\n" + site.render_narrative(metadata["narrative"])
        path.write_text(render_full([Document(name, reader_url, catalogue)],
                                    title=name, generated=generated), encoding="utf-8")
    # Describe the emitted vocabulary and graph, without inventing definitions
    # or neighbours. Keep the compiler's navigation through the shared parser.
    defined = sum(bool(parsed and parsed[2]) for line in vocabulary.splitlines()
                  if (parsed := parse_vocab_line(line)))
    undefined = manifest["lexicon"]["terms"] - defined
    manifest["lexicon"].update(defined=defined, undefined=undefined)
    descriptions = {
        "llms-small.txt": "Budgeted selection of complete units by facet",
        "llms-full.txt": "Every kept unit by facet with original source citations",
        "llms-vocabulary.txt": f"{defined} defined terms; {undefined} named, not yet defined terms",
        "concept-graph.json": f"{len(graph['nodes'])} nodes; {len(graph['edges'])} relation edges",
    }
    index = parse_index((out / "llms.txt").read_text(encoding="utf-8"))
    entries = []
    for entry in index["entries"]:
        description = descriptions.get(entry["url"], entry["notes"])
        if entry["url"] in descriptions and entry["url"].endswith(".txt"):
            token_count = lca._tokens_of((out / entry["url"]).read_text(encoding="utf-8"))
            description += f" — ≈{token_count} tokens"
        url = entry["url"]
        if entry["section"] == "Facets":
            url = "llms-full.txt#" + heading_slug(entry["name"])
        entries.append(IndexEntry(entry["name"], url, description, entry["section"],
                                  optional=entry["section"] == "Optional"))
    (out / "llms.txt").write_text(render_index(entries, title=index["h1"][0][1],
        summary=" ".join(text for _, text in index["blockquote"]), generated=generated), encoding="utf-8")
    manifest.update({key: value for key, value in metadata.items() if key not in manifest})
    manifest["generated"] = generated
    for filename in manifest["files"]:
        text = (out / filename).read_text(encoding="utf-8")
        manifest["files"][filename] = {"bytes": len(text.encode()), "tokens": lca._tokens_of(text)}
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    if any(not (out / filename).is_file() for filename in PACK_FILES):
        raise ValueError(f"{name}: llms compiler did not produce all required files")


def public_pack_files(repo: Path, hub: Path, files: dict, lca, withheld=()) -> dict:
    """Recompile a publication-safe copy; leave private inputs untouched."""
    scrub = load_module("codex_pack_scrub", repo / "scripts/publish_scrub.py")
    website = load_module("codex_pack_publication", repo / "scripts/research_site_sync.py")
    cache = hub / "research/.site-public-references.json"
    blocked = set(withheld)
    if cache.is_file():
        blocked.update(key for key, value in json.loads(cache.read_text(encoding="utf-8")).items() if not value["public"])
    terms = [*scrub.gate.denylist(), *blocked]
    original_metadata = json.loads(files["manifest.json"])
    metadata = website.publication_pack(original_metadata, scrub, terms)
    for original, assertion in zip(original_metadata.get("narrative", []), metadata.get("narrative", [])):
        if any(assertion.get(key) != original.get(key) for key in ("text", "sources")):
            assertion.setdefault("originValidationStatus", original["validationStatus"])
            assertion["validationStatus"] = "REDACTED-PROJECTION"
    originals = [json.loads(line) for line in files["units.jsonl"].split("\n") if line.strip()]
    rows = []
    for original in originals:
        row = website.publication_pack(original, scrub, terms)
        rows.append(row)
        if any(row.get(key) != original.get(key) for key in ("text", "source_url", "also")) and "validation_status" in row:
            if row["validation_status"] == "REMEDIATED-PROJECTION":
                row["publication_redacted"] = True
            else:
                row.setdefault("origin_validation_status", row["validation_status"])
                row["validation_status"] = "REDACTED-PROJECTION"
    if not rows or any(row.get("origin") != "dr" for row in rows):
        raise ValueError("Repository claim export requires authored DR units")
    with tempfile.TemporaryDirectory(prefix="public-dr-pack-") as temporary:
        out = Path(temporary)
        compile_rows(lca, out, metadata["concept"], metadata["slug"], rows, metadata)
        return {filename: (out / filename).read_text(encoding="utf-8") for filename in PACK_FILES}


def _finalize_artifacts(shared, manifest: dict, claims: dict[str, dict], status: str,
                       repo: Path | None = None, transaction=None, artifact=None) -> dict:
    """Back up and merge each tree independently; mirror packs in both roots.

    Callers hold the run lock. The global DR lock serializes this operation with
    other DR finish operations. Existing tree placement and slugs win.
    """
    if not claims:
        return {"ok": True, "skipped": "no recorded claims", "packs": [], "trees": []}
    repo = repo or repository()
    sys.path.insert(0, str(repo / "scripts"))
    lca = load_module("codex_dr_lca", repo / ".claude/skills/llms-concept-abstractor/scripts/concept_abstract.py")
    sync = load_module("codex_dr_tree_sync", repo / "scripts/codex_research_assets/concept-family-explorer/scripts/sync_trees.py")
    scrub = load_module("codex_dr_publication_scrub", repo / "scripts/publish_scrub.py")
    ct = shared.concept_tree
    run = shared.run_dir(manifest["slug"])
    tree_paths = {"hub": shared.HUB_DIR / "concept-tree/tree.json",
                  "repository": repo / "concept-tree/tree.json"}
    topic = artifact["topic"] if artifact else manifest["topic"]
    by_name = {}
    for doc in claims.values():
        by_name.setdefault(doc["concept"], []).append(doc)
    cohort_parent = manifest.get("cohort_parent")
    managed = manifest.get("research_library_managed", {})
    mongo_ancestry = managed.get("projection_ancestry")
    documents = (by_name if cohort_parent else
                 {topic: list(claims.values()),
                  **{name: docs for name, docs in by_name.items() if name != topic}})
    today = shared._today()
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S.%fZ")
    backup = run / "artifacts/backups" / stamp

    with nullcontext() if transaction else shared.locked(shared.RESEARCH_DIR / ".global.lock"):
        planned, jobs = {}, {}
        for label, path in tree_paths.items():
            if not path.is_file():
                raise ValueError(f"DR artifact tree not found: {path}")
            before = ct.load_nodes(path)
            after = copy.deepcopy(before)
            def owner_title(value, nodes=after):
                titles = {node["concept"].casefold(): node["concept"] for node in nodes}
                for node in nodes:
                    for alias in node.get("aliases", []):
                        titles.setdefault(alias.casefold(), node["concept"])
                return titles.get(value.casefold(), value) if value else value
            for name in documents:
                current = owner_title(name)
                if current != name:
                    ct.rename(after, current, name)
            existing = {node["concept"]: node for node in after}
            queue_path = path.with_name("RESEARCH_QUEUE.md")
            queue_rows = ct.load_queue(queue_path) if queue_path.is_file() else []
            for name, docs in documents.items():
                children = [child for doc in docs for child in doc.get("child_concepts", [])]
                if name == topic:
                    children += [child for child in by_name if child != topic]
                # Keep each target's curated placement. Only new nodes receive
                # the run's proposed parent. A frontier-only parent resolves to
                # its documented existing ancestor without completing the parent.
                parent = existing[name].get("parentConcept") if name in existing else (
                    manifest.get("cohort_parents", {}).get(name) or cohort_parent
                    or (manifest.get("parent_concept") if name == topic else topic))
                if name not in existing:
                    if name == topic and mongo_ancestry is not None:
                        parent = resolve_mongo_parent(after, mongo_ancestry, managed.get("projection_parent_ids"))
                    else:
                        parent = resolve_parent(after, parent, queue_rows)
                skill_id = manifest.get("skill_id") or manifest["slug"]
                if manifest.get("kind") == "spoke" and manifest.get("hub"):
                    skill_id = f"{manifest['hub']}/references/{skill_id}.md"
                sync.upsert(ct, after, {
                    "concept": name, "skillId": skill_id if ct.skill_paths(skill_id) else None,
                    "parentConcept": owner_title(parent), "childConcepts": [owner_title(child) for child in children],
                    "aliases": manifest.get("aliases", []) if name == topic else [],
                    "sourcesCount": len({url for doc in docs for claim in doc["claims"] for url in claim["sources"]}),
                    "conceptsCount": len(docs), "researchedAt": today,
                }, today)
            for node in after:
                if node["concept"] in documents:
                    slug = node["slug"]
                    if slug in jobs and jobs[slug] != node["concept"]:
                        raise ValueError(f"DR pack slug collision: {slug}")
                    jobs[slug] = node["concept"]
                    node["llmsFile"] = f"{slug}.llms/llms-facts.txt"
                    if artifact:
                        if label == "hub" and slug != artifact["concept_slugs"][node["concept"]]:
                            raise ValueError("hub slug differs from frozen canonical owner: " + node["concept"])
                        node["canonicalConceptId"] = artifact["concept_ids"][node["concept"]]
                        node["canonicalArtifactSha256"] = artifact["artifact_sha256"]
            # Preserve init --alias semantics for frontier placeholders in
            # both trees. A name with its own researched node stays intact.
            known_names = {node["concept"] for node in after}
            consumed = set(manifest.get("aliases", [])) - known_names
            for node in after:
                node["childConcepts"] = [child for child in node.get("childConcepts", [])
                                         if child not in consumed]
            new_problems = set(ct.ConceptTree(after).validate()) - set(ct.ConceptTree(before).validate())
            if len(after) < len(before) or new_problems:
                raise ValueError(f"DR tree merge refused for {path}: {sorted(new_problems)}")
            planned[label] = before, after

        private_names = set()
        for name, source_documents in documents.items():
            if any(scrub._matches(title, scrub.gate.denylist()) for doc in source_documents
                   for title in [doc.get("recorded_concept_title", ""), *doc.get("recorded_concept_titles", [])]):
                private_names.add(name)
        if scrub._matches(" ".join(filter(None, (topic, manifest["topic"], cohort_parent, manifest.get("parent_concept")))), scrub.gate.denylist()):
            private_names.update(documents)
        while True:
            discovered = set()
            for _, after in planned.values():
                _, excluded, _ = scrub.filter_tree(after, scrub.gate.denylist(), private_names)
                discovered.update(excluded)
            if discovered <= private_names:
                break
            private_names.update(discovered)
        for _, target_nodes in planned.values():
            for node in target_nodes:
                if node["concept"] in private_names:
                    node["publicationPrivate"] = True
        before, after = planned["repository"]
        public_after, _, _ = scrub.filter_tree(after, scrub.gate.denylist(), private_names)
        public_before, _, _ = scrub.filter_tree(before, scrub.gate.denylist(), private_names)
        problems = set(ct.ConceptTree(public_after).validate()) - set(ct.ConceptTree(before).validate())
        if len(public_after) < len(public_before) or problems:
            raise ValueError(f"DR publication tree merge refused: {sorted(problems)}")
        planned["repository"] = before, public_after

        destinations = [(label, root / f"{slug}.llms", slug, name)
                        for label, root in (("hub", shared.HUB_DIR / "llms-concepts"),
                                            ("repository", repo / "outputs/llms-concepts"))
                        for slug, name in jobs.items() if label == "hub" or name not in private_names]
        excluded_destinations = [("repository", repo / "outputs/llms-concepts" / f"{slug}.llms", slug, name)
                                 for slug, name in jobs.items() if name in private_names]
        # Check every destination before writing any packs or trees.
        owners = [node for before, after in planned.values() for node in [*after, *before]]
        for _, dest, slug, name in [*destinations, *excluded_destinations]:
            if dest.exists():
                old_manifest = dest / "manifest.json"
                if not old_manifest.is_file() or not pack_identity_matches(
                        json.loads(old_manifest.read_text()).get("concept"), name, slug, owners):
                    raise ValueError(f"refusing to replace another concept's pack: {dest}")
            if transaction:
                transaction.remember(dest)
        staging = run / "artifacts"
        staging.mkdir(parents=True, exist_ok=True)
        pack_receipts = []
        with tempfile.TemporaryDirectory(prefix="compile-", dir=staging) as temporary:
            compiled = Path(temporary)
            for slug, name in jobs.items():
                compile_claims(lca, compiled / slug, name, slug, documents[name], status,
                               artifact["artifact_sha256"] if artifact else None,
                               artifact["concept_ids"][name] if artifact else None)
            originals = {slug: {filename: (compiled / slug / filename).read_text() for filename in PACK_FILES} for slug in jobs}
            verifier = repo / "scripts/public_research_references.py"
            reference_writes, withheld = {}, []
            if verifier.is_file():
                reference_writes, withheld = load_module("codex_pack_reference_check", verifier).resolve(
                    repo, shared.HUB_DIR, {dest / filename: originals[slug][filename]
                                          for label, dest, slug, _ in destinations if label == "repository"
                                          for filename in PACK_FILES})
            public = {slug: public_pack_files(repo, shared.HUB_DIR, originals[slug], lca, withheld)
                      for label, _, slug, _ in destinations if label == "repository"}
            if artifact:
                canonical = load_module("canonical_public_projection", Path(__file__).with_name("research_artifact.py"))
                for slug, contents in public.items():
                    projection = canonical.public_projection(contents)
                    shared.atomic_write(repo / "outputs/research-artifacts" / (slug + ".json"), json.dumps(projection, indent=2) + "\n")
                for _, _, slug, _ in excluded_destinations:
                    path = repo / "outputs/research-artifacts" / (slug + ".json")
                    if path.exists():
                        transaction.write(path, None)
            for path, text in reference_writes.items():
                shared.atomic_write(path, text)
            for label, dest, slug, name in destinations:
                contents = originals[slug] if label == "hub" else public[slug]
                changed = [filename for filename in PACK_FILES if not (dest / filename).is_file()
                           or (dest / filename).read_text() != contents[filename]]
                if changed and dest.exists():
                    shutil.copytree(dest, backup / label / dest.name)
                for filename in changed:
                    shared.atomic_write(dest / filename, contents[filename])
                pack_receipts.append({"target": label, "concept": name, "path": str(dest),
                                      "claims": sum(len(doc["claims"]) for doc in documents[name]),
                                      "changed": changed})
        for label, dest, _, _ in excluded_destinations:
            if dest.exists():
                shutil.copytree(dest, backup / label / dest.name)
                shutil.rmtree(dest)
        tree_receipts = []
        for label, path in tree_paths.items():
            before, after = planned[label]
            if before != after:
                saved = backup / label / "tree.json"
                saved.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, saved)
                shared.atomic_write(path, json.dumps(after, indent=2, ensure_ascii=False) + "\n")
            tree_receipts.append({"target": label, "path": str(path),
                                  "before": len(before), "after": len(after), "changed": before != after})
        receipt = {"ok": True, "status": status, "packs": pack_receipts, "trees": tree_receipts,
                   "excluded_repository_concepts": sorted(private_names & set(documents)),
                   "backup": str(backup) if backup.exists() else None}
    website = load_module("codex_dr_website", repo / "scripts/research_site_sync.py")
    # Each tree can retain its own curated slug. Only repository targets are
    # readers; private-only completion retains the existing privacy sweep.
    reader_slugs = sorted({node["slug"] for node in planned["repository"][1]
                           if node["concept"] in documents and node["concept"] not in private_names})
    receipt["website"] = website.sync(repo, shared.HUB_DIR, apply=True, merge_tree=False,
                                      authoritative_slugs=list(jobs), transaction=transaction,
                                      only_slugs=reader_slugs)
    shared.atomic_write(run / "artifacts/receipt.json", json.dumps(receipt, indent=2) + "\n")
    return receipt


def _transactional_finalize(shared, manifest: dict, claims: dict[str, dict], status: str,
                       repo: Path | None = None) -> dict:
    checkpoint = getattr(shared, "_research_library_lease_checkpoint", None)
    if callable(checkpoint):
        checkpoint()
    if not claims:
        return {"ok": True, "skipped": "no recorded claims", "packs": [], "trees": []}
    canonical = load_module("canonical_research_artifact", Path(__file__).with_name("research_artifact.py"))
    transactions = load_module("research_projection_transaction", Path(__file__).with_name("research_transaction.py"))
    root = shared.run_dir(manifest["slug"]) / "artifacts/transactions"
    transactions.recover_pending(shared.RESEARCH_DIR, repo or repository(), scope_root=root)
    artifact, path = canonical.build(shared, manifest, claims, status)
    transaction = transactions.Transaction(root / datetime.now(UTC).strftime("%Y%m%dT%H%M%S.%fZ"),
                                           registry=transactions.registry_dir(shared.RESEARCH_DIR))
    original = shared.atomic_write
    shared.atomic_write = transaction.write
    try:
        receipt = _finalize_artifacts(shared, manifest, artifact["documents"], status, repo, transaction, artifact)
        stored = canonical.verify(json.loads(path.read_text()))
        if stored != artifact:
            raise ValueError("canonical artifact changed during projection")
        if manifest.get("gate_contract_version") in (2, 3, 4):
            shared.verify_current_gate(shared.load_manifest(manifest["slug"]))
        receipt["canonical_artifact"] = {"sha256": artifact["artifact_sha256"], "path": str(path),
                                         "validation": artifact["validation"]}
        receipt["transaction"] = str(transaction.root / "journal.json")
        transaction.write(shared.run_dir(manifest["slug"]) / "artifacts/receipt.json", json.dumps(receipt, indent=2) + "\n")
        # A lost distributed fence rolls back every projection in this journal.
        if callable(checkpoint):
            checkpoint()
        transaction.commit()
        return receipt
    except BaseException:
        transaction.rollback()
        raise
    finally:
        shared.atomic_write = original


def finalize_artifacts(shared, manifest: dict, claims: dict[str, dict], status: str,
                       repo: Path | None = None) -> dict:
    with shared.locked(shared.RESEARCH_DIR / ".global.lock"):
        return _transactional_finalize(shared, manifest, claims, status, repo)
