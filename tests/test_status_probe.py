"""Regressions for Parcel Tracker status evidence and grading."""

import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from ai_interviewer.interviewer import Interviewer


class StatusProbeTests(unittest.TestCase):
    def start(self, edit=None):
        candidate = Path(__file__).resolve().parents[1] / "vendor/starter-kit/candidates/candidate_03"
        manifest = json.loads((candidate / "candidate.json").read_text(encoding="utf-8"))
        repo = next(entry for entry in manifest["repos"] if entry["name"] == "parcel-tracker")
        build = next(entry for entry in manifest["build_results"] if entry["repo"] == repo["name"])
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        clone = Path(directory.name) / repo["name"]
        subprocess.run(["git", "clone", "-q", str(candidate / repo["bundle"]), str(clone)], check=True)
        if edit is not None:
            edit(clone)
            subprocess.run(["git", "-C", str(clone), "add", "."], check=True)
            subprocess.run(["git", "-C", str(clone), "-c", "user.name=Fixture", "-c",
                            "user.email=fixture@example.invalid", "commit", "-qm", "Change live query"], check=True)
        interview = Interviewer()
        interview.start(
            {"text_path": str(candidate / "resume.txt"), "pdf_path": str(candidate / "resume.pdf")},
            [{**repo, "path": str(clone)}], {"path": str(candidate / "job_description.md")},
            [{**build, "build_log_path": str(candidate / build["build_log"]),
              "run_output_path": str(candidate / build["run_output"])}], "ai_only",
        )
        return interview

    def test_bigger_id_explanation_resolves_tie_without_follow_up(self):
        interview = self.start()
        interview.asked(interview.suggest()["question"])
        answer = ("Parcel status comes from the latest event, picked by a correlated subquery. "
                  "It sorts occurred_at descending then event id descending. "
                  "For equal timestamps the bigger id wins, so the later inserted event supplies the status.")
        feedback = interview.record(answer)
        self.assertIsNone(feedback["follow_up"])
        self.assertTrue(interview.suggest()["question"].startswith(("In ", "On ")))
        self.assertEqual(interview.report()["skills"]["understanding"],
                         {"level": 2, "evidence": feedback["evidence"]})
        quote = next(item["quote"] for item in feedback["evidence"] if item["type"] == "answer")
        self.assertIn("the bigger id wins", quote)

    def test_hypothetical_tie_breaker_does_not_resolve_the_question(self):
        answers = (
            "It uses the latest event. It would use the highest id if it had a tie-breaker, but it has none.",
            "It uses the latest event. In a hypothetical implementation, the highest event ID wins the "
            "timestamp tie. In this implementation there is no tie-breaker.",
            "It uses the latest event. The highest event ID wins in a hypothetical implementation.",
            "It uses the latest event. The highest event ID wins. The query has no tie-breaker.",
            "It uses the latest event. If there were a tie-breaker, the highest event ID wins. "
            "This implementation has none.",
            "It uses the latest event. The highest ID wins if we imagine a tie-breaker. "
            "In fact, the code applies no tie-breaker.",
            "It uses the latest event. In an implementation with a tie-breaker, the highest ID wins. "
            "In this implementation, tie-breaking is absent.",
        )
        for answer in answers:
            with self.subTest(answer=answer):
                interview = self.start()
                interview.asked(interview.suggest()["question"])
                feedback = interview.record(answer)
                self.assertIsNotNone(feedback["follow_up"])
                self.assertEqual(interview.notes()["verified"], [])
                self.assertIsNone(interview.report()["skills"]["understanding"]["level"])

    def test_query_parameter_does_not_resolve_to_same_named_module_constant(self):
        def shadow_query(repo):
            path = repo / "parceltrack/store.py"
            text = path.read_text(encoding="utf-8")
            text = text.replace("def list_parcels(conn, ", "def list_parcels(conn, WITH_STATUS, ")
            path.write_text(text, encoding="utf-8")

        interview = self.start(shadow_query)
        self.assertIsNone(interview.probe)
        self.assertRegex(interview.suggest()["question"], r"^(?:In |Walk me through |What happens inside )")

    def test_carriage_return_only_source_does_not_produce_invalid_code_lines(self):
        def change_line_endings(repo):
            path = repo / "parceltrack/store.py"
            path.write_bytes(path.read_bytes().replace(b"\n", b"\r"))

        interview = self.start(change_line_endings)
        self.assertIsNone(interview.probe)
        for source in interview.sources.values():
            citation = source.evidence()
            if citation["type"] == "code":
                self.assertNotEqual(citation["path"], "parceltrack/store.py")
        self.assertRegex(interview.suggest()["question"], r"^(?:In |Walk me through |What happens inside )")
