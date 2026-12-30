"""Greedy choice of the next token under a grammar, without checking the whole vocabulary at every step.

llama-cpp-python 0.3.37 puts the grammar in front of the greedy sampler, so every step tests each token of the vocabulary. llama.cpp's
own tools take the best token first and test only that one (common/sampling.h). At temperature 0 both ways choose the same token: the
best token of all is also the best allowed one if the grammar allows it, and otherwise the whole vocabulary is tested as before.
"""

import ctypes


class GreedyGrammarSampler:
    """Takes the place of the binding's sampler chain. Valid only at temperature 0 and without repetition penalties."""

    def __init__(self, api, vocab, n_vocab: int, grammar):
        import numpy as np

        self._np, self._api, self._n = np, api, n_vocab
        self._row = np.dtype([("id", np.int32), ("logit", np.float32), ("p", np.float32)])
        self._grammar = api.llama_sampler_init_grammar(vocab, grammar._grammar.encode("utf-8"), grammar._root.encode("utf-8"))
        if not self._grammar:
            raise ValueError("the grammar could not be read")

    def _allowed(self, ids, logits):
        """The logits after the grammar: minus infinity where a token does not fit."""
        rows = self._np.zeros(len(ids), self._row)
        rows["id"], rows["logit"] = ids, logits
        data = self._api.llama_token_data_array(data=rows.ctypes.data_as(self._api.llama_token_data_p), size=len(rows), selected=-1, sorted=False)
        self._api.llama_sampler_apply(self._grammar, ctypes.byref(data))
        return rows["logit"]

    def choose(self, logits) -> int:
        """The first token with the highest logit that the grammar allows, as the greedy sampler takes it."""
        best = int(self._np.argmax(logits))
        if self._allowed([best], logits[best])[0] == -self._np.inf:
            best = int(self._np.argmax(self._allowed(self._np.arange(self._n), logits)))
        self._api.llama_sampler_accept(self._grammar, best)
        return best

    def sample(self, context, index: int) -> int:
        """Called by llama_cpp.Llama with its own context."""
        pointer = self._api.llama_get_logits_ith(context.ctx, index)
        if not pointer:
            raise RuntimeError("llama.cpp returned no next-token logits")
        return self.choose(self._np.ctypeslib.as_array(pointer, shape=(self._n,)))

    def close(self):
        if self._grammar:
            self._api.llama_sampler_free(self._grammar)
            self._grammar = None

    __del__ = close


def install(llama, api) -> None:
    """Let greedy text generation with a grammar use the sampler above. Every other call keeps the sampler of the binding."""
    original = llama._init_sampler

    def sampler(**settings):
        plain = (settings.get("temp") == 0 and settings.get("logits_processor") is None and settings.get("repeat_penalty", 1.0) == 1.0
                 and not settings.get("frequency_penalty") and not settings.get("presence_penalty"))
        if settings.get("grammar") is None or not plain:
            return original(**settings)
        return GreedyGrammarSampler(api, llama._model.vocab, llama._n_vocab, settings["grammar"])

    llama._init_sampler = sampler
