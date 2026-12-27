"""Deterministic claim checks and report-only ranking."""

from unittest import TestCase

from ai_interviewer.interviewer import Interviewer
from tests.test_ownership import BODY, RepositoryFixture


class VerdictTests(TestCase):
    def setUp(self):
        self.fixture = RepositoryFixture(self)
        self.fixture.commit("billing.py", BODY)
        self.fixture.commit("test_billing.py", "def test_total():\n    assert True\n")

    def claim(self, text):
        self.fixture.start(text)
        return self.fixture.brief["projects"][0]["claims"][0]

    def test_verified_language_and_contradicted_test_count(self):
        language = self.claim("Uses Python.")
        self.assertEqual(language["status"], "verified")
        self.assertEqual({item["type"] for item in language["evidence"]}, {"resume", "code"})
        count = self.claim("Includes 4 unit tests.")
        self.assertEqual(count["status"], "contradicted")
        self.assertIn("code", {item["type"] for item in count["evidence"]})

    def test_run_failure_preserves_build_success(self):
        build = [{"repo": "ledger", "status": "success", "run_exit_code": 1}]
        self.fixture.start("Builds successfully.", build=build)
        project = self.fixture.brief["projects"][0]
        self.assertEqual(project["claims"][0]["status"], "verified")
        self.assertEqual(project["build_status"], "success")
        self.fixture.start("Runs successfully.", build=build)
        claim = self.fixture.brief["projects"][0]["claims"][0]
        self.assertEqual(claim["status"], "contradicted")
        self.assertIn({"type": "build", "repo": "ledger"}, claim["evidence"])

    def test_rank_permutation_and_attested_levels(self):
        report = self.fixture.start().report()
        jd = {"path": str(self.fixture.root / "job.md")}
        ownership = {"level": 2, "evidence": [{"type": "commit", "repo": "ledger", "commit": "1234567"}]}
        stronger = {**report, "skills": {**report["skills"], "ownership": ownership}}
        reports = [{"candidate": "z", "report": stronger}, {"candidate": "a", "report": report}]
        result = Interviewer().rank(jd, reports)
        self.assertEqual(result, Interviewer().rank(jd, list(reversed(reports))))
        self.assertEqual(result["ranking"][0]["candidate"], "z")
        self.assertTrue(result["heuristics"])
