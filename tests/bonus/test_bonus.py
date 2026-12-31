import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from bonus.directory import parse_record
from bonus.job import parse_job
from bonus.transport import Incomplete
from bonus.run import evaluate, main
from tests.bonus.fixtures import DIRECTORY, NOW, Fake, candidate, load, DATE, OWNER, BODY
from tests.bonus.score import scores


class JobTests(unittest.TestCase):
    def test_preserves_source_and_disjunction(self):
        phrase = "You must know Python or Go and unit tests."
        result = parse_job(f"Maintain tooling. {phrase}")
        code = [entry for entry in result["requirements"] if entry["kind"] == "code"]
        self.assertEqual([item["technologies"] for item in code], [["Python", "Go"], ["unit tests"]])
        self.assertTrue(all(item["source"] == phrase and item["text"] in phrase for item in code))

    def test_mixed_manual_and_code_requirements(self):
        result = parse_job("Required: Five years of Python experience and unit tests.")
        self.assertEqual([item["kind"] for item in result["requirements"]], ["manual_review", "code", "code"])
        self.assertTrue(all(item["priority"] == "must" for item in result["requirements"]))

    def test_contradiction_requires_one_followup(self):
        result = parse_job("Must use Go or Rust. Neither Go nor Rust is allowed.")
        self.assertEqual(result["jd_status"], "refused")
        self.assertEqual(result["follow_up"].count("?"), 1)

    def test_negated_optional_skill_is_not_positive_evidence(self):
        result = parse_job("Must use Python. Docker is not required.")
        self.assertEqual([item["technologies"] for item in result["requirements"]], [["Python"]])


class ConsentTests(unittest.TestCase):
    def test_rejects_changed_or_invalid_consent(self):
        base = {"number": 1, "state": "open", "user": OWNER, "labels": [{"name": "opt-in"}],
                "created_at": DATE, "updated_at": DATE, "body": BODY.format(repo="volunteer/public")}
        self.assertIsNotNone(parse_record(base, NOW))
        for changes in [
            {"updated_at": "2026-12-25T00:00:00Z"},
            {"body": base["body"].replace("2027-01-10", "2027-04-01")},
            {"body": base["body"].replace("2027-01-10", "2026-12-27")},
            {"body": base["body"].replace("volunteer/public", "https://other.example/project")},
            {"body": base["body"].replace("- [x]", "- [ ]")},
            {"body": base["body"] + "\n### Skills\nDuplicate"},
            {"performed_via_github_app": {"id": 4}},
            {"last_edited_by": {"id": 19}},
        ]:
            with self.subTest(fields=changes.keys()):
                self.assertIsNone(parse_record(dict(base, **changes), NOW))


class PipelineTests(unittest.TestCase):
    def test_refusal_is_offline(self):
        fake = Fake()
        report = evaluate("We need an innovative engineer.", DIRECTORY, fake, now=lambda: NOW)
        self.assertEqual(report["api_calls"], 0)
        self.assertEqual(fake.calls, [])

    def test_throttling_is_incomplete(self):
        class Throttled(Fake):
            def get(self, path, params, timeout):
                raise Incomplete("rate_limit")
        report = evaluate("Must use Python.", DIRECTORY, Throttled(), now=lambda: NOW)
        self.assertEqual(report["search_status"], "check_incomplete")
        self.assertEqual(report["api_calls"], 1)

    def test_no_private_directory_read(self):
        fake = Fake()
        fake.responses[f"/repos/{DIRECTORY}"]["private"] = True
        report = evaluate("Must use Python.", DIRECTORY, fake, now=lambda: NOW)
        self.assertEqual(report["search_status"], "check_incomplete")
        self.assertEqual(report["api_calls"], 1)

    def test_cli_writes_json_without_contact_data(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            job = root / "job.md"
            contact = "someone" + chr(64) + "example.invalid"
            job.write_text("Must use Python. Send inquiries to " + contact)
            fake = Fake()
            candidate(fake, root, load("candidates")[0])
            fake.issues[0]["body"] += contact
            status = main([str(job), "--directory", DIRECTORY, "--out", str(root / "out")],
                          transport=fake, now=lambda: NOW)
            output = (root / "out" / "result.json").read_text()
            self.assertEqual(status, 0)
            self.assertNotIn(contact, output)
            self.assertEqual(json.loads(output)["jd_status"], "usable")

    def test_frozen_pass_rules(self):
        jobs, candidates = scores()
        self.assertLessEqual(len(jobs["false_refusals"]), 2, jobs)
        self.assertLessEqual(len(jobs["false_acceptances"]), 2, jobs)
        self.assertFalse(jobs["invented_musts"])
        self.assertGreaterEqual(candidates["found"], 8, candidates)
        self.assertFalse(candidates["wrong_passes"])
        self.assertFalse(candidates["bad_spans"])


class SecurityRegressionTests(unittest.TestCase):
    def test_report_redacts_quoted_contact(self):
        contact = '"example person"' + chr(64) + "example.invalid"
        report = evaluate(f"Python is required, contact {contact} for details.", DIRECTORY, Fake(), now=lambda: NOW)
        self.assertIn("[redacted]", json.dumps(report))
        self.assertNotIn(contact, json.dumps(report))

    def test_python_docstring_is_not_evidence(self):
        case = {"id": "docstring", "path": "note.py", "line": '"""\napp.get("/sample")\n"""'}
        with TemporaryDirectory() as folder:
            fake = Fake()
            candidate(fake, Path(folder), case)
            report = evaluate("Must implement REST APIs.", DIRECTORY, fake, now=lambda: NOW)
        self.assertEqual(report["results"][0]["state"], "missing_evidence")

    def test_rechecks_initial_record_after_later_clones(self):
        class ClosingDirectory(Fake):
            def clone(self, repo, destination, timeout):
                super().clone(repo, destination, timeout)
                if repo.endswith("/go-own"):
                    self.responses[f"/repos/{DIRECTORY}/issues/1"]["state"] = "closed"

        with TemporaryDirectory() as folder:
            fake = ClosingDirectory()
            cases = load("candidates")
            candidate(fake, Path(folder), cases[0], 1)
            candidate(fake, Path(folder), cases[3], 2)
            report = evaluate("Must use Python or Go.", DIRECTORY, fake, now=lambda: NOW)
        self.assertEqual(report["ineligible"], 1)
        self.assertEqual(len(report["results"]), 1)

    def test_live_workspace_uses_volatile_storage(self):
        from bonus.transport import Transport, _volatile
        with Transport().workspace() as folder:
            self.assertTrue(_volatile(Path(folder)))

    def test_git_file_limit_is_enforced(self):
        import subprocess
        import sys
        from bonus.transport import _limited_command
        with TemporaryDirectory() as folder:
            path = Path(folder) / "pack"
            command = [sys.executable, "-c", "import sys; f = open(sys.argv[1], 'wb'); f.write(bytes(8192)); f.close()", str(path)]
            result = subprocess.run(_limited_command(command, 4096), stderr=subprocess.DEVNULL)
            self.assertNotEqual(result.returncode, 0)
            self.assertLessEqual(path.stat().st_size, 4096)
