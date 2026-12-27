"""Independent checks for job-description priority across the adapter methods."""

from pathlib import Path
import subprocess
import tempfile
import unittest

from ai_interviewer.interviewer import Interviewer


JOB_DESCRIPTION = """# Storage engineer

## About the role
- Flexible office days.

## Requirements

Nice to have:
- Tune a cache.

### Must-have
- Design a retry protocol
  that preserves idempotency.

Must have:
- Explain a database migration.

### Nice-to-have
- Profile an asynchronous service
  under load.

## Benefits
- Use the office gym.

## How to apply
- Send a cover letter.
"""
MUST_HAVE = ("Design a retry protocol that preserves idempotency.", "Explain a database migration.")
NICE_TO_HAVE = ("Tune a cache.", "Profile an asynchronous service under load.")
UNCLASSIFIED = ("Flexible office days.", "Use the office gym.", "Send a cover letter.")


class JobPriorityTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        job_path = Path(directory.name) / "job.md"
        job_path.write_text(JOB_DESCRIPTION, encoding="utf-8")
        self.job_description = {"path": str(job_path)}
        sample = Path(__file__).resolve().parents[1] / "vendor/starter-kit/candidates/candidate_01"
        session = Interviewer()
        session.start(
            resume={"text_path": str(sample / "resume.txt"), "pdf_path": str(sample / "resume.pdf")},
            repos=[],
            job_description=self.job_description,
            build_results=[],
            mode="copilot",
        )
        self.prepared_report = session.report()

    def test_preparation_lists_only_concrete_requirements_with_wrapped_text(self):
        names = [entry["requirement"] for entry in self.prepared_report["job_fit"]]
        self.assertCountEqual(names, (*MUST_HAVE, *NICE_TO_HAVE))

    def test_each_prepared_must_have_ranks_above_each_prepared_nice_to_have(self):
        for required in MUST_HAVE:
            for preferred in NICE_TO_HAVE:
                with self.subTest(required=required, preferred=preferred):
                    ranking = self.rank(
                        self.scored_report("a-preferred", {preferred: 4}),
                        self.scored_report("z-required", {required: 4}),
                    )
                    self.assertEqual(self.candidates(ranking), ["z-required", "a-preferred"])

    def test_each_prepared_nice_to_have_breaks_an_equal_must_have_score(self):
        for preferred in NICE_TO_HAVE:
            with self.subTest(preferred=preferred):
                same_required = {MUST_HAVE[0]: 2, MUST_HAVE[1]: 2}
                ranking = self.rank(
                    self.scored_report("a-required", same_required),
                    self.scored_report("z-preferred", {**same_required, preferred: 4}),
                )
                self.assertEqual(self.candidates(ranking), ["z-preferred", "a-required"])

    def test_unclassified_report_entries_do_not_change_priority_score(self):
        baseline = self.rank(self.scored_report("a", {}), self.scored_report("z", {}))
        self.assertEqual(self.candidates(baseline), ["a", "z"])
        for text in (*UNCLASSIFIED, "A skill absent from the job description."):
            with self.subTest(text=text):
                ranking = self.rank(self.scored_report("a", {}), self.scored_report("z", {text: 4}))
                self.assertEqual(ranking, baseline)

    def test_preparation_project_order_agrees_with_standalone_rank(self):
        job_path = Path(self.job_description["path"])
        job_path.write_text("""# Storage engineer

## Requirements

### Nice-to-have
- Reading Java services.

### Must-have
- Building Python services
  with retries.

Benefits:
- C tooling supplied.
""", encoding="utf-8")
        root = job_path.parent
        build_log = root / "build.log"
        build_log.write_text("No build tool configured for this fixture.\n", encoding="utf-8")
        repos = []
        builds = []
        resume_lines = ["PROJECTS", ""]
        for name, filename, source in (
            ("B-Preferred", "Service.java", "class Service {}\n"),
            ("A-Benefit", "service.c", "int run(void) {return 0;}\n"),
            ("C-Required", "service.py", "def run():\n    return 0\n"),
        ):
            repo = root / name
            repo.mkdir()
            (repo / filename).write_text(source, encoding="utf-8")
            subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
            subprocess.run(["git", "-C", str(repo), "add", filename], check=True)
            subprocess.run(
                ["git", "-C", str(repo), "-c", "user.name=Fixture", "-c",
                 "user.email=fixture@example.invalid", "commit", "-qm", "Add source"],
                check=True,
            )
            url = f"https://code.example/org/{name}"
            resume_lines.extend((name, url, ""))
            repos.append({"name": name, "path": str(repo), "url": url})
            builds.append({
                "repo": name,
                "status": "failure",
                "environment": "local fixture",
                "build_command": "false",
                "build_exit_code": 1,
                "build_log_path": str(build_log),
                "run_command": None,
                "run_exit_code": None,
                "run_output_path": None,
            })

        resume = root / "resume.txt"
        resume.write_text("\n".join(resume_lines), encoding="utf-8")
        sample = Path(__file__).resolve().parents[1] / "vendor/starter-kit/candidates/candidate_01"
        session = Interviewer()
        brief = session.start(
            resume={"text_path": str(resume), "pdf_path": str(sample / "resume.pdf")},
            repos=repos,
            job_description=self.job_description,
            build_results=builds,
            mode="copilot",
        )
        self.prepared_report = session.report()
        ranking = self.rank(
            self.scored_report("B-Preferred", {"Reading Java services.": 4}),
            self.scored_report("A-Benefit", {"C tooling supplied.": 4}),
            self.scored_report("C-Required", {"Building Python services with retries.": 4}),
        )
        expected = ["C-Required", "B-Preferred", "A-Benefit"]
        with self.subTest(reply="start"):
            self.assertEqual([project["repo"] for project in brief["projects"]], expected)
        with self.subTest(reply="report"):
            self.assertCountEqual(
                [entry["requirement"] for entry in self.prepared_report["job_fit"]],
                ["Building Python services with retries.", "Reading Java services."],
            )
        with self.subTest(reply="rank"):
            self.assertEqual(self.candidates(ranking), expected)

    def scored_report(self, candidate, levels):
        # Simulate assessed levels while preserving the actual zero-turn report shape.
        # Also allow unknown report entries to check how rank handles them.
        names = dict.fromkeys(entry["requirement"] for entry in self.prepared_report["job_fit"])
        names.update(levels)
        job_fit = [
            {
                "requirement": name,
                "level": level,
                "evidence": [{"type": "answer", "turn": 1, "quote": "Synthetic assessment."}] if level else [],
            }
            for name, level in names.items()
        ]
        return {"candidate": candidate, "report": {**self.prepared_report, "job_fit": job_fit}}

    def rank(self, *reports):
        return Interviewer().rank(job_description=self.job_description, reports=list(reports))["ranking"]

    @staticmethod
    def candidates(ranking):
        return [entry["candidate"] for entry in ranking]
