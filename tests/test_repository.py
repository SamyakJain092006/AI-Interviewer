import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from ai_interviewer.repository import GitLimits, GitReadError, open_snapshot


class GitSnapshotTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory(prefix="interviewer repository ")
        self.addCleanup(directory.cleanup)
        self.repo = Path(directory.name)
        self.env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        self.env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                        GIT_AUTHOR_DATE="2000-01-01T00:00:00Z", GIT_COMMITTER_DATE="2000-01-02T00:00:00Z")
        self.git("init", "-q", "--template=", "-b", "main")

    def git(self, *args):
        return subprocess.check_output(
            ["git", "-C", str(self.repo), "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
             "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false",
             "-c", f"core.hooksPath={os.devnull}", *args],
            env=self.env,
        ).decode().strip()

    def commit(self, message):
        self.git("add", "--all")
        self.git("commit", "-qm", message)
        return self.git("rev-parse", "HEAD")

    def test_source_uses_pinned_main(self):
        source = self.repo / "notes source.py"
        source.write_bytes(b"first\r\nsecond\r\n")
        original = self.commit("Original")
        snapshot = open_snapshot("notes", self.repo)
        source.write_bytes(b"new commit\n")
        self.commit("Updates main")
        source.write_bytes(b"uncommitted\n")

        evidence = snapshot.read_source("notes source.py")

        self.assertEqual((evidence.repo, evidence.commit, evidence.path), ("notes", original, "notes source.py"))
        self.assertEqual(evidence.text, "first\r\nsecond\r\n")
        self.assertEqual(evidence.lines, ("first", "second"))

    def test_source_line_numbers_follow_harness_lf_boundaries(self):
        text = "first\u2028still first\r\nsecond\rstill second\n"
        (self.repo / "source.txt").write_bytes(text.encode("utf-8"))
        self.commit("Source with non-LF separators")

        evidence = open_snapshot("notes", self.repo).read_source("source.txt")

        self.assertEqual(evidence.text, text)
        self.assertEqual(evidence.lines, ("first\u2028still first", "second\rstill second"))

    def test_history_reports_renamed_path_and_scan_limit(self):
        (self.repo / "old name.py").write_text("print(1)\n", encoding="utf-8")
        first = self.commit("Original")
        self.git("mv", "old name.py", "new name.py")
        second = self.commit("Rename")
        snapshot = open_snapshot("notes", self.repo)

        partial = snapshot.scan_history(1)

        self.assertFalse(partial.complete)
        self.assertEqual(partial.reason, "commit_limit")
        self.assertEqual([entry.commit for entry in partial.commits], [second])
        self.assertEqual(partial.commits[0].changed_paths, ("old name.py", "new name.py"))
        self.assertEqual(partial.commits[0].author_time, 946684800)
        self.assertEqual(partial.commits[0].committer_time, 946771200)
        full = snapshot.scan_history(2)
        self.assertTrue(full.complete)
        self.assertEqual([entry.commit for entry in full.commits], [second, first])
        self.assertEqual(snapshot.scan_history(2), full)

    def test_oversized_blob_and_non_source_entries_yield_no_citation(self):
        (self.repo / "large.txt").write_bytes(b"x" * 65)
        (self.repo / "small.txt").write_bytes(b"evidence\n")
        (self.repo / "binary.bin").write_bytes(b"text\x00data")
        (self.repo / "shortcut").symlink_to("small.txt")
        self.commit("Files")
        snapshot = open_snapshot("notes", self.repo, limits=GitLimits(max_blob_bytes=64))

        self.assertIsNone(snapshot.read_source("large.txt"))
        self.assertIsNone(snapshot.read_source("binary.bin"))
        self.assertIsNone(snapshot.read_source("shortcut"))
        self.assertIsNone(snapshot.read_source("../small.txt"))
        self.assertEqual(snapshot.read_source("small.txt").text, "evidence\n")

    def test_history_byte_budget_is_reported_as_partial(self):
        for index in range(25):
            (self.repo / f"filename-number-{index:02}.txt").write_text("yes\n", encoding="utf-8")
        self.commit("Wide tree")
        snapshot = open_snapshot("notes", self.repo, limits=GitLimits(max_command_bytes=200))

        history = snapshot.scan_history(8)

        self.assertFalse(history.complete)
        self.assertEqual(history.reason, "output_limit")

    def test_history_byte_budget_retains_complete_newer_commits(self):
        for index in range(25):
            (self.repo / f"filename-number-{index:02}.txt").write_text("yes\n", encoding="utf-8")
        self.commit("Wide root")
        (self.repo / "a.txt").write_text("before\n", encoding="utf-8")
        earlier = self.commit("Small change")
        (self.repo / "a.txt").write_text("after\n", encoding="utf-8")
        latest = self.commit("Another small change")

        history = open_snapshot("notes", self.repo, limits=GitLimits(max_command_bytes=200)).scan_history(8)

        self.assertEqual(history.reason, "output_limit")
        self.assertEqual([entry.commit for entry in history.commits], [latest, earlier])

    def test_diff_scope_requires_exact_file_paths(self):
        docs = self.repo / "docs"
        docs.mkdir()
        (docs / "summary.txt").write_text("inside directory\n", encoding="utf-8")
        (self.repo / "exact.txt").write_text("exact file\n", encoding="utf-8")
        commit = self.commit("Files")
        snapshot = open_snapshot("notes", self.repo)

        self.assertIsNone(snapshot.read_diff(commit, ("docs",)))
        diff = snapshot.read_diff(commit, ("docs", "exact.txt"))
        self.assertEqual(diff.paths, ("exact.txt",))
        self.assertNotIn("inside directory", diff.text)

    def test_diff_blob_budget_checks_the_old_and_new_versions(self):
        file = self.repo / "large.txt"
        file.write_text("x" * 65, encoding="utf-8")
        self.commit("Large predecessor")
        file.write_text("small\n", encoding="utf-8")
        update = self.commit("Reduce file size")
        snapshot = open_snapshot("notes", self.repo, limits=GitLimits(max_blob_bytes=64))

        self.assertIsNone(snapshot.read_diff(update, ("large.txt",)))

    def test_deleted_file_remains_available_in_historical_diff(self):
        file = self.repo / "historical.txt"
        file.write_text("old behavior\n", encoding="utf-8")
        self.commit("Old")
        file.unlink()
        update = self.commit("Delete")
        snapshot = open_snapshot("notes", self.repo)

        self.assertIsNone(snapshot.read_source("historical.txt"))
        self.assertIn("-old behavior\n", snapshot.read_diff(update, ("historical.txt",)).text)

    def test_read_diff_is_scoped_to_ancestor_and_paths(self):
        shown = self.repo / "visible.txt"
        hidden = self.repo / "unrelated.txt"
        shown.write_text("old\n", encoding="utf-8")
        hidden.write_text("irrelevant old\n", encoding="utf-8")
        self.commit("Base")
        shown.write_text("new\n", encoding="utf-8")
        hidden.write_text("irrelevant new\n", encoding="utf-8")
        pinned = self.commit("Update both")
        snapshot = open_snapshot("notes", self.repo)
        shown.write_text("future\n", encoding="utf-8")
        future = self.commit("Advance main")

        diff = snapshot.read_diff(pinned, ("visible.txt",))

        self.assertEqual((diff.repo, diff.commit, diff.paths), ("notes", pinned, ("visible.txt",)))
        self.assertIn("+new\n", diff.text)
        self.assertNotIn("irrelevant", diff.text)
        self.assertIsNone(snapshot.read_diff(future, ("visible.txt",)))

    def test_diff_is_stable_after_local_diff_settings_and_attributes_change(self):
        source = self.repo / "visible.txt"
        source.write_text("before\n", encoding="utf-8")
        self.commit("Base")
        source.write_text("after\n", encoding="utf-8")
        commit = self.commit("Update")
        snapshot = open_snapshot("notes", self.repo)
        original = snapshot.read_diff(commit, ("visible.txt",))

        self.git("config", "core.abbrev", "12")
        self.git("config", "diff.noprefix", "true")
        (self.repo / ".gitattributes").write_text("visible.txt -diff\n", encoding="utf-8")

        self.assertIn("+after\n", original.text)
        self.assertEqual(snapshot.read_diff(commit, ("visible.txt",)), original)

    def test_shallow_history_is_partial_even_below_the_commit_limit(self):
        source = self.repo / "notes.txt"
        source.write_text("first\n", encoding="utf-8")
        self.commit("First")
        source.write_text("latest\n", encoding="utf-8")
        pinned = self.commit("Latest")
        with TemporaryDirectory(prefix="interviewer shallow ") as directory:
            destination = Path(directory) / "clone"
            self.git("clone", "--quiet", "--template=", "--depth=1", self.repo.as_uri(), str(destination))
            history = open_snapshot("notes", destination).scan_history(8)

        self.assertEqual([entry.commit for entry in history.commits], [pinned])
        self.assertFalse(history.complete)
        self.assertEqual(history.reason, "shallow_history")

    def test_missing_main_and_repository_discovery_are_controlled(self):
        with self.assertRaises(GitReadError):
            open_snapshot("empty", self.repo)
        (self.repo / "nested").mkdir()
        (self.repo / "source.py").write_text("hello\n", encoding="utf-8")
        self.commit("Main")

        with self.assertRaises(GitReadError):
            open_snapshot("wrong location", self.repo / "nested")

    def test_repository_reads_ignore_inherited_git_discovery_environment(self):
        (self.repo / "tracked.txt").write_text("available\n", encoding="utf-8")
        commit = self.commit("Main")
        with patch.dict(os.environ, {"GIT_DIR": str(self.repo / "missing")}, clear=False):
            snapshot = open_snapshot("notes", self.repo)
            self.assertEqual(snapshot.read_source("tracked.txt").commit, commit)

    def test_harness_repo_can_be_read_under_git_ownership_check(self):
        (self.repo / "tracked.txt").write_text("available\n", encoding="utf-8")
        commit = self.commit("Main")
        real_git = shutil.which("git")
        with TemporaryDirectory(prefix="interviewer-git-command-") as directory:
            wrapper = Path(directory) / "git"
            wrapper.write_text(
                f"#!{sys.executable}\nimport os, sys\n"
                "os.environ['GIT_TEST_ASSUME_DIFFERENT_OWNER'] = '1'\n"
                f"os.execv({real_git!r}, [{real_git!r}, *sys.argv[1:]])\n",
                encoding="utf-8",
            )
            wrapper.chmod(0o700)
            with patch.dict(os.environ, {"PATH": directory + os.pathsep + os.environ["PATH"]}):
                self.assertEqual(open_snapshot("notes", self.repo).read_source("tracked.txt").commit, commit)
