"""Black-box regression checks for evidence across interview turns."""

import json
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
KIT = ROOT / "vendor" / "starter-kit"
ADAPTER = ROOT / "ai_interviewer" / "interviewer.py"
QUESTION = "What prevents a second sequential refund on the same cancelled order?"
SUPPORTED = (
    "It sets paidPaise to zero after crediting the wallet. "
    "The second call sees zero and returns false before another wallet credit."
)
UNRELATED = "The menu screen lets students browse available dishes by category."
CONTRADICTED = (
    "I take that back. Each call credits the wallet again. "
    "The paid amount is never cleared."
)
REFUND_PATH = "src/campuseats/payment/PaymentService.java"
CONNECTIONS = {
    "class": ["--class", f"{ADAPTER}:Interviewer"],
    "jsonl": ["--cmd", shlex.join([sys.executable, str(ADAPTER)])],
}


class IndependentF3Tests(unittest.TestCase):
    def run_interview(self, connection, *answers):
        with tempfile.TemporaryDirectory(prefix="independent-f3-") as temporary:
            work = Path(temporary)
            script = work / "interview.json"
            output = work / "output"
            script.write_text(
                json.dumps(
                    {
                        "notes_after_each_turn": True,
                        "turns": [
                            {"question": QUESTION, "answer": answer} for answer in answers
                        ],
                    }
                ),
                encoding="utf-8",
            )
            run = subprocess.run(
                [
                    sys.executable, "-m", "harness", "run",
                    *CONNECTIONS[connection],
                    "--mode", "copilot",
                    "--candidate", "candidates/candidate_02",
                    "--script", str(script),
                    "--out", str(output),
                ],
                cwd=KIT,
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            transcript = json.loads((output / "transcript.json").read_text(encoding="utf-8"))
            notes = [call["result"] for call in transcript["calls"] if call["method"] == "notes"]
            self.assertEqual(len(notes), len(answers))
            report = json.loads((output / "report.json").read_text(encoding="utf-8"))
            return notes, report

    def check_refund_evidence(self, evidence, turn, answer, required_clauses):
        answer_quotes = [
            item["quote"] for item in evidence
            if item["type"] == "answer" and item["turn"] == turn
        ]
        self.assertTrue(answer_quotes, evidence)
        for quote in answer_quotes:
            self.assertIn(quote, answer)
        for clause in required_clauses:
            self.assertTrue(any(clause in quote for quote in answer_quotes), evidence)

        source_lines = {
            line
            for item in evidence
            if item["type"] == "code"
            and item["repo"] == "campus-eats"
            and item["path"] == REFUND_PATH
            for line in range(item["start_line"], item["end_line"] + 1)
        }
        self.assertTrue({33, 34, 36, 38} <= source_lines, evidence)
        self.assertTrue(source_lines <= set(range(28, 41)), evidence)

    def check_preserved(self, second_answer):
        for connection in CONNECTIONS:
            with self.subTest(connection=connection):
                control_notes, control_report = self.run_interview(connection, SUPPORTED)
                notes, report = self.run_interview(connection, SUPPORTED, second_answer)
                control_skill = control_report["skills"]["understanding"]
                skill = report["skills"]["understanding"]
                self.assertEqual(control_skill["level"], 2)
                self.check_refund_evidence(
                    control_skill["evidence"], 1, SUPPORTED,
                    ("sets paidPaise to zero", "sees zero and returns false"),
                )
                self.assertEqual(notes[0]["verified"], control_notes[0]["verified"])

                self.assertEqual(skill["level"], control_skill["level"])
                for citation in control_skill["evidence"]:
                    self.assertIn(citation, skill["evidence"])
                self.assertEqual(notes[1]["contradicted"], [])
                self.assertTrue(notes[0]["verified"])
                for verified in notes[0]["verified"]:
                    self.assertIn(verified, notes[1]["verified"])

    def test_blank_follow_up_preserves_demonstrated_level_and_exact_citations(self):
        self.check_preserved("")

    def test_unrelated_follow_up_preserves_demonstrated_level_and_exact_citations(self):
        self.check_preserved(UNRELATED)

    def test_later_contradiction_is_visible_and_cited(self):
        for connection in CONNECTIONS:
            with self.subTest(connection=connection):
                notes, report = self.run_interview(connection, SUPPORTED, CONTRADICTED)
                self.assertTrue(notes[0]["verified"])
                self.assertEqual(notes[0]["contradicted"], [])
                self.assertTrue(notes[1]["contradicted"])
                conflict = [item for note in notes[1]["contradicted"] for item in note["evidence"]]
                self.check_refund_evidence(
                    conflict, 2, CONTRADICTED,
                    ("credits the wallet again", "paid amount is never cleared"),
                )
                summary = report["summary"].lower()
                self.assertIn("turn 1", summary)
                self.assertIn("turn 2", summary)
                self.assertRegex(summary, r"\b(?:conflict|contradict)\w*\b")
