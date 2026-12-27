"""Independent checks for partial historical patches and preparation uncertainty."""

import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from ai_interviewer.interviewer import Interviewer
from ai_interviewer.repository import GitLimits, open_snapshot


CANDIDATE = Path(__file__).resolve().parents[1] / "vendor/starter-kit/candidates/candidate_03"
REPO = "parcel-tracker"
URL = "https://gitforge.example/ruata-pachuau/parcel-tracker"
READABLE_PATH = "README.md"
OMITTED_PATH = "parceltrack/store.py"
CLAIM = "The current status of a parcel is taken from its latest event with a subquery and is not stored as a column."
MARKER = "Fixture documentation change."


class PartialPatchTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory(prefix="independent-f5-")
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.repo = self.root / REPO
        self.env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        self.env.update(
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_CONFIG_NOSYSTEM="1",
            GIT_AUTHOR_DATE="2026-05-01T00:00:00Z",
            GIT_COMMITTER_DATE="2026-05-01T00:00:00Z",
        )
        self.git("clone", "--quiet", "--branch", "main",
                 str(CANDIDATE / f"repos/{REPO}.bundle"), str(self.repo), cwd=self.root)

    def git(self, *args, cwd=None):
        return subprocess.check_output(
            ["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
             "-c", "commit.gpgsign=false", "-c", f"core.hooksPath={os.devnull}", *args],
            cwd=self.repo if cwd is None else cwd, env=self.env, text=True,
        ).strip()

    def commit_mixed_change(self, padding_bytes=GitLimits().max_blob_bytes):
        with (self.repo / READABLE_PATH).open("a", encoding="utf-8") as document:
            document.write(f"\n{MARKER}\n")
        with (self.repo / OMITTED_PATH).open("a", encoding="utf-8") as source:
            source.write("\n#" + (" pad" * (padding_bytes // 4)) + "\n")
        self.git("add", "--", READABLE_PATH, OMITTED_PATH)
        self.git("commit", "--quiet", "-m", "Update documentation and pad store source")
        return self.git("rev-parse", "HEAD")

    def prepare_status_claim(self):
        resume = self.root / "resume.txt"
        resume.write_text(f"PROJECTS\nParcel Tracker - Parcel tracking\n{URL}\n- {CLAIM}\n", encoding="utf-8")
        build = CANDIDATE / f"build_results/{REPO}"
        session = Interviewer()
        brief = session.start(
            resume={"text_path": str(resume), "pdf_path": str(CANDIDATE / "resume.pdf")},
            repos=[{"name": REPO, "url": URL, "path": str(self.repo)}],
            job_description={"path": str(CANDIDATE / "job_description.md")},
            build_results=[{
                "repo": REPO,
                "status": "success",
                "environment": "Fixture",
                "build_command": "python -m unittest discover -s tests -v",
                "build_exit_code": 0,
                "build_log_path": str(build / "build.log"),
                "run_command": "python scripts/demo.py",
                "run_exit_code": 0,
                "run_output_path": str(build / "run_output.txt"),
            }],
            mode="copilot",
        )
        project, = brief["projects"]
        self.assertEqual(project["repo"], REPO)
        claim, = [item for item in project["claims"] if CLAIM in item["claim"]]
        return project, claim

    def assert_readable_patch_survives(self, commit, result):
        self.assertIsNotNone(result)
        self.assertEqual((result.repo, result.commit, result.paths), (REPO, commit, (READABLE_PATH,)))
        self.assertIn(f"+{MARKER}\n", result.text)
        self.assertNotIn(OMITTED_PATH, result.text)

    def test_mixed_patch_preserves_readable_file_and_exposes_blob_limit(self):
        commit = self.commit_mixed_change()
        snapshot = open_snapshot(REPO, self.repo)
        result = snapshot.read_diff(commit, (READABLE_PATH, OMITTED_PATH))

        self.assert_readable_patch_survives(commit, result)
        self.assertEqual(getattr(result, "omissions", ()), ((OMITTED_PATH, "blob_limit"),))

    def test_mixed_patch_preserves_readable_file_when_combined_output_exceeds_cap(self):
        commit = self.commit_mixed_change(padding_bytes=2048)
        snapshot = open_snapshot(REPO, self.repo, limits=GitLimits(max_diff_bytes=1024))
        self.assertIsNotNone(snapshot.read_source(OMITTED_PATH))
        result = snapshot.read_diff(commit, (READABLE_PATH, OMITTED_PATH))

        self.assert_readable_patch_survives(commit, result)
        self.assertEqual(getattr(result, "omissions", ()), ((OMITTED_PATH, "output_limit"),))

    def test_preparation_grounds_the_status_behavior_when_its_source_is_readable(self):
        project, _ = self.prepare_status_claim()
        self.assertTrue(any(
            "latest event" in statement["text"].lower()
            and any(item.get("type") == "code" and item.get("path") == OMITTED_PATH
                    for item in statement["evidence"])
            for statement in project["statements"]
        ))

    def test_preparation_keeps_the_claim_unresolved_when_its_source_is_over_budget(self):
        self.commit_mixed_change()

        project, claim = self.prepare_status_claim()

        self.assertEqual(claim["status"], "unverifiable")
        self.assertEqual(project["build_status"], "success")
        self.assertEqual(project.get("coverage", {}).get("omitted_patch_paths"), {OMITTED_PATH: "blob_limit"})
        self.assertFalse(any("latest event" in statement["text"].lower() for statement in project["statements"]))
        self.assertTrue(all(item.get("type") == "resume" for item in claim["evidence"]))


if __name__ == "__main__":
    unittest.main()
