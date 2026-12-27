"""M1b settings variants: config entries that change one setting of a registered model."""

import json
import unittest
from unittest.mock import patch

from ai_interviewer.llm import config
from ai_interviewer.llm.backend import inference_settings, load_settings
from ai_interviewer.llm.prompts import _EXAMPLES, PromptRenderer
from ai_interviewer.llm.schemas import output_schema, parse_output


def renderer(**options):
    seen = []

    def chat(system, user):
        seen.append((system, user))
        return "<s>" + system + "<u>" + user

    return PromptRenderer(chat, lambda text: len(text.split()), **options), seen


class VariantTests(unittest.TestCase):
    def test_every_variant_changes_one_setting_of_a_registered_model(self):
        for name, variant in config.VARIANTS.items():
            with self.subTest(name):
                base = config.base_model(name)
                self.assertIn(base, config.MODELS)
                self.assertEqual(config.variant_settings(name)["styles"], ("C",))
                changed = {key for key in variant if key not in {"model", "styles", "note"}}
                self.assertLessEqual(len(changed), 1)
        self.assertEqual(config.variant_settings("granite4.2-3b"),
                         {"load": {}, "prompt": "current", "few_shot": 0, "styles": ("F", "C")})

    def test_variants_share_the_base_model_artifacts(self):
        from pathlib import Path

        self.assertEqual(config.model_folder(Path("/a"), "granite4.2-3b--fa"),
                         Path("/a/models/granite4.2-3b"))
        with self.assertRaises(ValueError):
            config.base_model("granite4.2-3b--unknown")

    def test_load_overrides_reach_llama_cpp_and_the_recorded_settings(self):
        self.assertEqual(load_settings("granite4.2-3b"), config.RUNTIME["load"])
        kv = load_settings("mellum2.1-12b-a2.5b--kv8")
        self.assertEqual((kv["flash_attn"], kv["type_k"], kv["type_v"]), (True, 8, 8))
        self.assertTrue(load_settings("granite4.2-3b--fa")["flash_attn"])
        settings = inference_settings("granite4.2-3b--strict", True)
        self.assertEqual((settings["base_model"], settings["prompt"]), ("granite4.2-3b", "strict"))
        bad = {"x": {"model": "granite4.2-3b", "load": {"type_v": "q8_0"}}}
        with patch.dict(config.VARIANTS, bad):
            with self.assertRaisesRegex(ValueError, "flash attention"):
                load_settings("x")

    def test_after_data_moves_instructions_and_strict_adds_rules(self):
        current, seen_current = renderer()
        current.render("Why?", ["code"], "because", style="C", follow_up_ids=("none", "edge_case"))
        after, seen_after = renderer(prompt="after_data")
        after.render("Why?", ["code"], "because", style="C", follow_up_ids=("none", "edge_case"))
        strict, seen_strict = renderer(prompt="strict")
        strict.render("Why?", ["code"], "because", style="C", follow_up_ids=("none", "edge_case"))
        system, user = seen_current[-1]
        self.assertTrue(user.startswith("<candidate-data>") and user.endswith("</candidate-data>"))
        a_system, a_user = seen_after[-1]
        self.assertNotIn("Output schema", a_system)
        self.assertTrue(a_user.startswith("<candidate-data>") and a_user.endswith(system))
        s_system, s_user = seen_strict[-1]
        self.assertEqual(s_user, user)
        self.assertTrue(s_system.startswith(system.split(" Output schema")[0] + " Rules:"))

    def test_worked_examples_are_valid_outputs_with_exact_quotes(self):
        for style, ids in (("C", ("none", "walk_through", "show_evidence", "edge_case")), ("F", ())):
            schema = output_schema(style, ids)
            for data, output, (style_c, style_f) in _EXAMPLES:
                value = {**output, **(style_c if style == "C" else style_f)}
                parse_output(json.dumps(value), schema)
                answer = data["answer"]
                if value["relation"] != "unresolved":
                    span = answer[value["quote_start"]:value["quote_end"]]
                    self.assertTrue(span.strip())
        few, seen = renderer(few_shot=2)
        few.render("Why?", ["code"], "because", style="C", follow_up_ids=("none", "edge_case"))
        self.assertIn("Worked examples, with invented data", seen[-1][0])
        self.assertIn('"quote_start":26,"quote_end":63', seen[-1][0])


if __name__ == "__main__":
    unittest.main()
