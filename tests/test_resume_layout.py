"""Résumés as people really make them: hidden links, other bullets, dates on the right, small capitals."""

from pathlib import Path
import tempfile
import unittest
import zlib

from ai_interviewer.interviewer import NO_ANSWER, _NO_ANSWER
from ai_interviewer.ownership import contact
from ai_interviewer.preparation import match_projects
from ai_interviewer.resume_layout import blocks, likeness, link_key, pdf_links, section

RESUME = """Asha Verma
+91 90000 00000
# asha.verma@mail.example
§ GitHub

Education
Some College
CGPA: 9.1/10

Personal Projects
TinyShell: A Unix Shell from Scratch
C, POSIX, Make

2026
§ GitHub

– Wrote a lexer, a parser and an executor that supports pipelines and I/O
redirection.
– Added job control.
Aster — Small Window Compositor
Rust, Winit
GitHub
• Draws shared-memory buffers.

Technical Skills and Interests
Languages: C, Rust
"""
REPOS = [{"name": "tinyshell", "url": "https://github.com/asha-v/TinyShell"}, {"name": "aster-compositor", "url": "https://github.com/asha-v/Aster-compositor"}]
LINKS = ("mailto:asha.verma@mail.example", "https://github.com/asha-v", "https://github.com/asha-v/TinyShell", "https://github.com/asha-v/Aster-compositor/")


