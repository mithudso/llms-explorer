"""Parsed routing identifiers must survive the YAML representation intact."""
import os
from pathlib import Path
import re

import pytest
import yaml

SKILLS = Path(__file__).resolve().parents[2]
SOURCE = Path(os.environ.get("SKO_TEST_SKILLS_ROOT", SKILLS))
NAMES = ["artifact-to-procedure", "crawl-customer-to-llms", "crawl-repo-to-llms",
         "crawl-to-llms-txt", "llms-concept-abstractor", "llms-deep-optimizer",
         "memory-to-llms-txt", "note-organizer", "notes-to-llms", "notes-to-llms-txt",
         "skill-tree-architect"]


def read_description(name):
    source = SOURCE / name / "SKILL.md"
    if name != "artifact-to-procedure" and "SKO_TEST_SKILLS_ROOT" not in os.environ and not source.is_file():
        pytest.skip(f"{name} is outside this standalone package")
    return yaml.safe_load(source.read_text().split("---", 2)[1])["description"]


@pytest.mark.parametrize("name", NAMES)
def test_folded_description_preserves_complete_tokens(name):
    description = read_description(name)
    assert not re.search(r"[\w/][\w/-]*-\s+[a-z][\w-]*(?:\.[a-z]+)?", description), description
    assert len(description) <= 1000


@pytest.mark.parametrize("name,token", [
    ("crawl-repo-to-llms", "/crawl-repo2llms"),
    ("memory-to-llms-txt", "notes-to-llms-txt"),
    ("note-organizer", "content-ingestion-extraction"),
    ("notes-to-llms", "references/document-distiller.md"),
])
def test_concrete_alias_and_deferral_tokens(name, token):
    assert token in read_description(name)
