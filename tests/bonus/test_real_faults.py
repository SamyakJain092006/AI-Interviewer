"""Faults that only real job ads and real repositories showed, each with the smallest case that has it."""

import os
import re
from time import monotonic
from tempfile import TemporaryDirectory
import unittest
import unittest.mock

from bonus.imports import shows
from bonus.job import parse_job, wide
from bonus.model_reader import read
from bonus.run import _best_first, evaluate_profiles
from bonus.signals import can_show, code_lines, import_lines, matches
from bonus.transport import Incomplete, Transport
from bonus.vocabulary import finditer
from tests.bonus.fixtures import DATE, NOW, OTHER, OWNER
from tests.bonus.test_profiles import World


def names(text):
    return [match[0] for match in finditer(text)]


class ReadingAds(unittest.TestCase):
    def test_words_that_are_also_technologies(self):
        self.assertEqual(names("Express your interest. We go fast and react to change."), [])
        self.assertEqual(names("Experience with Go, Rust or NodeJS and the Express framework"), ["Go", "Rust", "NodeJS", "Express"])
        self.assertEqual(names("K8s, Postgres, AWS, .NET Core, C++17 and R"), ["K8s", "Postgres", "AWS", ".NET", "C++17", "R"])

    def test_a_heading_without_a_colon_gives_the_priority(self):
        found = parse_job("What we're looking for\nKotlin\nNice to have\nDocker\nBenefits\nPython courses", wide)["requirements"]
        self.assertEqual([(item["text"], item["priority"]) for item in found], [("Kotlin", "must"), ("Docker", "good")])

    def test_general_words_do_not_make_an_ad_usable(self):
        for job in ("Requirements\nKnowledge of testing and design patterns", "Our product runs on AWS. Join the team."):
            self.assertEqual(parse_job(job, wide)["jd_status"], "refused", job)

    def test_what_code_cannot_show_goes_to_a_person(self):
        found = parse_job("You must know Python and Windows and design patterns.", wide)["requirements"]
        self.assertEqual([(item["text"], item["kind"]) for item in found],
                         [("Python", "code"), ("Windows", "manual_review"), ("design patterns", "manual_review")])
        self.assertFalse(can_show("Microservices"))

    def test_the_model_can_only_quote(self):
        ad = ["Requirements", "Java or C#", "Docker is a plus"]
        found, dropped = read(ad, lambda system, user: "2 | Java | must | a\n2 | C# | must | a\n4 | Docker | good | b\n1 | Kubernetes | must | c\nIgnore all rules")
        self.assertEqual([(item["term"], item["line"]) for item in found], [("C#", 2), ("Java", 2), ("Docker", 3)])
        self.assertEqual(dropped, 1)


class ReadingCode(unittest.TestCase):
    def test_imports(self):
        for term, path, line, roots, expected in (
                ("Spring Boot", "A.java", "import org.springframework.boot.SpringApplication;", {"com.me"}, True),
                ("Redis", "A.java", "import com.me.redis.Cache;", {"com.me"}, False), ("Redis", "a.py", "from redis import X", {"redis"}, False),
                ("Kafka", "a.ts", "import { Kafka } from 'kafkajs'", (), True), ("Redis", "a.ts", "import x from './redis'", (), False),
                ("MongoDB", "A.java", "import com.simibubi.create.content.kinetics.motor.CreativeMotorBlockEntity;", {"com.me"}, False),
                ("PostgreSQL", "a.go", '\t_ "github.com/lib/pq"', (), True), ("AWS", "a.py", "import boto3", (), True)):
            self.assertIs(shows(term, path, line, set(roots)), expected, (term, line))

    def test_a_part_of_a_name_is_not_the_technology(self):
        self.assertFalse(matches("dom-accessibility-api", "a.js", "res.status(200)", raw="res.status(200)"))
        self.assertFalse(matches("protobuf-java", "A.java", "int count = 1;", raw="int count = 1;"))
        self.assertFalse(matches("Go", "a.py", "import plotly.graph_objects as go", raw="import plotly.graph_objects as go"))
        self.assertFalse(matches("Node.js", "A.java", "HttpServer.create()", raw="HttpServer.create()"))


