"""Offline interview adapter for the first evidence-backed refund slice."""

from dataclasses import dataclass
from fractions import Fraction
import json
from pathlib import Path
import re
import subprocess
import sys


REFUND_PATH = "src/campuseats/payment/PaymentService.java"
DUPLICATE_QUESTION = "What prevents a second sequential refund on the same cancelled order?"
STATUS_QUESTION = "Which order status permits a refund, and what happens for any other status?"
QUESTION_LIMIT = 10
QUESTIONS = {"duplicate": DUPLICATE_QUESTION, "status": STATUS_QUESTION}


def read(path):
    return Path(path).read_text(encoding="utf-8")


def requirements(job):
    """The starter fixtures express their concrete job requirements as bullets."""
    priority = "must"
    entries = []
    for raw in job.splitlines():
        line = raw.strip()
        if re.match(r"(?:#+\s*)?(?:about|how to apply)\b", line, re.I):
            priority = None
        elif re.match(r"(?:#+\s*)?(?:requirements|must have)\b", line, re.I):
            priority = "must"
        elif re.match(r"(?:#+\s*)?nice to have\b", line, re.I):
            priority = "nice"
        elif priority is not None and line.startswith(("- ", "* ")):
            entries.append((line[2:].strip(), priority))
        elif line and raw.startswith(("  ", "\t")) and priority is not None and entries:
            previous, previous_priority = entries.pop()
            entries.append((f"{previous} {line}", previous_priority))
    items = {}
    for name, priority in entries:
        items.setdefault(name, priority)
    return items


def project_entries(resume, repos):
    by_url = {repo["url"]: repo["name"] for repo in repos}
    used = set()
    entries = []
    active = False
    project = None
    for raw in resume.splitlines():
        line = raw.strip()
        if line.upper() == "PROJECTS":
            active = True
            continue
        if not active or not line:
            continue
        if line.isupper() and line.replace(" ", "").isalpha():
            break
        if line.startswith(("https://", "http://")) and project is not None:
            repo = by_url.get(line)
            if repo is not None and repo not in used:
                project["repo"] = repo
                used.add(repo)
        elif line.startswith("- ") and project is not None:
            project["claims"].append({"claim": line[2:], "status": "unverifiable",
                                      "evidence": [{"type": "resume", "quote": line}]})
        else:
            project = {"name": line.split(" - ", 1)[0], "repo": None, "claims": []}
            entries.append(project)

    entries.extend({"name": repo["name"], "repo": repo["name"], "claims": []}
                   for repo in repos if repo["name"] not in used)
    occupied = set()
    for project in entries:
        base = project["name"]
        suffix = 2
        while project["name"] in occupied:
            project["name"] = f"{base} ({suffix})"
            suffix += 1
        occupied.add(project["name"])
    return entries


@dataclass(frozen=True)
class Source:
    key: str
    repo: str
    first: int
    last: int

    def evidence(self):
        return {"type": "code", "repo": self.repo, "path": REFUND_PATH,
                "start_line": self.first, "end_line": self.last}

    def pointer(self):
        return f"{self.repo}/PaymentService.java lines {self.first} to {self.last}"


def refund_sources(repo):
    try:
        source = subprocess.run(
            ["git", "-C", repo["path"], "show", f"refs/heads/main:{REFUND_PATH}"],
            check=True, capture_output=True, text=True, encoding="utf-8", timeout=5
        ).stdout
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return {}
    # Only enable the reviewed probe when the committed method has the expected
    # flow. Match the guards and update together, then derive citation lines.
    pattern = (
        r"public boolean refund\(Order order\)\s*\{\s*"
        r"if \(order\.getStatus\(\) != OrderStatus\.CANCELLED\)\s*\{\s*return false;\s*\}\s*"
        r"if \(order\.getPaidPaise\(\) == 0\)\s*\{\s*return false;\s*\}\s*"
        r"wallet\.topUp\(order\.getStudentId\(\), order\.getPaidPaise\(\)\);\s*"
        r"(?://[^\n]*\n\s*)?order\.setPaidPaise\(0\);\s*return true;\s*\}"
    )
    match = re.search(pattern, source)
    if match is None:
        return {}
    return {key: Source(key, repo["name"], source.count("\n", 0, match.start()) + 1,
                        source.count("\n", 0, match.end()) + 1) for key in QUESTIONS}


