"""Failures found on unseen candidates on 2026-12-27, one test per fix."""

import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

from ai_interviewer.general_questions import enclosing_function, function_pool
from ai_interviewer.interviewer import NO_ANSWER, NOT_ABOUT_CODE, Interviewer, _short_requirement
from ai_interviewer.ownership import explicit_admission
from ai_interviewer.preparation import _reading_order, _readme_paragraph, match_projects, requirements
from ai_interviewer.repository import SourceFile
from tests import test_general_questions
from tests.test_general_questions import FUNCTION, project

ROOT = Path(__file__).resolve().parents[1]
REPOS = [{"name": "a", "url": "https://g.example/x/a"}, {"name": "b", "url": "https://g.example/x/b"}]
BODY = ("Alpha - tool (2026)\nhttps://g.example/x/a\n- Built alpha.\n\n"
        "Beta - app (2026)\nhttps://g.example/x/b\n- Built beta.\n\n")


def matched(resume, repos=REPOS):
    return [(item.name, item.repo, len(item.claims)) for item in match_projects(resume, repos)]


class ResumeTests(unittest.TestCase):
    expected = [("Alpha", "a", 1), ("Beta", "b", 1)]

    def test_project_section_titles(self):
        for title in ("PROJECTS", "ACADEMIC PROJECTS", "Key Projects", "PROJECT EXPERIENCE", "PROJECTS & OPEN SOURCE"):
            with self.subTest(title=title):
                self.assertEqual(matched(f"Name\n\n{title}\n{BODY}EDUCATION\nBTech\n"), self.expected)

    def test_linked_repository_outside_every_known_section_is_found(self):
        self.assertEqual(matched(f"Name\nhttps://g.example/x\n\nThings I made\n{BODY}Fun\nMusic\n"), self.expected)

    def test_later_section_titles_are_not_projects(self):
        for title, text in (("POSITIONS OF RESPONSIBILITY", "- Club head."), ("LANGUAGES", "Hindi, English"),
                            ("CODING PROFILES", "https://codes.example/x\n- 1600"), ("SPORTS AND MUSIC", "Tabla, chess")):
            with self.subTest(title=title):
                self.assertEqual(matched(f"Name\n\nPROJECTS\n{BODY}{title}\n{text}\n"), self.expected)

    def test_link_without_scheme(self):
        repos = [{"name": "a", "url": "g.example/x/a"}]
        self.assertEqual(matched("Name\n\nPROJECTS\nAlpha | tool\ng.example/x/a\n- Built.\n", repos), [("Alpha", "a", 1)])

    def test_job_section_labels(self):
        job = "## Requirements\n\n**Must-haves**\n\n- Go: x.\n\n**Good to have**\n\n- Rust: y.\n\n## Benefits\n\n- Lunch\n"
        self.assertEqual(requirements(job), {"Go: x.": "must", "Rust: y.": "nice"})

    def test_short_requirement(self):
        self.assertEqual(_short_requirement("SQL: you can write queries."), "SQL")
        self.assertEqual(_short_requirement("Experience with a relational database such as SQLite."), "a relational database")


class RepositoryTests(unittest.TestCase):
    def test_own_source_is_read_before_docs_and_examples(self):
        paths = [".github/x.md", "docs/conf.py", "examples/a.py", "src/app.py", "tests/test_app.py", "README.md"]
        self.assertEqual(sorted(paths, key=_reading_order)[:3], ["README.md", "src/app.py", "tests/test_app.py"])

    def test_readme_paragraph_skips_titles_and_badges(self):
        text = "Tool\n====\n\n[![b](x)](y)\n\n```\ncode is not prose at all here\n```\nIt reads **logs** and prints\na [summary](u) of them.\n"
        self.assertEqual(_readme_paragraph(SourceFile("r", "c", "README.md", text)),
                         ("It reads logs and prints a summary of them.", 9, 10))

    def test_kotlin_functions(self):
        source = SourceFile("r", "c", "A.kt", "class A {\n  override fun <T> add(x: T): Int {\n    if (x == 1) {\n      return 2\n    }\n    return 3\n  }\n}\n")
        self.assertEqual([(f.name, f.condition) for f in function_pool(source, min_lines=1)], [("add", "x == 1")])

    def test_enclosing_function_also_reads_tests(self):
        source = SourceFile("r", "c", "tests/test_a.py", "import a\n\ndef test_x():\n    assert a.b\n")
        self.assertEqual(enclosing_function(source, 4).name, "test_x")
        self.assertIsNone(enclosing_function(source, 1))


