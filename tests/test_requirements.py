"""Job descriptions as people write them: numbered, labelled, or without any list signs."""

import unittest

from ai_interviewer.interviewer import _short_requirement
from ai_interviewer.preparation import requirements

BODY = ["Build backend code in Python.", "Design HTTP APIs with JSON bodies.", "Write automated tests."]


class RequirementTests(unittest.TestCase):
    def job(self, sign, heading="## Must have", nice="## Nice to have"):
        lines = "\n".join(sign.replace("N", str(n)) + text for n, text in enumerate(BODY, 1))
        return f"# Backend Intern\n\nJoin a small team that keeps\nold tools alive.\n\n{heading}\n\n{lines}\n\n{nice}\n\n{sign.replace('N', '1')}Work with a job queue.\n\n## Benefits\n\n{sign.replace('N', '1')}Free lunch\n"

    def test_every_list_sign_gives_the_same_requirements(self):
        expected = {**dict.fromkeys(BODY, "must"), "Work with a job queue.": "nice"}
        for sign in ("- ", "* ", "• ", "+ ", "N. ", "N) ", "(N) ", ""):
            self.assertEqual(requirements(self.job(sign)), expected, sign)

    def test_headings_are_known_by_their_words(self):
        for heading in ("### Requirements for this role", "**What you'll bring**", "Skills and experience:", "## Essential skills", "Minimum qualifications"):
            self.assertEqual(list(requirements(self.job("- ", heading)))[:3], BODY, heading)
        for nice in ("## Preferred", "Bonus points if you have:", "## Good to have"):
            self.assertEqual(requirements(self.job("- ", nice=nice))["Work with a job queue."], "nice", nice)

    def test_tasks_and_benefits_are_no_requirements(self):
        found = requirements("# Intern\n\n## What you'll do\n\n1. Fix bugs\n\n## Requirements\n\n1. Python\n\n## What we offer\n\n1. Free lunch\n")
        self.assertEqual(found, {"Python": "must"})

    def test_a_list_without_any_known_heading_still_counts(self):
        self.assertEqual(requirements("# Intern\n\n## The person\n\n1. Python\n2. SQL\n\n## Benefits\n\n1. Lunch\n"), {"Python": "must", "SQL": "must"})

    def test_a_label_does_not_become_the_name(self):
        self.assertEqual(_short_requirement("**M1** Build backend code in Python."), "Build backend code in Python")
        self.assertEqual(_short_requirement("M2. Validate structured input"), "Validate structured input")
        self.assertEqual(_short_requirement("**M2. Python data processing.** Turn CSV input into a report."), "Python data processing")
        self.assertEqual(_short_requirement("Python: explain how the code works."), "Python")
        self.assertEqual(_short_requirement("C++17 or Rust"), "C++17 or Rust")
        self.assertEqual(_short_requirement("S3 storage"), "S3 storage")


if __name__ == "__main__":
    unittest.main()
