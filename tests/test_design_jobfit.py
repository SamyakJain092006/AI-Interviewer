"""A technical level requires the linked, source-grounded conversation."""

from unittest import TestCase

from ai_interviewer.interviewer import Interviewer
from ai_interviewer.llm.adapter import HybridWorker
from tests.test_claim_worker import Scripted, worker
from tests.test_ownership import BODY, RepositoryFixture, ask_area


class DesignJobFitTests(TestCase):
    def setUp(self):
        self.fixture = RepositoryFixture(self)
        self.fixture.commit("billing.py", BODY)

    def start(self):
        backend = Scripted({"prices": "yes", "cost": "yes"})
        return self.fixture.start(session=Interviewer(HybridWorker(worker(backend))))

    def test_why_level_needs_construct_reason_and_confirmation(self):
        session = self.start()
        ask_area(session, "design_reasoning", "The dict holds prices because it maps names to totals.",
                 "The cost is multiplied by two before it is stored.")
        self.assertEqual(session.report()["skills"]["design_reasoning"]["level"], 3)

    def test_readme_summary_without_reason_does_not_reach_why(self):
        self.fixture.commit("README.md", "# Ledger\nThe prices are a dictionary.\n")
        session = self.start()
        ask_area(session, "design_reasoning", "The prices are a dictionary.",
                 "The cost is multiplied by two.")
        self.assertNotEqual(session.report()["skills"]["design_reasoning"]["level"], 3)

    def test_job_fit_requires_conversation_on_a_matched_artifact(self):
        session = self.start()
        self.assertTrue(all(item["level"] is None for item in session.report()["job_fit"]))
        ask_area(session, "job_fit", "The prices dictionary holds the total.",
                 "The cost is multiplied by two.")
        fit = session.report()["job_fit"]
        self.assertEqual([item["level"] for item in fit], [2, None])
        self.assertEqual({item["type"] for item in fit[0]["evidence"]},
                         {"job_description", "code", "answer"})