class OwnQuestionTests(unittest.TestCase):
    start = test_general_questions.GeneralQuestionTests.start

    def ask(self, session, question, answer="It doubles the value."):
        session.asked(question)
        return session.record(answer), session.turns[-1]

    def test_rewording_and_own_questions_find_their_code(self):
        other = FUNCTION.replace("normalize", "parse_price").replace("value", "price")
        session = self.start(project("tool", {"src/scale.py": FUNCTION, "src/money.py": other}))
        reply, finding = self.ask(session, "Can you explain how normalize works in src/scale.py?")
        self.assertEqual(finding.source.source.path, "src/scale.py")
        _, finding = self.ask(session, "What happens inside parse_price() for a negative price?")
        self.assertEqual(finding.source.source.path, "src/money.py")

    def test_question_about_no_code_is_recorded_and_not_judged(self):
        session = self.start(project("tool", {"src/scale.py": FUNCTION}))
        reply, finding = self.ask(session, "What is the capital of France?", "Paris")
        self.assertIn(NOT_ABOUT_CODE, reply["assessment"])
        self.assertEqual(reply["evidence"], [{"type": "answer", "turn": 1, "quote": "Paris"}])
        reply, _ = self.ask(session, "Why?", " ")
        self.assertIn(NO_ANSWER, reply["assessment"])
        self.assertEqual(reply["evidence"], [])

    def test_script_without_functions_still_gets_an_understanding_question(self):
        session = self.start(project("tiny", {"main.py": "print('hello')\n"}))
        self.assertEqual(session.suggest()["question"].partition(" What I am looking for: ")[0], "In main.py, what does the script do, and how does it do it?")


class AdmissionTests(unittest.TestCase):
    def test_admissions(self):
        for text in ("I did not contribute to this project.", "Honestly, I didn't write it.", "My friend built it.",
                     "I copied the project from a tutorial.", "I never worked on this repository, sorry."):
            self.assertTrue(explicit_admission(text), text)

    def test_partial_or_hypothetical_denials_are_not_admissions(self):
        for text in ("I didn't write this test.", "I did not write this function, a teammate did.",
                     "If I did not write it, I would say so.", "I didn't use a framework.", "I copied it into a buffer.",
                     "It is not true that I did not write it."):
            self.assertFalse(explicit_admission(text), text)

    def test_pronouns_count_only_for_authorship_questions(self):
        self.assertFalse(explicit_admission("I didn't write that.", about_authorship=False))
        self.assertTrue(explicit_admission("I didn't write this project.", about_authorship=False))


class PipeTests(unittest.TestCase):
    def test_broken_unicode_in_an_answer_does_not_stop_the_process(self):
        lines = [{"method": "asked", "params": {"question": "\ud800"}}, {"method": "suggest", "params": {}}]
        env = {key: value for key, value in os.environ.items() if key != "AI_INTERVIEWER_ARTIFACTS"}
        done = subprocess.run([sys.executable, "-m", "ai_interviewer.interviewer"], cwd=ROOT, env=env, text=True,
                              input="".join(json.dumps(line) + "\n" for line in lines), capture_output=True)
        self.assertEqual(len(done.stdout.splitlines()), 2, done.stderr)


if __name__ == "__main__":
    unittest.main()
