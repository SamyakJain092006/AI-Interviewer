"""Show the replies as formatted HTML in a notebook.

The harness prints every reply as plain text. This shows the same reply once more, laid out for reading. It only reads
the replies: what the harness receives, checks and saves is unchanged. Every text can come from a résumé, a repository
or an answer, so all of it is escaped. Colours are half transparent and work on a light and on a dark page.
"""

from html import escape
import re

from ai_interviewer.guide import LEAD

_GREEN, _RED, _AMBER, _BLUE, _GREY = "46,160,67", "218,54,51", "210,140,20", "56,120,220", "130,130,130"
_VERDICTS = {
    "Author": (_GREEN, "The history and the answers both show that the candidate built the listed projects."),
    "Not Author": (_RED, "The history and the candidate's own words show that someone else built a listed project."),
    "Inconclusive": (_AMBER, "There is not enough evidence to decide either way. This is not the same as Not Author."),
}
_CLAIMS = {
    "verified": (_GREEN, "Verified", "code or history shows it"),
    "contradicted": (_RED, "Contradicted", "code or history speaks against it"),
    "unverifiable": (_AMBER, "To ask", "the files alone cannot settle it"),
}
_NOTES = (("verified", _GREEN, "Verified", "the code confirms these answers"),
          ("contradicted", _RED, "Contradicted", "the code or the history speaks against these"),
          ("unclear", _AMBER, "Still unclear", "not counted for or against the candidate"))
_AREAS = {"ownership": ("Ownership", "Did the candidate build it?"),
          "understanding": ("Understanding", "Do they know how it works?"),
          "design_reasoning": ("Design reasoning", "Do they know why it is built this way?"),
          "job_fit": ("Job fit", "Does it show what the role needs?")}
_LEVELS = {1: "describes what the project does", 2: "explains how it works", 3: "explains why each choice was made",
           4: "adapts it to new constraints"}
_CELL = "padding:8px 12px;vertical-align:top;text-align:left;border-bottom:1px solid rgba(130,130,130,.25);white-space:normal"


def _text(value):
    return escape(" ".join(str(value).split())) if value is not None else ""


def _chip(label, colour):
    return (f'<span style="display:inline-block;padding:1px 9px;border-radius:10px;font-size:12px;font-weight:600;white-space:nowrap;'
            f'background:rgba({colour},.18);border:1px solid rgba({colour},.55)">{_text(label)}</span>')


def _light(text):
    return f'<span style="opacity:.68;font-size:12.5px">{text}</span>'


def _heading(text, note=""):
    return (f'<div style="margin:20px 0 8px;font-size:15px;font-weight:700">{_text(text)}'
            f'{f" &nbsp;{_light(_text(note))}" if note else ""}</div>')


def _table(heads, rows, widths=()):
    head = "".join(f'<th style="{_CELL};font-size:12px;opacity:.7;font-weight:600{f";width:{width}" if width else ""}">{_text(name)}</th>'
                   for name, width in zip(heads, [*widths, *[""] * len(heads)]))
    body = "".join("<tr style='background:transparent'>" + "".join(f'<td style="{_CELL}">{cell}</td>' for cell in row) + "</tr>" for row in rows)
    return (f'<table style="border-collapse:collapse;width:100%;margin:4px 0 10px;font-size:13.5px;table-layout:auto">'
            f'<thead><tr style="background:transparent">{head}</tr></thead><tbody>{body}</tbody></table>')


def _bullets(items):
    return '<ul style="margin:4px 0 10px;padding-left:22px">' + "".join(f'<li style="margin:5px 0">{item}</li>' for item in items) + "</ul>"


def _fold(title, content, opened=False):
    return (f'<details style="margin:8px 0"{" open" if opened else ""}><summary style="cursor:pointer;font-weight:600;font-size:13.5px">'
            f'{_text(title)}</summary><div style="margin:6px 0 6px 4px">{content}</div></details>')


def _card(title, content, colour=_BLUE):
    return (f'<div style="border:1px solid rgba(130,130,130,.35);border-left:5px solid rgba({colour},.85);border-radius:8px;padding:14px 20px;'
            'margin:12px 0;max-width:1000px;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;font-size:14px;line-height:1.55">'
            f'<div style="font-size:18px;font-weight:700;margin-bottom:6px">{title}</div>{content}</div>')


def _items(value):
    return [item for item in value or () if isinstance(item, dict)]


