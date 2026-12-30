"""Different kinds of questions about a project, each with the evidence that can settle it."""

import unittest

from ai_interviewer.angles import angles
from ai_interviewer.repository import SourceFile
from tests.test_ownership import RepositoryFixture

STORE = ("class Ledger:\n    def __init__(self):\n        self.rows = []\n\n\ndef read_rows(path):\n    ledger = Ledger()\n    try:\n        data = open(path).read()\n"
         "    except OSError:\n        return None\n    if not data:\n        raise ValueError(path)\n    ledger.rows = data.split()\n    return ledger\n\n\n"
         "def total(path):\n    ledger = read_rows(path)\n    count = 0\n    for row in ledger.rows:\n        count += int(row)\n    return count\n\n\ndef copy(ledger):\n    other = Ledger()\n    other.rows = list(ledger.rows)\n    return other\n")
README = ("# Ledger\n\nLedger adds up the numbers of a text file. It loads the file, splits it into rows and adds them.\n\n"
          "## Limits\n\nLedger does not support files with commas. Negative numbers are planned. It keeps the whole file in memory, so very large files are outside its scope.\n")
TESTS = "".join(f"def test_{name}():\n    assert total('{name}') == 1\n\n\n" for name in ("empty_file", "one_row", "many_rows", "bad_number"))


def project(readme=README, **texts):
    return [SourceFile("r", "c", name.replace("__", "/") + ".py", text) for name, text in texts.items()] + ([SourceFile("r", "c", "README.md", readme)] if readme else [])


class AngleTests(unittest.TestCase):
    def kinds(self, sources, place=0, wrote=lambda excerpt: True):
        return dict(angles("Ledger", sources, wrote, place))

    def test_each_kind_brings_what_can_settle_the_answer(self):
        found = self.kinds(project(store=STORE, a=STORE.replace("Ledger", "Page"), b="def show(x):\n    return x\n", c="def draw(x):\n    return x\n", tests__test_store=TESTS))
        self.assertEqual(set(found), {"parts", "together", "state", "failure", "limits", "tests"})
        self.assertIn("does not support files with commas", found["limits"].text)
        self.assertIn("test_bad_number", found["tests"].text)
        self.assertIn("store.py: ", found["parts"].text)
        self.assertIn("total calls read_rows", found["together"].asks)
        self.assertIn("called from there: read_rows", found["together"].text)
        self.assertIn("read_rows (", found["failure"].asks)
        self.assertRegex(found["state"].asks, "defines (?:Ledger|Page)")
        for flow in found.values():
            self.assertLessEqual(len(flow.text), 6000)
            self.assertTrue(1 <= flow.first <= flow.last <= len(flow.source.lines))

    def test_no_evidence_no_question(self):
        self.assertEqual(self.kinds(project(readme="", only="def f(x):\n    return x\n")), {})
        self.assertEqual(self.kinds(project(store=STORE), wrote=lambda excerpt: False).keys() & {"together", "state", "failure"}, set())

    def test_an_interview_does_not_repeat_a_kind(self):
        fixture = RepositoryFixture(self)
        fixture.commit("store.py", STORE)
        fixture.commit("README.md", README)
        session = fixture.start()
        asks = [session.sources[key].asks for key in session.sources if key.startswith("flow:")]
        self.assertGreaterEqual(len(asks), 3)
        self.assertEqual(len(set(asks)), len(asks))
        self.assertNotIn("not do yet", session.suggest()["question"])


class PathTests(unittest.TestCase):
    def test_a_short_name_that_fits_two_files_is_spelled_out(self):
        fixture = RepositoryFixture(self)
        for folder in ("rough/design/src", "app/core/design/src"):
            fixture.commit(f"{folder}/keyboard.py", STORE)
        named = [question for question in fixture.start().questions.values() if "keyboard.py" in question]
        self.assertTrue(named)
        for question in named:
            self.assertRegex(question, r"(?:app/core|rough)/design/src/keyboard\.py")


if __name__ == "__main__":
    unittest.main()
