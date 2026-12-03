"""Known-good and deliberately mutated observations, independent of an interviewer."""
import copy
import unittest

from tests.campus_eats.oracle import CASES, FIXTURE, failures


def evidence(criterion, answer):
    return [
        {"type": "code", "repo": "campus-eats", "path": criterion["path"],
         "start_line": min(criterion["required_lines"]), "end_line": max(criterion["required_lines"])},
        {"type": "answer", "turn": 1, "quote": answer}
    ]


def observation(case):
    question = FIXTURE["questions"][case["question"]]
    suggestion = FIXTURE["questions"][case.get("expected_suggestion", case["question"])]
    criterion = FIXTURE["criteria"][case["question"]]
    citations = evidence(criterion, case["answer"])
    report = {
        "verdict": "Inconclusive",
        "projects": [{"repo": "campus-eats", "verdict": "Inconclusive"}],
        "skills": {"understanding": {
            "level": case["understanding"],
            "evidence": citations if case["answer_facts"] else []
        }}
    }
    notes = {"contradicted": [{"evidence": citations}] if case["contradiction"] else []}
    return {
        "candidate": "candidate_02", "interview_mode": case["mode"], "failure": None,
        "calls": [
            {"method": "start"},
            {"method": "suggest", "result": {"question": suggestion}},
            {"method": "asked", "params": {"question": question}},
            {"method": "record", "params": {"candidate_answer": case["answer"]}},
            {"method": "notes", "result": notes},
            {"method": "report", "result": report}
        ]
    }


class OracleTests(unittest.TestCase):
    def test_accepts_all_seven_reference_observations(self):
        for case in CASES.values():
            with self.subTest(case=case["id"]):
                self.assertEqual(failures(case, observation(case)), [])

    def test_rejects_unsupported_ownership(self):
        case = CASES["refund-mechanism"]
        for target in ("overall", "project"):
            with self.subTest(target=target):
                transcript = observation(case)
                report = transcript["calls"][-1]["result"]
                entry = report if target == "overall" else report["projects"][0]
                entry["verdict"] = "Author"
                self.assertIn("ownership.insufficient-attribution", failures(case, transcript))

    def test_rejects_bad_evidence_even_when_level_is_correct(self):
        case = CASES["refund-mechanism"]
        for mutation in ("irrelevant", "guard-only", "wrong-repository", "wrong-turn", "partial-quote"):
            with self.subTest(mutation=mutation):
                transcript = observation(case)
                code, answer = transcript["calls"][-1]["result"]["skills"]["understanding"]["evidence"]
                if mutation == "irrelevant":
                    code.update(path="src/campuseats/payment/Wallet.java", start_line=25, end_line=25)
                if mutation == "guard-only":
                    code.update(start_line=33, end_line=34)
                if mutation == "wrong-repository":
                    code.update(repo="splitkar")
                if mutation == "wrong-turn":
                    answer.update(turn=2)
                if mutation == "partial-quote":
                    answer.update(quote="sets paidPaise to zero")
                self.assertIn("evidence.missing-code-or-answer-support", failures(case, transcript))

    def test_accepts_split_source_and_answer_spans(self):
        case = CASES["refund-mechanism"]
        transcript = observation(case)
        target = transcript["calls"][-1]["result"]["skills"]["understanding"]
        code, answer = target["evidence"]
        target["evidence"] = [
            dict(code, start_line=33, end_line=34),
            dict(code, start_line=36, end_line=38),
            *(dict(answer, quote=fact) for fact in case["answer_facts"])
        ]
        self.assertEqual(failures(case, transcript), [])

    def test_distinguishes_omission_from_contradiction(self):
        omission = CASES["refund-omitted-mechanism"]
        wrong = CASES["refund-explicit-contradiction"]
        transcript = observation(omission)
        transcript["calls"][-2]["result"]["contradicted"] = copy.deepcopy(
            observation(wrong)["calls"][-2]["result"]["contradicted"])
        self.assertIn("grading.unexpected-answer-contradiction", failures(omission, transcript))
        transcript = observation(wrong)
        transcript["calls"][-2]["result"]["contradicted"] = []
        self.assertIn("grading.missing-grounded-contradiction", failures(wrong, transcript))

    def test_rejects_grade_for_superseded_question(self):
        case = CASES["override-wrong-target"]
        transcript = observation(case)
        transcript["calls"][-1]["result"]["skills"]["understanding"]["level"] = 2
        self.assertIn("grading.understanding-level", failures(case, transcript))

    def test_rejects_script_answer_bound_to_different_ai_question(self):
        case = CASES["refund-ai-only"]
        transcript = observation(case)
        question = FIXTURE["questions"]["status"]
        transcript["calls"][1]["result"]["question"] = question
        transcript["calls"][2]["params"]["question"] = question
        self.assertEqual(failures(case, transcript),
                         ["fixture.actual-question-mismatch", "fixture.suggestion-mismatch"])


if __name__ == "__main__":
    unittest.main()
