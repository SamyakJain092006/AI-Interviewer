"""Plans in an answer, and questions that name a commit."""

import re
import unittest

from ai_interviewer.display import feedback_html
from ai_interviewer.interviewer import Interviewer
from ai_interviewer.llm import plans
from ai_interviewer.llm.adapter import HybridWorker
from ai_interviewer.llm.notes_judge import THRESHOLDS, NotesJudge
from ai_interviewer.llm.prompts import PromptRenderer
from tests.test_ownership import BODY, RepositoryFixture
from tests.test_scores import Scores

RENDERER = PromptRenderer(lambda system, user: system + user, len)
NOW, LATER = "It multiplies the cost by five and returns it in a dictionary.", "Later I want to add a web page for the bills."


class Planner(Scores):
    """Finds a plan in every part that says "want", and gives each plan one grade."""

    def __init__(self, correct=0.8, complete=0.9, grade="A", broken=False):
        super().__init__(correct, complete)
        self.grade, self.broken, self.judged = grade, broken, []

    def choice_probs(self, prompt, prefix, choices, *, deadline_s=19):
        if prefix == plans.WHEN_PREFIX:
            part = re.search(r'"part":"([^"]*)"', prompt)[1]
            return {"A": 0.1, "B": 0.9, "C": 0.0} if "want" in part else {"A": 0.9, "B": 0.1, "C": 0.0}
        if prefix == plans.CHECK_PREFIX:
            if self.broken:
                raise TimeoutError("no time")
            return {choice: 0.91 if choice == self.grade else 0.03 for choice in choices}
        self.judged.append(prompt)
        return super().choice_probs(prompt, prefix, choices, deadline_s=deadline_s)


