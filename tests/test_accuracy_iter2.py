"""Probability-based ClaimWorker and split isolation."""
from dataclasses import replace
from fractions import Fraction
from pathlib import Path
import unittest
from unittest.mock import patch

from ai_interviewer.llm import claim
from ai_interviewer.llm.backend import FakeBackend
from ai_interviewer.llm.worker_process import WorkerProcess
from tests.test_claim_worker import Scripted, worker
from ai_interviewer.interviewer import Request
from ai_interviewer.repository import SourceFile
from ai_interviewer.retrieval import SourceExcerpt


class ProbabilityJudgeTests(unittest.TestCase):
    def setUp(self):
        code = "def refund(order):\n    refund_pending(order)"
        source = SourceExcerpt(SourceFile("repo", "a" * 40, "refund.py", code), 1, 2, code)
        self.request = Request(1, "status", "When is refund called?", "Refund the order.", source)

    def test_thresholds_margin_and_veto(self):
        verdict = claim.sentence_verdict
        self.assertEqual("yes", verdict(.7, .2, .7, .6, .49))
        self.assertEqual("cannot_tell", verdict(.7, .2, .7, .6, .51))
        self.assertEqual("no", verdict(.3, .6, .3, .6, 0))
        self.assertEqual("cannot_tell", verdict(.3, .5, .3, .6, 0))
        self.assertEqual("cannot_tell", verdict(None, None, .3, .6, 0))

    def test_aggregation_counts_abstentions_and_respects_no(self):
        votes = [(4, "yes"), (1, "cannot_tell"), (1, "cannot_tell")]
        for mode, relation in (("any_yes", "supported"), ("majority_yes", "unresolved"),
                               ("weighted_majority", "supported")):
            self.assertEqual(relation, claim.aggregate_verdicts(votes, mode))
            self.assertEqual("contradicted", claim.aggregate_verdicts(votes + [(1, "no")], mode))

    def test_fallback_only_when_probabilities_are_unavailable(self):
        class Backend(Scripted):
            def choice_probs(self, *args, **kwargs):
                if self.probabilities is None:
                    raise NotImplementedError
                return self.probabilities

        backend = Backend({"Refund": "yes"})
        backend.probabilities = {"yes": .1, "no": .1, "cannot": .7}
        judge = worker(backend)
        self.assertEqual("unresolved", judge.propose(self.request).relation)
        self.assertEqual([], backend.prompts)
        backend.probabilities = None
        self.assertEqual("supported", judge.propose(self.request).relation)
        self.assertEqual(1, len(backend.prompts))

    def test_fake_backend_matches_pipe_and_restarts_deterministically(self):
        class RecordingFake(FakeBackend):
            def choice_probs(self, prompt, prefix, choices, *, deadline_s):
                self.input = (prompt, prefix, choices)
                return super().choice_probs(prompt, prefix, choices, deadline_s=deadline_s)

        backend = RecordingFake()
        with patch.dict(claim.CLAIM_CONFIG, variant="focus_strict", few_shot=False,
                        t_yes=.7, t_no=.3, margin=0, k=1):
            local = worker(backend).propose(self.request)
            self.assertEqual("contradicted", local.relation)
            prompt, prefix, choices = backend.input
            self.assertEqual(claim.VERDICT_CHOICES, choices)
            self.assertLessEqual(len(prompt + prefix), claim.CLAIM_PROMPT_TOKENS)
            for _ in range(2):
                with WorkerProcess() as pipe:
                    with patch.object(pipe, "choice_probs", wraps=pipe.choice_probs) as called:
                        judge = worker(pipe)
                        self.assertEqual(local, judge.propose(self.request))
                        self.assertEqual(local, judge.propose(self.request))
                    self.assertEqual(2, called.call_count)
            self.assertEqual("unresolved", worker(backend).propose(
                replace(self.request, answer="There is nothing relevant here.")
            ).relation)

    def test_tuner_rejects_test_paths_before_opening(self):
        from tests.acc.tune2 import practice_probe
        for split in ("cosqa-test", "sweqa-heldout"):
            path = Path("runs/acc2/kaggle/result/probe") / split / "model.jsonl"
            with self.subTest(split=split), self.assertRaises(AssertionError):
                practice_probe(path, "cosqa")

    def test_joint_objective_and_independent_credit_caps(self):
        from tests.acc.tune2 import gap, tradeoff

        # This candidate has a higher gap but exceeds the CoSQA cap.
        high = {"sets": {"sweqa": dict(accepted=4, right=4, credited=0, wrong=10),
                         "cosqa": dict(accepted=9, right=10, credited=3, wrong=10)}}
        feasible = {"sets": {"sweqa": dict(accepted=3, right=4, credited=2, wrong=10),
                             "cosqa": dict(accepted=6, right=10, credited=1, wrong=10)}}
        for row in (high, feasible):
            row["config"] = dict(claim.CLAIM_CONFIG)
        self.assertEqual(Fraction(21, 40), gap(feasible))
        curve = dict(tradeoff([high, feasible]))
        self.assertEqual(feasible, curve[Fraction(1, 5)])
        self.assertEqual(high, curve[Fraction(3, 10)])

    def test_final_metrics_and_freeze_guard(self):
        from tests.acc.final_eval import cosqa_row, frozen_config, swe_row

        with patch.dict(claim.CLAIM_CONFIG, frozen=False):
            with self.assertRaisesRegex(ValueError, "placeholder"):
                frozen_config()
        with patch.dict(claim.CLAIM_CONFIG, frozen=True, k=5):
            with self.assertRaisesRegex(ValueError, "runtime cap"):
                frozen_config()
        relations = {"a": "supported", "b": "unresolved", "c": "contradicted", "d": "supported"}
        self.assertIn("| 1/2 (50%", swe_row("Toy", relations, ["a", "b"], ["a"], ["c", "d"]))
        self.assertIn("| 2/4 (50%", cosqa_row("Toy", relations, ["a", "b"], ["c", "d"]))
