"""Every question asks for all that the grading looks at, in one piece, and the judge still reads the short form (version 2.4)."""

import re
import unittest

from ai_interviewer import guide
from ai_interviewer.assessment import DesignChoice, _CHOICE_QUESTIONS, adaptation_questions, adaptation_spoken
from ai_interviewer.claim_gaps import ClaimGap
from ai_interviewer.flow import Flow, flow_question, flow_spoken
from ai_interviewer.interviewer import SPOKEN_REQUIREMENT, _short_requirement
from ai_interviewer.ownership import CommitHunk
from ai_interviewer.preparation import ResumeClaim
from ai_interviewer.repository import SourceFile
from ai_interviewer.retrieval import SourceExcerpt
from tests import test_interview_flow as flow


class SpokenQuestionTests(unittest.TestCase):
    setUp, start = flow.FlowTests.setUp, flow.FlowTests.start

    def ask(self, change=lambda text: text):
        self.start()
        shown = self.session.suggest()["question"]
        self.session.asked(change(shown))
        return shown, self.session.pending, self.judge.prepared[-1][1]

    def test_every_question_and_follow_up_is_asked_in_full(self):
        for mode in ("copilot", "ai_only"):
            self.start(mode)
            self.assertEqual(self.session.questions.keys(), self.session.spoken.keys())
            spoken, short = set(self.session.spoken.values()), set(self.session.questions.values())
            follow, seen = None, 0
            while question := follow or self.session.suggest()["question"]:
                self.assertIn(question, spoken - short)
                self.assertNotIn("\n", question)
                self.assertNotIn("What I am looking for", question)
                self.session.asked(question)
                follow, seen = self.session.record("It goes through the items.")["follow_up"], seen + 1
            self.assertGreater(seen, 2)

    def test_the_judge_reads_the_short_form(self):
        _, (_, criterion), judged = self.ask()
        self.assertEqual(judged, self.session.questions[criterion])
        for change in (str.upper, lambda text: f"  {text}  ", lambda text: self.session.questions[criterion]):
            _, (_, same), again = self.ask(change)
            self.assertEqual((same, again), (criterion, judged))

    def test_a_small_change_stays_with_its_code_and_reaches_the_judge(self):
        _, (_, criterion), _ = self.ask()
        shown, (_, same), judged = self.ask(lambda text: text.replace("special cases", "an empty list"))
        self.assertEqual(same, criterion)
        self.assertEqual(judged, shown.replace("special cases", "an empty list"))

    def test_politeness_typos_and_a_shorter_end_change_nothing(self):
        for change in (lambda text: "Okay, next one. Could you please tell me: " + text, lambda text: text.replace("which", "wich").replace("goes", "gos"),
                       lambda text: text.rpartition(", and what")[0] + "?", lambda text: text.replace("special cases", "an empty input")):
            _, (_, criterion), _ = self.ask()
            shown, (_, same), _ = self.ask(change)
            self.assertNotEqual(change(shown), shown)
            self.assertEqual(same, criterion)

    def test_the_beginning_of_a_question_is_the_same_question(self):
        self.start()
        self.session.spoken["flow:1:tests"] = guide.tests("Notes")
        for question in ("Give me an overview of all the tests of Notes.", "Could you please give me an overview of all the tests of Notes?"):
            self.assertTrue(self.session._reworded(question, "flow:1:tests"), question)
        self.session.spoken["flow:1"] = self.session.questions["flow:1"] = flow_question("Notes", Flow(None, 1, 2, "", (), "main", True), 0)
        for question in ("Walk me through Notes.", "Okay, walk me through Notes?"):
            self.assertTrue(self.session._reworded(question, "flow:1"), question)
        for question in ("Walk me through.", "Walk me through your tests.", "Walk me through Notes and its tests."):
            self.assertFalse(self.session._reworded(question, "flow:1"), question)
        for question in ("Give me an overview.", "Give me an overview of all the parts of Notes?", "Which of the tests of Notes is slow?",
                         "Before that, one more thing about you and your team: give me an overview of all the tests of Notes"):
            self.assertFalse(self.session._reworded(question, "flow:1:tests"), question)

    def test_a_new_name_or_another_topic_is_no_small_change(self):
        self.start()
        shown = self.session.suggest()["question"]
        key = self.session.suggested
        self.assertTrue(self.session._reworded(shown, key))
        for question in (shown + " And what does other_name in old/shop.py do?", "What are your strengths?", "Why do you want to work here?", "Did you use AI for this?",
                         "What does it do?", "And then?"):
            self.assertFalse(self.session._reworded(question, key), question)

    def test_a_constructor_is_named_by_its_class(self):
        lines = ["class First {", "}", "export class Queue {", "  constructor(size) {"]
        self.assertEqual(guide.class_around(lines, 4), "Queue")
        self.assertEqual(guide.class_around(lines, 2), "First")
        self.assertIsNone(guide.class_around(lines))   # two classes, and no line that decides
        self.assertEqual(guide.class_around(["class Value:", "    def __init__(self):"]), "Value")
        self.assertIsNone(guide.class_around(()))
        for name in ("constructor", "__init__"):
            self.assertEqual(guide.name_constructor(f"In a.ts, would {name} still cope?", "Queue"), "In a.ts, would the constructor of Queue still cope?")
            self.assertEqual(guide.name_constructor(f"In a.ts, would {name} still cope?", None), "In a.ts, would the constructor still cope?")
        for text in ("In src/constructor.ts, what does make_constructor do?", "What does add do?", 'Why "constructor" there?'):
            self.assertEqual(guide.name_constructor(text, "Queue"), text)
        shown = " [To remind you, some of the changed lines, now: constructor(size) {]"
        self.assertEqual(guide.name_constructor("near __init__." + shown, "Queue"), "near the constructor of Queue." + shown)

    def test_a_question_without_a_spoken_form_does_not_stop_the_start(self):
        self.start()
        self.session.sources["event_status"] = next(iter(self.session.sources.values()))
        before = dict(self.session.spoken)
        self.session._name_constructors()
        self.assertEqual(self.session.spoken, before)

    def test_a_long_job_requirement_is_not_cut_in_the_middle(self):
        long = "Use SQL and transactions to keep local data consistent when simultaneous requests change the same record."
        self.assertTrue(_short_requirement(long).endswith("consistent when"))   # the short form stays as the judge was tested with it
        self.assertEqual(_short_requirement(long, SPOKEN_REQUIREMENT), long.rstrip("."))

    def test_wordings_that_led_answers_astray_do_not_come_back(self):
        """Found on the T4: 29 of 40 answers to "which test would you miss most" named a test that does not exist."""
        questions = [guide.tests("Notes"), guide.together("a.py", "Notes", "save", "check"), guide.state("a.py", "Notes", "Store"),
                     guide.adapt("two people did this at once", "a.py", "save")]
        for question in questions:
            for wording in ("miss", "result that it gets back", "different values", "fail first"):
                self.assertNotIn(wording, question)
        self.assertIn("existing tests", guide.tests("Notes"))
        self.assertIn("say what it is", guide.job_function('The role asks for "Go".', "save", "a.py", 1))

    def test_two_kinds_are_asked_in_their_short_form(self):
        """A longer form drew out worse answers: 16 against 25 of 28 for the overview, 43 against 55 of 80 for the follow-up of a change."""
        source = SourceFile("r", "a" * 40, "app.py", "def load(path):\n    return open(path).read()\n")
        excerpt = SourceExcerpt(source, 1, 2, source.text)
        self.assertEqual(adaptation_spoken("load", excerpt)[1], adaptation_questions("load", excerpt)[1])
        self.assertNotEqual(adaptation_spoken("load", excerpt)[0], adaptation_questions("load", excerpt)[0])
        for whole in (True, False):
            for place in range(3):
                found = Flow(source, 1, 2, source.text, (), "load", whole)
                self.assertEqual(flow_spoken("Notes", found, place), flow_question("Notes", found, place))

    def test_nobody_is_asked_what_a_test_returns(self):
        question = guide.job_test_result('The role asks for "Testing".', "TestCache", "cache_test.go")
        self.assertNotIn("return", question)
        self.assertIn("the test TestCache in cache_test.go", question)

    def test_another_function_in_our_sentence_is_another_question(self):
        self.start()
        key = next(key for key in self.session.spoken if key.startswith("code:") and not key.endswith(":follow"))
        name = self.session.code_functions[key]
        self.session.asked(self.session.spoken[key].replace(name, "no_such_function"))
        self.assertNotEqual(self.session.pending[1], key)

    def test_a_change_is_asked_about_as_a_whole(self):
        text = "@@ -1,2 +1,2 @@\n-old_value = 1\n+new_value = 2\n"
        hunk = CommitHunk("r", "a" * 40, "src/load.py", text, ("new_value = 2",), "2026-01-02", lines=("-old_value = 1", "+new_value = 2"))
        spoken, follow = hunk.spoken()
        self.assertIn("your whole change to this file", spoken)
        self.assertTrue(spoken.endswith("[To remind you, some of the changed lines, before: old_value = 1 | now: new_value = 2]"))
        self.assertIn("pick one example yourself", follow)

    def test_reasons_are_asked_for_where_they_are_graded_and_nowhere_else(self):
        for asked in (guide.parts("Ledger"), *(guide.function("load", "a.py", place) for place in range(3)),
                      guide.job_function("The role asks for \"Go\".", "load", "a.go", 0)):
            self.assertNotRegex(asked, r"\bwhy\b|\breason|\bdesign")
        for asked in (guide.technique("Redis", "Ledger", 0), guide.choice("In a.py,", "why does load use a dict rather than a list?")):
            self.assertRegex(asked, r"(?i)\bwhy\b.*\bcost you\b")

    def test_giving_the_question_back_is_no_answer(self):
        shown, (_, criterion), _ = self.ask()
        for answer in (shown, "I say " + shown.partition(": ")[2]):
            self.ask()
            self.judge.propose = lambda request: self.fail("this answer must not reach the judge")
            reply = self.session.record(answer)
            self.assertIn("adds nothing of its own", reply["assessment"])
            self.assertIsNone(self.session.report()["skills"]["understanding"]["level"])

    def test_short_answers_with_the_words_of_the_question_are_answers(self):
        for answer in ("It returns None.", "The import now names the new path of client.go.", "It takes the items, adds their prices up and returns the total."):
            self.assertFalse(guide.only_repeats(answer, "In client.go, what does load do, and how does it do it?", guide.function("load", "client.go", 0)))

    def test_every_resume_check_asks_in_full(self):
        source = SourceFile("ledger", "0" * 40, "README.md", "Redis: to do\n")
        excerpt, claim = SourceExcerpt(source, 1, 1, source.text), ResumeClaim("Used Redis.", "Used Redis.")
        for kind in ("planned", "absent", "open", "credit", "team", "figure", "told", "language", "missing", "build", "time"):
            for topics in (("Redis",), ("Redis", "JWT")):
                gap = ClaimGap(kind, topics, (claim,), "text", excerpt, "the history has two commits")
                for short, spoken in zip(gap.questions("Ledger"), gap.spoken("Ledger")):
                    self.assert_well_formed(spoken)
                    self.assertGreater(len(spoken), len(short), kind)
                    # Nothing new is claimed: the name of a person, file or figure comes from the short form.
                    self.assertLessEqual(set(re.findall(r"\"[^\"]+\"|\b\w+\.\w+\b|\d+", spoken)), set(re.findall(r"\"[^\"]+\"|\b\w+\.\w+\b|\d+", " ".join(gap.questions("Ledger")))))

    def test_every_design_decision_reads_as_one_sentence(self):
        source = SourceFile("ledger", "0" * 40, "src/load.py", "return None\n")
        excerpt = SourceExcerpt(source, 1, 1, source.text)
        for construct in (*_CHOICE_QUESTIONS, "mutex", "linear probing"):
            why, follow = DesignChoice("load", construct, (construct,), excerpt, "return None").spoken()
            for spoken in (why, follow):
                self.assert_well_formed(spoken)
                self.assertEqual(spoken.count("?"), 1, spoken)
            self.assertLessEqual(why.count(", and what "), 1, why)

    def test_the_kinds_that_the_samples_do_not_have(self):
        asks = 'The role asks for "Docker".'
        questions = [*guide.dockerfile(asks, "Dockerfile"), *guide.layout(asks, "style.css", 3, 9), *guide.script(asks, "run.sh"), guide.job_test(asks, "test_add", "test_a.py"),
                     *guide.attribution("Ledger", ""), *guide.attribution("Ledger", '3 of the 9 commits in Ledger are by "ada".'), *guide.hardest("Ledger"),
                     *guide.claim("Built the ledger.", "Ledger"), *guide.decision("Ledger"), *guide.skill("SQL"), guide.figure("40%", "Ledger"), guide.slowest("Ledger")]
        for asked in questions:
            self.assert_well_formed(asked)

    def test_each_kind_of_change_has_its_own_question(self):
        for text, lines, fixes, words in (("+new = 2\n", ("+new = 2",), False, "What was missing before"), ("-old = 1\n", ("-old = 1",), False, "no longer needed"),
                                          ("-old = 1\n+new = 2\n", ("-old = 1", "+new = 2"), True, "What was going wrong before"), ("+new = 2\n", (), False, "why did you add it?")):
            hunk = CommitHunk("r", "a" * 40, "src/load.py", "@@ -1 +1 @@\n" + text, ("x",), fixes=fixes, lines=lines)
            spoken, follow = hunk.spoken()
            self.assertIn(words, spoken)
            self.assertTrue(spoken.startswith("In commit aaaaaaaa, you "))
            self.assertEqual("[To remind you" in spoken, bool(lines))
            self.assert_well_formed(follow)

    def test_a_file_name_that_fits_two_files_is_written_in_full_when_asked(self):
        for folder in ("app/src", "old/src"):
            self.fixture.commit(f"{folder}/billing.py", flow.BODY.replace("format_total", "total_" + folder[:3]))
        self.start()
        for key, short in self.session.questions.items():
            for path in ("app/src/billing.py", "old/src/billing.py"):
                self.assertEqual(path in short, path in self.session.spoken[key], key)

    def test_an_interviewer_can_ask_the_short_form(self):
        self.start()
        for key, short in self.session.questions.items():
            self.session.pending = None
            self.session.asked(short)
            self.assertEqual(self.session.pending, (short, key))

    def test_the_grading_of_an_answer_does_not_depend_on_the_form(self):
        replies = []
        for spoken in (True, False):
            self.start()
            key = next(key for key in self.session.schedule if key.startswith("code:"))
            self.session.asked((self.session.spoken if spoken else self.session.questions)[key])
            replies.append((self.session.record("A good answer about the prices."), self.judge.seen[-1].question))
        self.assertEqual(*replies)

    def assert_well_formed(self, question):
        self.assertRegex(question, r"[?.]$")
        self.assertIn("?", question)
        self.assertNotRegex(question.replace("::", "."), r"  | [?,.;]|[?.,;:]{2}|\n|[{}]|\b(\w+) \1\b")


if __name__ == "__main__":
    unittest.main()
