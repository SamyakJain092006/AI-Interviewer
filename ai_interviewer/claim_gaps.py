"""Find résumé claims that the repository does not back up, and turn each into something to ask about.

Four fixed checks, with no model:
1. A technology the résumé says was used, with no trace in the code, the configuration or the history.
2. A licence or package file that names someone else as the author.
3. A measured figure that no committed file or build result contains.
4. In a team project, a claimed part whose code was mostly committed by other people.

A gap is a question to ask, never a verdict. It cannot make anyone "Not Author".
"""

from dataclasses import dataclass
import json
from pathlib import PurePosixPath
import re

from .ownership import MAJORITY, _MATERIAL, _identity_key, _plain_name, compare_names, contact
from .preparation import ResumeClaim
from .repository import GitReadError
from .retrieval import SourceExcerpt

# name in the résumé -> what any use of it leaves in a repository
_IN_CODE = {
    "Redis": r"redis|jedis|lettuce", "JWT": r"jwt|jsonwebtoken|json web token|jose", "OAuth": r"oauth", "GraphQL": r"graphql|gql",
    "gRPC": r"grpc|tonic", "Kafka": r"kafka|sarama", "RabbitMQ": r"rabbit|amqp|pika|lapin", "Celery": r"celery", "MongoDB": r"mongo",
    "PostgreSQL": r"postgres|psycopg|asyncpg|pgx|pgvector|'pg'|\"pg\"|\bjsonb\b|\btimestamptz\b|plpgsql|::text|vector_(cosine|l2|ip)_ops|\bbigserial\b", "MySQL": r"mysql|mariadb", "SQLite": r"sqlite", "Firebase": r"firebase|firestore",
    "Elasticsearch": r"elastic", "Cassandra": r"cassandra", "DynamoDB": r"dynamo", "Neo4j": r"neo4j", "Supabase": r"supabase",
    "Prisma": r"prisma", "SQLAlchemy": r"sqlalchemy", "Hibernate": r"hibernate|javax\.persistence|jakarta\.persistence",
    "WebSocket": r"websocket|tungstenite|socket\.io|ws://|wss://", "WebRTC": r"webrtc|rtcpeer", "Socket.IO": r"socket\.?io", "bcrypt": r"bcrypt",
    "React": r"react", "Angular": r"angular", "Vue": r"vue", "Svelte": r"svelte", "Next.js": r"next", "Redux": r"redux",
    "Tailwind": r"tailwind", "Express": r"express", "Flask": r"flask", "Django": r"django", "FastAPI": r"fastapi",
    "Spring Boot": r"springframework|spring-boot", "Spring": r"spring", "TensorFlow": r"tensorflow", "PyTorch": r"torch", "Keras": r"keras",
    "scikit-learn": r"sklearn|scikit", "OpenCV": r"cv2|opencv", "pandas": r"pandas", "NumPy": r"numpy", "Spark": r"spark",
    "Airflow": r"airflow", "LangChain": r"langchain", "OpenAI": r"openai", "Hugging Face": r"transformers|hugging", "Stripe": r"stripe",
    "OpenMP": r"omp", "MPI": r"mpi", "CUDA": r"cuda", "OpenGL": r"opengl|glfw|glad|glut", "Protobuf": r"proto|prost",
    "Selenium": r"selenium", "Cypress": r"cypress", "Playwright": r"playwright", "Jest": r"jest", "pytest": r"pytest",
    "JUnit": r"junit", "Docker Compose": r"services:", "Docker": r"^\s*FROM\s|docker",
}
# These can live outside the repository, so finding nothing leaves the claim open.
_OUTSIDE = {
    "Kubernetes": r"kubernetes|k8s|kubectl|apiVersion:|helm", "AWS": r"aws|boto|amazonaws|lambda_handler", "Azure": r"azure",
    "GCP": r"gcp|gcloud|googleapis|google\.cloud", "Google Cloud": r"gcp|gcloud|googleapis|google\.cloud", "Terraform": r"terraform",
    "Ansible": r"ansible", "Jenkins": r"jenkins|pipeline \{", "GitHub Actions": r"runs-on:", "Nginx": r"nginx", "Heroku": r"heroku|^web:",
    "Vercel": r"vercel", "Netlify": r"netlify", "Prometheus": r"prometheus", "Grafana": r"grafana",
}
_TECHNOLOGIES = _IN_CODE | _OUTSIDE
# "no Flask", "instead of Redis", "Redis-like", "such as JUnit were not allowed": the claim is not that it was used.
_NOT_USED = re.compile(r"\b(?:no|not|never|without|avoid\w*|instead|rather|unlike|like|than|similar|inspired|such as|replac\w*|"
                       r"clone|alternative|allowed|compatible|from scratch)\b|-(?:like|style|free|compatible|inspired)\b", re.I)
