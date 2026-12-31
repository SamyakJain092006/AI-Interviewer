"""Public accounts with "Available for hire" on. Every reply is a fake one."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import unittest.mock

from bonus import profiles
from bonus.job import parse_job
from bonus.run import evaluate_profiles, main
from bonus.transport import Incomplete
from tests.bonus.fixtures import DATE, NOW, OTHER, OWNER, START, Fake, git, metadata

JOB = "Must use Python and SQLite."
CODE = "import sqlite3\n\n" + "".join(f"def step_{n}(value):\n    return sqlite3.connect(value + {n})\n\n" for n in range(12))


class World(Fake):
    """One repository of one account, with a search that finds it."""

    def __init__(self, folder, *, hireable=(True,), kind="User", fork=False, own=60, others=5, tests=True, code=CODE, by=OWNER["id"], found=True):
        super().__init__()
        self.hireable, self.name = list(hireable), "volunteer/tool"
        path = Path(folder) / "tool"
        path.mkdir()
        git(path, "init", "-q", "-b", "main")
        files = {"README.md": "# Tool\n", "tool/store.py": code, **{f"tool/part{n}.py": f"VALUE_{n} = {n}\n" for n in range(5)}}
        if tests:
            files["tests/test_store.py"] = "def test_step():\n    assert True\n"
        for name, text in files.items():
            (path / name).parent.mkdir(exist_ok=True)
            (path / name).write_text(text)
        git(path, "add", ".")
        git(path, "commit", "-qm", "Add tool")
        self.repositories[self.name] = path
        base = f"/repos/{self.name}"
        owner = dict(OWNER, type=kind)
        item = dict(metadata(self.name, owner, fork), license={"spdx_id": "MIT"}, stargazers_count=5)
        self.responses.update({
            "/search/repositories": {"incomplete_results": False, "items": [item] if found else []}, base: item,
            base + "/contributors": [dict(OWNER, contributions=own), dict(OTHER, contributions=others)],
            base + "/commits": [{"sha": git(path, "rev-parse", "HEAD"), "author": dict(OWNER, id=by),
                                 "commit": {"author": {"date": DATE}, "committer": {"date": DATE}}}]})

    def get(self, path, params, timeout):
        if path == f"/user/{OWNER['id']}":
            self.calls.append((path, params))
            value = self.hireable.pop(0) if len(self.hireable) > 1 else self.hireable[0]
            return dict(OWNER, created_at=START, hireable=value), False
        return super().get(path, params, timeout)


class ProfileTests(unittest.TestCase):
    def run_world(self, job=JOB, **options):
        with TemporaryDirectory() as folder:
            world = World(folder, **options)
            return evaluate_profiles(job, world, now=lambda: NOW), world

    def test_an_open_account_with_its_own_code_is_verified(self):
        report, _ = self.run_world()
        self.assertEqual([row["state"] for row in report["results"]], ["verified_for_review"])
        self.assertIn("available_for_hire_read", report["results"][0])
        self.assertIn("not consent", report["notice"])
        self.assertTrue(all(item["evidence"][0]["file"] == "tool/store.py" for item in report["results"][0]["requirements"]))

    def test_who_is_left_out(self):
        for options in (dict(hireable=(None,)), dict(hireable=(False,)), dict(kind="Organization"), dict(fork=True), dict(own=60, others=20),
                        dict(own=10, others=0), dict(tests=False), dict(found=False)):
            with self.subTest(**{key: str(value) for key, value in options.items()}):
                report, _ = self.run_world(**options)
                self.assertEqual((report["results"], report["search_status"]), ([], "complete"))

    def test_the_setting_switched_off_during_the_run(self):
        report, _ = self.run_world(hireable=(True, True, False))
        self.assertEqual((report["results"], report["ineligible"]), ([], 1))

    def test_lines_that_somebody_else_wrote_are_no_evidence(self):
        self.assertEqual(self.run_world(by=OTHER["id"])[0]["results"][0]["state"], "attribution_uncertain")

    def test_one_line_does_not_show_a_language(self):
        report, _ = self.run_world(job="Must use Python.", code="VALUE = 1\n")
        self.assertNotEqual(report["results"][0]["state"], "verified_for_review")

    def test_a_large_project_uses_what_was_read_and_never_calls_the_rest_missing(self):
        with unittest.mock.patch("bonus.verify.BLAMED_FILES", 1):
            found, _ = self.run_world(job="Must use Python and SQLite.")
            open_question, _ = self.run_world(job="Must use Python and Flask and SQLite.", code=CODE)
        self.assertEqual(found["results"][0]["state"], "verified_for_review")
        self.assertNotEqual(open_question["results"][0]["state"], "verified_for_review")
        with unittest.mock.patch("bonus.verify.FILES", 0):   # nothing could be read
            self.assertEqual(self.run_world()[0]["results"][0]["state"], "check_incomplete")

    def test_a_refused_job_makes_no_call(self):
        report, world = self.run_world(job="We need a rockstar who moves fast.")
        self.assertEqual((report["jd_status"], report["api_calls"], world.calls), ("refused", 0, []))

    def test_a_limit_is_reported_as_incomplete(self):
        class Throttled(Fake):
            def get(self, path, params, timeout):
                raise Incomplete("rate_limit")
        report = evaluate_profiles(JOB, Throttled(), now=lambda: NOW)
        self.assertEqual((report["search_status"], report["results"]), ("check_incomplete", []))

    def test_searches_come_from_the_requirements_and_ignore_popularity(self):
        found = profiles.queries(parse_job("Must use Python or Go. Must use Docker and SQLite. React preferred.")["requirements"], NOW.date())
        self.assertEqual(len(found), 4)
        self.assertTrue(all("fork:false" in query and "sort" not in query for query in found))
        with TemporaryDirectory() as folder:
            world = World(folder)
            evaluate_profiles(JOB, world, now=lambda: NOW)
        self.assertEqual({params["sort"] for path, params in world.calls if path == "/search/repositories"}, {"updated"})

    def test_names_stay_off_the_screen_and_the_file_is_private(self):
        import contextlib
        import io
        with TemporaryDirectory() as folder:
            job = Path(folder) / "job.md"
            job.write_text(JOB)
            screen = io.StringIO()
            with contextlib.redirect_stdout(screen):
                self.assertEqual(main([str(job), "--public", "--out", f"{folder}/out"], transport=World(folder), now=lambda: NOW), 0)
            result = Path(folder) / "out/result.json"
            self.assertNotIn("volunteer", screen.getvalue())
            self.assertIn("candidate 1", screen.getvalue())
            self.assertEqual(result.stat().st_mode & 0o077, 0)
            self.assertEqual(json.loads(result.read_text())["results"][0]["account"], "volunteer")


if __name__ == "__main__":
    unittest.main()
