from pathlib import Path
import subprocess
import tempfile
import unittest

from ai_interviewer import interviewer


class SliceTests(unittest.TestCase):
    def setUp(self):
        self.session = interviewer.Interviewer()
        self.session.started = True
        self.session.projects = [{"name": "Example", "repo": "example"}]
        self.session.requirements = {"Testing": "must"}
        self.source = interviewer.Source("duplicate", "example", 29, 40)
        self.session.sources = {"duplicate": self.source}
        self.answer = "It clears paidPaise. The next call sees zero and returns false before any credit."

    def test_zero_turns_and_notes_are_read_only(self):
        self.assertEqual(self.session.notes(), self.session.notes())
        report = self.session.report()
        self.assertEqual(report["verdict"], "Inconclusive")
        self.assertIsNone(report["skills"]["understanding"]["level"])

    def test_blank_answer_consumes_one_turn_and_cannot_be_recorded_twice(self):
        self.session.asked(interviewer.DUPLICATE_QUESTION)
        feedback = self.session.record("")
        self.assertEqual(feedback["evidence"], [])
        self.assertEqual(len(self.session.turns), 1)
        with self.assertRaises(ValueError):
            self.session.record(self.answer)

    def test_stale_and_out_of_scope_worker_proposals_are_rejected(self):
        for turn, source, span in (
            (2, self.source, (0, len(self.answer))),
            (1, interviewer.Source("duplicate", "another-repo", 29, 40), (0, len(self.answer))),
            (1, self.source, (0, len(self.answer) + 1)),
        ):
            with self.subTest(turn=turn, source=source, span=span):
                self.session.worker.propose = lambda request: interviewer.Proposal(
                    turn, request.criterion, "supported", source, span
                )
                self.session.asked(interviewer.DUPLICATE_QUESTION)
                feedback = self.session.record(self.answer)
                # The reply cites what was asked about and said, never the rejected proposal.
                self.assertEqual(feedback["evidence"], [
                    self.source.evidence(), {"type": "answer", "turn": 1, "quote": self.answer[:200].rstrip()}])
                notes = self.session.notes()
                self.assertEqual((notes["verified"], notes["contradicted"]), ([], []))
                self.assertIsNone(self.session.report()["skills"]["understanding"]["level"])
                self.session.turns.clear()

    def test_actual_question_blocks_out_of_scope_credit(self):
        self.session.asked("How are orders removed from the queue?")
        self.session.record(self.answer)
        self.assertIsNone(self.session.report()["skills"]["understanding"]["level"])

    def test_ten_actual_turn_limit(self):
        for _ in range(10):
            self.session.asked("How are orders removed from the queue?")
            self.session.record("")
        with self.assertRaises(ValueError):
            self.session.asked(interviewer.DUPLICATE_QUESTION)

    def test_citations_are_derived_from_committed_code(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            subprocess.run(["git", "init", "-q", "-b", "main", raw], check=True)
            file = root / interviewer.REFUND_PATH
            file.parent.mkdir(parents=True)
            file.write_text("""public boolean refund(Order order) {
    if (order.getStatus() != OrderStatus.CANCELLED) { return false; }
    if (order.getPaidPaise() == 0) { return false; }
    wallet.topUp(order.getStudentId(), order.getPaidPaise());
    order.setPaidPaise(0);
    return true;
}
""", encoding="utf-8")
            subprocess.run(["git", "-C", raw, "add", "."], check=True)
            subprocess.run(["git", "-C", raw, "-c", "user.name=Fixture", "-c",
                            "user.email=fixture@example.invalid", "commit", "-qm", "fixture"], check=True)
            file.write_text("working tree only\n", encoding="utf-8")
            facts = interviewer.refund_sources({"path": raw, "name": "example"})
            self.assertEqual((facts["duplicate"].first, facts["duplicate"].last), (1, 7))
            # The model check sees the committed lines, never the working tree.
            self.assertIn("order.setPaidPaise(0);", facts["duplicate"].text)
            self.assertNotIn("working tree only", facts["duplicate"].text)
            self.assertEqual(facts["duplicate"], interviewer.Source("duplicate", "example", 1, 7))

    def test_job_requirements_keep_wrapped_text_and_priority(self):
        self.assertEqual(interviewer.requirements(
            "## Requirements\nMust have:\n- Java and\n  exceptions.\nNice to have:\n- SQL.\n"
        ), {"Java and exceptions.": "must", "SQL.": "nice"})

    def test_plain_benefits_heading_ends_the_requirement_section(self):
        self.assertEqual(interviewer.requirements(
            "Must-have\n- Java\nBenefits\n- Free meals\n"
        ), {"Java": "must"})

    def test_rank_uses_a_fresh_instance_and_is_permutation_invariant(self):
        with tempfile.TemporaryDirectory() as raw:
            jd = Path(raw) / "job.md"
            jd.write_text("## Requirements\n- Testing\n", encoding="utf-8")
            reports = [
                {"candidate": "b", "report": {"verdict": "Not Author", "job_fit": []}},
                {"candidate": "a", "report": {"verdict": "Inconclusive", "job_fit": []}}
            ]
            first = interviewer.Interviewer().rank({"path": str(jd)}, reports)
            second = interviewer.Interviewer().rank({"path": str(jd)}, list(reversed(reports)))
            self.assertEqual(first, second)
            self.assertEqual([item["candidate"] for item in first["ranking"]], ["a", "b"])


if __name__ == "__main__":
    unittest.main()