_PROSE = re.compile(r"(?:^|/)(?:docs?|documentation)/|\.(?:md|markdown|rst|adoc)$|(?:^|/)(?:readme|licen[cs]e|copying|notice|"
                    r"changelog|changes|history|todo|roadmap)[^/]*$", re.I)
_COMMENT = ("#", "//", "/*", "*", "<!--", ";", "--")
_PLANNED_HEADING = re.compile(r"\b(?:to[ -]?dos?|roadmap|planned|plans?|future|next steps?|not (?:yet )?(?:done|implemented|finished)|"
                              r"ideas?|later|wish ?list|coming soon|upcoming|missing)\b", re.I)
_PLANNED_LINE = re.compile(r"^\s*(?:[-*+]\s*)?\[ \]|\b(?:not (?:yet )?(?:implemented|done|finished|supported|built|added)|planned|"
                           r"to[ -]?do|coming soon|not yet|in future|future work)\b", re.I)
_COPYRIGHT = re.compile(r"copyright\s+(?:\(c\)|©|&copy;)?\s*(?:\d{4}(?:\s*[-–,]\s*(?:\d{4}|present))*)?,?\s*(?:by\s+)?([^\n<(]{2,60})", re.I)
_NOBODY = re.compile(r"\[|<|\{|\b(?:authors?|contributors|holders?|owner|foundation|name|notice|your|all rights|project|license[ds]?|"
                     r"law|and|or|the|inc|ltd|llc|corp\w*|university|institute|college|team|club|lab)\b", re.I)
_FIGURE = re.compile(r"(?<![\w./])(?:\d[\d,]*(?:\.\d+)?)\s*(?:%|percent\b|x\b(?= (?:faster|slower|speed|better|less|more|improvement))|"
                     r"times (?:faster|slower|better)|(?:ms|milliseconds|seconds)\b|(?:k|thousand|million|billion)?\s*(?:\w+/(?:s|sec|second)\b|"
                     r"(?:requests|reads|writes|queries|messages|operations|ops|users|downloads|transactions|records)\b))", re.I)
# "Built the complete backend" claims the whole project. "Built the search" claims a part.
_WHOLE = re.compile(r"\b(?:complete|entire|whole|full|all (?:of )?the|single-handed\w*|solo|alone|by myself|from scratch)\b", re.I)
_ABOUT_TESTS = re.compile(r"\b(?:tests?|testing|coverage)\b", re.I)
OTHERS_SHARE = 0.25   # below this share of the matching lines, a claimed part counts as mostly committed by others
MIN_CLAIM_LINES = 8   # fewer matching lines than this say nothing about who built a part
_CONCEDED = re.compile(
    r"\b(?:I|we)(?:.ve| have)? (?:actually |honestly |really )?(?:did not|didn.t|have not|haven.t|never|not) (?:\w+ ){0,3}?"
    r"(?:implement|add|buil[dt]|finish|use|deploy|measure|do|done|get|got|wr[io]te|written|start)\w*"
    r"|\bnot (?:actually |really )?(?:implemented|built|done|finished|there|added|in the (?:code|repo\w*|project))(?: yet)?\b"
    r"|\b(?:only|just|still) (?:a plan|planned|an idea|on (?:the|my) (?:list|roadmap)|to[- ]?do)\b"
    r"|\b(?:it|that|this)(?:.s| is| was) (?:only |just |still )?(?:planned|a plan|an idea|a to[- ]?do)\b", re.I)


