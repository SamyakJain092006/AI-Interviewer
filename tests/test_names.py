"""The same person under another spelling, order or e-mail, and different people with similar names."""

from unittest import TestCase

from ai_interviewer.ownership import compare_names
from tests.test_ownership import BODY, RepositoryFixture, ask_area


class CompareNamesTests(TestCase):
    def test_pairs(self):
        for name, other, expected in (
                ("Priya Sharma", "Sharma Priya", "same"), ("José Peña", "Jose Pena", "same"),
                ("Łukasz Nowak", "Lukasz Nowak", "same"), ("Nguyen Thi Hoa", "Hoa Nguyen Thi", "same"),
                ("Mary-Jane O'Neil", "Mary Jane O’Neil", "same"), ("राम शर्मा", "शर्मा राम", "same"),
                ("Rahul Sharma", "RahulSharma", "same"),
                ("Rahul Sharma", "Rahul K. Sharma", "longer"), ("Nguyen Thi Hoa", "Hoa Nguyen", "longer"),
                ("Rahul Sharma", "rahul", "possible"), ("Rahul Sharma", "R. Sharma", "possible"),
                ("Rahul Sharma", "rahulsharma22", "possible"), ("Rahul Sharma", "rsharma", "possible"),
                ("K Sai Teja", "Sai Teja Kondapalli", "possible"),
                ("Rahul Sharma", "Rahul Verma", None), ("Rahul Sharma", "Rohit Sharma", None),
                ("Rahul Sharma", "R S", None), ("राम शर्मा", "रमा शर्मा", None), ("Rahul Sharma", "", None),
                ("Rahul Sharma", "root", None), ("Rahul Sharma", "Your Name", None)):
            self.assertEqual(compare_names(name, other), expected, (name, other))
            self.assertEqual(compare_names(other, name), expected, (other, name))


class CommitIdentityTests(TestCase):
    """The résumé of the fixture says Ada Maker, ada@example.test."""

    def ownership(self, *identities):
        fixture = RepositoryFixture(self)
        for number, identity in enumerate(identities):
            fixture.commit("billing.py", BODY.replace("* 2", f"* {number + 3}"), identity)
        self.session = fixture.start()
        return self.session.report()["projects"][0]["ownership"], str(fixture.brief)

    def test_one_person_with_several_addresses_and_spellings(self):
        found, brief = self.ownership(("Ada Maker", "ada@laptop.local"), ("Ada Maker", "ada@college.example"), ("Maker Ada", "a@home.example"))
        self.assertEqual(found["candidate_commits"], 3)
        self.assertIn("All 3 commits carry", brief)

    def test_a_middle_name_counts_when_nobody_else_fits(self):
        self.assertEqual(self.ownership(*[("Ada B. Maker", "x@y.example")] * 3)[0]["candidate_commits"], 3)
        self.assertEqual(self.ownership(("Ada Maker Reddy", "x@y.example"), ("Ada Maker Singh", "z@y.example"))[0]["candidate_commits"], 0)

    def test_a_shorter_name_is_reported_and_accuses_nobody(self):
        found, brief = self.ownership(*[("ada", "x@y.example")] * 3)
        self.assertEqual(found["candidate_commits"], 0)
        self.assertIn('3 are by "ada", which could be the candidate', brief.replace("\\", ""))
        ask_area(self.session, "ownership", "I did not contribute to this project.", "I did not contribute to this project.")
        self.assertEqual(self.session.report()["verdict"], "Inconclusive")

    def test_other_people_stay_other_people(self):
        found, brief = self.ownership(*[("Bob Maker", "bob@y.example")] * 3)
        self.assertEqual(found["candidate_commits"], 0)
        self.assertIn("None of the 3 commits", brief)
        self.assertNotIn("could be the candidate", brief)
