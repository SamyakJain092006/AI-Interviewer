"""The model-backed adapter: rules first, claim check second, rules alone if the model is absent."""

import unittest

from ai_interviewer import interviewer
from ai_interviewer.llm.adapter import HybridWorker, ModelInterviewer

RULE_ANSWER = "It clears paidPaise. The next call sees zero and returns false before any credit."


class FakeClaim:
    def __init__(self, relation="supported"):
        self.relation, self.calls = relation, 0

    def propose(self, request):
        self.calls += 1
        return interviewer.Proposal(request.turn, request.criterion, self.relation, request.source,
                                    (0, len(request.answer)))


class AdapterTests(unittest.TestCase):
    def session(self, worker):
        session = interviewer.Interviewer(worker)
        session.started = True
        session.projects = [{"name": "Example", "repo": "example"}]
        session.requirements = {}
        session.questions = interviewer.QUESTIONS
        session.sources = {"duplicate": interviewer.Source("duplicate", "example", 29, 40),
                           "status": interviewer.Source("status", "example", 20, 28)}
        return session

    def record(self, session, question, answer):
        session.asked(question)
        return session.record(answer)

    def test_rule_decision_is_used_and_stays_confirmed(self):
        claim = FakeClaim()
        session = self.session(HybridWorker(claim))
        feedback = self.record(session, interviewer.DUPLICATE_QUESTION, RULE_ANSWER)
        self.assertEqual(claim.calls, 0)
        self.assertNotIn("Unconfirmed", feedback["assessment"])
        self.assertEqual(len(session.notes()["verified"]), 1)

    def test_claim_check_covers_what_the_rules_leave_and_is_unconfirmed(self):
        claim = FakeClaim()
        session = self.session(HybridWorker(claim))
        feedback = self.record(session, interviewer.DUPLICATE_QUESTION, "The refund code checks the order first.")
        self.assertEqual(claim.calls, 1)
        self.assertIn("Unconfirmed model verdict", feedback["assessment"])
        self.assertEqual(feedback["follow_up"], interviewer.STATUS_QUESTION)
        self.assertEqual(session.notes()["verified"], [])

    def test_without_artifacts_the_adapter_runs_on_rules_alone(self):
        adapter = ModelInterviewer(artifacts=None)
        self.assertIsNone(adapter.worker.claim)
        self.assertIsNone(adapter.model_error)

    def test_missing_artifacts_fall_back_to_rules_and_record_why(self):
        adapter = ModelInterviewer(artifacts="/nonexistent/artifacts")
        self.assertIsNone(adapter.worker.claim)
        self.assertIn("FileNotFoundError", adapter.model_error)


if __name__ == "__main__":
    unittest.main()