@dataclass(frozen=True)
class ClaimGap:
    kind: str                # planned, absent, open, credit, team, figure, language or missing
    topics: tuple[str, ...]
    claims: tuple            # the ResumeClaim objects it concerns
    text: str                # one plain sentence for the brief
    excerpt: SourceExcerpt | None   # the committed lines behind it, when there are any
    raw: str = ""            # what was measured, for the heuristics list

    whole: bool = False      # team: the claim covers the whole project

    @property
    def contradicted(self):
        return self.kind in {"planned", "absent"} or (self.kind == "team" and self.whole)

    def headline(self):
        """A few words for the summary of the brief. The full sentence and its evidence are in the statements."""
        topics = _join(self.topics)
        place = self.excerpt.source.path if self.excerpt is not None else "the repository"
        return {"planned": f"{place} lists {topics} as not done", "absent": f"no trace of {topics}", "open": f"nothing supplied shows {topics}",
                "credit": f"{place} names {topics} as {'the copyright holder' if _PROSE.search(place) else 'its author'}", "team": "teammates committed most of a claimed part",
                "figure": f"nothing supplied shows the figure \"{topics}\"", "language": f"the résumé lists {topics}, the code is {self.raw}",
                "missing": f"{place} uses {topics}, which is not committed"}[self.kind]

    def questions(self, project):
        topics = _join(self.topics)
        if self.kind == "credit":
            place = self.excerpt.source.path
            return (f"In {project}, {place} names {topics}, not you. Which parts did you write yourself, and which came from there?",
                    f"Which part of {project} would not exist without you, and what was the hardest thing about it?")
        if self.kind == "team":
            return (f"Your résumé says: \"{_short(self.claims[0].text)}\". In {project}, other people committed most of that code, "
                    f"for example {self.excerpt.source.path}. Which parts of it did you write yourself?",
                    f"How did your team split the work on {project}, and what did you decide yourself?")
        if self.kind == "figure":
            return (f"Your résumé gives the figure \"{topics}\" for {project}. How did you measure it, on what machine and with what input?",
                    f"What would someone have to run in {project} to see \"{topics}\" for themselves?")
        if self.kind == "language":
            return (f"Your résumé lists {topics} for {project}, but the repository is written in {self.raw}. Is this the same project, and which parts did you write?",
                    f"What would be hardest about moving {project} from {self.raw} to {self.topics[0]}?")
        if self.kind == "missing":
            place = self.excerpt.source.path
            return (f"In {project}, {place} uses {topics}, which is not in the repository. What does it contain, and where is it now?",
                    f"Take one part of {self.topics[0]} that you wrote. How does it work, step by step?")
        found = (f"{self.excerpt.source.path} lists {'it' if len(self.topics) == 1 else 'them'} as not done yet"
                 if self.kind == "planned" else "I could not find it in the repository" if len(self.topics) == 1
                 else "I could not find them in the repository")
        return (f"Your résumé says you used {topics} in {project}, but {found}. What did you actually build, and where is it?",
                f"If you added {self.topics[0]} to {project} now, which file would change first, and what could go wrong?")

    def result(self, answer, paths):
        """One plain sentence on the answer. It repeats what was checked and accuses nobody."""
        topics = _join(self.topics)
        if self.kind == "credit":
            return (f"The candidate's account is recorded. {self.excerpt.source.path} names {topics}, "
                    "so the repository alone cannot show who wrote the project.")
        if self.kind == "team":
            return (f"The candidate's account is recorded. {self.raw}, so the history alone does not show this part as theirs.")
        if self.kind == "figure":
            return f"The candidate's account is recorded. No committed file or build result shows the figure \"{topics}\"."
        if self.kind == "language":
            return f"The candidate's account is recorded. The résumé lists {topics}, and the repository is written in {self.raw}."
        if self.kind == "missing":
            return f"The candidate's account is recorded. {self.excerpt.source.path} uses {topics}, which is not committed, so the code cannot confirm it."
        if _CONCEDED.search(answer):
            return f"The candidate says this part is not built, which agrees with the repository. The résumé claims {topics}."
        named = next((path for path in sorted(paths, key=len, reverse=True)
                      if len(PurePosixPath(path).stem) > 2 and re.search(rf"(?<![\w/]){re.escape(PurePosixPath(path).name)}(?!\w)", answer, re.I)),
                     None)
        if named is not None:
            return f"The answer points to {named}, but no committed code there or elsewhere shows {topics}."
        where = "is listed as not done" if self.kind == "planned" else "was not found in the repository"
        return f"The answer does not say where {topics} can be seen. It {where}." if len(self.topics) == 1 else (
            f"The answer does not say where {topics} can be seen. They {where.replace('is ', 'are ').replace('was ', 'were ')}.")

    def reason(self, project):
        return {"planned": f"The résumé claims {_join(self.topics)}, and the project's own notes list {'it' if len(self.topics) == 1 else 'them'} as not done.",
                "absent": f"The résumé claims {_join(self.topics)}, and nothing in {project} or its history shows {'it' if len(self.topics) == 1 else 'them'}.",
                "open": f"The résumé claims {_join(self.topics)}, and {project} does not show {'it' if len(self.topics) == 1 else 'them'}.",
                "team": f"The résumé claims a part of {project} that other people mostly committed.",
                "credit": f"{project} names someone else as its author, so this asks what the candidate wrote.",
                "figure": "The résumé gives a measured figure that nothing supplied can confirm.",
                "language": f"The résumé and the repository of {project} name different languages.",
                "missing": f"The code of {project} depends on a part that is not committed."}[self.kind]


