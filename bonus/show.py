"""Show one run in a notebook. All text from outside is escaped. Names and links only when asked for."""

import html
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from .run import NOTICE, evaluate_profiles
from .transport import Transport

_STATES = {"verified_for_review": ("#1a7f37", "Every must-have shown"), "partly_shown": ("#9a6700", "Part of the must-haves shown"),
           "missing_evidence": ("#57606a", "Too little shown"), "attribution_uncertain": ("#57606a", "Not clearly their own lines"),
           "check_incomplete": ("#57606a", "Not read to the end")}
_FUNNEL = (("accounts_found", "accounts in the search results"), ("open_to_work_with_a_licensed_project", "open to work, with a licensed project"),
           ("mostly_their_own_work", "with a project that is mostly their own work"), ("code_read", "whose code was read"))


def _cell(text):
    return html.escape(str(text))


def page(report, show_names=False):
    """The report as HTML."""
    rows = "".join(f"<tr><td>{_cell(item['priority'])}</td><td><b>{_cell(', '.join(item['names']) or item['text'])}</b></td>"
                   f"<td>{'a person decides' if item['kind'] == 'manual_review' else 'checked in code'}</td><td><i>{_cell(item['source'][:160])}</i></td></tr>"
                   for item in report["requirements"])
    parts = ["<h3>1. The job description</h3>"]
    if report["jd_status"] == "refused":
        parts.append(f"<p><b>Refused.</b> {_cell(report['reason'])}</p><p>One question: {_cell(report['follow_up'])}</p>")
    if rows:
        parts.append(f"<table><tr><th>Priority</th><th>Requirement</th><th>How</th><th>Sentence</th></tr>{rows}</table>")
    if report["jd_status"] == "refused":
        return "".join(parts)
    funnel = report.get("funnel") or {}
    parts.append("<h3>2. The search</h3><ul>" + "".join(f"<li>{funnel[key]} {text}</li>" for key, text in _FUNNEL if key in funnel) + "</ul>")
    if report["search_status"] != "complete":
        parts.append(f"<p>The search stopped early ({_cell(report.get('search_reason'))}). What follows is what was read until then.</p>")
    parts.append("<h3>3. People whose public code was checked</h3>")
    for number, row in enumerate(report["results"], 1):
        colour, label = _STATES.get(row["state"], ("#57606a", row["state"]))
        name = row.get("account", "") if show_names else f"Candidate {number}"
        lines = []
        for item in row.get("requirements", ()):
            if item["kind"] != "code":
                continue
            place = ""
            for proof in item.get("evidence", ()):
                where = f"{proof['file']} line {proof['first_line']}, commit {proof['commit'][:8]} of {proof['date']}, {proof['own_lines_seen']} own lines seen"
                place = f'<a href="{html.escape(proof["url"], quote=True)}">{_cell(where)}</a>' if show_names else _cell(where)
            lines.append(f"<tr><td>{_cell(item['priority'])}</td><td>{_cell(', '.join(item['technologies']))}</td><td>{_cell("found, but in one very large commit: ask about it" if item['status'] == "ask_about_it" else item['status'].replace('_', ' '))}</td><td>{place}</td></tr>")
        parts.append(f"<details {'open' if row['state'] == 'verified_for_review' else ''}><summary><b>{_cell(name)}</b>: <span style='color:{colour}'>{_cell(label)}</span> "
                     f"({_cell(row.get('must_haves_shown', ''))} must-haves)</summary><table>{''.join(lines)}</table><p>{_cell(' '.join(row.get('notes', ())))}</p></details>")
    parts.append(f"<p>{_cell(NOTICE)} {report['api_calls']} calls to GitHub.</p>")
    return "".join(parts)


def run_and_show(job, show_names=False):
    """One live run with the token from the Kaggle secrets, or the made-up accounts when there is none."""
    from IPython.display import HTML, display
    if not os.environ.get("BONUS_GITHUB_TOKEN"):
        try:
            from kaggle_secrets import UserSecretsClient
            os.environ["BONUS_GITHUB_TOKEN"] = UserSecretsClient().get_secret("BONUS_GITHUB_TOKEN").strip()
        except Exception:
            pass
    if os.environ.get("BONUS_GITHUB_TOKEN"):
        report = evaluate_profiles(job, Transport())
    else:
        print("No BONUS_GITHUB_TOKEN in the secrets. This is the same pipeline with one made-up account and a made-up job description.")
        report = example()
    display(HTML(page(report, show_names)))
    return None


def example():
    from tests.bonus.fixtures import NOW
    from tests.bonus.test_real_faults import Batched
    os.environ["BONUS_GITHUB_TOKEN"] = "made_up"
    try:
        with TemporaryDirectory() as folder:
            return evaluate_profiles("Must use Python and SQLite. Must know design patterns. Docker is a plus.", Batched(Path(folder)), now=lambda: NOW)
    finally:
        del os.environ["BONUS_GITHUB_TOKEN"]
