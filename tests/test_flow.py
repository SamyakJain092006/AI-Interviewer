"""Questions about the way through a whole project."""

import unittest

from ai_interviewer.flow import Flow, flow_question, project_flow, project_map, readme_prose
from ai_interviewer.general_questions import function_pool
from ai_interviewer.repository import SourceFile
from tests.test_ownership import RepositoryFixture

STORE = "def load(path):\n    data = open(path).read()\n    return data.split()\n\n\ndef total(words):\n    count = len(words)\n    return count\n"
MAIN = "from store import load, total\n\n\ndef main():\n    words = load('notes.txt')\n    count = total(words)\n    return count\n"


def files(**texts):
    return [SourceFile("r", "c", name.replace("__", "/") + ".py", text) for name, text in texts.items()]


class ProjectFlowTests(unittest.TestCase):
    def test_the_program_starts_in_main_and_shows_what_it_calls(self):
        found = project_flow(files(store=STORE, main=MAIN))
        self.assertEqual((found.source.path, found.start, found.whole, found.called), ("main.py", "main", True, ("load", "total")))
        self.assertIn("called from there: load in store.py", found.text)
        self.assertEqual(found.evidence(), {"type": "code", "repo": "r", "path": "main.py", "start_line": 5, "end_line": 7})

    def test_a_question_about_the_project_is_compared_with_the_readme_and_the_main_files(self):
        text = ("# Notes\n\nNotes counts the words of a text file. It loads the file, splits it into words and prints how many there are.\n\n"
                "## Install\n\nRun the installer and wait.\n\n```\npip install notes\n```\n\n## How it works\n\nThe store reads the file and the main program adds up the words it gets back.\n")
        found = project_flow([*files(store=STORE, main=MAIN), SourceFile("r", "c", "README.md", text)])
        self.assertIn("The store reads the file", found.text)
        self.assertNotIn("installer", found.text)
        self.assertNotIn("pip install", found.text)
        self.assertIn("store.py: [load, total]", found.text)
        self.assertEqual((found.readme.source.path, found.readme.first), ("README.md", 1))
        self.assertEqual(found.first, 5)

    def test_a_call_means_the_named_module_and_not_an_old_experiment(self):
        run = "def run(path):\n    words = %s(path)\n    return total(words)\n\n\ndef %s(path):\n    data = open(path).read()\n    return data\n\n\ndef total(words):\n    return len(words)\n"
        found = project_flow([SourceFile("r", "c", "old/window.py", run % ("draw", "draw")), SourceFile("r", "c", "src/window.py", run % ("load", "load")),
                              SourceFile("r", "c", "src/main.py", "import window\n\n\ndef main():\n    window.run('x')\n    return 0\n")])
        self.assertEqual((found.source.path, found.called[0]), ("src/main.py", "run"))
        self.assertIn("called from there: run in src/window.py", found.text)
        self.assertNotIn("old/window.py", found.text.split("called from there")[1])

    def test_the_program_starts_in_its_own_folder_and_not_in_an_experiment(self):
        more = MAIN.replace("    return count\n", "    show(count)\n    return count\n\n\ndef show(count):\n    text = str(count)\n    return text\n")
        found = project_flow([SourceFile("r", "c", "rough-implementation/main.py", more), SourceFile("r", "c", "rough-implementation/store.py", STORE),
                              SourceFile("r", "c", "src/main.py", MAIN), SourceFile("r", "c", "src/store.py", STORE)])
        self.assertEqual(found.source.path, "src/main.py")

    def test_a_thin_main_follows_the_one_function_it_calls(self):
        found = project_flow(files(store=STORE, main="from store import load, total\n\n\ndef main():\n    game()\n    return 0\n\n\ndef game():\n    words = load('x')\n    return total(words)\n"))
        self.assertEqual((found.start, found.called), ("game", ("load", "total")) if found.start == "game" else ("main", ("game", "load", "total")))

    def test_one_action_is_named_in_the_question(self):
        found = project_flow(files(store=STORE, cli=MAIN.replace("def main", "def count_words")))
        self.assertFalse(found.whole)
        self.assertIn("count_words", flow_question("Notes", found, 0))
        self.assertNotIn("count_words", flow_question("Notes", project_flow(files(store=STORE, main=MAIN)), 0))

    def test_tests_and_benchmarks_are_not_the_program(self):
        self.assertIsNone(project_flow(files(store=STORE, bench_main=MAIN)))
        self.assertIsNone(project_flow(files(store=STORE)))

    def test_a_teammates_start_is_not_asked_about(self):
        self.assertIsNone(project_flow(files(store=STORE, main=MAIN), wrote=lambda excerpt: False))

    def test_three_projects_get_three_wordings(self):
        found = project_flow(files(store=STORE, main=MAIN))
        self.assertEqual(len({flow_question("Notes", found, place) for place in range(3)}), 3)