def _join(items):
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} and {items[-1]}"


def _clauses(text):
    """Split at sentence ends, semicolons and colons, never inside a name such as Node.js."""
    return re.split(r"[;:]|\.(?=\s|$)", text)


def claimed_technologies(text):
    """The technologies a claim says were used, in reading order."""
    found = {}
    for clause in _clauses(text):
        if _NOT_USED.search(clause):
            continue
        for name in _TECHNOLOGIES:
            flags = 0 if name in {"React", "Express", "Spring", "Spark", "Flask", "Vue", "Celery", "Stripe", "Jest", "MPI", "Cypress"} else re.I
            match = re.search(rf"(?<![\w.-]){re.escape(name)}(?:s|DB|\.js)?(?![\w+-])", clause, flags)
            if match:
                found[name] = text.index(clause) + match.start()
    names = sorted(found, key=found.get)
    return [name for name in names if not any(name != other and name in other for other in names)]


def _heading_above(lines, number):
    return next((line for line in reversed(lines[:number - 1]) if re.match(r"\s*#{1,6}\s|\s*[=-]{3,}\s*$", line)), "")


def _trace(repository, name):
    """(code or configuration shows it, the line that lists it as not done, whether only words mention it)."""
    pattern = _TECHNOLOGIES[name]
    snapshot, planned, prose = repository.snapshot, None, False
    # A file name such as Dockerfile or k8s/ is a trace too.
    token = re.compile(re.escape(name.split()[0].casefold()) + ("|k8s" if name == "Kubernetes" else ""))
    names, limit = snapshot.source_paths()
    if limit is not None:
        raise GitReadError(limit)
    if any(token.search(path.casefold()) and not _PROSE.search(path) for path in names):
        return True, None, False
    mention = re.compile(rf"{pattern}|{re.escape(name)}", re.I)
    for path in snapshot.search(f"{pattern}|{re.escape(name)}"):
        source = snapshot.read_source(path)
        if source is None:   # too large or not text: do not claim to know
            return True, None, False
        for number, line in enumerate(source.lines, 1):
            if not mention.search(line):
                continue
            if not _PROSE.search(path):
                if not line.lstrip().startswith(_COMMENT) or re.match(r"\s*#\s*include\b", line):
                    return True, None, False
                prose = True   # only a comment speaks of it, so the claim stays open
                continue
            prose = True
            if planned is None and (_PLANNED_LINE.search(line) or (re.match(r"\s*[-*+]\s", line)
                                    and _PLANNED_HEADING.search(_heading_above(source.lines, number)))):
                planned = SourceExcerpt(source, number, number, line)
    return False, planned, prose


def _technology_gaps(project, claims, excerpt_for):
    repository, checked, missing = project.repository, {}, {}
    for claim in claims:
        for name in claimed_technologies(claim.text):
            try:
                if name not in checked:
                    used, planned, prose = _trace(repository, name)
                    if not used and planned is None and not prose:
                        # Removed code still counts as having been built.
                        used = any(not _PROSE.search(path) for path in repository.snapshot.search_history(_TECHNOLOGIES[name]))
                    checked[name] = used, planned, prose
            except GitReadError:
                checked[name] = True, None, False
            used, planned, prose = checked[name]
            if used:
                continue
            kind = "planned" if planned else "open" if name in _OUTSIDE or prose or not repository.history.complete else "absent"
            missing.setdefault(kind, []).append((name, claim, planned))
    gaps = []
    for kind in ("planned", "absent", "open"):
        found = missing.get(kind, [])
        if not found:
            continue
        topics = tuple(dict.fromkeys(name for name, _, _ in found))
        concerned = tuple(dict.fromkeys(claim for _, claim, _ in found))
        excerpt = found[0][2] or excerpt_for(concerned[0].text)
        if kind == "planned":
            text = " ".join(f"The résumé claims {name}, but {planned.source.path} line {planned.first} lists it as not done: "
                            f"\"{' '.join(planned.text.split())[:160]}\"." for name, _, planned in found)
        else:
            text = (f"The résumé claims {_join(topics)}. No committed code or configuration"
                    + (" and no earlier commit" if kind == "absent" else "") + f" shows {'it' if len(topics) == 1 else 'them'}.")
        gaps.append((ClaimGap(kind, topics, concerned, text, excerpt, "0 matching lines outside comments and documentation"),
                     [planned for _, _, planned in found if planned]))
    return gaps


