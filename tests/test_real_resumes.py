"""Checks that came from trying four real résumés, and the formatted view of the replies."""

import json
import unittest

from ai_interviewer import display
from ai_interviewer.interviewer import QUESTION_LIMIT, Interviewer, ResumeSource
from ai_interviewer.llm.adapter import HybridWorker
from tests.test_interview_flow import BODY, Judge
from tests.test_ownership import RepositoryFixture

LONG = "\n".join(f"\tx{number} := {number}" for number in range(12))
JOB = "## Requirements\n- Python: explain how the code works.\n- Graph algorithms: shortest paths.\n"


class RealResumeTests(unittest.TestCase):
    def setUp(self):
        self.fixture = RepositoryFixture(self)

    def start(self, resume, build=(), mode="copilot"):
        (self.fixture.root / "resume.txt").write_text(resume)
        (self.fixture.root / "job.md").write_text(JOB)
        self.session = Interviewer(HybridWorker(Judge()))
        self.brief = self.session.start(
            {"text_path": str(self.fixture.root / "resume.txt")}, [{"name": "ledger", "url": self.fixture.url, "path": str(self.fixture.repo)}],
            {"path": str(self.fixture.root / "job.md")}, list(build), mode)
        return [statement["text"] for project in self.brief["projects"] for statement in project["statements"]]

    def resume(self, *claims, stack="", more=""):
        # Printed without its scheme, so that the reader for laid-out résumés is the one at work.
        return (f"Ada Maker\nada@example.test\n\nPROJECTS\nLedger | {self.fixture.url.removeprefix('https://')}\n{stack}\n"
                + "".join(f"• {claim}\n" for claim in claims) + more)

    def interview(self, answer="It walks the list and adds each value."):
        turns = []
        while (suggestion := self.session.suggest())["question"]:
            self.session.asked(suggestion["question"])
            turns.append((suggestion, self.session.record(answer)))
        return turns

    def test_postgres_syntax_counts_as_postgres(self):
        self.fixture.commit("store.py", 'def setup(cursor):\n    cursor.execute("CREATE TABLE a (b jsonb, c vector(3))")\n    return cursor\n')
        self.assertFalse([text for text in self.start(self.resume("Stored vectors in PostgreSQL.")) if "PostgreSQL" in text and "claims" in text])

    def test_another_language_than_the_resume_names(self):
        self.fixture.commit("main.go", f"package main\n\nfunc total() int {{\n{LONG}\n\treturn 1\n}}\n")
        text = next(text for text in self.start(self.resume("Built the ledger.", stack="C++, Make")) if "lists C++" in text)
        self.assertIn("written in Go", text)
        turn = next(item for item in self.interview() if "C++" in item[0]["question"] and "Go" in item[0]["question"])
        self.assertIn("account is recorded", turn[1]["assessment"])
        self.assertNotEqual(self.session.report()["verdict"], "Not Author")
        # One shared language is enough, and C and C++ are not told apart.
        for stack in ("Go, C++", "Go", "Make, Linux"):
            self.assertFalse([text for text in self.start(self.resume("Built the ledger.", stack=stack)) if "résumé lists" in text], stack)

    def test_a_module_that_was_never_committed(self):
        self.fixture.commit("main.go", f'package main\n\nimport (\n\tledger "Ledger/src"\n)\n\nfunc total() int {{\n{LONG}\n\treturn ledger.Sum()\n}}\n')
        self.assertTrue([text for text in self.start(self.resume("Built it.")) if "uses Ledger/src, and no such file is committed" in text])
        self.fixture.commit("src/sum.go", "package src\n")
        self.assertFalse([text for text in self.start(self.resume("Built it.")) if "no such file" in text])

    def test_imports_that_resolve_or_point_outside_are_fine(self):
        body = "export function add(a, b) {\n  const one = a;\n  const two = b;\n  return one + two;\n}\n"
        self.fixture.commit("src/util/index.ts", body)
        self.fixture.commit("src/app.ts", "import { add } from './util';\nimport x from 'react';\nimport css from './generated/a';\nimport { b } from './b.js';\n" + body)
        self.fixture.commit("src/b.ts", body)
        self.fixture.commit("src/lib.rs", "#[cfg(windows)]\nmod other;\nmod inner;\n")
        self.fixture.commit("src/inner/mod.rs", "pub fn f() {}\n")
        self.assertFalse([text for text in self.start(self.resume("Built it.")) if "no such file" in text])
        self.fixture.commit("src/app.ts", "import { add } from './gone';\n" + body)
        self.assertTrue([text for text in self.start(self.resume("Built it.")) if "uses ./gone" in text])

    def test_claims_without_code_are_asked_about_and_never_scored(self):
        self.fixture.commit("billing.py", BODY)
        self.start(self.resume("Built it.", more="Router\nC++\n• Answered queries in 180 ms on a road graph.\n• Kept shortest paths exact.\n"))
        turns = self.interview()
        about = [(suggestion, reply) for suggestion, reply in turns if suggestion["project"] == "Router"]
        self.assertTrue(any('"180 ms"' in suggestion["question"] for suggestion, _ in about))
        self.assertTrue(any("Graph algorithms" in question for question in self.session.questions.values()))
        for suggestion, reply in about:
            self.assertEqual({item["type"] for item in suggestion["evidence"]} - {"job_description"}, {"resume"})
            self.assertIn("not counted for or against", reply["assessment"])
        self.assertLessEqual(len(turns), QUESTION_LIMIT)
        report = self.session.report()
        self.assertEqual(next(item for item in report["projects"] if item["name"] == "Router")["verdict"], "Inconclusive")
        self.assertIsNone(next(item for item in report["job_fit"] if item["requirement"].startswith("Graph"))["level"])

    def test_a_full_plan_gets_no_such_question(self):
        for number in range(6):
            self.fixture.commit(f"part{number}.py", BODY.replace("def ", f"def p{number}_"))
        self.start(self.resume("Built it."))
        if len(self.session.schedule) >= QUESTION_LIMIT:
            self.assertFalse([key for key, source in self.session.sources.items() if isinstance(source, ResumeSource)])

    def test_a_command_that_does_nothing_is_no_build(self):
        self.fixture.commit("billing.py", BODY)
        log = self.fixture.root / "log.txt"
        log.write_text("Ran 12 tests in 1s\n")
        build = {"repo": "ledger", "status": "success", "environment": "none", "build_command": "true", "build_exit_code": 0,
                 "build_log_path": str(log), "run_command": "true", "run_exit_code": 0, "run_output_path": str(log)}
        texts = self.start(self.resume("Wrote 12 tests."), [build])
        self.assertFalse([text for text in texts if "Build result" in text or "log confirms" in text])
        self.assertEqual(self.brief["projects"][0]["build_status"], "success")   # the harness wants the given status
        self.assertIn("not built", display.brief_html(self.brief))
        self.assertTrue([text for text in self.start(self.resume("Wrote 12 tests."), [{**build, "build_command": "make"}]) if "Build result" in text])


