"""Visible scores, partial credit and explained feedback."""

import json
import unittest

from ai_interviewer.display import feedback_html, report_html
from ai_interviewer.interviewer import NO_ANSWER, Interviewer, Request
from ai_interviewer.llm.adapter import HybridWorker
from ai_interviewer.llm.backend import CompletionResult
from ai_interviewer.llm.notes_judge import THRESHOLDS, NotesJudge
from ai_interviewer.llm.prompts import PromptRenderer
from ai_interviewer.repository import SourceFile
from ai_interviewer.retrieval import SourceExcerpt
from tests.test_interview_flow import Backend
from tests.test_ownership import BODY, RepositoryFixture


class Scores(Backend):
    """Says yes with one probability for correctness and with another for completeness."""

    def __init__(self, correct, complete):
        super().__init__(correct)
        self.correct, self.complete_yes = correct, complete

    def choice_probs(self, prompt, prefix, choices, *, deadline_s=19):
        self.yes = self.complete_yes if "Judge only completeness" in prompt else self.correct
        return super().choice_probs(prompt, prefix, choices, deadline_s=deadline_s)


class ScoreTests(unittest.TestCase):
    def interview(self, correct, complete, mode="copilot", answer="It multiplies the cost by five and returns it in a dictionary."):
        fixture = RepositoryFixture(self)
        for number in range(3):
            fixture.commit("billing.py", BODY.replace("* 2", f"* {number + 3}"))
        judge = NotesJudge(Scores(correct, complete), PromptRenderer(lambda system, user: system + user, len), THRESHOLDS)
        session = fixture.start(session=Interviewer(HybridWorker(judge)), mode=mode)
        question = session.suggest()["question"]
        session.asked(question)
        return session.record(answer), session

    def test_a_confirmed_answer_is_explained(self):
        reply, session = self.interview(0.45, 0.9)
        text = reply["assessment"]
        self.assertIn("Explained", text)
        self.assertIn("Score: 45 of 100 for correctness (40 or more confirms the answer), 90 of 100 for completeness", text)
        self.assertIn("The model's reading of the code, to compare with the lines themselves", text)
        self.assertIn("What it shows: level 2 of 4, the candidate explains how this part works. This question asks for no more than that. Level 3", text)
        self.assertIn("So far: ownership not shown yet, understanding level 2", text)
        self.assertEqual(session.report()["skills"]["understanding"]["level"], 2)

    def test_right_but_incomplete_earns_level_one_and_nothing_else(self):
        reply, session = self.interview(0.8, 0.2)
        report = session.report()
        self.assertIn("leaves the question open", reply["assessment"])
        self.assertIn("level 1 of 4 so far", reply["assessment"])
        self.assertEqual(report["skills"]["understanding"]["level"], 1)
        self.assertTrue(all(item["level"] is None for item in report["job_fit"]))
        self.assertEqual(report["verdict"], "Inconclusive")

    def test_an_answer_that_leaves_everything_open_earns_nothing_and_has_no_score(self):
        for complete, level in ((0.04, None), (0.12, 1)):
            reply, session = self.interview(0.97, complete, answer="yes")
            report = session.report()
            self.assertEqual("does not say what was asked" in reply["assessment"], level is None)
            self.assertEqual("Score:" in reply["assessment"], level is not None)
            self.assertEqual(report["skills"]["understanding"]["level"], level)

    def test_punctuation_is_no_answer(self):
        for answer in (".", "?!", "...", "-", "()"):
            reply, session = self.interview(0.97, 0.9, answer=answer)
            self.assertIn(NO_ANSWER, reply["assessment"])
            self.assertIsNone(session.report()["skills"]["understanding"]["level"])

    def test_a_low_score_earns_nothing_and_accuses_nobody(self):
        reply, session = self.interview(0.1, 0.9)
        self.assertIn("Score: 10 of 100", reply["assessment"])
        self.assertIn("nothing for or against the candidate yet", reply["assessment"])
        self.assertIsNone(session.report()["skills"]["understanding"]["level"])

    def test_the_candidate_does_not_see_the_code_reading_in_ai_only_mode(self):
        self.assertNotIn("reading of the code", self.interview(0.1, 0.9, mode="ai_only")[0]["assessment"])

    def test_the_report_lists_every_score_with_its_mark(self):
        _, session = self.interview(0.45, 0.9)
        report = session.report()
        entry = next(item for item in report["heuristics"] if item["name"] == "Turn 1 answer")
        self.assertIn("45 of 100", str(entry["raw_value"]))
        self.assertIn("40 for correctness", str(entry["threshold"]))
        self.assertIn("Scores for correctness: turn 1 45; average 45 of 100.", report["summary"])

    def test_the_formatted_view_shows_bars(self):
        reply, session = self.interview(0.45, 0.9)
        page = feedback_html(reply)
        self.assertIn("width:45%", page)
        self.assertIn("mark 40", page)
        self.assertIn("Confirmed by the code", page)
        self.assertIn("width:45%", report_html(json.loads(json.dumps(session.report()))))


