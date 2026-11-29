"""Removed website surfaces must stay absent after a complete build."""
import sys
from pathlib import Path

import pytest

SITE = Path(__file__).resolve().parents[1]
DIST = SITE / "dist"
sys.path.insert(0, str(SITE / "tools"))
import check_publication  # noqa: E402


def test_removed_surfaces_are_absent_from_the_build():
    check_publication.check(DIST)
    for page in ("tree/index.html", "tree/3d/index.html", "context/index.html"):
        assert (DIST / page).is_file()
    home = (DIST / "index.html").read_text()
    assert 'href="/directory/"' not in home
    assert 'href="/tree/"' in home


SELLER = "google.com, pub-1706083044457708, DIRECT, f08c47fec0942fa0\n"


@pytest.fixture
def isolated(tmp_path):
    """A build output and a site tree that hold no published articles of their own.

    Checking against the real site would make these guards fail whenever an article is
    published, because its images are not in the empty build output."""
    site = tmp_path / "repo/site"
    (site / "public").mkdir(parents=True)
    (tmp_path / "repo/ads.txt").write_text(SELLER)
    (site / "public/ads.txt").write_text(SELLER)
    dist = tmp_path / "dist"
    dist.mkdir()
    return dist, site


@pytest.mark.parametrize("route", ["directory/index.html", "sources/hub/doc/index.html",
                                  "downloads/sources/hub/doc.md", "llms-full/files/doc.txt"])
def test_publication_guard_rejects_reintroduced_content(isolated, route):
    dist, site = isolated
    target = dist / route
    target.parent.mkdir(parents=True)
    target.write_text("archived content")
    with pytest.raises(ValueError, match="Removed website content"):
        check_publication.check(dist, site=site)


def test_publication_guard_rejects_merged_archived_corpora(isolated):
    dist, site = isolated
    (dist / "llms.txt").write_text("# Site\n<!-- migrated sections below: -->")
    with pytest.raises(ValueError, match="Archived repository corpus"):
        check_publication.check(dist, site=site)


def test_publication_guard_requires_a_real_missing_page_response(isolated):
    dist, site = isolated
    for name in ("llms.txt", "llms-facts.txt"):
        (dist / name).write_text("# Original site content")
    with pytest.raises(ValueError, match="Missing 404.html"):
        check_publication.check(dist, site=site)


@pytest.mark.parametrize("body", [None, "<html>Homepage fallback</html>",
                                  "google.com, pub-0000000000000000, DIRECT, f08c47fec0942fa0\n"])
def test_publication_guard_rejects_missing_or_wrong_root_ads_txt(isolated, body):
    dist, site = isolated
    for name in ("llms.txt", "llms-facts.txt", "404.html"):
        (dist / name).write_text("Original site content")
    if body is not None:
        (dist / "ads.txt").write_text(body)
    with pytest.raises(ValueError, match="Missing or incorrect Google seller record"):
        check_publication.check(dist, site=site)