class DisplayTests(unittest.TestCase):
    def test_every_reply_is_shown_and_escaped(self):
        fixture = RepositoryFixture(self)
        fixture.commit("billing.py", BODY)
        fixture.commit("billing.py", BODY.replace("* 2", "* 3"))
        evil = "<script>alert(1)</script>"
        session = fixture.start(f"Built the ledger {evil} in Python.", session=Interviewer(HybridWorker(Judge())))
        pages = [display.brief_html(fixture.brief)]
        while (suggestion := session.suggest())["question"]:
            code = display.code_behind(suggestion, {"ledger": str(fixture.repo)})
            self.assertEqual(bool(code), any(item["type"] in {"code", "commit"} for item in suggestion["evidence"]), suggestion["question"])
            pages.append(display.suggestion_html(suggestion, 1, code + evil))
            session.asked(suggestion["question"])
            pages.append(display.feedback_html(session.record(f"The good answer {evil}")))
        pages += [display.suggestion_html(suggestion, 9), display.notes_html(session.notes())]
        report = session.report()
        before = json.dumps(report, sort_keys=True)
        pages.append(display.report_html(report))
        self.assertEqual(json.dumps(report, sort_keys=True), before)
        pages.append(display.ranking_html(session.rank({"path": str(fixture.root / "job.md")}, [{"candidate": "a", "report": report}])))
        for page in pages:
            self.assertNotIn("<script", page)
            self.assertEqual(page.count("<div"), page.count("</div>"))
        for text in ("Final report", "Ownership", "Fit for the role", "every number and threshold", report["verdict"]):
            self.assertIn(text, "".join(pages))

    def test_odd_replies_do_not_break_the_view(self):
        for make in (display.brief_html, display.notes_html, display.report_html, display.ranking_html, display.feedback_html):
            self.assertIn("<div", make({}))
        self.assertIn("complete", display.suggestion_html({"question": None, "reason": "Done."}, 4))
        self.assertIsNone(display.show("<b>no notebook here</b>"))


if __name__ == "__main__":
    unittest.main()