class ConflictTests(unittest.TestCase):
    """A real candidate's partly right answers were called conflicts with the code."""

    def session(self, second_correct):
        fixture = RepositoryFixture(self)
        for number in range(3):
            fixture.commit("billing.py", BODY.replace("* 2", f"* {number + 3}"))
        backend = Scores(0.001, 0.9)
        session = fixture.start(session=Interviewer(HybridWorker(NotesJudge(backend, PromptRenderer(lambda system, user: system + user, len), THRESHOLDS))))
        session.asked(session.suggest()["question"])
        first = session.record("It rounds the cost and returns a list.")
        self.first_notes = session.notes()
        backend.correct = second_correct
        session.asked(first["follow_up"])
        return first, session.record("It returns the average as a list."), session

    def test_one_check_accuses_nobody(self):
        first, second, session = self.session(0.3)
        self.assertIn("may differ from the code", first["assessment"])
        self.assertNotIn("conflicts with", first["assessment"])
        self.assertEqual((self.first_notes["contradicted"], session.notes()["contradicted"]), ([], []))

    def test_two_conflicting_answers_about_one_part_are_reported(self):
        _, second, session = self.session(0.001)
        self.assertIn("conflicts with", second["assessment"])
        self.assertIn("two answers about this part differ", second["assessment"])
        self.assertEqual(len(session.notes()["contradicted"]), 2)
        self.assertEqual(session.report()["verdict"], "Inconclusive")


class StatementTests(unittest.TestCase):
    """An answer with a right main point and a wrong detail, scored by its statements."""

    def judged(self, whole, parts, complete=0.9):
        class Parts(Scores):
            def complete(self, prompt, *, schema, max_tokens, deadline_s):
                if "s1" in schema["properties"]:
                    return CompletionResult("", value={name: (list(parts) + [""] * 4)[place] for place, name in enumerate(("s1", "s2", "s3", "s4"))})
                return super().complete(prompt, schema=schema, max_tokens=max_tokens, deadline_s=deadline_s)

            def choice_probs(self, prompt, prefix, choices, *, deadline_s=19):
                found = next((value for text, value in parts.items() if f'"statement":"{text}"' in prompt), None)
                if found is None:
                    return super().choice_probs(prompt, prefix, choices, deadline_s=deadline_s)
                return {"yes": found[0], "no": found[1], "cannot_tell": round(1 - found[0] - found[1], 4)}

        judge = NotesJudge(Parts(whole, complete), PromptRenderer(lambda system, user: system + user, len), THRESHOLDS, by_statement=True)
        source = SourceExcerpt(SourceFile("r", "c", "a.py", "def f(x):\n    return x\n"), 2, 2, "    return x")
        judge.prepare("how", "What does f do?", source)
        return judge.propose(Request(1, "code:1", "What does f do?", "It takes x and gives it back doubled.", source))

    def test_one_wrong_detail_does_not_sink_the_answer(self):
        found = self.judged(0.01, {"It takes x.": (0.97, 0.03), "It returns x.": (0.95, 0.05), "It doubles x.": (0.02, 0.98)})
        self.assertNotEqual(found.relation, "contradicted")
        self.assertAlmostEqual(found.judgement.correct, (0.01 + (0.97 + 0.95 + 0.02) / 3) / 2, places=3)
        self.assertEqual(found.judgement.parts, ('Fits the code: "It takes x." (97)', 'Fits the code: "It returns x." (95)', 'Differs from the code: "It doubles x." (2)'))

    def test_a_wrong_answer_stays_wrong(self):
        self.assertEqual(self.judged(0.001, {"It doubles x.": (0.01, 0.99)}).relation, "contradicted")

    def test_what_the_code_cannot_settle_counts_neither_way(self):
        found = self.judged(0.7, {"It is fast.": (0.1, 0.1), "It returns x.": (0.9, 0.1)})
        self.assertEqual((found.relation, round(found.judgement.correct, 2)), ("supported", 0.8))
        self.assertIn('Not settled by this code: "It is fast."', found.judgement.parts)


