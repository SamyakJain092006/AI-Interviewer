import unittest

from ai_interviewer.preparation import match_projects


class ProjectMatchingTests(unittest.TestCase):
    def test_exact_link_precedes_normalized_collision(self):
        resume = "PROJECTS\nParcel Tracker\nhttps://forge.example/team/parcel-tracker\n"
        repos = [
            {"name": "other", "url": "https://FORGE.example/team/parcel-tracker"},
            {"name": "parcel-tracker", "url": "https://forge.example/team/parcel-tracker"},
        ]

        project, = match_projects(resume, repos)

        self.assertEqual(project.repo, "parcel-tracker")
        self.assertEqual(project.match_reason, "exact_url")
        self.assertEqual(project.normalizations, ())

    def test_normalized_match_records_only_applied_rules(self):
        resume = "## Projects\n### Notes API — personal notes [Code](HTTPS://FORGE.example:443/team/%6Eotes)\n"
        repos = [{"name": "notes", "url": "https://forge.example/team/notes"}]

        project, = match_projects(resume, repos)

        self.assertEqual(project.name, "Notes API")
        self.assertEqual(project.repo, "notes")
        self.assertEqual(project.match_reason, "normalized_url")
        self.assertEqual(project.normalizations, ("scheme_case", "host_case", "default_port", "percent_unreserved"))

    def test_name_only_keeps_repo_unresolved(self):
        resume = "PROJECTS\nParcel Tracker - delivery events\n- Built tracking.\n"
        repos = [{"name": "parcel-tracker", "url": "https://forge.example/team/parcel-tracker"}]

        project, = match_projects(resume, repos)

        self.assertIsNone(project.repo)
        self.assertEqual(project.possible_repo, "parcel-tracker")
        self.assertEqual(project.match_reason, "name_only")

    def test_duplicate_exact_links_do_not_depend_on_resume_order(self):
        resume = "PROJECTS\nAlpha\nhttps://forge.example/team/notes\n\nBeta\nhttps://forge.example/team/notes\n"
        repos = [{"name": "notes", "url": "https://forge.example/team/notes"}]

        projects = match_projects(resume, repos)

        self.assertEqual([p.name for p in projects], ["Alpha", "Beta"])
        self.assertTrue(all(p.repo is None and p.match_reason == "ambiguous_url" for p in projects))

    def test_conflicting_links_and_normalization_collisions_stay_unresolved(self):
        repos = [
            {"name": "alpha", "url": "https://forge.example/team/alpha"},
            {"name": "beta", "url": "https://forge.example/team/beta"},
            {"name": "other-alpha", "url": "https://FORGE.example/team/alpha"},
        ]
        for links in (
            "https://forge.example/team/alpha\nhttps://forge.example/team/beta",
            "HTTPS://forge.example/team/alpha",
        ):
            with self.subTest(links=links):
                resume = f"PROJECTS\nAlpha project\n{links}\n"
                project, = match_projects(resume, repos)
                self.assertIsNone(project.repo)
                self.assertEqual(project.match_reason, "ambiguous_url")
                self.assertEqual(match_projects(resume, list(reversed(repos))), [project])

    def test_normalization_keeps_distinct_urls_distinct(self):
        url_pairs = (
            ("http://forge.example/team/repo", "https://forge.example/team/repo"),
            ("https://forge.example/team/Repo", "https://forge.example/team/repo"),
            ("https://forge.example/team%2Frepo", "https://forge.example/team/repo"),
            ("https://forge.example/team/%2e/repo", "https://forge.example/team/./repo"),
            ("https://forge.example/team/repo?", "https://forge.example/team/repo"),
        )
        for resume_url, repo_url in url_pairs:
            with self.subTest(url=resume_url):
                repos = [{"name": "repo", "url": repo_url}]
                project, = match_projects(f"PROJECTS\nRepo\n{resume_url}\n", repos)
                self.assertIsNone(project.repo)
                self.assertIsNone(project.possible_repo)

    def test_wrapped_claim_preserves_resume_quote_and_section_boundaries(self):
        resume = (
            "## Projects\n"
            "### API — notes\n"
            "- Implemented client-side filtering\n"
            "  and offset pagination.\n"
            "\n### CLI\n"
            "- Added a plain text exporter.\n"
            "\n## Experience\n- Unrelated claim.\n"
        )

        api, cli = match_projects(resume, [])

        self.assertEqual((api.name, cli.name), ("API", "CLI"))
        self.assertEqual(api.claims[0].text, "Implemented client-side filtering and offset pagination.")
        self.assertEqual(api.claims[0].quote, "- Implemented client-side filtering\n  and offset pagination.")
        self.assertEqual([claim.text for claim in cli.claims], ["Added a plain text exporter."])

    def test_plain_text_activities_section_does_not_become_project(self):
        resume = "PROJECTS\nAPI\n- Designed the endpoint.\n\nACTIVITIES\n- Helped at a coding club.\n"

        project, = match_projects(resume, [])

        self.assertEqual(project.name, "API")
        self.assertEqual([claim.text for claim in project.claims], ["Designed the endpoint."])

    def test_standalone_markdown_link_belongs_to_the_current_project(self):
        url = "https://forge.example/team/notes"
        for link in (f"[Source code]({url})", f"<{url}>"):
            with self.subTest(link=link):
                resume = f"## Projects\n### Notes\n{link}\n- Built search.\n"
                projects = match_projects(resume, [{"name": "notes", "url": url}])
                self.assertEqual([(project.name, project.repo) for project in projects], [("Notes", "notes")])
                self.assertEqual(projects[0].claims[0].text, "Built search.")

    def test_bare_url_with_parentheses_is_never_matched_as_a_prefix(self):
        url = "https://forge.example/team/notes"
        resume = f"PROJECTS\nNotes\n{url}(archive)\n"
        repos = [{"name": "notes", "url": url}]

        project, = match_projects(resume, repos)

        self.assertEqual(project.urls, (url + "(archive)",))
        self.assertIsNone(project.repo)
