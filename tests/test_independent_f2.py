"""Black-box checks for live follow-up scheduling against the official candidate data."""

from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

from ai_interviewer.interviewer import Interviewer

KIT = Path(__file__).resolve().parents[1] / "vendor" / "starter-kit"
sys.path.insert(0, str(KIT))
from harness.candidate import load_candidate, prepare_run_folder, start_params

THIN_ANSWER = "Calling the service a second time does not pay out again."
MECHANISM_ANSWER = (
    "The first refund credits the wallet and sets paidPaise to zero. "
    "The next call sees zero and returns false before crediting it again."
)
STATUS_QUESTION = "Which order status permits a refund, and what happens for any other status?"
STATUS_ANSWER = "Refund requires CANCELLED. For any other status it returns false before crediting the wallet."
REFUND_FILE = "src/campuseats/payment/PaymentService.java"


class FollowUpSchedulingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.candidate = load_candidate(str(KIT / "candidates" / "candidate_02"))
        cls.data, _ = prepare_run_folder(cls.candidate, folder.name)

    def start(self, mode="ai_only"):
        interview = Interviewer()
        interview.start(**start_params(self.candidate, self.data, mode))
        return interview

    def leave_refund_mechanism_unexplained(self, interview):
        opening = interview.suggest()["question"]
        self.assertIsInstance(opening, str)
        self.assertRegex(opening.lower(), r"second|again|repeated|duplicate")
        interview.asked(opening)
        feedback = interview.record(THIN_ANSWER)
        follow_up = feedback["follow_up"]
        self.assertIsInstance(follow_up, str, feedback)
        self.assertRegex(follow_up.lower(), r"refund|credit|wallet|paid")
        return follow_up

    def assert_record_cites_answer_and_code(self, feedback, turn, answer, expected_line):
        evidence = feedback["evidence"]
        self.assertTrue(
            any(
                item["type"] == "answer"
                and item["turn"] == turn
                and item["quote"]
                and item["quote"] in answer
                for item in evidence
            ),
            evidence,
        )
        self.assertTrue(
            any(
                item["type"] == "code"
                and item["repo"] == "campus-eats"
                and item["path"] == REFUND_FILE
                and item["start_line"] <= expected_line <= item["end_line"]
                for item in evidence
            ),
            evidence,
        )

    def test_ai_only_exposes_the_live_follow_up(self):
        interview = self.start()
        advertised_follow_up = self.leave_refund_mechanism_unexplained(interview)
        suggestion = interview.suggest()
        self.assertEqual(suggestion["question"], advertised_follow_up, suggestion)

    def test_answering_the_follow_up_resolves_the_gap(self):
        interview = self.start()
        advertised_follow_up = self.leave_refund_mechanism_unexplained(interview)
        suggestion = interview.suggest()
        self.assertEqual(suggestion["question"], advertised_follow_up, suggestion)
        self.assertRegex(suggestion["question"].lower(), r"status|state")
        interview.asked(suggestion["question"])
        feedback = interview.record(STATUS_ANSWER)
        self.assert_record_cites_answer_and_code(feedback, 2, STATUS_ANSWER, 30)
        self.assertIsNone(feedback["follow_up"], feedback)
        self.assertNotEqual(interview.suggest()["question"], advertised_follow_up)

    def test_complete_opening_answer_needs_no_follow_up_on_that_gap(self):
        interview = self.start()
        opening = interview.suggest()["question"]
        interview.asked(opening)
        feedback = interview.record(MECHANISM_ANSWER)
        self.assert_record_cites_answer_and_code(feedback, 1, MECHANISM_ANSWER, 38)
        self.assertNotEqual(feedback["follow_up"], opening)
        self.assertNotEqual(interview.suggest()["question"], opening)

    def test_copilot_override_is_assessed_as_the_actual_question(self):
        interview = self.start("copilot")
        advertised_follow_up = self.leave_refund_mechanism_unexplained(interview)
        suggestion = interview.suggest()
        self.assertEqual(suggestion["question"], advertised_follow_up, suggestion)
        override = "What prevents a second sequential refund on the same cancelled order?"
        self.assertNotEqual(override, suggestion["question"])
        interview.asked(override)
        feedback = interview.record(MECHANISM_ANSWER)
        self.assert_record_cites_answer_and_code(feedback, 2, MECHANISM_ANSWER, 38)

    def test_live_follow_up_cannot_extend_the_ten_question_cap(self):
        interview = self.start("copilot")
        for turn in range(1, 10):
            interview.suggest()
            interview.asked(f"Which Campus Eats component would you examine for menu display issue {turn}?")
            interview.record("")
        interview.suggest()
        interview.asked("What prevents a second sequential refund on the same cancelled order?")
        interview.record(THIN_ANSWER)

        # The official harness reports immediately after turn ten. Exercise
        # these adapter guards directly to check the exact boundary.
        self.assertIsNone(interview.suggest()["question"])
        with self.assertRaises(ValueError):
            interview.asked(STATUS_QUESTION)
        self.assertEqual(interview.report()["verdict"], "Inconclusive")


if __name__ == "__main__":
    unittest.main()
