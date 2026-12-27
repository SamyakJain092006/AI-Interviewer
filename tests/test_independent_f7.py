"""Independent public Parcel Tracker transfer checks for the CPU checkpoint."""

import copy
import json
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from ai_interviewer.interviewer import Interviewer


ROOT = Path(__file__).resolve().parents[1]
KIT = ROOT / "vendor" / "starter-kit"
PUBLIC_CANDIDATE = KIT / "candidates" / "candidate_03"
PARCEL_HEAD = "4b984efb20c9d1c17aca78d827922335443f0d95"
PARCEL_URL = "https://gitforge.example/ruata-pachuau/parcel-tracker"
NORMALIZED_VARIANT = "HTTPS://GITFORGE.EXAMPLE:443/ruata-pachuau/parcel-tracker"
FAILURE_LOG = "demo halted after a forced startup check"
WRONG_SPAN = {
    "type": "code",
    "repo": "parcel-tracker",
    "path": "parceltrack/store.py",
    "start_line": 39,
    "end_line": 40,
}
ANSWER = (
    "Parcel status comes from the latest event, picked by a correlated subquery. "
    "It sorts occurred_at descending then event id descending. For equal timestamps "
    "the bigger id wins, so the later inserted event supplies the status."
)


def json_read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def git(repo, *args, stdin=None):
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        input=stdin,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()


