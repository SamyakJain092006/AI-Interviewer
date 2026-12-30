"""A project that the résumé lists outside its project section, with only the word "GitHub" as its link."""

import unittest

from ai_interviewer.general_questions import short_path
from ai_interviewer.resume_layout import match_blocks

RESUME = """Ada Maker
GitHub Profile

Personal Projects
Ledger - Shared expenses § GitHub
2026
• Splits a bill between friends.

Events
FarmDay - A bot competition § GitHub
2026
• Built an evaluation pipeline with queued workers.
• Ran the event for 50 students.

Achievements
Third place in a contest
"""
LINKS = ("https://github.com/ada", "https://www.linkedin.com/in/ada", "https://github.com/ada/ledger", "https://github.com/ada/agriculture")


class LinkedEntryTests(unittest.TestCase):
    def match(self, links=LINKS):
        found = match_blocks(RESUME, [{"name": "ledger", "url": LINKS[2]}, {"name": "agriculture", "url": LINKS[3]}], links)
        return {repo: block for block, repo, _ in found}

    def test_the_second_link_belongs_to_the_second_entry(self):
        block = self.match()["agriculture"]
        self.assertEqual(block.name, "FarmDay")
        self.assertEqual([text for text, _ in block.claims], ["Built an evaluation pipeline with queued workers.", "Ran the event for 50 students."])

    def test_with_another_number_of_links_nothing_is_guessed(self):
        self.assertIsNone(self.match((*LINKS, "https://github.com/ada/third"))["agriculture"])


class ShortPathTests(unittest.TestCase):
    def test_long_ways_are_cut_and_short_ones_stay(self):
        self.assertEqual(short_path("src/diff.rs"), "src/diff.rs")
        self.assertEqual(short_path("a_very_long_folder_name/another_long_folder/rehearsal.py"), "another_long_folder/rehearsal.py")


if __name__ == "__main__":
    unittest.main()