def candidate_names(resume_text, urls):
    """The name on the résumé, the e-mail alias and the account that holds the repository."""
    name, emails, _ = contact(resume_text)
    emails = sorted(email.split("@", 1)[0] for email in emails)
    owners = [parts[-2] for url in urls if len(parts := url.rstrip("/").split("/")) >= 2]
    return [name, *emails, *owners]


_TESTS_CLAIMED = re.compile(r"(?<![\w.,])(\d{1,6})\s+(?:[A-Za-z][\w.-]*\s+){0,4}?tests?\b(?!\s+(?:cases?\s+)?(?:bot|suite|runner)\b)", re.I)
# How test runners print their total: unittest, node:test, pytest and Jest, cargo, Maven, CTest.
_TESTS_RUN = (r"^Ran (\d+) tests? in ", r"^(?:#|\u2139) tests (\d+)\s*$", r"^=+ (?:\d+ failed, )?(\d+) passed\b", r"^Tests:.*?(\d+) total\s*$",
              r"^(\d+) passed, \d+ failed\s*$", r"^test result: \w+\. (\d+) passed;", r"^\[?(?:INFO\] )?Tests run: (\d+), .*[^s]\s*$",
              r"tests failed out of (\d+)\s*$")


def recorded_tests(build):
    """(number of tests, the log line) when the supplied logs agree on one total, else None."""
    found = {}
    for line in _build_text(build).splitlines():
        for pattern in _TESTS_RUN:
            match = re.search(pattern, line.strip())
            if match:
                found.setdefault(int(match.group(1)), line.strip()[:200])
    return next(iter(found.items())) if len(found) == 1 else None


def test_counts(claims, build):
    """For each claim with a number of tests: (claim, claimed, recorded, log line)."""
    recorded = recorded_tests(build)
    if recorded is None:
        return []
    return [(claim, int(match.group(1)), *recorded) for claim in claims if (match := _TESTS_CLAIMED.search(claim.text))]


def _credits(repository):
    """(name, cited line) for each author the project's own top-level files give."""
    names, _ = repository.snapshot.source_paths()
    # A package file says more than a licence line, so it comes first.
    for path in sorted((path for path in names if "/" not in path), key=lambda path: (_PROSE.search(path) is not None, path)):
        name = path.casefold()
        if re.match(r"(?:licen[cs]e|copying|notice)\b", name):
            pattern = _COPYRIGHT
        elif name == "package.json":
            pattern = re.compile(r"\"author\"\s*:\s*(?:\{\s*\"name\"\s*:\s*)?\"([^\"<(]{2,60})")
        elif name in {"cargo.toml", "pyproject.toml", "setup.py", "setup.cfg"}:
            pattern = re.compile(r"\bauthors?\s*=\s*\[?\s*(?:\{\s*name\s*=\s*)?[\"']([^\"'<(]{2,60})")
        else:
            continue
        try:
            source = repository.snapshot.read_source(path)
        except GitReadError:
            continue
        for number, line in enumerate(source.lines[:200] if source else (), 1):
            match = pattern.search(line)
            person = re.sub(r"\s*(?:,|\band\b|&)\s*(?:the\s+|other\s+)*(?:[\w.-]+\s+){0,3}(?:contributors|authors|others)\b.*$", "",
                            match.group(1), flags=re.I).strip(" .,;:-*/") if match else ""
            if person and not _NOBODY.search(person) and re.search(r"[^\W\d_]{2}", person):
                yield person, SourceExcerpt(source, number, number, line)
                break


