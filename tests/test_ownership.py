"""Ownership assessment against temporary repositories with known contributors."""

from pathlib import Path
import os
from subprocess import run
from tempfile import TemporaryDirectory
from unittest import TestCase

from ai_interviewer.ownership import without_change
from ai_interviewer.interviewer import Interviewer
from ai_interviewer.llm.adapter import HybridWorker
from tests.test_claim_worker import Scripted, worker


BODY = """def format_total(cost):
    prices = dict()
    prices['total'] = cost * 2
    return prices
"""


class RepositoryFixture:
    repo_name = "ledger"
    url = "https://gitforge.example/dev-alias/ledger"

    def __init__(self, test):
        temp = TemporaryDirectory()
        test.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.repo = self.root / self.repo_name
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main", "--template=")

    def git(self, *args, identity=("Ada Maker", "ADA@example.test")):
        name, email = identity
        env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        env.update(GIT_AUTHOR_DATE="2025-01-01T00:00:00Z", GIT_COMMITTER_DATE="2025-01-01T00:00:00Z")
        run(["git", "-C", str(self.repo), "-c", f"user.name={name}", "-c", f"user.email={email}",
             "-c", "commit.gpgsign=false", "-c", f"core.hooksPath={os.devnull}", *args],
            env=env, check=True, capture_output=True)

    def commit(self, path, text, identity=("Ada Maker", "ADA@example.test")):
        destination = self.repo / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(text)
        self.git("add", "--", path)
        self.git("commit", "-qm", "Update " + path, identity=identity)

    def start(self, claim="Built the ledger in Python.", session=None, build=None, mode="copilot"):
        resume = self.root / "resume.txt"
        resume.write_text(f"Ada Maker\nada@example.test | https://gitforge.example/dev-alias\n\n## Projects\n"
                          f"### [Ledger]({self.url})\n- {claim}\n")
        job = self.root / "job.md"
        job.write_text("## Requirements\n- Python: explain how the code works.\n- PostgreSQL.\n")
        session = session or Interviewer()
        self.brief = session.start({"text_path": str(resume)},
                                   [{"name": self.repo_name, "url": self.url, "path": str(self.repo)}],
                                   {"path": str(job)}, build or [], mode)
        return session


def ask_area(session, area, first, follow):
    while (suggestion := session.suggest())["question"]:
        session.asked(suggestion["question"])
        if suggestion["area"] == area:
            feedback = session.record(first)
            if feedback["follow_up"]:
                session.asked(feedback["follow_up"])
                session.record(follow)
            return suggestion
        session.record("")
    raise AssertionError(f"No {area} question")


