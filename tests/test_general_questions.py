"""General understanding questions through the adapter's interview entry points."""

import unittest
from unittest.mock import Mock, patch

from ai_interviewer import guide
from ai_interviewer.general_questions import function_pool
from ai_interviewer.interviewer import (
    DUPLICATE_QUESTION, REFUND_PATH, STATUS_QUESTION, Interviewer, Request, RuleWorker,
)
from ai_interviewer.llm.adapter import ModelInterviewer
from ai_interviewer.preparation import (
    Preparation, PreparedProject, PreparedRepository, ProjectMatch, ResumeClaim,
)
from ai_interviewer.repository import HistoryScan, Snapshot, SourceFile
from tests.test_claim_worker import Scripted, worker


FUNCTION = """def normalize(value):
    if value < 0:
        value = -value
    scaled = value * 2
    rounded = round(scaled)
    return rounded
"""


def project(name, files, claim="normalize value"):
    snapshot = Mock(spec=Snapshot, repo=name)
    sources = tuple(SourceFile(name, "a" * 40, path, body) for path, body in files.items())
    snapshot.read_source.side_effect = lambda path: next(
        (source for source in sources if source.path == path), None
    )
    repo = PreparedRepository(snapshot, sources, HistoryScan((), True), {}, None)
    match = ProjectMatch(name, (ResumeClaim(claim, claim),), (), name)
    brief = {"name": name, "repo": name, "statements": [], "coverage": {}, "match_reason": "exact_url"}
    return PreparedProject(match, brief, repo, None, (0, 0))