def _credit_gap(project, candidate_names):
    own = {_identity_key(name) for name in candidate_names if name}
    others = {}
    for person, excerpt in _credits(project.repository):
        key = _identity_key(_plain_name(person))
        if any(compare_names(_plain_name(person), name) for name in candidate_names if name) or any(
                key == name or (len(key) > 3 and len(name) > 3 and (key in name or name in key)) for name in own):
            return None   # the candidate is named, alone or with others
        others.setdefault(person, excerpt)
    if not others:
        return None
    person, excerpt = next(iter(others.items()))
    role = "as the copyright holder" if _PROSE.search(excerpt.source.path) else "as the author"
    text = f"{excerpt.source.path} names {person} {role}, not the candidate."
    try:
        about = json.loads(excerpt.source.text).get("description") if excerpt.source.path == "package.json" else None
    except (ValueError, AttributeError):
        about = None
    if isinstance(about, str) and about.strip():
        text += f" It describes the code as \"{' '.join(about.split())[:160]}\"."
    text += " This can have an innocent reason, such as a template or a teammate, so ask about it."
    return ClaimGap("credit", (person,), (), text, excerpt, f"{len(others)} other name(s), candidate not named")


def _figure_gap(claims, build):
    for claim, claimed, recorded, line in test_counts(claims, build):
        if recorded != claimed:
            return ClaimGap("figure", (f"{claimed} tests",), (claim,), f"The résumé says {claimed} tests, and the supplied log says "
                            f"\"{line}\". The run may cover only a part, so ask.", None, f"{recorded} in the log")
    build_text = _build_text(build)
    for claim in claims:
        for match in _FIGURE.finditer(claim.text):
            figure = " ".join(match.group().split())
            digits = re.match(r"[\d,.]+", figure).group().rstrip(".,")
            forms = {digits, digits.replace(",", "")}
            if any(re.search(rf"(?<![\d.,]){re.escape(form)}(?![\d]|[.,]\d)", build_text) for form in forms):
                continue
            seen = ("The build and run output do not show it" if build_text and build.get("status") == "success"
                    else "The recorded build failed, so there is no run to compare it with" if build.get("status") == "failure"
                    else "There is no run output to compare it with")
            return ClaimGap("figure", (figure,), (claim,), f"The résumé gives the figure \"{figure}\" ({claim.text.rstrip('.')}). "
                            f"{seen}, so ask how it was measured.", None, "not in the build or run output")
    return None


def _short(text, limit=110):
    """The start of a claim, cut at a word, for use inside a question."""
    text = " ".join(text.replace('"', "'").split()).rstrip(".")
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0].rstrip(",;:(") + "…"


@dataclass(frozen=True)
class ClaimShare:
    """How many lines of the code that best matches a claim come from the candidate's commits."""
    claim: object
    own: int
    total: int
    others: tuple[str, ...]
    excerpt: SourceExcerpt   # the matching function with the smallest share

    @property
    def share(self):
        return self.own / self.total


def claim_shares(project, claims, excerpts_for):
    """One entry per claim about building something, for projects with commits by the candidate and by others."""
    details, shares = project.ownership, []
    if details is None or not details.matched or details.possible or len(details.matched) == len(details.commits) or not details.complete_history:
        return []
    own, names, blamed = {entry.commit for entry in details.matched}, {entry.commit: entry.author_name for entry in details.commits}, {}
    for claim in claims:
        if not _MATERIAL.search(claim.text) or _ABOUT_TESTS.search(claim.text):
            continue
        parts, others = [], []
        for excerpt in excerpts_for(claim.text):
            source = excerpt.source
            try:
                if source.path not in blamed:
                    blamed[source.path] = project.repository.snapshot.blame_lines(source, timeout=5.0)
            except GitReadError:
                parts = []
                break
            commits = [blamed[source.path][number] for number in range(excerpt.first, excerpt.last + 1)]
            parts.append((sum(commit in own for commit in commits), len(commits), excerpt))
            others += [names.get(commit, "") for commit in commits if commit not in own]
        total = sum(size for _, size, _ in parts)
        if total >= MIN_CLAIM_LINES:
            lowest = min(parts, key=lambda part: (part[0] / part[1], -part[1]))[2]
            people = tuple(name for name in sorted(set(others), key=lambda name: (-others.count(name), name)) if name)
            shares.append(ClaimShare(claim, sum(count for count, _, _ in parts), total, people, lowest))
    return shares