class OwnershipTests(TestCase):
    def setUp(self):
        self.fixture = RepositoryFixture(self)
        self.other = ("Other Contributor", "other@example.test")

    def account(self, answer):
        session = self.fixture.start()
        session.asked("Did you build this project yourself?")
        feedback = session.record(answer)
        return feedback["assessment"], feedback["evidence"], session

    def test_a_claim_of_sole_authorship_is_compared_with_the_history(self):
        self.history()
        text, _, _ = self.account("Yes, I built it alone.")
        self.assertIn("all 3 commits carry their name", text)
        for amount in (7, 8, 9):
            self.fixture.commit("billing.py", BODY.replace("* 2", f"* {amount}"), self.other)
        text, evidence, session = self.account("I wrote everything by myself.")
        self.assertIn("but 3 of the 6 commits are by other people", text)
        cited = next(item["commit"] for item in evidence if item["type"] == "commit")
        details = session.preparation.projects[0].ownership
        self.assertNotIn(cited, {entry.commit for entry in details.matched})
        self.assertEqual(session.report()["verdict"], "Inconclusive")   # it changes no verdict
        for answer in ("I did not build it alone, we were two.", "I built the billing part.", "If I had built it alone it would be smaller."):
            self.assertIn("account of their contribution is recorded", self.account(answer)[0], answer)

    def history(self, identity=("Ada Maker", "ADA@example.test")):
        self.fixture.commit("billing.py", BODY.replace("* 2", "* 1"), identity)
        self.fixture.commit("billing.py", BODY, identity)
        self.fixture.commit("ledger.py", "currency = 'USD'\n", identity)

    def model(self):
        return Interviewer(HybridWorker(worker(Scripted({"prices": "yes", "cost": "yes"}))))

    def test_author_requires_commits_and_confirmed_answers(self):
        self.history(("DEV-ALIAS", "123+dev-alias@users.noreply.github.com"))
        session = self.fixture.start(session=self.model())
        initial = session.report()
        self.assertEqual(initial["verdict"], "Inconclusive")
        self.assertEqual(initial["projects"][0]["ownership"]["commit_share"], 1)
        self.assertEqual(initial["projects"][0]["ownership"]["line_share"], 1)
        question = ask_area(session, "ownership", "The prices total now uses cost multiplied by two.",
                            "The cost multiplier used to be one.")
        self.assertEqual(question["evidence"][0]["type"], "commit")
        self.assertEqual(session.report()["verdict"], "Author")
        self.assertEqual(session.report()["skills"]["ownership"]["level"], 2)

    def hunk(self, before, after, name="app.rs"):
        self.fixture.commit("keep.py", BODY)
        self.fixture.commit(name, before)
        self.fixture.commit(name, after)
        return self.fixture.start().preparation.projects[0].ownership.hunk

    def test_edited_comments_and_moved_code_are_no_change(self):
        user = 'fn extract_user(headers: &HeaderMap) -> String {\n    let name = headers.get("name");\n    "Anonymous".to_string()%s\n}\n'
        listed = "\npub fn get_problems(state: State) -> Vec<Problem> {\n    let rows = state.query();\n    rows.collect()\n}\n"
        create = "\npub fn create_problem(state: State) {\n    state.insert();\n    state.commit();\n}\n"
        before, after = user % "" + listed + create, user % " // the default" + create + listed
        found = self.hunk(before, after)
        self.assertNotIn("changed app.rs", found.questions()[0])   # only the first version of the file is left to ask about
        self.assertIn("added code", found.questions()[0])

    def test_the_question_names_the_function_whose_code_changed(self):
        first = "fn load(path: &str) -> String {\n    let text = read(path);\n    text.trim().to_string()\n}\n"
        second = "\nfn total(words: &[String]) -> usize {\n    let count = words.len();\n    count\n}\n"
        found = self.hunk(first + second, first.replace("text.trim().to_string()", "text.trim().to_string() // tidy") + second.replace("words.len()", "words.iter().count()"))
        self.assertIn("near total.", found.questions()[0])

    def test_a_call_is_not_the_place_of_a_change(self):
        first = 'int main()\n{\n    Engine engine;\n    assert(engine.submit(1));\n    assert(engine.submit(2));\n    return 0;\n}\n'
        found = self.hunk(first, first.replace("    assert(engine.submit(2));", "    if (!engine.submit(2)) return 1;"), "main.cpp")
        self.assertIn("near main.", found.questions()[0])

    def test_the_question_quotes_the_change_and_the_judge_reads_the_question_without_it(self):
        first = "int main()\n{\n    char *line = read();\n    if (blank(line)) continue;\n    use(line);\n    free(line);\n    return 0;\n}\n"
        question = self.hunk(first, first.replace("if (blank(line)) continue;", "if (blank(line)) {\n        free(line);\n        continue;\n    }"), "main.cpp").questions()[0]
        self.assertIn("free(line);", question)   # also when the same line stands elsewhere in the block
        self.assertNotIn("\n", question)
        self.assertTrue(without_change(question).endswith("why did you change it?"))

    def test_after_a_forgotten_commit_the_others_come_last(self):
        self.history()
        session = self.fixture.start()
        hunk = next(key for key, (_, detail) in session.assessment_probes.items() if detail == "hunk")
        session.asked(session.questions[hunk])
        session.record("")
        self.assertTrue(session._forgot_a_commit())
        kinds = [session.assessment_probes.get(key, (None, None))[1] == "hunk" for key in session._remaining()]
        self.assertEqual(kinds, sorted(kinds))

    def test_a_new_function_is_not_the_place_of_a_change(self):
        pick = "def _pick(index, seats):\n    seat = index % seats\n    return seat\n"
        found = self.hunk(pick, "def _seat(rel, seats):\n    assert rel < seats\n    return rel\n\n\n" + pick.replace("index % seats", "_seat(index, seats)"), "actions.py")
        self.assertNotIn("near _seat", found.questions()[0])

    def test_scoped_contributor_only_gets_credit_for_claimed_component(self):
        self.history(self.other)
        self.fixture.commit("billing.py", BODY.replace("* 2", "* 5"))
        self.fixture.commit("billing.py", BODY.replace("* 2", "* 3"))
        session = self.fixture.start("Contributed to billing.py.", session=self.model())
        ask_area(session, "ownership", "The prices total uses cost multiplied by three.",
                 "The cost multiplier used to be five.")
        self.assertEqual(session.report()["projects"][0]["verdict"], "Author")
        self.assertAlmostEqual(session.report()["projects"][0]["ownership"]["commit_share"], 0.4)

    def test_outsider_requires_explicit_clarified_attribution(self):
        self.history(self.other)
        session = self.fixture.start()
        self.assertEqual(session.report()["verdict"], "Inconclusive")
        ask_area(session, "ownership", "I did not contribute to this project.",
                 "I did not contribute to this project.")
        self.assertEqual(session.report()["verdict"], "Not Author")

    def test_unrelated_or_repeated_answer_cannot_authorize_attribution(self):
        self.history()
        session = self.fixture.start(session=self.model())
        repeated = "The prices total uses cost."
        ask_area(session, "ownership", repeated, repeated)
        self.assertEqual(session.report()["verdict"], "Inconclusive")
        self.assertIsNone(session.report()["skills"]["ownership"]["level"])

    def test_readme_retelling_does_not_establish_ownership(self):
        self.history()
        self.fixture.commit("README.md", "The prices total uses cost multiplied by two.\n")
        session = self.fixture.start(session=self.model())
        ask_area(session, "ownership", "The README says prices use cost multiplied by two.",
                 "The README describes prices as costs multiplied by two.")
        self.assertEqual(session.report()["verdict"], "Inconclusive")
        self.assertIsNone(session.report()["skills"]["ownership"]["level"])

    def test_broad_claim_with_minority_history_stays_inconclusive(self):
        self.history(self.other)
        self.fixture.commit("billing.py", BODY.replace("* 2", "* 5"))
        self.fixture.commit("billing.py", BODY.replace("* 2", "* 3"))
        session = self.fixture.start(session=self.model())
        ask_area(session, "ownership", "The prices total uses cost multiplied by three.",
                 "The cost multiplier used to be five.")
        self.assertEqual(session.report()["verdict"], "Inconclusive")
        self.assertEqual(session.report()["skills"]["ownership"]["level"], 2)

    def test_single_commit_stays_inconclusive_after_confirmation(self):
        self.fixture.commit("billing.py", BODY)
        session = self.fixture.start(session=self.model())
        ask_area(session, "ownership", "The prices dictionary holds the total.",
                 "The cost is multiplied by two.")
        self.assertEqual(session.report()["verdict"], "Inconclusive")
        self.assertEqual(session.report()["projects"][0]["ownership"]["commit_share"], 1)
