"""Fix 5 (skeptic prompt modes) and fix 3 (evaluation-only sentence claim check)."""

import json
import unittest

from ai_interviewer.llm import config
from ai_interviewer.llm.prompts import _SKEPTIC_RULES, PromptRenderer
from ai_interviewer.llm.schemas import parse_output
from tests.test2b.claim_check import CLAIM_SCHEMA, aggregate, render_claim, sentences


def renderer(**options):
    seen = []

    def chat(system, user):
        seen.append((system, user))
        return "<s>" + system + "<u>" + user

    return PromptRenderer(chat, lambda text: len(text.split()), **options), seen


def render(**options):
    r, seen = renderer(**options)
    r.render("Why?", ["code"], "because", style="C", follow_up_ids=("none", "edge_case"))
    return seen[-1]


class SkepticPromptTests(unittest.TestCase):
    def test_skeptic_variants_are_registered_and_change_only_the_prompt(self):
        for name, prompt in (("granite4.2-3b--skeptic", "skeptic"),
                             ("mellum2.1-12b-a2.5b--skeptic", "skeptic"),
                             ("mellum2.1-12b-a2.5b--after-data-skeptic", "after_data_skeptic")):
            settings = config.variant_settings(name)
            self.assertEqual((settings["prompt"], settings["load"], settings["few_shot"]), (prompt, {}, 0))

    def test_skeptic_adds_rules_and_keeps_layout(self):
        system, user = render()
        s_system, s_user = render(prompt="skeptic")
        self.assertEqual(s_user, user)
        self.assertTrue(s_system.startswith(system.split(" Output schema")[0] + _SKEPTIC_RULES))
        self.assertIn("When unsure, use unresolved.", s_system)

    def test_after_data_skeptic_is_after_data_plus_rules(self):
        a_system, a_user = render(prompt="after_data")
        system, user = render(prompt="after_data_skeptic")
        self.assertEqual(system, a_system)
        self.assertIn(_SKEPTIC_RULES, user)
        self.assertEqual(user.replace(_SKEPTIC_RULES, ""), a_user)

    def test_existing_modes_unchanged_and_unknown_mode_rejected(self):
        self.assertNotIn(_SKEPTIC_RULES, render()[0] + render(prompt="strict")[0])
        with self.assertRaises(ValueError):
            renderer(prompt="sceptic")


class ClaimCheckTests(unittest.TestCase):
    def test_schema_allows_only_the_three_verdicts(self):
        for verdict in ("yes", "no", "cannot_tell"):
            parse_output(json.dumps({"verdict": verdict}), CLAIM_SCHEMA)
        for bad in ({"verdict": "maybe"}, {"verdict": "yes", "x": 1}, {}):
            with self.assertRaises(ValueError):
                parse_output(json.dumps(bad), CLAIM_SCHEMA)

    def test_aggregation(self):
        self.assertEqual(aggregate(["yes", "cannot_tell"]), "supported")
        self.assertEqual(aggregate(["yes", "no"]), "contradicted")
        self.assertEqual(aggregate(["cannot_tell", None]), "unresolved")
        self.assertEqual(aggregate([]), "unresolved")

    def test_sentence_split_keeps_code_dots(self):
        self.assertEqual(sentences("It calls `a.b()` first. Then it returns None."),
                         ["It calls `a.b()` first.", "Then it returns None."])
        self.assertEqual(sentences("   "), [])

    def test_render_trims_excerpts_to_budget_and_shows_one_sentence(self):
        text, tokens, truncated = render_claim(lambda s, u: s + u, lambda t: len(t) // 4,
                                               "Q?", ["x" * 4000], "One claim.", 600)
        self.assertLessEqual(tokens, 600)
        self.assertTrue(truncated)
        self.assertIn('"sentence":"One claim."', text)


if __name__ == "__main__":
    unittest.main()
