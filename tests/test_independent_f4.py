import json
from pathlib import Path
import unittest

from ai_interviewer.preparation import match_projects


PUBLIC_PROJECTS = {
    "candidate_01": [("Tlawng Raft", "tlawng-raft"), ("selfchat", "selfchat")],
    "candidate_02": [("Campus Eats", "campus-eats"), ("Splitkar", "splitkar")],
    "candidate_03": [("Parcel Tracker", "parcel-tracker"), ("Roomsplit", "roomsplit")],
    "candidate_04": [("Jotter API", "jotter-api"), ("logtally", "logtally")],
    "candidate_05": [("SprintBoard", "sprint-board"), ("timetable-ics", "timetable-ics")],
    "candidate_06": [("emberkv", "emberkv"), ("pagesim", "pagesim")],
}
PUBLIC_CANDIDATES = Path(__file__).resolve().parents[1] / "vendor/starter-kit/candidates"


class IndependentProjectBoundaryTests(unittest.TestCase):
    def test_project_descriptions_and_community_preserve_exact_claim_associations(self):
        atlas_url = "https://forge.example/example/minute-atlas"
        forecast_url = "https://forge.example/example/forecast-notes"
        repos = [
            {"name": "minute-atlas", "url": atlas_url},
            {"name": "forecast-notes", "url": forecast_url},
        ]
        descriptions = "Builds a compact index from local trail reports.\n"
        community = (
            "\nCOMMUNITY\n"
            "Neighborhood Mapping Group\n"
            "- Taught volunteers to record public trail access.\n"
        )
        expected = [
            (
                "Minute Atlas",
                "minute-atlas",
                ["Implemented a local trail index.", "Added a CSV export for the index."],
            ),
            (
                "Forecast Notes",
                "forecast-notes",
                ["Cached the most recent forecast for offline use."],
            ),
        ]
        for label, prose, later_section in (
            ("project description", descriptions, ""),
            ("later section", "", community),
            ("both boundaries", descriptions, community),
        ):
            with self.subTest(boundary=label):
                resume = (
                    "PROJECTS\n"
                    "Minute Atlas - trail data exporter\n"
                    f"{atlas_url}\n"
                    f"{prose}"
                    "- Implemented a local trail index.\n"
                    "- Added a CSV export for the index.\n"
                    "\nForecast Notes - forecast text viewer\n"
                    f"{forecast_url}\n"
                    "- Cached the most recent forecast for offline use.\n"
                    f"{later_section}"
                )
                projects = match_projects(resume, repos)
                observed = [
                    (project.name, project.repo, [claim.text for claim in project.claims])
                    for project in projects
                ]
                self.assertEqual(observed, expected)

    def test_public_project_matches_with_both_repository_orders(self):
        for candidate, expected in PUBLIC_PROJECTS.items():
            folder = PUBLIC_CANDIDATES / candidate
            metadata = json.loads((folder / "candidate.json").read_text(encoding="utf-8"))
            resume = (folder / metadata["resume"]["text"]).read_text(encoding="utf-8")
            repos = [{"name": repo["name"], "url": repo["url"]} for repo in metadata["repos"]]
            for order, descriptors in (("published", repos), ("reversed", list(reversed(repos)))):
                with self.subTest(candidate=candidate, order=order):
                    observed = [(project.name, project.repo) for project in match_projects(resume, descriptors)]
                    self.assertEqual(observed, expected)