@dataclass(frozen=True)
class Request:
    turn: int
    criterion: str
    question: str
    answer: str
    source: Source


@dataclass(frozen=True)
class Proposal:
    turn: int
    criterion: str
    relation: str
    source: Source
    span: tuple


class RuleWorker:
    """Scripted proposition matcher for this slice, with no evaluator inputs."""

    @staticmethod
    def propose(request):
        answer = request.answer
        def find(pattern):
            return re.search(pattern, answer, re.I)

        if request.criterion == "duplicate":
            steps = (
                find(r"\b(?:sets?\s+(?:paidpaise|(?:the )?(?:stored )?paid amount)\s+to\s+(?:zero|0)|"
                     r"(?:clears?|zeroes?|resets?)\s+(?:paidpaise|(?:the )?(?:stored )?paid amount)(?:\s+to\s+(?:zero|0))?)\b"),
                find(r"\b(?:zero|0)\b[^.!?]*\b(?:returns? false|triggers? false)\b[^.!?]*\bbefore\b")
            )
            contradictions = (find(r"\b(?:each|every|second|next)\s+call\s+credits?\s+the\s+wallet\s+again\b"),
                              find(r"\b(?:paid amount|paidpaise)\s+is\s+never\s+cleared\b"))
        else:
            steps = (find(r"\b(?:must be|requires?|only when(?:\s+it\s+is)?)\s+cancelled\b"),
                     find(r"\b(?:any other status|otherwise|other statuses)\b[^.!?]*\bfalse\b"))
            contradictions = (find(r"\b(?:must be|requires?)\s+(?:paid|placed)\b"),
                              find(r"\bany status\s+(?:can|may)\s+(?:be\s+)?refund"))
        opposed = [match for match in contradictions if match is not None]
        negated = any(match and re.search(
            r"\b(?:never|not|doesn.t|don.t|does\s+not)\b[^.!?]*$",
            answer[max(answer.rfind(".", 0, match.start()), answer.rfind("!", 0, match.start()),
                       answer.rfind("?", 0, match.start())) + 1:match.start()], re.I
        ) for match in steps)
        if opposed and not all(steps):
            chosen, relation = opposed, "contradicted"
        elif all(steps) and not opposed and not negated:
            chosen, relation = steps, "supported"
        else:
            return None
        first = min(match.start() for match in chosen)
        last = max(match.end() for match in chosen)
        tail = re.match(r"[^.!?\n]*", answer[last:])
        return Proposal(request.turn, request.criterion, relation, request.source,
                        (first, last + tail.end()))


@dataclass(frozen=True)
class Finding:
    turn: int
    question: str
    criterion: str | None
    relation: str
    source: Source | None = None
    quote: str = ""

    def evidence(self):
        if self.source is None:
            return []
        return [self.source.evidence(), {"type": "answer", "turn": self.turn, "quote": self.quote}]

    def text(self):
        if self.relation == "supported":
            result = ("Explained why a second sequential refund returns false."
                      if self.criterion == "duplicate" else "Explained the cancellation status gate.")
        elif self.relation == "contradicted":
            result = "The answer conflicts with the refund behavior in the committed code."
        else:
            result = "The answer provides no verified explanation of the question asked."
        pointer = f" Evidence at {self.source.pointer()}." if self.source else ""
        return f"Turn {self.turn}. {result}{pointer}"


