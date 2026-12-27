"""Independent review cases at the official Parcel Tracker interview boundary."""

import contextlib
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from ai_interviewer.interviewer import Interviewer

KIT = Path(__file__).resolve().parents[1] / "vendor" / "starter-kit"
sys.path.insert(0, str(KIT))
from harness import run
from harness.runner import check

PUBLIC_CANDIDATE = KIT / "candidates" / "candidate_03"
PARCEL_REPO = "parcel-tracker"
PARCEL_MAIN = "4b984efb20c9d1c17aca78d827922335443f0d95"
RUN_ERROR = b"Parcel demo crashed \xff before returning the tracking status.\n"


def git(folder, *args):
    return subprocess.check_output(
        ["git", "-C", str(folder), *args], text=True
    ).strip()


class IndependentIntegrationFixTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.scratch = Path(temporary.name)
        self.candidate = self.scratch / "candidate"
        shutil.copytree(PUBLIC_CANDIDATE, self.candidate)

    def interview(self, answer=None):
        script = self.scratch / "interview.json"
        script.write_text(json.dumps({
            "notes_after_each_turn": True,
            "turns": [] if answer is None else [{"question": None, "answer": answer}],
        }), encoding="utf-8")
        out = self.scratch / "run"
        with contextlib.redirect_stdout(io.StringIO()):
            result = run(
                Interviewer(), candidate=str(self.candidate), script=str(script),
                out_dir=str(out), mode="copilot",
            )
            self.assertEqual(result.exit_code, 0, result.problems)
            checked = check(str(out))
        self.assertEqual(checked, 0, (out / "validation.json").read_text(encoding="utf-8"))
        return {
            name: json.loads((out / f"{name}.json").read_text(encoding="utf-8"))
            for name in ("brief", "report", "transcript")
        }

    def project(self, interview):
        project, = [
            project for project in interview["brief"]["projects"]
            if project["repo"] == PARCEL_REPO
        ]
        return project

    def current_status_claim(self, interview):
        claim, = [
            claim for claim in self.project(interview)["claims"]
            if "latest event" in claim["claim"].lower()
        ]
        return claim

    def assert_actual_status_question(self, interview, answer):
        calls = interview["transcript"]["calls"]
        asked, = [call["params"]["question"] for call in calls if call["method"] == "asked"]
        recorded, = [
            call["params"]["candidate_answer"] for call in calls if call["method"] == "record"
        ]
        self.assertIn("current status", asked.lower())
        self.assertEqual(recorded, answer)

    def test_losing_lower_id_and_winning_higher_id_resolve_the_timestamp_tie(self):
        answer = (
            "The latest event is chosen first by descending occurred_at. When two timestamps "
            "are equal, the lower event ID is not chosen. The higher event ID wins "
            "the tie and supplies the parcel's current status."
        )
        interview = self.interview(answer)
        self.assert_actual_status_question(interview, answer)
        understanding = interview["report"]["skills"]["understanding"]
        self.assertGreaterEqual(understanding["level"] or 0, 2, understanding)
        self.assertTrue(any(
            item["type"] == "answer" and item["turn"] == 1 and item["quote"] in answer
            for item in understanding["evidence"]
        ), understanding)
        self.assertTrue(any(
            item["type"] == "code" and item["repo"] == PARCEL_REPO
            and item["path"] == "parceltrack/store.py"
            and item["start_line"] <= 33 <= item["end_line"]
            for item in understanding["evidence"]
        ), understanding)

    def test_explicitly_ignoring_the_latest_event_does_not_demonstrate_understanding(self):
        answer = (
            "I sort by occurred_at descending, then the higher event ID wins a timestamp tie "
            "to identify the latest event. The latest event is ignored when setting the "
            "parcel's current status. The parcel stays created."
        )
        interview = self.interview(answer)
        self.assert_actual_status_question(interview, answer)
        understanding = interview["report"]["skills"]["understanding"]
        self.assertLess(understanding["level"] or 0, 2, understanding)

    def replace_status_query(self, decoy):
        bundle = self.candidate / "repos" / "parcel-tracker.bundle"
        clone = self.scratch / "parcel-tracker"
        git(self.scratch, "clone", "--quiet", str(bundle), str(clone))
        self.assertEqual(git(clone, "rev-parse", "main"), PARCEL_MAIN)
        path = clone / "parceltrack" / "store.py"
        original = path.read_text(encoding="utf-8")
        begin = original.index("# parcels with their current status")
        end = original.index("\n\n\ndef now", begin)
        obsolete = original[begin:end]
        current = (
            '# The live query emits a fixed value for current status.\n'
            'WITH_STATUS = "(SELECT p.*, \'created\' AS status FROM parcels p)"'
        )
        edited = original[:begin] + current + original[end:]
        edited = edited.replace(
            'parcel["status"] = parcel["events"][-1]["status"]',
            'parcel["status"] = "created"',
        )
        self.assertNotEqual(edited, original[:begin] + current + original[end:])
        if decoy == "documentation":
            notes = clone / "docs" / "previous_status_design.md"
            notes.write_text(
                "# Previous design\n\nThe old calculation was removed.\n\n"
                f"```python\n{obsolete}\n```\n",
                encoding="utf-8",
            )
        else:
            edited += "\n\n" + obsolete.replace("WITH_STATUS", "LEGACY_WITH_STATUS") + "\n"
        path.write_text(edited, encoding="utf-8")
        git(clone, "add", ".")
        git(
            clone, "-c", "user.name=Fixture Reviewer",
            "-c", "user.email=fixture@example.invalid",
            "commit", "--quiet", "-m", "Keep obsolete design and use a fixed current status",
        )
        git(clone, "bundle", "create", str(bundle), "HEAD", "main")

        actual = subprocess.check_output(
            [sys.executable, "-c", """
import json
from parceltrack import db, store

conn = db.connect(":memory:")
db.init_db(conn)
code = store.create_parcel(conn, "Sender", "Recipient", "Origin", "Depot", 500)
parcel_id = store.find_id(conn, code)
conn.executemany(
    "INSERT INTO events (parcel_id, status, location, occurred_at) VALUES (?, ?, ?, ?)",
    [(parcel_id, "picked_up", "Depot", "2099-01-01T00:00:00Z"),
     (parcel_id, "delivered", "Depot", "2099-01-01T00:00:00Z")],
)
items, _ = store.list_parcels(conn)
item = store.get_parcel(conn, code)
print(json.dumps([items[0]["status"], item["status"], item["events"][-1]["status"]]))
"""],
            cwd=clone,
            text=True,
        )
        self.assertEqual(json.loads(actual), ["created", "created", "delivered"])

    def assert_no_current_status_finding(self, interview):
        claim = self.current_status_claim(interview)
        self.assertIn(claim["status"], {"unverifiable", "contradicted"}, claim)
        project = self.project(interview)
        brief_text = [project["overview"], *(item["text"] for item in project["statements"])]
        for text in brief_text:
            self.assertNotRegex(text.lower(), r"\b(?:derives?|takes?|selects?|gets?)\b.*\blatest event\b")

    def test_obsolete_query_in_committed_documentation_cannot_verify_live_status(self):
        self.replace_status_query("documentation")
        self.assert_no_current_status_finding(self.interview())

    def test_unused_source_constant_cannot_verify_live_status(self):
        self.replace_status_query("unused constant")
        self.assert_no_current_status_finding(self.interview())

    def test_malformed_utf8_retains_separate_build_and_run_outcomes_and_citation(self):
        metadata_path = self.candidate / "candidate.json"
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        build, = [item for item in metadata["build_results"] if item["repo"] == PARCEL_REPO]
        build["run_exit_code"] = 13
        metadata_path.write_text(json.dumps(metadata), encoding="utf-8")
        (self.candidate / build["run_output"]).write_bytes(RUN_ERROR)
        project = self.project(self.interview())
        self.assertEqual(project["build_status"], "success")
        run_failure = [
            statement for statement in project["statements"]
            if "run" in statement["text"].lower()
            and re.search(r"fail|exit(?:ed)?(?: with)?(?: code)?\s*13", statement["text"], re.I)
        ]
        self.assertTrue(run_failure, project["statements"])
        readable_log = " ".join(RUN_ERROR.decode("utf-8", "replace").split())
        self.assertTrue(any(
            item["type"] == "build" and item["repo"] == PARCEL_REPO
            and item.get("quote") and " ".join(item["quote"].split()) in readable_log
            for statement in run_failure
            for item in statement["evidence"]
        ), run_failure)
