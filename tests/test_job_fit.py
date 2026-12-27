"""Which code shows which job requirement, and which change is worth asking about."""

import unittest

from ai_interviewer.assessment import demonstrates
from ai_interviewer.interviewer import Interviewer
from ai_interviewer.llm.adapter import HybridWorker
from tests.test_interview_flow import BODY, Judge
from tests.test_ownership import RepositoryFixture


class RequirementTests(unittest.TestCase):
    def test_language_names_with_versions_and_lookalikes(self):
        for requirement, path, expected in (("C++17: non-trivial.", "a.cpp", True), ("C: memory.", "a.c", True), ("C++: x.", "a.c", False),
                                            ("C#: x.", "a.c", False), ("JavaScript: x.", "a.java", False), ("Python3 scripts.", "a.py", True)):
            self.assertEqual(demonstrates(requirement, path, "x"), expected, (requirement, path))

    def test_code_shows_topics(self):
        for requirement, code in (("REST APIs: status codes.", "def do_POST(self):"), ("Data structures: hash tables.", "slots_[i] = bucket;"),
                                  ("Concurrency: shared state.", "c.mu.Lock()"), ("Asynchronous code.", "await queue.add(run)"),
                                  ("Data quality: checks.", "except ValueError:\n    skipped += 1")):
            self.assertTrue(demonstrates(requirement, "a.txt", code), requirement)
            self.assertFalse(demonstrates(requirement, "a.txt", "total = price * 2"), requirement)

    def test_a_comment_shows_nothing(self):
        self.assertFalse(demonstrates("Concurrency: x.", "a.txt", "# TODO: a mutex here\nx = 1"))


class CommitChoiceTests(unittest.TestCase):
    def test_the_change_with_a_story_is_asked_about(self):
        fixture = RepositoryFixture(self)
        fixture.commit("billing.py", BODY)
        fixture.commit("billing.py", BODY.replace("    total = cost * 2\n    prices[name] = total\n",
                                                  "    total = round(cost * 2, 2)\n    if name in prices:\n        total += prices[name]\n    prices[name] = total\n"))
        fixture.commit("billing.py", BODY.replace("prices, name, cost", "prices, name, cost, "))
        session = fixture.start(session=Interviewer(HybridWorker(Judge())))
        self.assertIn("prices[name] = total", session.preparation.projects[0].ownership.hunk.text)
        self.assertGreater(len(session.preparation.projects[0].ownership.hunk.changed), 2)


if __name__ == "__main__":
    unittest.main()