def _sentences(text):
    return [part for part in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'“])", " ".join(str(text or "").split())) if part]


def references(evidence, most=4):
    """Where the evidence is: files with lines, commits, answers and the résumé, without repeating one."""
    found = []
    for item in _items(evidence):
        kind = item.get("type")
        if kind == "code":
            first, last = item.get("start_line"), item.get("end_line")
            found.append(f"<code>{_text(item.get('path'))}</code> line{'s' if first != last else ''} {_text(first)}{f'–{_text(last)}' if first != last else ''}")
        elif kind == "commit":
            found.append(f"commit <code>{_text(str(item.get('commit'))[:8])}</code>")
        elif kind == "answer":
            found.append(f"answer {_text(item.get('turn'))}: “{_text(_cut(item.get('quote'), 90))}”")
        elif kind == "resume":
            found.append("résumé")
        elif kind == "job_description":
            found.append("job description")
        elif kind == "build":
            found.append("build result")
    found = list(dict.fromkeys(found))
    more = f" and {len(found) - most} more" if len(found) > most else ""
    return ", ".join(found[:most]) + more


def _cut(text, limit):
    text = " ".join(str(text or "").split())
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "…"


def _cited(text, evidence):
    where = references(evidence)
    return f"{_text(text)}{f'<br>{_light(where)}' if where else ''}"


def _level(level):
    if not isinstance(level, int):
        return _light("not shown")
    dots = "●" * level + "○" * (4 - level)
    return f'<b>{level}</b> of 4 <span style="letter-spacing:2px">{dots}</span><br>{_light(_LEVELS.get(level, ""))}'


def _requirement(text):
    name, _, detail = str(text).partition(":")
    return f"<b>{_text(name)}</b>{f'<br>{_light(_text(detail))}' if detail.strip() else ''}"


def brief_html(brief):
    # The checks go into a box of their own. Each project's part ends with a full stop before the next name.
    summary = " ".join(str(brief.get("summary") or "").split())
    before, marker, after = summary.partition("Check first. ")
    checks, _, counts = after.partition(" Résumé claims: ") if marker else ("", "", "")
    if not marker:
        before, _, counts = summary.partition("Résumé claims: ")
    content = _bullets([_text(part) for part in _sentences(before)] + ([f"<b>Résumé claims:</b> {_text(counts)}"] if counts else []))
    names = [str(project.get("name")) for project in _items(brief.get("projects"))]
    if checks:
        starts = sorted((checks.find(f"{name}: "), name) for name in names if checks.startswith(f"{name}: ") or f" {name}: " in checks)
        parts = [checks[place:following].strip() for (place, _), following in zip(starts, [place for place, _ in starts[1:]] + [len(checks)])]
        rows = []
        for (_, name), part in zip(starts, parts):
            rows.append(f"<b>{_text(name)}</b>" + _bullets([_text(point.rstrip(".")) for point in part[len(name) + 2:].split("; ")]))
        content += (f'<div style="background:rgba({_AMBER},.12);border-radius:6px;padding:10px 14px;margin:10px 0"><b>Check these first</b>'
                    f'<div style="margin-top:6px">{"".join(rows) or _text(checks)}</div></div>')
    for number, project in enumerate(_items(brief.get("projects")), 1):
        build = project.get("build_status") if project.get("build_recorded", True) else "not built"
        content += (f'<div style="margin:24px 0 4px;padding-top:12px;border-top:2px solid rgba(130,130,130,.35);font-size:16px;font-weight:700">'
                    f'{number}. {_text(project.get("name"))}</div>')
        content += "<div>" + (f'{_light("Repository")} <code>{_text(project["repo"])}</code> &nbsp; {_light("Build")} '
                              f'{_chip(build, {"success": _GREEN, "failure": _RED}.get(build, _GREY))}' if project.get("repo")
                              else _chip("No repository supplied", _GREY)) + "</div>"
        content += f'<div style="margin:8px 0">{_text(project.get("overview"))}</div>'
        if project.get("relevance"):
            content += f"<div>{_light(_text(project['relevance']))}</div>"
        claims = _items(project.get("claims"))
        if claims:
            content += _heading("What the résumé claims")
            content += _table(("Status", "Claim"), [(_chip(*_CLAIMS.get(claim.get("status"), (_GREY, claim.get("status"), ""))[1::-1]),
                                                     _cited(claim.get("claim"), [item for item in _items(claim.get("evidence")) if item.get("type") != "resume"]))
                                                    for claim in claims], ("110px",))
        statements = _items(project.get("statements"))
        if statements:
            content += _heading("What the code and the history show")
            shown = [_cited(item.get("text"), item.get("evidence")) for item in statements]
            content += _bullets(shown[:5]) + (_fold(f"{len(shown) - 5} more findings", _bullets(shown[5:])) if len(shown) > 5 else "")
    plan = _items(brief.get("plan"))
    if plan:
        content += '<div style="margin-top:24px;padding-top:4px;border-top:2px solid rgba(130,130,130,.35)"></div>'
        content += _heading("Interview plan", "the order adapts to the answers")
        content += _table(("#", "Area", "Question"), [(str(number), f"<b>{_text(_AREAS.get(step.get('area'), (step.get('area'),))[0])}</b>",
                                                       _text(step.get("focus"))) for number, step in enumerate(plan, 1)], ("24px", "130px"))
    content += _light("Status of a claim: " + "; ".join(f"<b>{label}</b>, {meaning}" for _, label, meaning in _CLAIMS.values()) + ".")
    return _card("Interviewer brief", content)


def suggestion_html(suggestion, number, code="", change=""):
    """`code`: the lines behind the question. Only for a human interviewer, never in AI-only mode. `change`: the diff that a
    question about a commit is about. The candidate may see it, because nobody remembers a commit by its number."""
    if not suggestion.get("question"):
        return _card("The interview is complete", f"<div>{_text(suggestion.get('reason'))}</div>", _GREY)
    area = _AREAS.get(suggestion.get("area"), ("", ""))
    question, _, wants = str(suggestion["question"]).partition(LEAD)
    content = (f'<div style="font-size:16.5px;margin:4px 0 10px">{_text(question)}</div>'
               + (f'<div style="margin:0 0 10px"><b>{LEAD.strip()}</b> {_text(wants)}</div>' if wants else "")
               + f'<div>{_chip(area[0], _BLUE) if area[0] else ""} &nbsp;{_light(_text(suggestion.get("project")))}</div>'
               f'<div style="margin-top:8px"><b>Why now:</b> {_text(suggestion.get("reason"))}</div>')
    if change:
        content += _fold("The change this question is about (the candidate may look at it)",
                         f'<pre style="font-size:12px;line-height:1.45;overflow-x:auto;padding:10px;border-radius:6px;background:rgba(130,130,130,.12);white-space:pre">'
                         + "\n".join(f'<span style="color:{"#1a7f37" if line[:1] == "+" else "#cf222e" if line[:1] == "-" else "inherit"}">{escape(line)}</span>' for line in change.split("\n"))
                         + "</pre>", True)
    if code and not change:
        content += _fold("Show the code behind this question (for the interviewer, not the candidate)",
                         f'<pre style="font-size:12px;line-height:1.45;overflow-x:auto;padding:10px;border-radius:6px;background:rgba(130,130,130,.12);white-space:pre">'
                         f"{escape(code)}</pre>")
    return _card(f"Question {number} of at most 10", content)


_SCORE = re.compile(r"(\d+) of 100 for (correctness|completeness) \((\d+) or more")


def _bars(text):
    """Each score as a bar with its mark, green from the mark on."""
    rows = ""
    for value, name, mark in _SCORE.findall(text):
        colour = _GREEN if int(value) >= int(mark) else _AMBER
        rows += (f'<div style="display:flex;align-items:center;gap:10px;margin:4px 0"><span style="width:96px">{name.capitalize()}</span>'
                 f'<span style="position:relative;display:inline-block;width:200px;height:12px;border-radius:6px;background:rgba({_GREY},.22)">'
                 f'<span style="position:absolute;left:0;top:0;height:12px;border-radius:6px;width:{min(100, int(value))}%;background:rgba({colour},.75)"></span>'
                 f'<span style="position:absolute;left:{min(100, int(mark))}%;top:-3px;height:18px;border-left:2px solid currentColor;opacity:.6"></span></span>'
                 f'<b>{value}</b> <span style="white-space:nowrap">{_light(f"of 100, mark {mark}")}</span></div>')
    return f'<div style="margin:8px 0 10px">{rows}</div>' if rows else ""


def _explained(text):
    """The feedback line by line: scores as bars, and the start of a line up to the colon as its title."""
    first, *rest = [line for line in text.split("\n") if line.strip()] or [""]
    content = f"<div>{_text(first)}</div>"
    for line in rest:
        if line.startswith("Score:"):
            content += _bars(line)
            continue
        title, colon, body = line.partition(": ")
        content += f'<div style="margin-top:8px"><b>{_text(title)}{colon.strip()}</b> {_text(body)}</div>' if colon else f'<div style="margin-top:8px">{_text(line)}</div>'
    return content


def feedback_html(feedback):
    text = re.sub(r"^Turn \d+\.\s*", "", str(feedback.get("assessment") or ""))
    colour, label = next((found for pattern, found in (   # the first line holds the result, the others quote the candidate and the model
        (r"No answer was given", (_GREY, "No answer")),
        (r"Unconfirmed model verdict", (_AMBER, "Not confirmed yet")),
        (r"may differ from the code", (_AMBER, "May differ from the code")),
        (r"conflicts with|explicitly denied", (_RED, "Conflicts with the code")),
        (r"^(?:Explained|Supported)", (_GREEN, "Confirmed by the code")),
        (r"account (?:of their contribution )?is recorded", (_BLUE, "Recorded")),
        (r"leaves the question open", (_BLUE, "Partly right"))) if re.search(pattern, text.partition("\n")[0])), (_AMBER, "Not confirmed"))
    content = _explained(text)
    if feedback.get("follow_up"):
        content += f'<div style="margin-top:8px"><b>Good follow-up:</b> {_text(feedback["follow_up"])}</div>'
    return _card(f"Feedback &nbsp;{_chip(label, colour)}", content, colour)


def notes_html(notes):
    content = ""
    for key, colour, label, meaning in _NOTES:
        entries = _items(notes.get(key))
        progress = [item for item in entries if re.match(r"\d+ of \d+ questions answered", str(item.get("text")))]
        entries = [item for item in entries if item not in progress]
        content += f'<div style="margin:12px 0 2px">{_chip(f"{label}: {len(entries)}", colour)} &nbsp;{_light(meaning)}</div>'
        if entries:
            content += _bullets([_cited(item.get("text"), [part for part in _items(item.get("evidence")) if part.get("type") == "answer"]) for item in entries])
        if progress:
            content += "".join(f'<div style="margin-top:12px"><b>Progress.</b> {_text(item.get("text"))}</div>' for item in progress)
    return _card("Live notes", content)


def _share(value):
    return f"{100 * value:.0f}%" if isinstance(value, (int, float)) else "–"


def report_html(report):
    verdict = report.get("verdict")
    colour, meaning = _VERDICTS.get(verdict, (_GREY, ""))
    content = (f'<div style="background:rgba({colour},.14);border-radius:6px;padding:12px 16px;margin:8px 0">'
               f'<span style="font-size:20px;font-weight:700">{_text(verdict)}</span><br>{_text(meaning)}</div>')
    sentences = _sentences(report.get("summary"))
    if sentences and sentences[0].rstrip(".") == verdict:
        sentences = sentences[1:]   # the box above says it
    answers = [item for item in _items(report.get("heuristics")) if re.fullmatch(r"Turn \d+ answer", str(item.get("name")))]
    sentences = [text for text in sentences if not (answers and text.startswith("Scores for correctness"))]
    projects = _items(report.get("projects"))
    # The list of projects with their verdicts is a table below.
    sentences = [text for text in sentences if not (projects and text.startswith(f"{projects[0].get('name')} ({projects[0].get('verdict')})"))]
    if sentences:
        content += _heading("In short") + _bullets([_text(text) for text in sentences])
    if projects:
        rows = []
        for project in projects:
            history = project.get("ownership") or {}
            own = (f"{_text(history.get('candidate_commits'))} of {_text(history.get('commits'))} commits, {_share(history.get('line_share'))} of the lines"
                   if history.get("commits") else "–")
            rows.append((f"<b>{_text(project.get('name'))}</b><br>{_light(_text(project.get('repo') or 'no repository supplied'))}",
                         _chip(project.get("verdict"), _VERDICTS.get(project.get("verdict"), (_GREY,))[0]), own, _light(references(project.get("evidence"), 3)) or "–"))
        content += _heading("Projects") + _table(("Project", "Verdict", "Candidate's share", "Evidence"), rows)
    if answers:
        content += _heading("Answers", "how well each one matches the code and answers the question") + _table(("Turn", "Scores", "Result"), [
            (f"<b>{_text(item['name'].split()[1])}</b>", _bars(str(item.get("raw_value"))),
             _chip(item.get("verdict"), {"Confirmed": _GREEN, "Conflicts with the code": _RED}.get(item.get("verdict"), _AMBER))) for item in answers], ("50px", "430px"))
    skills = report.get("skills") or {}
    content += _heading("Skills", "0 to 4 dots; “not shown” means no answer confirmed it, not that the skill is missing")
    content += _table(("Area", "Level", "Evidence"), [(f"<b>{name}</b><br>{_light(question)}", _level((skills.get(area) or {}).get("level")),
                                                       references((skills.get(area) or {}).get("evidence")) or "–")
                                                      for area, (name, question) in _AREAS.items() if area != "job_fit"], ("210px", "210px"))
    fit = _items(report.get("job_fit"))
    if fit:
        content += _heading("Fit for the role") + _table(("Requirement", "Level", "Evidence"), [
            (_requirement(item.get("requirement")), _level(item.get("level")),
             references([part for part in _items(item.get("evidence")) if part.get("type") != "job_description"], 3) or "–") for item in fit], ("45%", "190px"))
    conflicts = _items(report.get("conflicts"))
    if conflicts:
        content += _heading("Answers that conflict") + _bullets([_cited(item.get("text"), item.get("evidence")) for item in conflicts])
    claims = [(project, claim) for project in projects for claim in _items(project.get("claims"))]
    if claims:
        content += _fold(f"Résumé claims ({len(claims)})", _table(("Project", "Status", "Claim"), [
            (_text(project.get("name")), _chip(*_CLAIMS.get(claim.get("status"), (_GREY, claim.get("status"), ""))[1::-1]), _text(claim.get("claim")))
            for project, claim in claims], ("160px", "110px")))
    numbers = _items(report.get("heuristics"))
    if numbers:
        content += _fold(f"How it was decided: every number and threshold ({len(numbers)})", _table(("Check", "Value", "Threshold", "Result", "Where from"), [
            tuple(_light(_text(item.get(key))) for key in ("name", "raw_value", "threshold", "verdict", "source")) for item in numbers]))
    return _card("Final report", content, colour)


def ranking_html(ranking):
    rows = []
    for number, entry in enumerate(_items(ranking.get("ranking")), 1):
        points = [part.strip() for part in str(entry.get("reason") or "").split("; ") if part.strip()]
        rows.append((f"<b>{number}</b>", f"<b>{_text(entry.get('candidate'))}</b>", _bullets([_text(point) for point in points])))
    return _card("Ranking, best fit first", _table(("Place", "Candidate", "Why"), rows, ("50px", "150px")))


def code_behind(suggestion, folders, limit=60):
    """The cited lines with their numbers, read from the committed version of the repository, or an empty text."""
    import subprocess

    for item in _items(suggestion.get("evidence")):
        folder = folders.get(item.get("repo"))
        if folder is None:
            continue
        if item.get("type") == "code":
            shown = subprocess.run(["git", "-C", folder, "show", f"HEAD:{item['path']}"], capture_output=True, timeout=5)
            lines = shown.stdout.decode("utf-8", "replace").split("\n") if shown.returncode == 0 else []
            first, last = item["start_line"], min(item["end_line"], item["start_line"] + limit - 1, len(lines))
            if lines:
                return f"{item['repo']}/{item['path']}\n\n" + "\n".join(f"{number:5}  {lines[number - 1]}" for number in range(first, last + 1))
        if item.get("type") == "commit":
            shown = subprocess.run(["git", "-C", folder, "show", "--no-color", "--no-ext-diff", "--no-textconv", "--format=commit %h, %as: %s", "--stat", "-p", "-U2", item["commit"]],
                                   capture_output=True, timeout=5)
            if shown.returncode == 0:
                lines = shown.stdout.decode("utf-8", "replace").split("\n")
                return "\n".join(line[:200] for line in lines[:limit]) + ("\n…" if len(lines) > limit else "")
    return ""


def change_behind(suggestion, folders, limit=60):
    """The part of the commit that the question names, without the commit message, which can tell the answer."""
    import subprocess

    item = next((item for item in _items(suggestion.get("evidence")) if item.get("type") == "commit"), None)
    folder = folders.get(item.get("repo")) if item else None
    question = str(suggestion.get("question"))
    if folder is None or str(item["commit"])[:8] not in question:
        return ""
    shown = subprocess.run(["git", "-C", folder, "show", "--no-color", "--no-ext-diff", "--no-textconv", "--format=", "-p", "-U3", item["commit"]], capture_output=True, timeout=5)
    for part in re.split(r"(?m)^(?=diff --git )", shown.stdout.decode("utf-8", "replace") if shown.returncode == 0 else ""):
        path = re.search(r"(?m)^\+\+\+ b/(.+)$", part)
        if path and any(path[1] == word or path[1].endswith("/" + word) for word in re.findall(r"[\w./-]+\.\w+", question)):
            lines = part[part.index("@@"):].rstrip("\n").split("\n") if "@@" in part else []
            return f"{path[1]}\n\n" + "\n".join(line[:200] for line in lines[:limit]) + ("\n…" if len(lines) > limit else "")
    return ""


def show(html):
    """Display in a notebook. Without one, or on any problem, nothing happens: the harness prints the text anyway."""
    try:
        from IPython import get_ipython
        from IPython.display import HTML, display
        if get_ipython() is not None:
            display(HTML(html))
    except Exception:   # a display problem must never end an interview
        pass