class GistTests(unittest.TestCase):
    def judged(self, grades, complete=0.9, given="both"):
        class Graded(Scores):
            def choice_probs(self, prompt, prefix, choices, *, deadline_s=19):
                return dict(zip(choices, grades)) if prefix == '{"grade": "' else super().choice_probs(prompt, prefix, choices, deadline_s=deadline_s)

        judge = NotesJudge(Graded(0.999, complete), PromptRenderer(lambda system, user: system + user, len), THRESHOLDS, gist_input=given)
        source = SourceExcerpt(SourceFile("r", "c", "a.py", "def f(x):\n    return x\n"), 2, 2, "    return x")
        judge.prepare("how", "What does f do?", source)
        return judge.propose(Request(1, "code:1", "What does f do?", "gives x back i think, maybe rounded", source))

    def test_a_right_idea_with_a_slip_is_confirmed(self):
        found = self.judged((0.1, 0.8, 0.05, 0.05, 0.0))
        self.assertEqual((found.relation, round(found.judgement.correct, 2)), ("supported", 0.72))

    def test_a_wrong_idea_and_an_empty_one_earn_nothing(self):
        self.assertEqual(self.judged((0.0, 0.05, 0.15, 0.8, 0.0)).relation, "unresolved")
        self.assertAlmostEqual(self.judged((0.0, 0.0, 0.1, 0.0, 0.9)).judgement.correct, 0.035)

    def test_the_mean_with_the_first_yes_or_no(self):
        found = self.judged((0.2, 0.0, 0.0, 0.8, 0.0), given="blind+first")
        self.assertAlmostEqual(found.judgement.correct, (0.2 + 0.999) / 2, places=3)

    def test_a_change_is_graded_without_notes(self):
        seen = []

        class Graded(Scores):
            def complete(self, prompt, **options):
                raise AssertionError("no notes are needed")

            def choice_probs(self, prompt, prefix, choices, *, deadline_s=19):
                seen.append(prompt)
                return dict(zip(choices, (0.4, 0.2, 0.4, 0.0, 0.0))) if prefix == '{"grade": "' else super().choice_probs(prompt, prefix, choices, deadline_s=deadline_s)

        judge = NotesJudge(Graded(0.999, 0.9), PromptRenderer(lambda system, user: system + user, len), THRESHOLDS, gist_input="both", gist_mark=0.68, proposal_mark=0.4)
        source = SourceExcerpt(SourceFile("r", "c", "a.py", "def f(x):\n    return x\n"), 2, 2, "    return x")
        for purpose in ("adapt", "next"):
            judge.prepare(purpose, "How would you change f for lists?", source)
            found = judge.propose(Request(1, "code:1", "How would you change f for lists?", "I would loop over the items.", source, purpose=purpose))
            self.assertEqual((found.relation, found.failed, found.judgement.reading), ("supported", False, ""))
        self.assertFalse(any('"notes"' in prompt for prompt in seen))

    def test_right_but_beside_the_question_is_partly_right(self):
        self.assertEqual(self.judged((0.9, 0.1, 0.0, 0.0, 0.0), complete=0.2).relation, "incomplete")


class CopiedFiles(unittest.TestCase):
    def test_a_copied_file_is_asked_about_once(self):
        fixture = RepositoryFixture(self)
        for folder in ("", "backup/", "release_2/"):
            fixture.commit(folder + "billing.py", BODY)
        session = fixture.start()
        asked = [question for key, question in session.questions.items() if key.startswith("code:") and not key.endswith(":follow")]
        self.assertEqual(sum("format_total" in question for question in asked), 1)


if __name__ == "__main__":
    unittest.main()