class PlanTests(unittest.TestCase):
    def interview(self, answer, backend=None, mode="copilot"):
        fixture = RepositoryFixture(self)
        for number in range(3):
            fixture.commit("billing.py", BODY.replace("* 2", f"* {number + 3}"))
        self.backend = backend or Planner()
        session = fixture.start(session=Interviewer(HybridWorker(NotesJudge(self.backend, RENDERER, THRESHOLDS))), mode=mode)
        session.asked(session.suggest()["question"])
        return session.record(answer), session

    def test_the_plan_is_left_out_of_the_score_and_shown_beside_it(self):
        reply, session = self.interview(f"{NOW} {LATER}")
        self.assertTrue(self.backend.judged)
        self.assertFalse(any("web page" in prompt for prompt in self.backend.judged))
        self.assertIn(f'Plan for later: "{LATER}". The model finds this possible', reply["assessment"])
        self.assertIn("A plan is not scored", reply["assessment"])
        self.assertIn("turn 1 possible", session.report()["summary"])

    def test_a_plan_changes_no_score_and_no_level(self):
        for grade in "ABCD":
            plain, first = self.interview(NOW, Planner(grade=grade))
            with_plan, second = self.interview(f"{NOW} {LATER}", Planner(grade=grade))
            score = lambda reply: re.search(r"Score:.*", reply["assessment"])[0]
            self.assertEqual(score(plain), score(with_plan))
            self.assertEqual([item["level"] for item in first.report()["skills"].values()], [item["level"] for item in second.report()["skills"].values()])
            self.assertEqual(first.report()["verdict"], second.report()["verdict"])

    def test_an_answer_with_only_plans_earns_nothing(self):
        reply, session = self.interview("I want to add a web page for the bills.", Planner(correct=0.99, complete=0.99))
        self.assertIn("says what is planned and not what the program does today", reply["assessment"])
        self.assertNotIn("Score:", reply["assessment"])
        self.assertTrue(all(skill["level"] is None for skill in session.report()["skills"].values()))

    def test_will_can_tell_what_the_program_does(self):
        answer = f"{NOW} Then the caller will print the dictionary for the user."
        reply, _ = self.interview(answer)
        self.assertNotIn("Plan for later", reply["assessment"])
        self.assertTrue(any("will print the dictionary" in prompt for prompt in self.backend.judged))

    def test_a_failed_check_leaves_the_score(self):
        reply, _ = self.interview(f"{NOW} {LATER}", Planner(broken=True))
        self.assertIn("Score:", reply["assessment"])
        self.assertIn("not sure whether this is possible", reply["assessment"])

    def test_the_candidate_does_not_read_the_models_reason(self):
        found = plans.Plan("add a web page", "possible", 0.9, "The billing module needs a server.")
        self.assertIn("needs a server", found.shown())
        self.assertNotIn("needs a server", found.shown(reason=False))

    def test_a_question_that_asks_for_a_change_is_left_alone(self):
        for question in ("What can Notes not do yet, and which of these would you change first?", "Suppose ten times more users come. What happens?"):
            self.assertEqual(plans.separate(None, RENDERER, question, LATER, lambda: 9), (LATER, ""))

    def test_the_rest_of_a_planned_sentence_is_planned_too(self):
        class Model:
            def choice_probs(self, prompt, prefix, choices, *, deadline_s=19):
                later = "in future" in re.search(r'"part":"([^"]*)"', prompt)[1].lower()
                return {"A": 0.1 if later else 0.9, "B": 0.9 if later else 0.1, "C": 0.0}

        def split(answer):
            return plans.separate(Model(), RENDERER, "What does load do?", answer, lambda: 9)
        plan = "In future load will go over every bill, skip a bill without a price, and collect the ones that match."
        self.assertEqual(split(plan)[0], "")
        self.assertEqual(split(f"{plan} {NOW}")[0], NOW)
        self.assertEqual(split("In future load will sort the bills, it returns them in a list today.")[0], "it returns them in a list today.")

    def test_everyday_words_for_a_plan_reach_the_model(self):
        for text in ("I\u2019d like to export it as a table.", "Maybe I\u2019ll add an option for that.", "I might split this into two files.", "At some point we could cache it.",
                     "Down the road, a phone version would be nice.", "One day I may rewrite it."):
            self.assertTrue(plans.MAYBE.search(plans.plain(text)), text)
        for text in ("It reads the file and returns a list.", "The loop stops when the queue is empty."):
            self.assertFalse(plans.MAYBE.search(plans.plain(text)), text)

    def test_parts_keep_every_word_and_small_pieces_stay_with_a_neighbour(self):
        text = "it saves to a file.... we have to make it faster and then we will add a web page, at the end our goal is to sell it"
        self.assertEqual([text[a:b] for a, b in plans.parts(text)], ["it saves to a file", "we have to make it faster", "and then we will add a web page",
                                                                    "at the end our goal is to sell it"])
        self.assertEqual(plans.parts("yes"), [(0, 3)])

    def test_words_of_the_candidate_do_not_colour_the_result(self):
        reply = {"assessment": 'Turn 1. Explained add consistently with the committed code.\nPlan for later: "a page that conflicts with nothing". It is possible.'}
        self.assertIn("Confirmed by the code", feedback_html(reply))


class NamedCommit(unittest.TestCase):
    def test_a_question_that_names_a_commit_is_compared_with_that_commit(self):
        fixture = RepositoryFixture(self)
        for factor in ("* 2", "* 7", "* 11", "* 13"):
            fixture.commit("billing.py", BODY.replace("* 2", factor))
        session = fixture.start()
        commits = [entry.commit for entry in session.preparation.projects[0].ownership.commits]
        texts = set()
        for commit in commits:
            key = session._bind_question(f"In commit {commit[:8]} you changed billing.py. What did the old code do, and why did you change it?", "")
            source = session.sources[key]
            self.assertEqual(source.commit, commit)
            self.assertEqual(session.purpose(key), "change")
            texts.add(source.text)
        self.assertEqual(len(texts), len(commits))
        self.assertIsNone(session._bind_commit("abcdef12", "What did commit abcdef12 change?"))


if __name__ == "__main__":
    unittest.main()