class GeneralQuestionTests(unittest.TestCase):
    def start(self, *projects, session=None):
        session = session if session is not None else Interviewer()
        prepared = Preparation(projects, {"scaled values": "must"})
        with patch("ai_interviewer.interviewer.prepare", return_value=prepared):
            session.start({}, [], {}, [], "copilot")
        return session

    def test_scores_lexical_matches_and_breaks_ties_by_path_and_line(self):
        files = {
            "z.py": FUNCTION,
            "b.py": FUNCTION.replace("normalize", "first") + "\n" + FUNCTION,
            "a.py": FUNCTION.replace("normalize", "other").replace("value", "index")
            .replace("scaled", "doubled"),
        }
        expected = [
            ("b.py", "normalize", 9, 13), ("z.py", "normalize", 2, 6),   # the first one and one more, not every function
        ]
        for order in (files, dict(reversed(list(files.items())))):
            session = self.start(project("tool", order))
            observed = []
            while (suggestion := session.suggest())["question"] is not None:
                session.asked(suggestion["question"])
                criterion = session.pending[1]
                if criterion.startswith("code:") and not criterion.endswith(":follow"):
                    excerpt = session.sources[criterion]
                    observed.append((excerpt.source.path, session.code_functions[criterion],
                                     excerpt.first, excerpt.last))
                    self.assertEqual(excerpt.text, "\n".join(excerpt.source.lines[excerpt.first - 1:excerpt.last]))
                session.record("It does some work there.")
            self.assertEqual(observed, expected)

    def test_skips_test_vendored_generated_and_minified_sources(self):
        files = dict.fromkeys(
            ["test/test_app.py", "vendor/app.py", "tests/app.py", "src/test_app.py",
             "src/app_test.py", "node_modules/app.py", "generated/app.py"], FUNCTION
        )
        files["src/generated.py"] = "# @generated\n" + FUNCTION
        files["a.min.js"] = "function minified() {\n  a();\n  b();\n  c();\n  d();\n  e();\n}\n"
        files["src/main.py"] = FUNCTION
        session = self.start(project("tool", files))
        self.assertEqual(session.suggest()["evidence"][0]["path"], "src/main.py")
        for _ in range(2):
            session.asked(session.suggest()["question"])
            session.record("It does some work there.")
        # No other file is asked about. What is left are questions about the résumé itself.
        while (suggestion := session.suggest())["question"]:
            self.assertEqual({item["type"] for item in suggestion["evidence"]} - {"job_description"}, {"resume"})
            session.asked(suggestion["question"])
            session.record("It does some work there.")

    def test_spreads_pairs_in_project_priority_order_within_the_turn_cap(self):
        projects = [project(name, {f"{name}{i}.py": FUNCTION for i in range(4)})
                    for name in ("first", "second", "third")]
        session = self.start(*projects)
        seen = []
        while (suggestion := session.suggest())["question"] is not None:
            seen.append(suggestion["project"])
            session.asked(suggestion["question"])
            session.record("It does some work there.")
        self.assertEqual(list(dict.fromkeys(seen)), ["first", "second", "third"])
        self.assertEqual(len(seen), 10)
        self.assertGreaterEqual(min(seen.count(name) for name in ("first", "second", "third")), 2)
        self.assertEqual(sum(key.startswith("code:") for key in session.questions), 10)

    def test_a_long_function_is_asked_about_through_its_parts(self):
        filler = "\n".join(f"    step({number});" for number in range(90))
        body = "\n".join(f"        if (row == {number}) {{ total += {number}; }}" for number in range(8))
        c = f"int parse(int count) {{\n{filler}\n    while (count > 0) {{\n{body}\n        count--;\n    }}\n    return total;\n}}\n"
        python = ("def parse(rows):\n" + "\n".join(f"    step({number})" for number in range(90))
                  + "\n    for row in rows:\n" + "\n".join(f"        total = add(total, row, {number})" for number in range(8)) + "\n    return total\n")
        rust = f"fn parse(count: i32) {{\n{filler}\n    while count > 0 {{\n{body.replace('(row', 'row').replace(') {', ' {')}\n    }}\n}}\n"
        for path, text, header in (("parse.c", c, "while (count > 0)"), ("parse.py", python, "for row in rows"), ("parse.rs", rust, "while count > 0")):
            function, = function_pool(SourceFile("tool", "0" * 40, path, text))
            self.assertEqual(function.name, f'the loop "{header}" in parse')
            self.assertIn(header, function.excerpt.text.splitlines()[0])
            self.assertLessEqual(len(function.excerpt.text.splitlines()), 80)
            self.assertIn(f'what does the loop "{header}" in parse do', function.questions()[0])

    def test_a_question_that_names_file_and_function_reaches_exactly_that_code(self):
        def body(word):
            return f"    if not {word}:\n        return None\n    total = len({word})\n    total = total * 2\n    kept = [total, {word}]\n    return kept\n"

        filler = "".join(f"    step({number})\n" for number in range(90))
        loop = "    for row in rows:\n" + "".join(f"        total = add(total, row, {number})\n" for number in range(8))
        files = {"a/read.py": f"def load(rows):\n{body('rows')}\ndef save(rows):\n{body('rows')}", "b/read.py": f"def load(items):\n{body('items')}",
                 "c/long.py": f"def run(rows):\n{filler}{loop}    total = 0\n{loop}    return total\n"}
        session = self.start(project("tool", files, claim="load rows"))
        for question, path, text in (("In b/read.py, what does load return for an empty list?", "b/read.py", "len(items)"),
                                     ("In a/read.py, how does save handle an empty list of rows?", "a/read.py", "len(rows)"),
                                     ('In c/long.py, what does the second loop "for row in rows" in run do?', "c/long.py", "for row in rows"),
                                     ("How does run in long.py add up the rows?", "c/long.py", "for row in rows")):
            session.asked(question)
            source = session.sources[session.pending[1]]
            self.assertEqual(source.source.path, path, question)
            self.assertIn(text, source.text)
            if "second" in question:
                self.assertGreater(source.first, 100)
            if "save" in question:
                self.assertGreater(source.first, 8)
            session.record("It does some work there.")

    def test_a_loop_that_stands_twice_gets_a_number(self):
        filler = "".join(f"    step({number})\n" for number in range(90))
        loop = "    for row in rows:\n" + "".join(f"        total = add(total, row, {number})\n" for number in range(8))
        text = f"def run(rows):\n{filler}{loop}    total = 0\n{loop}    return total\n"
        self.assertEqual([function.name for function in function_pool(SourceFile("tool", "0" * 40, "a.py", text))],
                         ['the first loop "for row in rows" in run', 'the second loop "for row in rows" in run'])

    def test_unit_tests_inside_rust_files_are_skipped(self):
        body = "".join(f"    let a{number} = {number};\n" for number in range(7))
        text = f"fn total() {{\n{body}}}\n\n#[cfg(test)]\nmod tests {{\n    #[test]\n    fn adds_up() {{\n{body}    }}\n}}\n"
        self.assertEqual([function.name for function in function_pool(SourceFile("tool", "0" * 40, "lib.rs", text))], ["total"])

    def test_a_help_text_is_no_opening(self):
        shown = "".join(f'    print("  command {number}")\n' for number in range(8))
        work = "".join(f"    total = total + rows[{number}]\n" for number in range(8))
        session = self.start(project("tool", {"a.py": f"def help_text():\n{shown}", "b.py": f"def add_rows(rows):\n{work}"}))
        self.assertIn("add_rows", session.suggest()["question"])

    def test_braced_functions_keep_original_body_lines_across_languages(self):
        cases = {
            "app.js": ("export function process(value) {", "(ready(value))", "ready(value)"),
            "app.ts": ("const process = (value: number): number => {", "(ready(value))", "ready(value)"),
            "app.tsx": ("  async process(value: number) {", "(ready(value))", "ready(value)"),
            "App.java": ("  public int process(int value) {", "(ready(value))", "ready(value)"),
            "App.cs": ("  private int process(int value) {", "(ready(value))", "ready(value)"),
            "app.c": ("static int process(int value) {", "(ready(value))", "ready(value)"),
            "app.cpp": ("int Tool::process(int value) const {", "(ready(value))", "ready(value)"),
            "app.go": ("func (t Tool) process(value int) int {", "(ready(value)) && value > 0",
                       "(ready(value)) && value > 0"),
            "app.rs": ("pub fn process(value: i32) -> i32 {", "ready(value)", "ready(value)"),
        }
        for path, (header, test, condition) in cases.items():
            with self.subTest(path=path):
                body = (f"  // a comment containing }} and if (false)\n"
                        f"  if {test} {{\n    log(\"}}\");\n  }}\n  return value;")
                session = self.start(project("tool", {path: f"{header}\n{body}\n}}\n"}))
                suggestion = session.suggest()
                self.assertIsNotNone(suggestion["question"])
                self.assertEqual(suggestion["evidence"][0]["start_line"], 2)
                self.assertEqual(suggestion["evidence"][0]["end_line"], 6)
                session.asked(suggestion["question"])
                self.assertEqual(session.sources[session.pending[1]].text, body)
                self.assertTrue(session.record("It does some work there.")["follow_up"].partition(guide.LEAD)[0].endswith(f"when {condition}?"))

    def test_model_support_waits_for_same_function_follow_up(self):
        backend = Scripted({"scaled": "yes", "rounded": "yes"})
        with patch.dict("os.environ", {"AI_INTERVIEWER_ARTIFACTS": ""}):
            model = ModelInterviewer()
        model.worker.claim = worker(backend)
        session = self.start(project("tool", {"src/main.py": FUNCTION}), session=model)
        primary = "In src/main.py, what does normalize do, and how does it do it?"
        follow_up = "In src/main.py, what happens in normalize when value < 0?"
        self.assertEqual(session.suggest()["question"], primary + guide.LEAD + guide.function("normalize"))
        session.asked("  " + primary.upper() + "  ")
        feedback = session.record("The scaled value is twice the absolute value.")
        self.assertEqual(feedback["follow_up"], follow_up + guide.LEAD + guide.case("normalize"))
        self.assertIn("Explained normalize consistently", feedback["assessment"])
        self.assertEqual(session.notes()["verified"], [])
        self.assertIsNone(session.report()["skills"]["understanding"]["level"])

        self.assertEqual(session.suggest()["question"], feedback["follow_up"])
        session.asked(follow_up)
        feedback = session.record("The value is negated before it is scaled.")
        self.assertIsNone(feedback["follow_up"])
        self.assertEqual(len(backend.prompts), 2)
        self.assertEqual(len(session.notes()["verified"]), 2)
        report = session.report()
        self.assertEqual(report["skills"]["understanding"]["level"], 2)
        self.assertEqual(report["verdict"], "Inconclusive")
        self.assertEqual(report["projects"][0]["verdict"], "Inconclusive")

    def test_only_reviewed_rules_run_without_the_model(self):
        session = self.start(project("tool", {"src/main.py": FUNCTION}))
        answer = "The order must be cancelled. Any other status returns false."
        for criterion in ("code:1", "code:1:follow", "unrelated", None):
            self.assertIsNone(RuleWorker.propose(Request(1, criterion, "Question?", answer, None)))
        session.asked(session.suggest()["question"])
        session.record(answer)
        self.assertEqual(session.turns[0].relation, "unresolved")
        self.assertIsNone(session.report()["skills"]["understanding"]["level"])

    def test_refund_opening_follow_up_and_status_grade_keep_priority(self):
        refund = """public boolean refund(Order order) {
    if (order.getStatus() != OrderStatus.CANCELLED) { return false; }
    if (order.getPaidPaise() == 0) { return false; }
    wallet.topUp(order.getStudentId(), order.getPaidPaise());
    order.setPaidPaise(0);
    return true;
}
"""
        session = self.start(project("campus", {REFUND_PATH: refund, "src/other.py": FUNCTION}))
        self.assertEqual(session.suggest()["question"], DUPLICATE_QUESTION)
        session.asked(DUPLICATE_QUESTION)
        session.record("I do not know.")
        self.assertEqual(session.suggest()["question"], STATUS_QUESTION)
        session.asked(STATUS_QUESTION)
        session.record("The order must be cancelled. Any other status returns false.")
        self.assertEqual(session.report()["skills"]["understanding"]["level"], 2)
        self.assertTrue(session.suggest()["question"].startswith("In "))
