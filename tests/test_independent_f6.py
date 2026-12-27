"""Black-box ranking checks based on the protocol's report and rank contracts."""

from copy import deepcopy
from itertools import permutations
from pathlib import Path
import tempfile
import unittest

from ai_interviewer.interviewer import Interviewer


REQUIREMENT = "Automated testing"


def report_for(candidate, verdict, level):
    ownership_quotes = {
        "Author": "I wrote the retry wrapper and its regression tests.",
        "Not Author": "My colleague wrote both. I only ran the final demonstration.",
    }
    testing_quotes = {
        2: "The test injects a timeout and checks that the retry succeeds.",
        3: "A fake clock lets the retry test verify backoff without waiting for real time.",
        4: "For concurrent retries, I would drive the fake clock deterministically and assert that duplicate writes are suppressed.",
    }
    ownership = []
    if verdict in ownership_quotes:
        ownership = [{"type": "answer", "turn": 1, "quote": ownership_quotes[verdict]}]
    testing = [{"type": "answer", "turn": 2, "quote": testing_quotes[level]}]
    return {
        "candidate": candidate,
        "report": {
            "verdict": verdict,
            "evidence": ownership,
            "summary": "Project understanding and design reasoning were not separately assessed.",
            "projects": [{
                "name": "Retry wrapper",
                "repo": None,
                "verdict": verdict,
                "evidence": ownership,
            }],
            "skills": {
                "ownership": {
                    "level": 2 if verdict == "Author" else None,
                    "evidence": ownership if verdict == "Author" else [],
                },
                "understanding": {"level": None, "evidence": []},
                "design_reasoning": {"level": None, "evidence": []},
            },
            "job_fit": [{
                "requirement": REQUIREMENT,
                "level": level,
                "evidence": testing,
            }],
            "heuristics": [],
        },
    }


class IndependentRankingTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        jd = Path(directory.name) / "job.md"
        jd.write_text(
            "# Site reliability engineer\n\n## Requirements\n\n"
            "Must have:\n\n"
            f"- {REQUIREMENT}\n",
            encoding="utf-8",
        )
        self.job = {"path": str(jd)}

    def rank(self, reports):
        return Interviewer().rank(deepcopy(self.job), deepcopy(list(reports)))["ranking"]

    def assert_order(self, ranking, expected):
        self.assertEqual([item["candidate"] for item in ranking], expected)

    def depth_pair(self):
        return [
            report_for("candidate_01", "Author", 2),
            report_for("candidate_02", "Author", 4),
        ]

    def uncertainty_group(self):
        return [
            report_for("candidate_01", "Not Author", 4),
            report_for("candidate_02", "Inconclusive", 4),
            report_for("candidate_03", "Author", 3),
        ]

    def test_evidenced_must_have_depth_breaks_equal_coverage(self):
        self.assert_order(self.rank(self.depth_pair()), ["candidate_02", "candidate_01"])

    def test_reasons_identify_the_evidenced_levels_that_break_equal_coverage(self):
        reasons = {item["candidate"]: item["reason"] for item in self.rank(self.depth_pair())}
        for candidate, level in (("candidate_01", 2), ("candidate_02", 4)):
            with self.subTest(candidate=candidate):
                reason = reasons[candidate].lower()
                self.assertRegex(reason, r"must[ -]have|testing|job[ -]fit")
                self.assertRegex(
                    reason,
                    rf"\b(?:level(?:s)?\D*{level}|{level}\s*/\s*4|{level}\s+of\s+4)\b",
                )
                self.assertTrue(reason.strip())
                self.assertEqual(len(reason.splitlines()), 1)

    def test_ownership_uncertainty_changes_placement_and_reason(self):
        reports = self.uncertainty_group()
        expected = ["candidate_03", "candidate_02", "candidate_01"]
        ranking = self.rank(reports)
        self.assert_order(ranking, expected)
        confirmed = report_for("candidate_02", "Author", 4)
        self.assert_order(
            self.rank([reports[0], confirmed, reports[2]]),
            ["candidate_02", "candidate_03", "candidate_01"],
        )

        uncertain = ranking[1]["reason"].lower()
        refuted = ranking[2]["reason"].lower()
        self.assertRegex(uncertain, r"inconclusive|uncertain|unverified|unresolved")
        self.assertNotEqual(uncertain, refuted)
        self.assertRegex(uncertain, r"authorship|ownership")
        self.assertRegex(uncertain, r"\b(?:placement|score|rank|position|ahead|behind|below|above)\b")
        self.assertRegex(refuted, r"not author|refuted|contradicted")

    def test_full_rank_reply_is_invariant_under_input_permutations(self):
        reports = self.uncertainty_group()
        reports.append(report_for("candidate_04", "Inconclusive", 4))
        original = self.rank(reports)
        self.assert_order(original, ["candidate_03", "candidate_02", "candidate_04", "candidate_01"])
        for item in original:
            self.assertTrue(item["reason"].strip())
            self.assertEqual(len(item["reason"].splitlines()), 1)
        for order in permutations(reports):
            with self.subTest(order=[item["candidate"] for item in order]):
                self.assertEqual(self.rank(order), original)


if __name__ == "__main__":
    unittest.main()