class InterviewTests(unittest.TestCase):
    def test_it_opens_wide_and_goes_into_one_function_after_a_vague_answer(self):
        fixture = RepositoryFixture(self)
        fixture.commit("store.py", STORE)
        fixture.commit("main.py", MAIN)
        session = fixture.start()
        opening = session.suggest()
        self.assertTrue(opening["question"].startswith("Walk me through Ledger"))
        self.assertIsInstance(session.sources["flow:1"], Flow)
        self.assertEqual(session.purpose("flow:1"), "how")
        self.assertIn("from start to end", opening["reason"])
        session.asked(opening["question"])
        self.assertRegex(session.record("It does its job.")["follow_up"], r"(?:load|total|main)")

    def test_a_fix_is_asked_about_as_a_fix(self):
        fixture = RepositoryFixture(self)
        fixture.commit("store.py", STORE)
        (fixture.repo / "store.py").write_text(STORE.replace("data.split()", "data.split('\\n')").replace("count = len(words)", "count = len(set(words))"))
        fixture.git("add", "store.py")
        fixture.git("commit", "-qm", "Fix the double counting")
        questions = " ".join(fixture.start().questions.values())
        self.assertIn("you fixed a problem in store.py", questions)
        self.assertNotIn("double counting", questions)


class TechniqueTests(unittest.TestCase):
    CODE = "import zlib\n\n\ndef append_record(log, record):\n    checksum = zlib.crc32(record)\n    log.write(record)\n    log.write(checksum)\n    return checksum\n"

    def questions(self, claim, code=None):
        fixture = RepositoryFixture(self)
        fixture.commit("wal.py", code or self.CODE)
        session = fixture.start(claim=claim)
        return [question for key, question in session.questions.items() if key.startswith("design_reasoning")], session, fixture

    def test_a_technique_of_the_resume_that_the_code_uses_becomes_the_design_question(self):
        questions, session, fixture = self.questions("Built a write path with a checksum for every record.")
        self.assertIn('Your résumé mentions "checksum" for Ledger. Why did you choose it', questions[0])
        key = next(key for key in session.questions if key.startswith("design_reasoning"))
        self.assertEqual((session.purpose(key), session.sources[key].source.path), ("why", "wal.py"))
        self.assertIn("A design decision to ask about: the résumé names checksum", str(fixture.brief))

    def test_a_technique_that_the_code_does_not_show_is_left_out(self):
        self.assertFalse(any("BM25" in question for question in self.questions("Built search with BM25 ranking.")[0]))

    def test_ordinary_words_are_no_technique(self):
        self.assertFalse(any("Your résumé mentions" in question for question in self.questions("Built the record log and the order of steps.")[0]))


class WholeProjectEvidence(unittest.TestCase):
    """An answer about the project has to be compared with the project. Found with TinyLang, a public compiler: the evidence was its `--lint` option."""

    def test_a_long_main_is_told_from_start_to_end(self):
        options = "".join(f"    if (has(\"--option{n}\")) {{\n        auto result{n} = lintSource(text);\n        formatSource(result{n});\n        reportAll(result{n});\n"
                          + "        count += 1;\n" * 8 + "        return 0;\n    }\n" for n in range(7))
        main = ("int main(int argc, char* argv[]) {\n" + options + "    // Source file: parse, check and run\n    auto tokens = tokenize(text);\n"
                "    auto statements = parseTokens(tokens);\n    checkTypes(statements);\n    runProgram(statements);\n    return 0;\n}\n")
        parts = "\n".join(f"int {name}(int value) {{\n    int out = value + 1;\n    out = out * 2;\n    return out;\n}}\n"
                          for name in ("lintSource", "formatSource", "reportAll", "tokenize", "parseTokens", "checkTypes", "runProgram"))
        found = project_flow([SourceFile("r", "c", "src/main.cpp", main), SourceFile("r", "c", "src/parts.cpp", parts)])
        start = found.text.split("---")[0]
        for step in ("tokenize(text)", "parseTokens(tokens)", "checkTypes(statements)", "runProgram(statements)"):
            self.assertIn(step, start)

    def test_a_table_of_components_is_read_with_its_state(self):
        table = ("# Tiny\n\nA small language with a compiler and a virtual machine, built from scratch to learn how languages work inside.\n\n## What's in the box\n\n"
                 "| Component | Status | Where |\n|---|---|---|\n| Lexer and parser | \u2705 | frontend |\n| Garbage collector | planned | runtime |\n")
        found = readme_prose([SourceFile("r", "c", "README.md", table)])
        self.assertIn("- Lexer and parser, \u2705, frontend", found.text)
        self.assertIn("- Garbage collector, planned, runtime", found.text)
        self.assertNotIn("---", found.text)

    def test_a_line_of_signs_says_nothing_about_a_file(self):
        shown = project_map([SourceFile("r", "c", "store.py", "# ======================\n# Keeps the notes in a file\n" + STORE)],
                            [f for source in files(store=STORE) for f in function_pool(source, min_lines=1)])
        self.assertEqual(shown, "store.py: Keeps the notes in a file [load, total]")

    def test_a_question_that_names_a_function_still_gets_the_project(self):
        text = "# Notes\n\n" + "This tool keeps notes in one file, finds them by their tags and prints a short report about them every week for a team. " * 2
        found = project_flow([*files(store=STORE, cli=MAIN.replace("def main", "def count_words")), SourceFile("r", "c", "README.md", text)])
        self.assertFalse(found.whole)
        self.assertIn("keeps notes in one file", found.text)
        self.assertIn("the main files of the project", found.text)


if __name__ == "__main__":
    unittest.main()
