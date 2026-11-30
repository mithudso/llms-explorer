"""Test the SEO ledger's actual evidence barriers."""

from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from seo_check import CATALOG, file_hash, fingerprint, load_catalog, validate


class SeoCheckTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        self.source = self.base / "template.html"
        self.source.write_text('<meta name="robots" content="noindex">', encoding="utf-8")
        prior = self.receipt("before.log", "FAIL: public fixture has unintended noindex", "EXECUTED")
        self.source.write_text('<meta name="robots" content="index">', encoding="utf-8")
        self.current = fingerprint([self.source])
        observed = self.receipt("response.txt", "200 public page, index; private control, noindex", "OBSERVED")
        review = self.receipt("review.txt", "Fresh reviewer verified the intended output", "ISOLATED")
        self.catalog = self.base / "methods.json"
        data = load_catalog()
        data["families"] = [f for f in data["families"] if f["id"] == "C"]
        data["methods"] = [m for m in data["methods"] if m["id"] in {"C02", "C04"}]
        self.catalog.write_text(json.dumps(data), encoding="utf-8")
        self.plan = {
            "schema": 1, "catalog_sha256": file_hash(self.catalog), "target": "fixture preview",
            "cells": ["public", "excluded"], "plan": {"C02": ["public", "excluded"], "C04": []},
        }
        self.report = {
            **deepcopy(self.plan), "version": "1.0.0", "delta": "Repaired index directive",
            "status": "CLEAN", "runtime": "fixture build 2", "editable": True,
            "fingerprint": self.current, "final_sweep_no_edits": True, "runtime_evidence": [observed],
            "passes": [
                {"id": "C02", "status": "PASS", "reason": "matched index intent",
                 "checked": ["public", "excluded"], "evidence": [observed]},
                {"id": "C04", "status": "N_A", "reason": "checked this fixture has no crawler logs",
                 "checked": [], "evidence": [observed]},
            ],
            "findings": [
                {"id": "wrong-directive", "methods": ["C02"], "severity": "Medium",
                 "status": "FIXED", "locator": "template.html", "criterion": "stated index intent",
                 "impact": "public guide is excluded", "verification": {
                     "test": "replay public and excluded control", "before": [prior],
                     "before_result": "FAIL", "after_result": "PASS", "after": [observed],
                 }},
            ],
            "independent_review": {"verdict": "PASS", "evidence": [review]},
        }

    def receipt(self, name, contents, kind):
        path = self.base / name
        path.write_text(contents, encoding="utf-8")
        return {"path": name, "sha256": file_hash(path),
                "fingerprint": fingerprint([self.source]), "kind": kind}

    def check(self):
        return validate(self.report, self.plan, [self.source], self.base, self.catalog)

    def test_catalog_is_complete_and_source_linked(self):
        data = load_catalog(CATALOG)
        self.assertGreaterEqual(len(data["methods"]), 85)
        self.assertGreaterEqual(len(data["families"]), 15)
        self.assertEqual(len({m["id"] for m in data["methods"]}), len(data["methods"]))

    def test_clean_with_current_bound_evidence(self):
        self.assertEqual(self.check(), [])

    def test_scope_shrink_is_rejected(self):
        self.report["plan"]["C02"].remove("excluded")
        self.report["passes"][0]["checked"].remove("excluded")
        self.assertIn("frozen plan changed: plan", self.check())

    def test_missing_method_is_rejected(self):
        del self.report["passes"][1]
        self.assertIn("final sweep must include each catalog method exactly once in order", self.check())

    def test_pass_requires_every_planned_cell(self):
        self.report["passes"][0]["checked"] = ["public"]
        self.assertIn("C02: pass has incomplete planned coverage", self.check())

    def test_core_cannot_disappear_from_both_ledgers(self):
        self.report["plan"]["C02"] = self.plan["plan"]["C02"] = []
        self.report["passes"][0].update(status="OUT_OF_SCOPE", checked=[])
        self.assertIn("C02: core method cannot be excluded", self.check())

    def test_unavailable_blocks_clean_but_not_partial_reporting(self):
        self.report["passes"][0].update(status="UNAVAILABLE", checked=[], evidence=[])
        self.assertIn("C02: incomplete evidence prevents CLEAN", self.check())
        self.report["status"] = "NEEDS_EVIDENCE"
        self.assertEqual(self.check(), [])

    def test_runtime_proof_cannot_be_expert_only(self):
        self.report["passes"][0]["evidence"] = [
            self.receipt("opinion.txt", "I think it works", "EXPERT")
        ]
        self.assertIn("C02: missing required evidence kind", self.check())

    def test_source_mutation_makes_receipts_stale(self):
        self.source.write_text("later change", encoding="utf-8")
        errors = self.check()
        self.assertIn("report fingerprint is stale", errors)
        self.assertIn("C02: stale evidence", errors)

    def test_read_only_cannot_claim_clean_or_a_repair(self):
        self.report["editable"] = False
        errors = self.check()
        self.assertIn("read-only run cannot be CLEAN", errors)
        self.assertIn("wrong-directive: repair needs an editable target", errors)

    def test_unverified_medium_finding_blocks_clean(self):
        self.report["findings"][0]["status"] = "BLOCKED"
        self.assertIn("wrong-directive: unresolved Medium-or-higher finding", self.check())

    def test_failed_change_cannot_close_finding(self):
        self.report["findings"][0]["verification"]["after_result"] = "FAIL"
        self.assertIn("wrong-directive: matched test must fail before and pass after", self.check())

    def test_author_review_does_not_satisfy_independent_gate(self):
        self.report["independent_review"]["evidence"] = [self.receipt("own.txt", "self-review", "EXPERT")]
        self.assertIn("independent review: missing required evidence kind", self.check())

    def test_evidence_hash_detects_mutation(self):
        (self.base / "response.txt").write_text("changed evidence", encoding="utf-8")
        self.assertIn("C02: evidence hash mismatch", self.check())


if __name__ == "__main__":
    unittest.main()
