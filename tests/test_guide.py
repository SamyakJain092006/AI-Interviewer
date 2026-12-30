"""Every question says what it is looking for, and the judge still reads the question alone (version 2.3)."""

import unittest

from ai_interviewer import guide
from ai_interviewer.display import suggestion_html
from ai_interviewer.interviewer import own_purpose
from tests import test_interview_flow as flow


class GuideTests(unittest.TestCase):
    setUp, start = flow.FlowTests.setUp, flow.FlowTests.start

    def ask(self, change=lambda text: text):
        self.start()
        shown = self.session.suggest()["question"]
        self.session.asked(change(shown))
        return shown, self.session.pending, self.judge.prepared[-1][1]

    def test_every_question_and_follow_up_has_its_second_part(self):
        for mode in ("copilot", "ai_only"):
            self.start(mode)
            follow, seen = None, 0
            while question := follow or self.session.suggest()["question"]:
                core, _, wants = question.partition(guide.LEAD)
                self.assertTrue(core.strip() and wants.strip().endswith("."), question)
                self.assertNotIn("\n", question)
                self.session.asked(question)
                follow, seen = self.session.record("It goes through the items.")["follow_up"], seen + 1
            self.assertGreater(seen, 2)
            self.assertEqual(self.session.questions.keys(), self.session.wants.keys())

    def test_the_judge_reads_the_question_alone(self):
        shown, (_, criterion), judged = self.ask()
        self.assertEqual(judged, shown.partition(guide.LEAD)[0])
        for change in (str.upper, lambda text: text.partition(guide.LEAD)[0], lambda text: f"  {text}  "):
            _, (_, same), judged = self.ask(change)
            self.assertEqual(same, criterion)
            self.assertNotIn(guide.LEAD.casefold(), judged.casefold())

    def test_a_second_part_the_interviewer_wrote_counts(self):
        _, (_, criterion), _ = self.ask()
        _, (_, same), judged = self.ask(lambda text: text.partition(guide.LEAD)[0] + guide.LEAD + "only the rounding, and why it is there.")
        self.assertEqual(same, criterion)
        self.assertTrue(judged.endswith("only the rounding, and why it is there."))

    def test_an_own_question_with_our_second_part_is_judged_as_its_own(self):
        self.start()
        wants = guide.LEAD + self.session.suggest()["question"].partition(guide.LEAD)[2]
        self.session.asked("Why does format_total multiply the cost?" + wants)
        question, _ = self.session.pending
        self.assertEqual(question, "Why does format_total multiply the cost?")
        self.assertEqual(own_purpose(question), "why")

    def test_a_change_says_that_the_quoted_lines_are_only_a_part(self):
        self.start()
        key = next(key for key, (_, detail) in self.session.assessment_probes.items() if detail == "hunk")
        self.assertIn("The quoted lines are only a reminder.", self.session.wants[key])
        self.assertIn("one example", self.session.wants[f"{key}:follow"])

    def test_an_overview_asks_for_no_reasons(self):
        for wants in (guide.WHOLE, guide.PARTS, guide.function("load"), guide.path_through("load")):
            self.assertTrue(wants.endswith(guide.NO_REASONS))
        for wants in (guide.TECHNIQUE, guide.choice("load"), guide.change(True, False, True)):
            self.assertNotIn("not part of this question", wants)
            self.assertRegex(wants, r"\breason\b")

    def test_giving_the_second_part_back_is_no_answer(self):
        shown, _, _ = self.ask()
        wants = shown.partition(guide.LEAD)[2]
        for answer in (wants, wants.replace("Say what", "I say what"), shown):
            self.ask()
            self.judge.propose = lambda request: self.fail("this answer must not reach the judge")
            reply = self.session.record(answer)
            self.assertIn("adds nothing of its own", reply["assessment"])
            self.assertIsNone(self.session.report()["skills"]["understanding"]["level"])

    def test_short_answers_with_the_words_of_the_question_are_answers(self):
        for answer in ("It returns None.", "The import now names the new path of client.go.", "It takes the items, adds their prices up and returns the total."):
            self.assertFalse(guide.only_repeats(answer, "In client.go, what does load do, and how does it do it?", guide.function("load")))

    def test_every_kind_of_resume_check_has_its_own(self):
        for kind in ("planned", "absent", "open", "credit", "team", "figure", "told", "language", "missing", "build", "time"):
            for follow in (0, 1):
                self.assertTrue(guide.gap(kind, follow).endswith("."))

    def test_the_notebook_shows_it_apart(self):
        page = suggestion_html({"question": "How does <b>load</b> work?" + guide.function("load").join((guide.LEAD, "")), "reason": "First."}, 1)
        self.assertRegex(page, r"How does &lt;b&gt;load&lt;/b&gt; work\?</div>")
        self.assertRegex(page, r"<b>What I am looking for:</b> all of load")
        self.assertNotIn("What I am looking for", suggestion_html({"question": "Why?", "reason": "First."}, 1))


if __name__ == "__main__":
    unittest.main()