def claimed_parts_are_own(shares, claims):
    """A team member who claims only their own part: every checked claim is mostly their lines, and none covers it all."""
    return (bool(shares) and all(item.share >= MAJORITY for item in shares)
            and not any(whole_claim(claim.text) for claim in claims))


def whole_claim(text):
    return bool(_WHOLE.search(text) and _MATERIAL.search(text))


def _team_gap(project, shares):
    details = project.ownership
    small = [item for item in shares if item.share < OTHERS_SHARE]
    whole = [item for item in shares if whole_claim(item.claim.text) and (details.line_share or 0) < 0.5
             and (details.commit_share or 0) < 0.5]
    if not small and not whole:
        return None
    lines = []
    for item in small:
        if item not in whole:
            lines.append(f"The résumé says \"{_short(item.claim.text)}\". Of the {item.total} lines that match it best, {item.own} come from the "
                         f"candidate's commits. The others were committed by {_join(item.others[:3])}.")
    for item in whole:
        lines.append(f"The résumé says \"{_short(item.claim.text)}\", but {len(details.matched)} of {len(details.commits)} commits and "
                     f"{details.line_share:.0%} of the current lines are the candidate's.")
    lines.append("Pair work or a shared computer can explain this, so ask.")
    # Ask about the part with the smallest share. A claim on everything is the wider, less precise question.
    chosen = min([item for item in small if item not in whole] or whole, key=lambda item: item.share)
    concerned = tuple(dict.fromkeys(item.claim for item in [chosen, *small, *whole]))
    return ClaimGap("team", chosen.others[:3], concerned, " ".join(lines), chosen.excerpt,
                    f"{chosen.own} of the {chosen.total} lines that match this claim best come from the candidate's commits",
                    bool(whole))


def _build_text(build):
    text = ""
    for key in ("build_log_path", "run_output_path"):
        try:
            with open(build[key], encoding="utf-8", errors="replace") as log:
                text += log.read(262144)
        except (KeyError, OSError, TypeError):
            continue
    return text


_LANGUAGE_NAMES = {".py": "Python", ".rs": "Rust", ".go": "Go", ".java": "Java", ".kt": "Kotlin", ".cs": "C#", ".rb": "Ruby",
                   ".js": "JavaScript", ".jsx": "JavaScript", ".mjs": "JavaScript", ".ts": "TypeScript", ".tsx": "TypeScript",
                   ".c": "C", ".cc": "C++", ".cpp": "C++", ".cxx": "C++", ".hpp": "C++", ".hh": "C++", ".hxx": "C++", ".ipynb": "Python"}


def _language_gap(project):
    """The line under the project's title names only languages that no committed file is written in."""
    stack = getattr(project.match, "stack", "")
    named = [name for name in dict.fromkeys(_LANGUAGE_NAMES.values())
             if re.search(rf"(?<![\w+#.-]){re.escape(name)}(?:\d\d)?(?![\w+#-]|\.\w)", stack)]
    paths, limit = project.repository.snapshot.source_paths()
    written = [path for path in paths if PurePosixPath(path.casefold()).suffix in _LANGUAGE_NAMES]
    used = list(dict.fromkeys(_LANGUAGE_NAMES[PurePosixPath(path.casefold()).suffix] for path in written))
    # C and C++ share headers and are often named for each other.
    if limit is not None or not named or not used or set(named) & set(used) or {"C", "C++"} & set(named) and {"C", "C++"} & set(used):
        return None
    source = next((source for source in project.repository.sources if source.path in written and source.lines), None)
    if source is None:
        return None
    line = next(index for index, text in enumerate(source.lines, 1) if text.strip()) if any(text.strip() for text in source.lines) else 1
    quote = next(row for row in stack.splitlines() if re.search(rf"(?<![\w+#.-]){re.escape(named[0])}", row)).strip()
    return ClaimGap("language", tuple(named), (ResumeClaim(quote, quote),), f"The résumé lists {_join(named)} for this project (\"{_short(quote)}\"), and the repository is "
                    f"written in {_join(used)}. It may be a rewrite or another project, so ask.",
                    SourceExcerpt(source, line, line, source.lines[line - 1]), _join(used))


# How code names another file of the same project. Only paths that can point nowhere else are looked at.
_LOCAL_IMPORT = {".js": r"""(?:from|require\(|import)\s*['"](\.{1,2}/[^'"]+)['"]""", ".go": r'^\s*(?:import\s+)?(?:[\w.]+\s+)?"([^"]+)"\s*$',
                 ".rs": r"^\s*(?:pub(?:\([^)]*\))?\s+)?mod\s+(\w+)\s*;"}
