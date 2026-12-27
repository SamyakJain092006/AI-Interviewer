"""The brief leads with what matters, and links requirements only to code that shows them."""

from unittest import TestCase

from ai_interviewer.assessment import demonstrates, requirement_links
from tests.test_ownership import BODY, RepositoryFixture
from ai_interviewer.repository import SourceFile

DOCKER = "Docker: you can write a Dockerfile"


def source(path, text):
    return SourceFile("app", "0" * 40, path, text)


class RequirementLinkTests(TestCase):
    def test_a_python_import_is_not_a_dockerfile(self):
        code = source("app/main.py", "import sys\nfrom app.parser import parse\n\ndef run(path):\n    from json import load\n    return load(path)\n")
        self.assertEqual(requirement_links({DOCKER: "must"}, [code]), {})
        self.assertFalse(demonstrates(DOCKER, "app/main.py", "from json import load"))
        dockerfile = source("Dockerfile", "FROM python:3.11-slim\nCOPY . .\nCMD [\"python\", \"app.py\"]\n")
        self.assertEqual(requirement_links({DOCKER: "must"}, [code, dockerfile])[DOCKER].source.path, "Dockerfile")
        self.assertTrue(demonstrates(DOCKER, "Dockerfile", dockerfile.text))

    def test_topics_that_credit_an_answer_also_find_the_code(self):
        table = ("static bool resize(struct map *map) {\n    struct bucket *buckets = map->buckets;\n    for (size_t i = 0; i < map->nbuckets; i++) {\n"
                 "        struct bucket *entry = &buckets[i];\n        if (!entry->hash) continue;\n        place(map, entry);\n    }\n    return true;\n}\n")
        data = "Data structures: you have implemented hash tables"
        self.assertIn(data, requirement_links({data: "must"}, [source("table.c", table)]))
        # One matching line can be a coincidence, and a demo proves nothing about the project.
        self.assertEqual(requirement_links({data: "must"}, [source("demo/table.c", table)]), {})
        self.assertEqual(requirement_links({data: "must"}, [source("a.c", "int f(int a) {\n    int b = a;\n    b++;\n    int hash = b;\n    b--;\n    return b;\n}\n")]), {})


class SummaryTests(TestCase):
    def brief(self, *files, claim="Built the ledger in Python."):
        fixture = RepositoryFixture(self)
        for path, text in files:
            fixture.commit(path, text)
        fixture.start(claim)
        return fixture.brief

    def test_the_summary_names_what_to_check_first(self):
        brief = self.brief(("billing.py", BODY), ("billing.py", BODY.replace("* 2", "* 3")), ("LICENSE", "Copyright (c) 2024 Corwin Aldaine\n"))
        self.assertIn("Check first. Ledger: LICENSE names Corwin Aldaine as the copyright holder.", brief["summary"])

    def test_a_clean_project_has_nothing_to_check_first(self):
        brief = self.brief(("billing.py", BODY), ("billing.py", BODY.replace("* 2", "* 3")), ("ledger.py", "currency = 'USD'\n"))
        self.assertNotIn("Check first", brief["summary"])
        texts = [item["text"] for item in brief["projects"][0]["statements"]]
        self.assertTrue(any(text.startswith("The change by the candidate with the most to explain") for text in texts))
