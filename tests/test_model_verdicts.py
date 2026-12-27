"""A model-only "supported" verdict is unconfirmed until a linked follow-up agrees."""

import unittest

from ai_interviewer import interviewer


class AlwaysSupported:
    """Stands in for LLMWorker: accepts every answer, as the M1 finalists mostly did."""

    def __init__(self, relations=None):
        self.relations = relations or {}

    def propose(self, request):
        relation = self.relations.get(request.criterion, "supported")
        return interviewer.Proposal(request.turn, request.criterion, relation, request.source,
                                    (0, len(request.answer)))


class ModelVerdictTests(unittest.TestCase):
    def session(self, worker):
        session = interviewer.Interviewer(worker)
        session.started = True
        session.projects = [{"name": "Example", "repo": "example"}]
        session.requirements = {}
        session.questions = interviewer.QUESTIONS
        session.sources = {"duplicate": interviewer.Source("duplicate", "example", 29, 40),
                           "status": interviewer.Source("status", "example", 20, 28)}
        session.opening = "duplicate"
        return session

    def answer(self, session, question, text="It clears the paid amount first."):
        session.asked(question)
        return session.record(text)

    def test_single_model_support_is_unclear_and_asks_the_follow_up(self):
        session = self.session(AlwaysSupported())
        feedback = self.answer(session, interviewer.DUPLICATE_QUESTION)
        self.assertTrue(feedback["assessment"].startswith("Turn 1. Unconfirmed model verdict:"))
        self.assertEqual(feedback["follow_up"], interviewer.STATUS_QUESTION)
        self.assertEqual(session.notes()["verified"], [])
        self.assertIsNone(session.report()["skills"]["understanding"]["level"])

    def test_supported_follow_up_confirms_both_turns(self):
        session = self.session(AlwaysSupported())
        self.answer(session, interviewer.DUPLICATE_QUESTION)
        self.answer(session, interviewer.STATUS_QUESTION)
        self.assertEqual(len(session.notes()["verified"]), 2)
        self.assertEqual(session.report()["skills"]["understanding"]["level"], 2)

    def test_unsupported_follow_up_leaves_the_first_turn_unconfirmed(self):
        session = self.session(AlwaysSupported({"status": "contradicted"}))
        self.answer(session, interviewer.DUPLICATE_QUESTION)
        self.answer(session, interviewer.STATUS_QUESTION)
        notes = session.notes()
        self.assertEqual(notes["verified"], [])
        self.assertEqual(len(notes["contradicted"]), 1)
        self.assertIsNone(session.report()["skills"]["understanding"]["level"])

    def test_rule_worker_verdicts_stay_confirmed(self):
        session = self.session(None)
        self.assertIsInstance(session.worker, interviewer.RuleWorker)
        feedback = self.answer(session, interviewer.DUPLICATE_QUESTION,
                               "It clears paidPaise. The next call sees zero and returns false before any credit.")
        self.assertNotIn("Unconfirmed", feedback["assessment"])
        self.assertIsNone(feedback["follow_up"])


if __name__ == "__main__":
    unittest.main()