_LOCAL_IMPORT.update(dict.fromkeys((".jsx", ".ts", ".tsx", ".mjs"), _LOCAL_IMPORT[".js"]))
_MADE_BY_TOOLS = re.compile(r"generated|\bgen\b|\.pb|_pb2?|dist|build|out/|target|\.d$|config|version|bindings", re.I)


def _missing_gap(project):
    """A module that the committed code imports from its own project and that is not committed."""
    paths, limit = project.repository.snapshot.source_paths()
    if limit is not None:
        return None
    known, folders = {path.casefold() for path in paths}, {parent.as_posix().casefold() for path in paths for parent in PurePosixPath(path).parents}
    module = next((match[1] for source in project.repository.sources if PurePosixPath(source.path).name == "go.mod"
                   and (match := re.search(r"(?m)^module\s+(\S+)", source.text))), project.repository.snapshot.repo)
    if "go.mod" in known and module == project.repository.snapshot.repo:
        try:   # go.mod is no source file for the questions, but it names the module
            text = project.repository.snapshot.read_source("go.mod").text
        except (GitReadError, AttributeError):
            return None
        module = match[1] if (match := re.search(r"(?m)^module\s+(\S+)", text)) else module
    for source in project.repository.sources:
        file = PurePosixPath(source.path)
        pattern = _LOCAL_IMPORT.get(file.suffix.casefold())
        if pattern is None or _PROSE.search(source.path) or re.search(r"(?:^|/)(?:tests?|examples?|fixtures?|vendor|node_modules)/", source.path, re.I):
            continue
        for number, line in enumerate(source.lines, 1):
            match = re.search(pattern, line)
            if match is None or line.lstrip().startswith(_COMMENT) or _MADE_BY_TOOLS.search(match[1]):
                continue
            name = match[1]
            if file.suffix == ".go":
                if name.casefold().split("/")[0] != module.casefold().split("/")[0] or not name.casefold().startswith(module.casefold() + "/"):
                    continue
                if name[len(module) + 1:].casefold() in folders:
                    continue
            elif file.suffix == ".rs":
                if number > 1 and "#[" in source.lines[number - 2] or not re.match(r"(?:pub|mod)", line):   # cfg, path and nested modules
                    continue
                if file.name not in {"main.rs", "lib.rs", "mod.rs"}:
                    continue   # another file can be a leftover that no build reads
                base = file.parent
                if any((base / option).as_posix().casefold() in known for option in (f"{name}.rs", f"{name}/mod.rs")):
                    continue
            else:
                parts = list(file.parent.parts)
                for part in name.split("?", 1)[0].split("/"):
                    if part == "..":
                        if not parts:
                            break
                        parts.pop()
                    elif part != ".":
                        parts.append(part)
                target = "/".join(parts).casefold()
                stem = re.sub(r"\.[cm]?jsx?$", "", target)
                if any(path == target or path.startswith((target + ".", target + "/", stem + ".", stem + "/")) for path in known):
                    continue
            return ClaimGap("missing", (name,), (), f"{source.path} line {number} uses {name}, and no such file is committed. "
                            "It may have been forgotten or ignored, so ask.", SourceExcerpt(source, number, number, line),
                            "imported from the project itself, not in the committed files")
    return None


def find_gaps(project, claims, build, candidate_names, excerpts_for, shares=()):
    """Every gap of one project, the most telling first, with the planned lines behind the first kind."""
    if project.repository is None:
        return []
    def excerpt_for(text):
        return next(iter(excerpts_for(text)), None)

    technology = _technology_gaps(project, claims, excerpt_for)
    team = _team_gap(project, shares) if shares else None
    credit = _credit_gap(project, candidate_names)
    try:
        language, missing = _language_gap(project), _missing_gap(project)
    except GitReadError:
        language = missing = None
    settled = {claim for gap, _ in technology if gap.contradicted for claim in gap.claims}
    figure = _figure_gap([claim for claim in claims if claim not in settled], build)
    if figure is not None:
        figure = ClaimGap(**{**figure.__dict__, "excerpt": excerpt_for(figure.claims[0].text)})
    return [(gap, planned) for gap, planned in ((credit, []), (language, []), *technology, (team, []), (missing, []), (figure, []))
            if gap is not None]