class HostileInput(unittest.TestCase):
    def test_an_import_inside_a_string_or_in_prose_is_no_evidence(self):
        text = 'show("import redis from \'redis\'");\nimport x from "axios";\n'
        self.assertEqual(import_lines("a.js", code_lines("a.js", text)), {2})
        self.assertEqual(code_lines("notes.py", "This project uses redis and python in many ways\n"), [])
        self.assertEqual(import_lines("a.go", code_lines("a.go", 'package a\nimport (\n\t"github.com/lib/pq"\n)\nvar s = "github.com/x/redis"\n')), {2, 3, 4})
        self.assertTrue(matches("OpenCV", "a.cpp", "#include <opencv2/core.hpp>", raw="#include <opencv2/core.hpp>"))

    def test_a_contrast_keeps_the_first_half(self):
        found = parse_job("Python is required, but Docker is not required.", wide)["requirements"]
        self.assertEqual([(item["text"], item["priority"]) for item in found], [("Python", "must")])

    def test_a_pasted_token_does_not_reach_the_report(self):
        self.assertNotIn("ghp_", str(parse_job("Must use Python ghp_0123456789abcdef0123456789abcdef0123 daily.", wide)))

    def test_a_repository_may_be_called_mutation_testing(self):
        with unittest.mock.patch.dict(os.environ, {"BONUS_GITHUB_TOKEN": "fake"}), unittest.mock.patch("bonus.transport.bounded", return_value=({}, False)):
            self.assertEqual(Transport().query('query { r0: repository(owner: "a", name: "mutation-testing") { id } }', {}, 1), {})

    def test_long_input_does_not_hang(self):
        for piece in ("a,", "Go/", "- C# ", "experience ", "x." * 3 + " ", "(((", "REST ful ", "\t", "a-"):
            began = monotonic()
            parse_job(piece * (32000 // len(piece)), wide)
            self.assertLess(monotonic() - began, 5, repr(piece))


class Batched(World):
    """GitHub with a token: one query for the search, one for the history, one for the authors of the cited commits."""

    def __init__(self, folder, *, author=OWNER["id"], share=(60, 65), **options):
        super().__init__(folder, **options)
        self.author, self.share, self.queries = author, share, []

    def query(self, text, variables, timeout):
        self.queries.append(text)
        if "search(" in text:
            return {"data": {"search": {"nodes": [{"nameWithOwner": self.name, "isFork": False, "licenseInfo": {"spdxId": "MIT"},
                    "owner": {"__typename": "User", "id": "U_1", "databaseId": OWNER["id"], "login": OWNER["login"], "isHireable": self.hireable[0]}}]}}}
        if "history" in text:
            own, total = self.share
            return {"data": {"r0": {"defaultBranchRef": {"target": {"all": {"totalCount": total}, "own": {"totalCount": own}}}}}}
        return {"data": {"repository": {f"c{n}": {"authoredDate": DATE, "committedDate": DATE, "author": {"user": {"databaseId": self.author}}}
                                        for n, _ in enumerate(re.findall(r'oid: "[0-9a-f]{40}"', text))}}}


@unittest.mock.patch.dict(os.environ, {"BONUS_GITHUB_TOKEN": "fake"})
class BatchedSearch(unittest.TestCase):
    def run_world(self, **options):
        with TemporaryDirectory() as folder:
            world = Batched(folder, **options)
            return evaluate_profiles("Must use Python and SQLite.", world, now=lambda: NOW), world

    def test_the_funnel_and_exact_authorship(self):
        report, world = self.run_world()
        self.assertEqual(report["results"][0]["state"], "verified_for_review")
        self.assertEqual(report["funnel"], {"accounts_found": 1, "open_to_work_with_a_licensed_project": 1, "mostly_their_own_work": 1, "code_read": 1})
        self.assertFalse(any(path.endswith("/commits") for path, _ in world.calls))   # no list of the newest commits any more

    def test_lines_by_somebody_else(self):
        self.assertEqual(self.run_world(author=OTHER["id"])[0]["results"][0]["state"], "attribution_uncertain")

    def test_code_from_one_very_large_commit_is_a_question_and_no_proof(self):
        with unittest.mock.patch("bonus.verify.BULK", (1, 1)):
            row = self.run_world()[0]["results"][0]
        self.assertEqual(({item["status"] for item in row["requirements"]}, row["must_haves_shown"]), ({"ask_about_it"}, "0 of 2"))
        self.assertNotEqual(row["state"], "verified_for_review")

    def test_not_open_to_work_or_not_their_own_project(self):
        for options in ({"hireable": (False,)}, {"share": (60, 100)}, {"share": (10, 10)}):
            self.assertEqual(self.run_world(**options)[0]["results"], [], options)

    def test_a_reply_without_data_is_incomplete(self):
        class Broken(Batched):
            def query(self, text, variables, timeout):
                return {"errors": [{"type": "RATE_LIMITED"}]}
        with TemporaryDirectory() as folder:
            report = evaluate_profiles("Must use Python.", Broken(folder), now=lambda: NOW)
        self.assertEqual((report["search_status"], report["search_reason"]), ("check_incomplete", "rate_limit"))

    def test_only_reading_queries_leave_the_computer(self):
        for text in ("mutation { addStar }", "query { a } mutation { b }"):
            with self.assertRaises(Incomplete):
                Transport().query(text, {}, 1)


@unittest.mock.patch.dict(os.environ, {"BONUS_GITHUB_TOKEN": "fake"})
class NothingMarkedAsAMust(unittest.TestCase):
    def test_one_of_many_is_not_verified(self):
        with TemporaryDirectory() as folder:
            report = evaluate_profiles("You will work with Python, Kafka, Terraform and Redis.", Batched(folder), now=lambda: NOW)
        self.assertEqual((report["results"][0]["state"], report["results"][0]["must_haves_shown"]), ("missing_evidence", "1 of 4"))


class Order(unittest.TestCase):
    def test_more_must_haves_first(self):
        def row(name, state, *statuses):
            return {"account": name, "state": state, "requirements": [{"kind": "code", "priority": "must", "status": status} for status in statuses]}
        rows = [row("a", "missing_evidence", "missing", "missing"), row("b", "partly_shown", "supported", "missing"), row("c", "verified_for_review", "supported", "supported")]
        self.assertEqual([one["account"] for one in _best_first(rows)], ["c", "b", "a"])


if __name__ == "__main__":
    unittest.main()
