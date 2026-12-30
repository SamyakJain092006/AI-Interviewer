"""The faster greedy choice has to give the token that testing the whole vocabulary gives."""

import ctypes
from types import SimpleNamespace
import unittest

try:
    import numpy as np
except ImportError:
    np = None

from ai_interviewer.llm.greedy import GreedyGrammarSampler, install


class _Row(ctypes.Structure):
    _fields_ = [("id", ctypes.c_int32), ("logit", ctypes.c_float), ("p", ctypes.c_float)]


class _Rows(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(_Row)), ("size", ctypes.c_size_t), ("selected", ctypes.c_int64), ("sorted", ctypes.c_bool)]


class _Api:
    """A grammar that allows a token only when it is on the list for this step."""

    llama_token_data_array, llama_token_data_p = _Rows, ctypes.POINTER(_Row)

    def __init__(self, allowed):
        self.allowed, self.accepted, self.tested, self.freed = allowed, [], 0, 0

    def llama_sampler_init_grammar(self, vocab, text, root):
        return 7

    def llama_sampler_apply(self, sampler, pointer):
        rows = pointer._obj
        self.tested += rows.size
        for row in range(rows.size):
            if rows.data[row].id not in self.allowed[len(self.accepted)]:
                rows.data[row].logit = float("-inf")

    def llama_sampler_accept(self, sampler, token):
        self.accepted.append(token)

    def llama_sampler_free(self, sampler):
        self.freed += 1


GRAMMAR = SimpleNamespace(_grammar="root ::= x", _root="root")


@unittest.skipIf(np is None, "numpy is part of the model runtime")
class GreedyTests(unittest.TestCase):
    def test_same_token_as_a_test_of_the_whole_vocabulary(self):
        random = np.random.default_rng(5)
        allowed = [set(random.choice(300, size=random.integers(1, 300), replace=False).tolist()) for _ in range(200)]
        api = _Api(allowed)
        sampler = GreedyGrammarSampler(api, None, 300, GRAMMAR)
        for step in range(200):
            logits = np.round(random.normal(size=300), 1).astype(np.float32)   # rounded, so that ties happen
            expected = max(range(300), key=lambda token: (logits[token] if token in allowed[step] else -np.inf, -token))
            self.assertEqual(sampler.choose(logits), expected)
        self.assertEqual(len(api.accepted), 200)

    def test_a_fitting_favourite_costs_one_test(self):
        api = _Api([{3, 4}])
        self.assertEqual(GreedyGrammarSampler(api, None, 1000, GRAMMAR).choose(np.eye(1, 1000, 4, dtype=np.float32)[0]), 4)
        self.assertEqual(api.tested, 1)

    def test_only_plain_greedy_generation_with_a_grammar_is_replaced(self):
        llama = SimpleNamespace(_init_sampler=lambda **settings: "binding", _model=SimpleNamespace(vocab=None), _n_vocab=9)
        install(llama, _Api([set()]))
        plain = {"temp": 0, "repeat_penalty": 1.0, "frequency_penalty": 0.0, "presence_penalty": 0.0, "logits_processor": None, "grammar": GRAMMAR}
        self.assertIsInstance(llama._init_sampler(**plain), GreedyGrammarSampler)
        for change in ({"temp": 0.2}, {"grammar": None}, {"repeat_penalty": 1.1}, {"presence_penalty": 0.5}, {"logits_processor": [1]}):
            self.assertEqual(llama._init_sampler(**{**plain, **change}), "binding")


if __name__ == "__main__":
    unittest.main()