class LayoutTests(unittest.TestCase):
    def found(self, resume=RESUME, repos=REPOS, links=LINKS):
        return [(project.name, project.repo, len(project.claims)) for project in match_projects(resume, repos, links)]

    def test_hidden_links_match_projects_by_name(self):
        self.assertEqual(self.found(), [("TinyShell", "tinyshell", 2), ("Aster", "aster-compositor", 1)])

    def test_claims_are_whole_and_quoted_exactly(self):
        project = match_projects(RESUME, REPOS, LINKS)[0]
        self.assertEqual(project.claims[0].text, "Wrote a lexer, a parser and an executor that supports pipelines and I/O redirection.")
        self.assertIn(project.claims[0].quote, RESUME)
        self.assertEqual(project.stack, "C, POSIX, Make")

    def test_a_name_without_any_link_confirms_nothing(self):
        self.assertTrue(all(repo is None for _, repo, _ in self.found(links=())))
        self.assertTrue(all(repo is None for _, repo, _ in self.found(links=("https://github.com/someone-else",))))

    def test_a_link_to_the_profile_and_the_name_are_enough(self):
        self.assertEqual([repo for _, repo, _ in self.found(links=("https://github.com/asha-v",))], ["tinyshell", "aster-compositor"])

    def test_a_linked_repository_without_a_fitting_title_is_kept(self):
        repos = [*REPOS, {"name": "zq", "url": "https://github.com/asha-v/zq"}]
        self.assertIn(("zq", "zq", 0), self.found(repos=repos, links=(*LINKS, "https://github.com/asha-v/zq")))

    def test_equal_names_stay_open(self):
        repos = [{"name": "shell-one", "url": "https://github.com/asha-v/shell-one"}]
        resume = "Projects\nShell One\n• Built it.\n\nShell One\n• Built it again.\n"
        self.assertTrue(all(repo is None for name, repo, _ in self.found(resume, repos, ("https://github.com/asha-v",)) if name != "shell-one"))

    def test_printed_link_without_scheme_and_small_capitals(self):
        resume = ("ASHA VERMA\nP ROJECTS\nRL Gym | github.com/asha-v/arcade-hackathon\nPython\n• Built the engine.\n"
                  "T ECHNICAL S KILLS\n• Languages: C\n")
        self.assertEqual(self.found(resume, [{"name": "arcade-hackathon", "url": "https://github.com/asha-v/arcade-hackathon"}], ()),
                         [("RL Gym", "arcade-hackathon", 1)])

    def test_layout_copy_with_the_date_on_the_right(self):
        resume = ("Projects\nTinyShell: A Shell                                   2026\nC, Make                             § GitHub\n"
                  " – Wrote a lexer and a parser for\n   pipelines.\n – Added jobs.\n")
        self.assertEqual(self.found(resume, REPOS[:1]), [("TinyShell", "tinyshell", 2)])

    def test_the_printed_link_reader_still_comes_first(self):
        resume = "PROJECTS\nParcel\nhttps://github.com/a/parcel\n- Built it.\n"
        project, = match_projects(resume, [{"name": "parcel", "url": "https://github.com/a/parcel"}], ())
        self.assertEqual(project.match_reason, "exact_url")

    def test_a_wrapped_line_after_an_abbreviation_is_no_new_project(self):
        resume = "Projects\nRouter\n• Reached 180 us per query on the big graph vs.\n190 ms for the simple search.\n• Matched it on all queries.\n"
        self.assertEqual([(item.name, len(item.claims)) for item in blocks(resume)], [("Router", 2)])

    def test_a_description_without_bullets_gives_claims(self):
        project, = blocks("Projects\nRouter\nC++, CMake\nThis program finds the shortest route between two cities. It reads the map from a file.\n")
        self.assertEqual([text for text, _ in project.claims], ["This program finds the shortest route between two cities.", "It reads the map from a file."])

    def test_other_common_layouts(self):
        repos = [{"name": name, "url": f"https://github.com/asha-v/{name}"} for name in ("gitlytics", "simple-paintball")]
        for resume in (
                "Projects\nGitlytics | Python, Flask\nJune 2020 – Present\n• Built the app\n• Added login\nSimple Paintball | Java\n• Wrote a plugin\n",
                "PROJECTS\n1. Gitlytics (Python, Flask)\n- Built the app.\n- Added login.\n2. Simple Paintball [Link]\nTech Stack: Java\n- Wrote a plugin.\n",
                "ACADEMIC PROJECTS\nGitlytics: Repository analytics\n◦ Built the app that shows who committed what and when\n◦ Added login\n"
                "Role: Backend developer\nSimple Paintball\n◦ Wrote a plugin\nEXTRA CURRICULAR ACTIVITIES\n• Football\n",
                "Projects\nGitlytics\n•\nBuilt the app.\n•\nAdded login.\nSimple Paintball\n•\nWrote a plugin.\nSkills\n"):
            self.assertEqual(self.found(resume, repos, tuple(repo["url"] for repo in repos)),
                             [("Gitlytics", "gitlytics", 2), ("Simple Paintball", "simple-paintball", 1)], resume)
            for project in match_projects(resume, repos, tuple(repo["url"] for repo in repos)):
                for claim in project.claims:
                    self.assertIn(claim.quote, resume)

    def test_headings(self):
        for line, kind in (("Selected Projects", "projects"), ("Open Source Contributions", "projects"), ("P ROJECTS", "projects"),
                           ("C OMPETITIVE P ROGRAMMING & A CHIEVEMENTS", "other"), ("Positions of Responsibility", "other"),
                           ("Falcon – Market Research Stack", None), ("TinyShell", None), ("Languages: C, C++", None)):
            self.assertEqual(section(line), kind, line)

    def test_link_keys_and_likeness(self):
        self.assertEqual(link_key("HTTPS://www.GitHub.com/A/b.git"), link_key("github.com/a/B/"))
        self.assertIsNone(link_key("mailto:a@b.example"))
        self.assertGreaterEqual(likeness("Paper-AI-Summarizer", "Paper AI Long Summary Assistant"), 0.6)
        self.assertLess(likeness("gridstore", "TinyShell: Custom Unix Shell"), 0.6)

    def test_links_of_a_pdf_plain_and_compressed(self):
        packed = zlib.compress(rb"<< /A << /S /URI /URI (https://github.com/a/b\(1\)) >> >>")
        data = b"%PDF-1.5\n1 0 obj << /URI (https://github.com/a) >>\nstream\n" + packed + b"\nendstream\nstream\nnot packed\nendstream"
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "resume.pdf"
            path.write_bytes(data)
            self.assertEqual(pdf_links(path), ("https://github.com/a", "https://github.com/a/b(1)"))
        self.assertEqual(pdf_links(path), ())
        self.assertEqual(pdf_links(None), ())

    def test_contact_details_below_the_second_line(self):
        name, emails, aliases = contact(RESUME, LINKS)
        self.assertEqual((name, emails), ("Asha Verma", {"asha.verma@mail.example"}))
        self.assertIn("ashav", aliases)
        # A referee's address further down is not the candidate's.
        self.assertEqual(contact(RESUME + "\nReferences\nprof@college.example\n")[1], {"asha.verma@mail.example"})
        self.assertEqual(contact("Asha Verma              +91 90000 00000\nEducation\n")[0], "Asha Verma")

    def test_a_careful_answer_is_not_a_missing_one(self):
        for text in ("I am not sure.", "I'm not sure", "I don't know, sorry", "Not sure about that one"):
            self.assertIsNotNone(_NO_ANSWER.fullmatch(text), text)
        for text in ("Not sure, but it returns None", "I don't remember, I think it locks", "not sure, maybe it retries"):
            self.assertIsNone(_NO_ANSWER.fullmatch(text), text)


if __name__ == "__main__":
    unittest.main()
