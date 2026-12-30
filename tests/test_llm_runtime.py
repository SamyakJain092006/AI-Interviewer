"""Check the pinned runtime call boundary without loading CUDA or transformers."""

from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from ai_interviewer.llm.backend import LlamaCppBackend
from ai_interviewer.llm.config import CHECKED_ENV, MODELS, RUNTIME, already_checked, file_state, model_folder
from ai_interviewer.llm.prompts import PromptRenderer
from ai_interviewer.llm.schemas import bounded_grammar, grammar_parts, output_schema, parse_output


class RuntimeTests(unittest.TestCase):
    def test_a_model_checked_in_this_session_is_not_hashed_again(self):
        with tempfile.TemporaryDirectory() as folder:
            path, digest = Path(folder) / "model.gguf", hashlib.sha256(b"weights").hexdigest()
            path.write_bytes(b"weights")
            with patch.dict("os.environ", {CHECKED_ENV: file_state(path, digest)}):
                self.assertTrue(already_checked(path, digest))
                self.assertFalse(already_checked(path, "0" * 64))   # another expected content
                path.write_bytes(b"other weights")
                self.assertFalse(already_checked(path, digest))     # the file has changed
            self.assertFalse(already_checked(path, digest))         # nothing was passed on

    def test_raw_completion_uses_fresh_state_and_records_native_timings(self):
        events = []
        grammar_inputs = []

        class Llama:
            _ctx = SimpleNamespace(ctx=object())
            _init_sampler = None

            def __init__(self, **settings):
                self.settings = settings

            def tokenize(self, raw, *, add_bos, special):
                if raw != b"rendered" or add_bos or not special:
                    raise AssertionError("The rendered prompt's own special tokens are required")
                return [42, 43, 44]

            def set_cache(self, cache):
                events.append(("cache", cache))

            def reset(self):
                events.append("reset")

            def create_completion(self, prompt, **settings):
                events.append((prompt, settings["grammar"], settings["temperature"], settings["top_k"]))
                return {
                    "choices": [{"text": '{"relation":"unresolved","quote_start":0,"quote_end":0,'
                                         '"level":null,"assessment":"","follow_up":""}',
                                 "finish_reason": "stop"}],
                    "usage": {"prompt_tokens": 3, "completion_tokens": 28},
                }

            def close(self):
                events.append("close")

        def converter(text):
            # Mirrors the pinned converter's output for constants: one literal per property.
            grammar_inputs.append(text)
            properties = json.loads(text)["properties"]
            return "".join(f'{name} ::= "\\"{rule["const"]}\\""\n'
                           for name, rule in properties.items() if "const" in rule) + "space ::= \" \"?\n"

        fake_api = SimpleNamespace(
            Llama=Llama, llama_supports_gpu_offload=lambda: True,
            LlamaGrammar=SimpleNamespace(
                from_string=lambda text, **__: grammar_strings.append(text) or "schema grammar"),
            llama_perf_context_reset=lambda _: events.append("perf reset"),
            llama_perf_context=lambda _: SimpleNamespace(t_p_eval_ms=2, t_eval_ms=4, n_p_eval=3, n_eval=28),
        )
        fake_grammar_module = SimpleNamespace(json_schema_to_gbnf=converter)
        grammar_strings = []
        with ExitStack() as stack:
            folder = Path(stack.enter_context(tempfile.TemporaryDirectory()))
            stack.enter_context(patch.dict(sys.modules, {"llama_cpp": fake_api,
                                                         "llama_cpp.llama_grammar": fake_grammar_module}))
            for name, replacement in (
                ("visible_t4", lambda: "Tesla T4"), ("version", lambda _: "0.3.37"),
                ("verify_file", lambda *_, **__: None), ("install_offline_guard", lambda: None),
            ):
                stack.enter_context(patch(f"ai_interviewer.llm.backend.{name}", replacement))
            backend = LlamaCppBackend("M-B", folder)
            self.assertEqual(backend.load().device, "Tesla T4")
            results = [backend.complete("rendered", schema=output_schema("F"), max_tokens=50,
                                        deadline_s=1) for _ in range(2)]
            backend.close()

        expected = [("cache", None), "reset", "perf reset", ([42, 43, 44], "schema grammar", 0, 1)]
        self.assertEqual(events, expected * 2 + ["close"])
        self.assertEqual(results[0].output_sha256, results[1].output_sha256)
        self.assertIsNone(results[0].error)
        self.assertEqual(results[0].prompt_eval_seconds, 0.002)
        self.assertEqual(results[0].generation_eval_seconds, 0.004)
        self.assertEqual(results[0].completion_tokens, 28)
        self.assertFalse(results[0].settings["enable_thinking"])
        # The pinned converter writes maxLength as one nested group per character, past
        # llama.cpp's 256-level limit (Kaggle T4 smoke, 2026-12-21). The converter never sees
        # a length bound; the grammar enforces it with a native flat repetition instead.
        self.assertEqual(len(grammar_inputs), 2)
        self.assertNotIn("maxLength", grammar_inputs[0])
        self.assertEqual(grammar_strings[0], grammar_strings[1])
        self.assertIn('assessment ::= "\\"" m1-bounded-char{0,300} "\\"" space', grammar_strings[0])
        self.assertIn('follow_up ::= "\\"" m1-bounded-char{0,200} "\\"" space', grammar_strings[0])
        # JSON forbids raw U+0000–U+001F inside strings. Jamba2-3B emitted one under the
        # converter's `[^"\\]` rule (WA-2 Stage S, 2026-12-21), so the grammar excludes them.
        self.assertTrue(grammar_strings[0].endswith(
            'm1-bounded-char ::= [^"\\\\\\x00-\\x1F] | "\\\\" (["\\\\/bfnrt] | "u" [0-9a-fA-F] '
            '[0-9a-fA-F] [0-9a-fA-F] [0-9a-fA-F])\n'))
        self.assertNotIn("__m1_bounded_", grammar_strings[0])

    def test_style_f_length_bounds_reach_the_grammar_and_strict_parsing(self):
        schema = output_schema("F")
        self.assertEqual(schema["properties"]["assessment"]["maxLength"], 300)
        self.assertEqual(schema["properties"]["follow_up"]["maxLength"], 200)
        base = {"relation": "unresolved", "quote_start": 0, "quote_end": 0, "level": None}
        parse_output(json.dumps({**base, "assessment": "a" * 300, "follow_up": "b" * 200}), schema)
        for field, size in (("assessment", 301), ("follow_up", 201)):
            value = {**base, "assessment": "", "follow_up": "", field: "x" * size}
            with self.assertRaises(ValueError):
                parse_output(json.dumps(value), schema)
        converter_schema, bounds = grammar_parts(schema)
        self.assertEqual(bounds, (("__m1_bounded_0__", 0, 300), ("__m1_bounded_1__", 0, 200)))
        self.assertNotIn("maxLength", json.dumps(converter_schema))
        self.assertEqual(converter_schema["required"], schema["required"])
        self.assertEqual(list(converter_schema["properties"]), list(schema["properties"]))
        self.assertEqual(schema["properties"]["assessment"]["maxLength"], 300)  # not mutated
        # Style C has no bounded strings, so its converter input and grammar stay as before.
        style_c = output_schema("C", ("none", "why"))
        self.assertEqual(grammar_parts(style_c), (style_c, ()))
        self.assertEqual(bounded_grammar("root ::= x\n", ()), "root ::= x\n")
        with self.assertRaises(ValueError):  # a missing or duplicated marker is never guessed
            bounded_grammar("root ::= x\n", bounds)

    def test_pinned_template_is_applied_with_thinking_disabled_and_local_only(self):
        calls = []

        class Tokenizer:
            def apply_chat_template(self, messages, **options):
                calls.append(options)
                return "\n".join(message["content"] for message in messages)

            def encode(self, text, **_):
                return text.split()

        def load_tokenizer(path, **options):
            calls.append((path, options))
            return Tokenizer()

        fake = SimpleNamespace(AutoTokenizer=SimpleNamespace(from_pretrained=load_tokenizer))
        with ExitStack() as stack:
            root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
            stack.enter_context(patch.dict(sys.modules, {"transformers": fake}))
            stack.enter_context(patch("ai_interviewer.llm.prompts.version", lambda _: "5.20.2"))
            stack.enter_context(patch("ai_interviewer.llm.prompts.install_offline_guard", lambda: None))
            folder = model_folder(root, "M-B") / "tokenizer"
            folder.mkdir(parents=True)
            hashes = {}
            for name in MODELS["M-B"]["tokenizer_files"]:
                data = b"pinned chat template" if name == "chat_template.jinja" else b"{}"
                (folder / name).write_bytes(data)
                hashes[name] = hashlib.sha256(data).hexdigest()
            renderer = PromptRenderer.from_artifacts(root, "M-B", tokenizer_hashes=hashes)
            renderer.render("Why?", ["source"], "because", style="F")
            (folder / "chat_template.jinja").write_text("modified")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                PromptRenderer.from_artifacts(root, "M-B", tokenizer_hashes=hashes)

        self.assertEqual(calls[0], (folder, {"local_files_only": True, "trust_remote_code": False,
                                             "use_fast": True}))
        for options in calls[1:]:
            # Templates that print today's date must see the registry's pinned date instead.
            pinned_clock = options.pop("strftime_now")
            self.assertEqual(pinned_clock("%Y-%m-%d"), RUNTIME["template_date"])
            self.assertEqual(options, {"chat_template": "pinned chat template",
                                       "add_generation_prompt": True, "tokenize": False,
                                       "enable_thinking": False})


if __name__ == "__main__":
    unittest.main()
