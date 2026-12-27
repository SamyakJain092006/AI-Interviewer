import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from ai_interviewer.llm.backend import FakeBackend, _choice_token_ids
from ai_interviewer.llm.claim import CLAIM_EXAMPLES, VERDICT_CHOICES, VERDICT_PREFIX, ranked_spans
from ai_interviewer.llm.worker_process import WorkerProcess
from tests.acc.run_probs import ARMS
from tests.acc.tune import best_config, configurations, frontier, load_predictions, relation
from tests.heldout.make_dev import HELDOUT, OUT, SOURCE, TEST2B, build_dev
from tests.heldout.make_heldout import read_jsonl


class AccuracyIterationTests(unittest.TestCase):
    def test_split_excludes_both_sources(self):
        with TemporaryDirectory() as temp:
            path = Path(temp)
            source, heldout, test2b = (path / name for name in ("source", "heldout", "test2b"))
            rows = [{"question": f"What is index {i}?", "correct_answer": "A",
                     "options": dict(zip("ABCD", ("one", "two", "three", "four"))),
                     "repo": "test", "code": f"index = {i}"} for i in range(152)]
            source.write_text("".join(json.dumps(row) + "\n" for row in rows))
            heldout.write_text('{"row_index": 0}\n')
            test2b.write_text('{"row_index": 1}\n')
            cases, meta = build_dev(source, heldout, test2b)
            self.assertEqual(450, len(cases))
            self.assertEqual(set(range(2, 152)), {case["row_index"] for case in cases})
            self.assertEqual(150, sum(case["option_kind"] == "correct" for case in cases))
            self.assertEqual(20261227, meta["seed"])
            self.assertEqual((cases, meta), build_dev(source, heldout, test2b))

    @unittest.skipUnless(all(path.is_file() for path in (SOURCE, HELDOUT, TEST2B, OUT / "cases.jsonl")),
                         "local SWE-QA artifacts are required")
    def test_saved_dev_matches_split_and_examples(self):
        saved = read_jsonl(OUT / "cases.jsonl")
        self.assertEqual(saved, build_dev()[0])
        by_id = {case["id"]: case for case in saved}
        self.assertEqual({"yes", "no", "cannot_tell"}, {example[3] for example in CLAIM_EXAMPLES})
        self.assertEqual(3, len({by_id[example[0]]["row_index"] for example in CLAIM_EXAMPLES}))
        for case_id, code, *_ in CLAIM_EXAMPLES:
            self.assertIn(code, "\n".join(by_id[case_id]["excerpts"]))

    def test_fake_probabilities_round_trip(self):
        fake = FakeBackend()
        expected = fake.choice_probs("test prompt", VERDICT_PREFIX, VERDICT_CHOICES)
        self.assertEqual(set(VERDICT_CHOICES), expected.keys())
        self.assertAlmostEqual(1, sum(expected.values()))
        self.assertNotEqual(expected, fake.choice_probs("other prompt", VERDICT_PREFIX, VERDICT_CHOICES))
        with WorkerProcess() as worker:
            self.assertIsNone(worker.load().error)
            pid = worker.pid
            for _ in range(2):
                self.assertEqual(expected, worker.choice_probs("test prompt", VERDICT_PREFIX, VERDICT_CHOICES))
            self.assertEqual(pid, worker.pid)

    def test_split_and_space_prefixed_choice_tokens(self):
        class Tokenizer:
            def tokenize(self, data, add_bos, special):
                self.assert_flags(add_bos, special)
                anchor = data.startswith(b'"')
                word = data[1:] if anchor else data
                ids = {b"": [], b"yes": [1], b" yes": [2], b"no": [3], b" no": [4],
                       b"cannot": [5, 6], b" cannot": [7, 6]}[word]
                return ([0] if anchor else []) + ids

            def assert_flags(self, add_bos, special):
                if add_bos or special:
                    raise AssertionError("unexpected tokenization flags")

            def detokenize(self, tokens):
                return {1: b"yes", 2: b" yes", 3: b"no", 4: b" no",
                        5: b"can", 7: b" can"}[tokens[0]]

        self.assertEqual({"yes": [1, 2], "no": [3, 4], "cannot": [5, 7]},
                         _choice_token_ids(Tokenizer(), '"', VERDICT_CHOICES))

    def test_rank_and_aggregation(self):
        ranked = ranked_spans("alpha. alpha beta. other. beta.", "alpha beta", 5)
        self.assertEqual([(2, 1), (1, 0), (1, 3)], [(score, index) for score, index, _ in ranked])
        votes = [
            {"sentence_score": 5, "p_yes": .6, "p_no": .1},
            {"sentence_score": 1, "p_yes": .1, "p_no": .2},
            {"sentence_score": 1, "p_yes": .2, "p_no": .2},
        ]
        self.assertEqual("supported", relation(votes, .6, .3, 1, "any_yes"))
        self.assertEqual("unresolved", relation(votes, .6, .3, 3, "majority_yes"))
        self.assertEqual("supported", relation(votes, .6, .3, 3, "weighted_majority"))
        votes[-1]["p_no"] = .3
        self.assertEqual("contradicted", relation(votes, .6, .3, 3, "weighted_majority"))

    def test_tuner_on_toy_file(self):
        labels = dict(zip(("a", "b", "c", "d", "e", "f", "g"), ["correct"] * 2 + ["wrong"] * 5))
        with TemporaryDirectory() as temp:
            path = Path(temp) / "probs.jsonl"
            with path.open("w") as stream:
                for case_id, p_yes in zip(labels, (.8, .7, .7, .6, .1, .1, .1)):
                    calls = [{"variant": variant, "few_shot": few_shot, "rank": 1,
                              "sentence_score": 1, "p_yes": p_yes, "p_no": .1, "p_cannot": .1}
                             for variant, few_shot in ARMS]
                    stream.write(json.dumps({"model": "toy", "id": case_id, "calls": calls}) + "\n")
            model, arms = load_predictions(path, labels)
        results = list(configurations(model, arms, labels))
        best = best_config(results)
        self.assertEqual((2, 1, 2, 5, .7), (best["accepted"], best["credited"],
                                             best["right"], best["wrong"], best["t_yes"]))
        self.assertEqual([(0, 1), (1, 2)], list(frontier(results)))


if __name__ == "__main__":
    unittest.main()