def accept(request, proposal):
    if not isinstance(proposal, Proposal):
        return None
    if (proposal.turn != request.turn or proposal.criterion != request.criterion
            or proposal.source != request.source or proposal.relation not in {"supported", "contradicted"}):
        return None
    if not isinstance(proposal.span, tuple) or len(proposal.span) != 2:
        return None
    first, last = proposal.span
    if type(first) is not int or type(last) is not int or not 0 <= first < last <= len(request.answer):
        return None
    quote = request.answer[first:last]
    if not quote.strip():
        return None
    return Finding(request.turn, request.question, request.criterion,
                   proposal.relation, request.source, quote)


class Interviewer:
    def __init__(self, worker=None):
        self.worker = RuleWorker() if worker is None else worker
        self.turns = []
        self.pending = None
        self.started = False

    def start(self, resume, repos, job_description, build_results, mode):
        if mode not in {"copilot", "ai_only"}:
            raise ValueError("unsupported interview mode")
        self.projects = project_entries(read(resume["text_path"]), repos)
        self.requirements = requirements(read(job_description["path"]))
        builds = {item["repo"]: item["status"] for item in build_results}
        self.sources = {}
        for repo in repos:
            self.sources = refund_sources(repo)
            if self.sources:
                break
        source = self.sources.get("duplicate")
        self.turns, self.pending, self.started = [], None, True
        brief = []
        for project in self.projects:
            relevant = source is not None and source.repo == project["repo"]
            fact = "The refund method checks cancellation and clears the paid amount after credit."
            brief.append({
                **project,
                "overview": fact if relevant else "Project identified. Its behavior has not been assessed in this slice.",
                "relevance": "Available for a Java control-flow probe." if relevant else "Job fit unassessed.",
                "build_status": builds.get(project["repo"], "unknown"),
                "statements": [{"text": fact, "evidence": [source.evidence()]}] if relevant else []
            })
        if source is not None:
            brief.sort(key=lambda project: project["repo"] != source.repo)
        self.projects = brief
        plan = [{"area": "understanding", "focus": DUPLICATE_QUESTION}] if source else []
        return {"summary": "Prepared the evidence-backed refund probe where the committed code supports it.",
                "projects": brief, "plan": plan}

    def suggest(self):
        self._require_started()
        if self.turns or self.pending or not self.sources:
            return {"question": None, "reason": "No further reviewed probe is available in this slice."}
        source = self.sources["duplicate"]
        project = next(project["name"] for project in self.projects if project["repo"] == source.repo)
        return {"question": DUPLICATE_QUESTION, "reason": "Checks how the refund guard prevents repeated credit.",
                "area": "understanding", "project": project, "evidence": [source.evidence()]}

    def asked(self, question):
        self._require_started()
        if self.pending or len(self.turns) >= QUESTION_LIMIT:
            raise ValueError("cannot open another turn")
        if not isinstance(question, str) or not question.strip() or "\n" in question or "\r" in question:
            raise ValueError("question must be one nonempty line")
        normalized = " ".join(question.split()).casefold()
        criterion = next((key for key, known in QUESTIONS.items() if known.casefold() == normalized), None)
        self.pending = (question, criterion)
        return {}

    def record(self, candidate_answer):
        self._require_started()
        if self.pending is None or not isinstance(candidate_answer, str):
            raise ValueError("a recorded answer requires a pending question and text")
        question, criterion = self.pending
        turn = len(self.turns) + 1
        source = self.sources.get(criterion)
        finding = None
        if source is not None and candidate_answer.strip():
            request = Request(turn, criterion, question, candidate_answer, source)
            try:
                finding = accept(request, self.worker.propose(request))
            except (OSError, TimeoutError, ValueError):
                finding = None
        finding = finding or Finding(turn, question, criterion, "unresolved")
        self.turns.append(finding)
        self.pending = None
        follow_up = (STATUS_QUESTION if criterion == "duplicate" and self.sources
                     and len(self.turns) < QUESTION_LIMIT
                     and not any(item.criterion == "status" for item in self.turns) else None)
        return {"assessment": finding.text(), "follow_up": follow_up, "evidence": finding.evidence()}

    def notes(self):
        self._require_started()
        notes = {"verified": [], "contradicted": [], "unclear": []}
        active = {}
        for finding in self.turns:
            active[finding.criterion if finding.criterion else finding.turn] = finding
        for finding in active.values():
            group = {"supported": "verified", "contradicted": "contradicted"}.get(finding.relation, "unclear")
            notes[group].append({"text": finding.text(), "evidence": finding.evidence()})
        notes["unclear"].append({
            "text": f"{len(self.turns)} of {QUESTION_LIMIT} questions answered. "
                    "Contribution scope, design reasoning, and job fit remain unassessed in this slice.",
            "evidence": []
        })
        return notes

    def report(self):
        self._require_started()
        if self.pending:
            raise ValueError("finish the pending turn before reporting")
        active = {}
        for finding in self.turns:
            if finding.criterion is not None:
                active[finding.criterion] = finding
        steps = [finding for finding in active.values() if finding.relation == "supported"]
        best = steps[0] if steps else None
        if best is not None:
            opening = best.text()
        elif any(finding.criterion for finding in self.turns):
            opening = "The reviewed questions yielded no demonstrated understanding level."
        else:
            opening = "Understanding remained untested by the available rubric."
        return {
            "verdict": "Inconclusive",
            "evidence": [],
            "summary": f"{opening} Ownership, design reasoning, and job fit were unassessed.",
            "projects": [{"name": p["name"], "repo": p["repo"], "verdict": "Inconclusive", "evidence": []}
                         for p in self.projects],
            "skills": {"ownership": {"level": None, "evidence": []},
                       "understanding": {"level": 2 if best else None, "evidence": best.evidence() if best else []},
                       "design_reasoning": {"level": None, "evidence": []}},
            "job_fit": [{"requirement": name, "level": None, "evidence": []}
                        for name in self.requirements],
            "heuristics": []
        }

    def rank(self, job_description, reports):
        priorities = requirements(read(job_description["path"]))
        ownership_weight = {"Author": Fraction(1), "Inconclusive": Fraction(1, 2), "Not Author": Fraction(0)}
        must = [name for name, priority in priorities.items() if priority == "must"]
        nice = [name for name, priority in priorities.items() if priority == "nice"]
        ordered = []
        for entry in reports:
            report = entry["report"]
            levels = {item["requirement"]: item["level"] or 0 for item in report["job_fit"]}
            must_fit = Fraction(sum(levels.get(name, 0) for name in must), 4 * max(1, len(must)))
            nice_fit = Fraction(sum(levels.get(name, 0) for name in nice), 4 * max(1, len(nice)))
            covered = sum(levels.get(name, 0) > 0 for name in must)
            verdict = report["verdict"]
            key = (-(must_fit + ownership_weight[verdict]), -covered, -nice_fit, entry["candidate"])
            reason = f"Ownership {verdict}. Demonstrated levels for {covered} of {len(must)} must-have requirements."
            ordered.append((key, {"candidate": entry["candidate"], "reason": reason}))
        return {"ranking": [item for _, item in sorted(ordered)]}

    def _require_started(self):
        if not self.started:
            raise ValueError("start an interview first")


def main():
    interviewer = Interviewer()
    allowed = {"start", "suggest", "asked", "record", "notes", "report", "rank"}
    for line in sys.stdin:
        try:
            request = json.loads(line)
            method = request["method"]
            if method not in allowed:
                raise ValueError("unknown method")
            response = {"result": getattr(interviewer, method)(**request["params"])}
        except (AttributeError, KeyError, OSError, TypeError, ValueError) as error:
            response = {"error": {"message": str(error)}}
        print(json.dumps(response, ensure_ascii=False, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