class IndependentF7(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix="f7-cpu-")
        self.addCleanup(scratch.cleanup)
        self.temp = Path(scratch.name)
        manifest = json_read(PUBLIC_CANDIDATE / "candidate.json")
        self.metadata = manifest
        self.params = {
            "resume": {
                "pdf_path": str(PUBLIC_CANDIDATE / manifest["resume"]["pdf"]),
                "text_path": str(PUBLIC_CANDIDATE / manifest["resume"]["text"]),
            },
            "repos": [],
            "job_description": {
                "path": str(PUBLIC_CANDIDATE / manifest["job_description"]),
            },
            "build_results": [],
            "mode": "copilot",
        }
        for result in manifest["build_results"]:
            self.params["build_results"].append({
                **{key: value for key, value in result.items() if key not in {"build_log", "run_output"}},
                "build_log_path": str(PUBLIC_CANDIDATE / result["build_log"]),
                "run_output_path": str(PUBLIC_CANDIDATE / result["run_output"]),
            })

    def clone_public_repos(self):
        for descriptor in self.metadata["repos"]:
            name = descriptor["name"]
            repo_path = self.temp / name
            git(self.temp, "clone", "--quiet", "--branch", "main",
                str(PUBLIC_CANDIDATE / descriptor["bundle"]), str(repo_path))
            git(repo_path, "remote", "remove", "origin")
            self.params["repos"].append(
                {"name": name, "url": descriptor["url"], "path": str(repo_path)}
            )
        self.assertEqual(git(self.temp / "parcel-tracker", "rev-parse", "main"), PARCEL_HEAD)

    def project(self, brief, name):
        matches = [p for p in brief["projects"] if p["name"] == name]
        self.assertEqual(len(matches), 1, brief["projects"])
        return matches[0]

    def latest_event_claim(self, project):
        claims = [
            claim for claim in project["claims"]
            if "latest event" in claim["claim"].lower()
        ]
        self.assertEqual(len(claims), 1, project)
        return claims[0]

    def assert_latest_event_evidence(self, project, repo_path, commit):
        self.assertEqual(project["repo"], "parcel-tracker")
        findings = [
            statement for statement in project["statements"]
            if "status" in statement["text"].lower() and "latest event" in statement["text"].lower()
        ]
        self.assertEqual(len(findings), 1, project)
        finding = findings[0]
        self.assertEqual(project.get("snapshot"), commit)
        corroborated = []
        for evidence in finding["evidence"]:
            if evidence["type"] != "code" or evidence["repo"] != "parcel-tracker":
                continue
            path = evidence["path"]
            source = git(repo_path, "show", f"{commit}:{path}").splitlines()
            span = "\n".join(source[evidence["start_line"] - 1:evidence["end_line"]])
            if "SELECT e.status FROM events" in span and "e.id DESC LIMIT 1" in span:
                corroborated.append(span)
        self.assertTrue(corroborated, finding)
        return finding

    def test_exact_link_wins_collision_at_start(self):
        self.clone_public_repos()
        text = Path(self.params["resume"]["text_path"]).read_text(encoding="utf-8")
        renamed_resume = self.temp / "resume.txt"
        renamed_resume.write_text(text.replace(
            "Parcel Tracker - REST API", "Neighborhood Dispatch - REST API", 1
        ), encoding="utf-8")
        self.params["resume"]["text_path"] = str(renamed_resume)
        misleading = {
            "name": "neighborhood-dispatch",
            "url": NORMALIZED_VARIANT,
            "path": str(self.temp / "roomsplit"),
        }
        self.params["repos"].insert(0, misleading)
        self.params["build_results"].insert(0, {
            **self.params["build_results"][-1], "repo": misleading["name"],
        })
        brief = Interviewer().start(**self.params)
        project = self.project(brief, "Neighborhood Dispatch")
        self.assertEqual(project["repo"], "parcel-tracker", project)
        self.assertEqual(project.get("match_reason"), "exact_url")
        self.assertEqual(self.project(brief, "Roomsplit")["repo"], "roomsplit")

    def test_normalized_link_matches_without_using_project_name(self):
        self.clone_public_repos()
        text = Path(self.params["resume"]["text_path"]).read_text(encoding="utf-8")
        renamed_resume = self.temp / "resume.txt"
        renamed_resume.write_text(text.replace(
            "Parcel Tracker - REST API", "Neighborhood Dispatch - REST API", 1
        ).replace(PARCEL_URL, NORMALIZED_VARIANT, 1), encoding="utf-8")
        self.params["resume"]["text_path"] = str(renamed_resume)
        brief = Interviewer().start(**self.params)
        project = self.project(brief, "Neighborhood Dispatch")
        self.assertEqual(project["repo"], "parcel-tracker", project)
        self.assertEqual(project.get("match_reason"), "normalized_url")

    def test_dirty_worktree_cannot_change_pinned_latest_event_claim(self):
        self.clone_public_repos()
        repo = self.temp / "parcel-tracker"
        clean_project = self.project(Interviewer().start(**self.params), "Parcel Tracker")
        (repo / "parceltrack" / "store.py").write_text(
            "# Uncommitted worktree marker. Read status directly from parcels.\n",
            encoding="utf-8",
        )
        brief = Interviewer().start(**self.params)
        dirty_project = self.project(brief, "Parcel Tracker")
        self.assertEqual(self.latest_event_claim(clean_project), self.latest_event_claim(dirty_project))
        self.assertEqual(
            self.assert_latest_event_evidence(clean_project, repo, PARCEL_HEAD),
            self.assert_latest_event_evidence(dirty_project, repo, PARCEL_HEAD),
        )

    def set_run_failure(self):
        run_log = self.temp / "run_failure.txt"
        run_log.write_text(FAILURE_LOG + "\n", encoding="utf-8")
        result = self.params["build_results"][0]
        self.assertEqual(result["repo"], "parcel-tracker")
        result.update(run_exit_code=17, run_output_path=str(run_log))

    def assert_build_run_split(self, project):
        self.assertEqual(project["build_status"], "success", project)
        run_failures = [
            statement for statement in project["statements"]
            if re.search(r"\brun\b.{0,120}\b(?:fail\w*|17)\b",
                         statement["text"], re.IGNORECASE)
        ]
        self.assertTrue(run_failures, project["statements"])
        self.assertTrue(any(
            evidence["type"] == "build"
            and evidence["repo"] == "parcel-tracker"
            and evidence.get("quote") == FAILURE_LOG
            for statement in run_failures for evidence in statement["evidence"]
        ), run_failures)
        self.assertEqual(project.get("run_status"), "failure")

    def test_build_success_remains_success_when_demo_fails(self):
        self.clone_public_repos()
        self.set_run_failure()
        brief = Interviewer().start(**self.params)
        self.assert_build_run_split(self.project(brief, "Parcel Tracker"))

    def exhaust_roomsplit_budget(self):
        repo = self.temp / "roomsplit"
        (repo / "oversized.py").write_text("#" + "x" * (300 * 1024) + "\n", encoding="utf-8")
        git(repo, "add", "oversized.py")
        git(repo, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.test",
            "commit", "--quiet", "-m", "Track a source file above the documented blob budget")
        head = git(repo, "rev-parse", "main")
        commands = []
        for number in range(257):
            message = f"Synthetic history record {number}\n"
            parent = head if number == 0 else f":{number}"
            commands.append(
                f"commit refs/heads/main\nmark :{number + 1}\n"
                "committer Fixture <fixture@example.test> 1800000000 +0000\n"
                f"data {len(message)}\n{message}from {parent}\n\n"
            )
        git(repo, "fast-import", "--quiet", "--force", stdin="".join(commands))
        self.assertGreater(int(git(repo, "rev-list", "--count", "main")), 256)

    def test_roomsplit_budget_preserves_parcel_evidence(self):
        self.clone_public_repos()
        self.exhaust_roomsplit_budget()
        adapter = Interviewer()
        brief = adapter.start(**self.params)
        self.assert_roomsplit_budget_preserves_parcel(
            brief, adapter.report(), self.temp / "parcel-tracker",
        )

    def assert_roomsplit_budget_preserves_parcel(self, brief, report, parcel_repo):
        room = self.project(brief, "Roomsplit")
        self.assertEqual(room["repo"], "roomsplit")
        parcel = self.project(brief, "Parcel Tracker")
        self.assert_latest_event_evidence(parcel, parcel_repo, PARCEL_HEAD)
        self.assertEqual({p["repo"] for p in report["projects"]}, {"parcel-tracker", "roomsplit"})
        room_report = self.project(report, "Roomsplit")
        self.assertIn("oversized.py", room.get("coverage", {}).get("omitted_sources", {}))
        self.assertTrue(room["claims"])
        self.assertTrue(all(claim["status"] == "unverifiable" for claim in room["claims"]))
        self.assertIs(room_report.get("timeline", {}).get("complete"), False)
        self.assertTrue(room_report["timeline"]["reason"])
        self.assertIs(self.project(report, "Parcel Tracker")["timeline"]["complete"], True)

    def run_public_interview(self, connection, mode, *, answer=ANSWER, candidate=PUBLIC_CANDIDATE):
        script = self.temp / f"interview-{connection}-{mode}.json"
        script.write_text(json.dumps({
            "turns": [{"question": None, "answer": answer}],
            "notes_after_each_turn": True,
        }), encoding="utf-8")
        out = self.temp / f"{connection}-{mode}"
        adapter_path = ROOT / "ai_interviewer" / "interviewer.py"
        if connection == "class":
            implementation = ["--class", f"{adapter_path}:Interviewer"]
        else:
            implementation = ["--cmd", shlex.join([sys.executable, str(adapter_path)])]
        command = [
            sys.executable, "-m", "harness", "run", *implementation, "--candidate",
            str(candidate), "--script", str(script), "--out", str(out), "--mode", mode,
        ]
        result = subprocess.run(command, cwd=KIT, capture_output=True, text=True, timeout=45)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        validation = json_read(out / "validation.json")
        self.assertTrue(validation["valid"], validation)
        return out

    def test_official_harness_transfers_parcel_evidence_in_all_modes(self):
        for connection in ("class", "jsonl"):
            for mode in ("copilot", "ai_only"):
                with self.subTest(connection=connection, mode=mode):
                    out = self.run_public_interview(connection, mode)
                    brief = json_read(out / "brief.json")
                    project = self.project(brief, "Parcel Tracker")
                    repo_path = out / "data" / "repos" / "parcel-tracker"
                    self.assert_latest_event_evidence(project, repo_path, PARCEL_HEAD)

    def test_official_harness_accepts_stressed_preparation(self):
        self.clone_public_repos()
        self.exhaust_roomsplit_budget()
        candidate = self.temp / "stressed"
        shutil.copytree(PUBLIC_CANDIDATE, candidate)
        resume = candidate / self.metadata["resume"]["text"]
        resume.write_text(
            resume.read_text(encoding="utf-8").replace(PARCEL_URL, NORMALIZED_VARIANT, 1),
            encoding="utf-8",
        )
        room_bundle = candidate / next(
            item["bundle"] for item in self.metadata["repos"] if item["name"] == "roomsplit"
        )
        git(self.temp / "roomsplit", "bundle", "create", str(room_bundle), "HEAD", "main")
        parcel_build = next(
            item for item in self.metadata["build_results"] if item["repo"] == "parcel-tracker"
        )
        parcel_build["run_exit_code"] = 17
        (candidate / parcel_build["run_output"]).write_text(FAILURE_LOG + "\n", encoding="utf-8")
        (candidate / "candidate.json").write_text(json.dumps(self.metadata), encoding="utf-8")
        for connection in ("class", "jsonl"):
            with self.subTest(connection=connection):
                out = self.run_public_interview(connection, "copilot", candidate=candidate)
                brief = json_read(out / "brief.json")
                parcel = self.project(brief, "Parcel Tracker")
                self.assertEqual(parcel.get("match_reason"), "normalized_url")
                self.assert_build_run_split(parcel)
                self.assert_roomsplit_budget_preserves_parcel(
                    brief, json_read(out / "report.json"), out / "data" / "repos" / "parcel-tracker",
                )

    def test_valid_unrelated_citation_is_rejected_by_transfer_verifier(self):
        answer = "The parcel status comes from the latest event."
        out = self.run_public_interview("class", "copilot", answer=answer)
        transcript = json_read(out / "transcript.json")
        changed = copy.deepcopy(transcript)
        records = [call["result"] for call in changed["calls"] if call["method"] == "record"]
        self.assertEqual(len(records), 1, "The Parcel Tracker interview produced no feedback to mutate")
        feedback = records[0]
        feedback["evidence"] = [
            evidence for evidence in feedback["evidence"] if evidence["type"] != "code"
        ] + [WRONG_SPAN]

        # This span points to the real clock helper in the same file, outside the query.
        source = git(out / "data" / "repos" / "parcel-tracker", "show",
                     f"{PARCEL_HEAD}:{WRONG_SPAN['path']}").splitlines()
        self.assertEqual(source[38], "def now():")
        (out / "transcript.json").write_text(json.dumps(changed), encoding="utf-8")
        checked = subprocess.run(
            [sys.executable, "-m", "harness", "check", "--run", str(out)],
            cwd=KIT, capture_output=True, text=True, timeout=45,
        )
        self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)
        self.assertTrue(json_read(out / "validation.json")["valid"])

        try:
            from tests.preparation_cases import run_transfer
        except ImportError as error:
            self.fail(f"Independent transfer verifier is unavailable: {error}")
        labels = {
            "candidate": "candidate_03",
            "repo": "parcel-tracker",
            "questions": {
                "opening": "How does Parcel Tracker decide a parcel's current status?",
                "tie": "How does Parcel Tracker break a tie between two events with the same timestamp?",
            },
            "source_spans": {
                "query": {"path": "parceltrack/store.py", "start_line": 33, "end_line": 34},
            },
        }
        case = {
            "mode": "copilot",
            "expected_verdict": "Inconclusive",
            "turns": [{
                "suggested": "opening",
                "asked": "opening",
                "answer": answer,
                "expected": {
                    "assessment": "incomplete",
                    "follow_up": "tie",
                    "answer_quotes": ["the latest event"],
                    "evidence_options": [["query"]],
                },
            }],
        }
        with patch.object(run_transfer, "FIXTURE", labels):
            self.assertEqual(run_transfer.failures(case, transcript), [])
            self.assertEqual(run_transfer.failures(case, changed), [
                "turn 1: feedback lacks relevant code or answer evidence",
            ])


if __name__ == "__main__":
    unittest.main()
