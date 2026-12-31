"""Offline interview adapter with bounded preparation and reviewed probes."""

from collections import Counter
from dataclasses import dataclass, field, replace
from fractions import Fraction
from itertools import zip_longest
import json
from math import log
import os
from pathlib import Path, PurePosixPath
import re
import sys


# The starter kit also imports this file directly from outside the project.
if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ai_interviewer import guide
from ai_interviewer.angles import angles
from ai_interviewer.choices import Technique, technique
from ai_interviewer.flow import Flow, flow_question, flow_spoken, project_flow
from ai_interviewer.general_questions import (enclosing_function, function_pool, is_part, select_functions, short_path,
                                              weak_name)
from ai_interviewer.assessment import (DesignChoice, adaptation_questions, adaptation_spoken, claim_terms_grounded, demonstrates, design_choice,
                                       requirement_links)
from ai_interviewer.injection import aimed_part, split_answer
from ai_interviewer.claim_gaps import _FIGURE, ClaimGap, _short as short_claim, candidate_names, claim_shares, claimed_parts_are_own, dated_heading, find_gaps, test_counts, whole_claim
from ai_interviewer.ownership import MAJORITY, CommitHunk, account_against_history, explicit_admission, is_code, named_hunk, without_change
from ai_interviewer.preparation import no_build, prepare, read_text, requirements, timeline
from ai_interviewer.repository import GitReadError, open_snapshot
from ai_interviewer.retrieval import SourceExcerpt
from ai_interviewer.status_probe import StatusProbe


REFUND_PATH = "src/campuseats/payment/PaymentService.java"
DUPLICATE_QUESTION = "What prevents a second sequential refund on the same cancelled order?"
STATUS_QUESTION = "Which order status permits a refund, and what happens for any other status?"
QUESTION_LIMIT = 10
QUESTIONS = {"duplicate": DUPLICATE_QUESTION, "status": STATUS_QUESTION}
MAX_GAP_QUESTIONS = 2   # of the ten questions, how many may go to résumé claims the repository does not show


NO_CODE = ("The candidate's account is recorded. No supplied code can confirm it, so it is not counted for or against the candidate.")


@dataclass(frozen=True)
class ResumeSource:
    """A question about a line of the résumé that no supplied code can answer."""
    project: str
    quote: str

    def evidence(self):
        return {"type": "resume", "quote": self.quote}

    def pointer(self):
        return "the résumé only"


# Words that carry the shape of a question and not its subject.
_QUESTION_WORDS = frozenset("""a about after all an and any are as at be been before but by can check could describe did do does
each every exactly explain for from give happen happens has have how i if in inside into is it its js java just know like
lib line lines list lists look make me mean mind of on one or out over part please produce project py return role run say
shall show src step tell that the their them then there they thing this through to under us use used uses using walk want
was we were what when where which while who why will with work works would you your
already another ask asked between enough first get gets getting go goes going got keep kept more new next pick picks same say
second than three two whose without""".split())
_ABOUT_AUTHORSHIP = re.compile(
    r"\byour (?:own |personal |exact |actual )?(?:role|contributions?|part|share)\b|\bwho (?:wrote|built|made|implemented)\b"
    r"|\bhow much of\b.{0,60}\byou\b|\bwhich parts?\b.{0,60}\byou (?:\w+ )?(?:write|wrote|build|built|made|make)\b"
    r"|^\W*(?:so,? )?did you (?:personally |really |actually )?(?:write|build|make|code|implement)\b(?!.*\btests?\b)", re.I)


def _stems(text):
    """Split paths and identifiers into rough word stems: `clean_note`, `cleanNote` and "clean notes" agree."""
    words = re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+|[^\W\d_a-zA-Z]+", text)
    return Counter(word[:5] if len(word) > 5 else word.removesuffix("s") if len(word) > 3 else word
                   for word in map(str.casefold, words) if word not in _QUESTION_WORDS)


SPOKEN_REQUIREMENT = 110   # characters. At 70 a question ended with "keep local data consistent when".


def _short_requirement(requirement, limit=70):
    """Name a job requirement in a few words, for use inside a question."""
    requirement = re.sub(r"^\W{0,2}[A-Z]{1,2}\d{1,2}(?:\s*[.:)–-]\W*|\*\*\W*)(?=\w)", "", requirement)   # a label such as "**M1.**"
    if lead := re.match(r"\*{0,2}([^*]{3,70}?)[.:]?\*\*", requirement):   # "**Python data processing.** Turn CSV input into a report."
        requirement = lead[1]
    requirement = re.sub(r"^(?:we (?:are|.re) )?looking for .{0,60}?\bwho (?:can |has |have |knows? )?|\s+(?:is|are|would be) (?:an? )?(?:big )?(?:plus|bonus|advantage|nice to have)\W*$", "", requirement, flags=re.I)
    # "Write readable, tested code" is one thing. "Python, SQL" is a list, and its first item is enough.
    stop = r"[;(]" if re.match(r"(?:write|build|design|read|debug|test|explain|develop|create|maintain|use|work)\b", requirement, re.I) else r"[,;(]"
    heading = re.split(rf":|\s+(?:such as|including|for example|e\.g\.)\s|{stop}", requirement, maxsplit=1)[0].strip(" .")
    heading = re.sub(r"^(?:some )?(?:basic )?(?:experience|familiarity|knowledge) (?:with|of|in) ", "", heading, flags=re.I)
    if len(heading) > limit:
        heading = heading[:limit].rsplit(" ", 1)[0]
        while (shorter := re.sub(r"[\s,]+(?:and|or|with|the|an?|of|that|which|for|to|in|on|from|by|using|is|are)$", "", heading, flags=re.I)) != heading:
            heading = shorter
    return heading


def _unique_evidence(evidence):
    return list({tuple(item.items()): item for item in evidence}.values())


def _heuristic(name, raw, threshold, verdict, source):
    return {"name": name, "raw_value": raw, "threshold": threshold, "verdict": verdict, "source": source}


@dataclass(frozen=True)
class Source:
    key: str
    repo: str
    first: int
    last: int
    # The committed lines first..last, for the opt-in model check. Not part of identity.
    text: str = field(default="", compare=False, repr=False)

    def evidence(self):
        return {"type": "code", "repo": self.repo, "path": REFUND_PATH,
                "start_line": self.first, "end_line": self.last}

    def pointer(self):
        return f"{self.repo}/PaymentService.java lines {self.first} to {self.last}"


def refund_sources(repo, *, snapshot=None):
    try:
        if snapshot is None:
            snapshot = open_snapshot(repo["name"], Path(repo["path"]))
        committed = snapshot.read_source(REFUND_PATH)
    except GitReadError:
        return {}
    if committed is None:
        return {}
    source = committed.text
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
    first, last = source.count("\n", 0, match.start()) + 1, source.count("\n", 0, match.end()) + 1
    lines = "\n".join(source.splitlines()[first - 1:last])
    return {key: Source(key, repo["name"], first, last, lines) for key in QUESTIONS}


@dataclass(frozen=True)
class Request:
    turn: int
    criterion: str
    question: str
    answer: str
    source: Source | SourceExcerpt | CommitHunk
    probe: StatusProbe | None = None
    # What a good answer has to do: how, case, example, what, change, why, adapt or next.
    purpose: str = "how"


@dataclass(frozen=True)
class Judgement:
    """The numbers behind a relation, from 0 to 1, and the model's own reading of the code."""
    correct: float
    complete: float | None = None
    mark: float = 0.5
    complete_mark: float = 0.5
    reading: str = ""
    # One line for each statement of the answer and what the code says about it.
    parts: tuple[str, ...] = ()


@dataclass(frozen=True)
class Proposal:
    turn: int
    criterion: str
    relation: str
    source: Source | SourceExcerpt | CommitHunk
    span: tuple
    judgement: Judgement | None = None
    plan: object = None    # what the answer wants to build later (llm/plans.py). It never changes the relation.
    failed: bool = False   # the model gave no result


class RuleWorker:
    """Scripted proposition matcher for this slice, with no evaluator inputs."""

    @staticmethod
    def propose(request):
        if request.criterion and request.criterion.startswith("event_"):
            return _status_proposal(request)
        if request.criterion not in {"duplicate", "status"}:
            return None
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


AREAS = ("understanding", "ownership", "design_reasoning", "job_fit")
# Requirements about how someone works, not about a technology, are shown by the matching area.
_AREA_REQUIREMENTS = (
    (re.compile(r"\bdesign reasoning\b|\btrade-?offs?\b|\barchitecture\b|\bsystem design\b", re.I), "design_reasoning"),
    (re.compile(r"\bversion control\b|\bgit\b", re.I), "ownership"),
    (re.compile(r"^(?:programming|coding|software development|problem solving)\b", re.I), "understanding"),
)
# A degree, a grade or a number of years is nothing that a project can show.
_EDUCATION = re.compile(r"\b(?:degree|bachelor\w*|master.?s|b\.?\s?(?:tech|e|sc)\b|m\.?\s?tech|cgpa|gpa|graduat\w+|diploma|(?:final|third|second)[- ]year)|^\W*\d+\+? years?\b", re.I)
_NO_ANSWER = re.compile(r"\W*(?:(?:sorry|um+|uh+|hmm+|well|honestly|actually)\W+)*(?:i\s+(?:really\s+|honestly\s+)?(?:do\s*n.?t|do not|"
                        r"can\s*not|can.?t)\s+(?:know|remember|recall|say)|no idea|(?:i\s*(?:am|.?m)\s+)?(?:really\s+)?not sure|pass|skip|no answer)\b"
                        # "Not sure, but I think it returns None" is a careful answer, not a missing one.
                        r"(?:(?!\b(?:but|think|maybe|probably|guess|believe|it|because)\b).){0,40}", re.I | re.S)
NOT_CONFIRMED = "The cited code does not confirm this answer, so it is not counted for or against the candidate."
NOT_CONFIRMED_BY_MATCH = ("The code that best matches this question does not confirm the answer, "
                          "so it is not counted for or against the candidate.")
NO_ANSWER = "No answer was given."
# Below this completeness, "fits the code but leaves the question open" earns nothing and is not scored. On the T4, "yes", "4" and
# "my answer is the same as the notes" reached 97 for correctness, with 0 to 4 for completeness. Of 19 written answers with partial
# credit, 18 had 9 or more (doc/AI_INTERVIEWER_VERSION2_2026-12-28.md, limits check).
PARTIAL_FROM = 0.10
NO_MODEL = "The language model did not load, so most answers cannot be confirmed. Do not use this interview to judge anyone."
MODEL_FAILED = "The language model gave no result for this answer, so it was not checked and counts for nothing. Judge it yourself, or ask again."
ONLY_PLANS = "The answer says what is planned and not what the program does today, so it is not scored and not counted for or against the candidate."
OFF_QUESTION = "The answer does not say what was asked, so it is not scored and not counted for or against the candidate."
ONLY_REPEATS = "The answer repeats the question and adds nothing of its own, so it is not scored and not counted for or against the candidate."
NOT_ABOUT_CODE = ("This question does not point to code in the matched repositories. "
                  "The answer is recorded and not judged.")
OWN_ACCOUNT = ("The candidate's account of their contribution is recorded. "
               "It changes no verdict unless the repository history agrees.")


_ABOUT_BUILD = re.compile(r"\b(?:build|compil\w+)\b.{0,60}\b(?:fail\w*|break\w*|broken|error\w*|not work)\b|\b(?:fail\w*|error)\b.{0,30}\b(?:build|compil\w+)\b|\bnot (?:build|compile)\b", re.I)
# What the interviewer's own question asks for. "What if the file is missing?" is a case and no change.
_ASKS_CHANGE = re.compile(r"\b(?:how|what|which|where) (?:[\w-]+ ){0,4}?(?:would|could|might|should) (?:you|we|one|it|this|have to|need to) (?:(?:\w+ ){0,3}?)(?:chang\w*|extend|adapt|add|improve|support|handle|"
                          r"scale|modify|redesign|rewrite|replace|make|do differently|do next|cope|start|go about)\b|\bif you had to\b(?=.*\b(?:would|could|where|what|how)\b)|\bwhat (?:would|could) (?:break|fail)\b|\bwhat would (?:have to|need to|you) (?:\w+ )?(?:change|break)\b"
                          r"|\b(?:\d+|ten|hundred|thousand|million)s?(?: ?x| times)? (?:more|as many|the) (?:users?|data|requests?|traffic|items?|load)\b", re.I)
_ASKS_WHY = re.compile(r"^\W*(?:(?:so|and|but|ok|okay)\W+)?why\b|[,;?.]\s*(?:and )?why\b|\bwhat (?:is|was|were|are) (?:the|your) (?:\w+ )?(?:reasons?|advantages?|"
                       r"trade-?offs?|benefits?|alternatives?)\b|\bwhy (?:did|do) you\b|\bwhat made you\b|\bhow come\b|\b(?:is|was) there (?:a|any) (?:\w+ )?reason\b", re.I)
# Questions about the person or the job have no answer in the code.
_ABOUT_CAREER = re.compile(r"\b(?:work (?:here|for us|with us|at)|compan(?:y|ies)|salary|careers?|colleges?|degrees?|stud(?:y|ied|ies)|internships?|hobb(?:y|ies)|strengths?|weakness\w*|teammates?|"
                           r"yourself|motivat\w*|this (?:role|job|position)|hire|relocat\w*|manager|deadlines?|disagree\w*)\b", re.I)

# A design question that names no function is compared with code only when it points at the work.
_ABOUT_WORK = re.compile(r"\b(?:it|its|this|that|these|those|them|projects?|code|codebase|program|app|application|system|tool|design|architecture|structure|implementation|solution|"
                         r"databases?|storage|schema|api|server|backend|frontend|interface|module|library|functions?|class(?:es)?|algorithm|data|input|output|users?|clients?|requests?|traffic)\b", re.I)


def own_purpose(question):
    """What the interviewer's own question asks for: a change, a reason, one case, or how it works."""
    changes = _ASKS_CHANGE.search(question)
    if changes and re.search(r"\bwould (?:it|this) handle\b", changes[0], re.I) and not re.search(r"\bmore\b", question, re.I):
        changes = None   # "How would it handle an empty file?" asks for a case of today
    return "adapt" if changes else "why" if _ASKS_WHY.search(question) else follow_purpose(None, question)


_CASE = re.compile(r"\bwhat happens\b|\b(?:if|when)\s+\w", re.I)
# What a complete answer to each kind of question says.
ANSWER_NEEDS = {
    "how": "what the code does in the asked situation, up to its result",
    "case": "what the code does in that case",
    "example": "one concrete input or state and what the code does with it",
    "what": "what the project does for its users",
    "change": "both what the code did or lacked before and why it was changed",
    "why": "a reason or benefit for building it this way",
    "adapt": "what the candidate would change in the code for the new situation, or why the code already copes",
    "next": "which part of the code the candidate would change first and how",
}
# What the skill scale says about a person, for the interviewer.
LEVEL_MEANS = {1: "describes what the code is for", 2: "explains how this part works", 3: "gives a sound reason for how it is built",
               4: "can adapt the design to a new situation"}
# An overview was followed by "Next, level 3 needs the reason", and two testers took that for a part that was missing.
NEXT_LEVEL = {1: "This question asks for no more than that. Level 2, how it works step by step, comes from another question.",
              2: "This question asks for no more than that. Level 3, the reason for a design choice or a change, comes from another question.",
              3: "This question asks for no more than that. Level 4, a change to the design for a new situation, comes from another question.",
              4: "This is the highest level."}
TO_GRADER = " A part of the answer spoke to the grader. It was left out of the judgement."


_EXAMPLE = re.compile(r"\bPick one concrete input\b")


def follow_purpose(detail, question):
    """What a good answer to a follow-up, or to the interviewer's own question, has to do."""
    if detail == "hunk":
        return "example"
    if detail == "adapt":
        return "next"
    if _EXAMPLE.search(question):
        return "example"
    return "case" if _CASE.search(question) else "how"


def _opening_quote(answer):
    """A short verbatim part of the answer, to cite when nothing in it was judged."""
    line = next((line.strip() for line in answer.splitlines() if line.strip()), "")
    return line[:200].rstrip()


_HYPOTHETICAL = re.compile(
    r"\b(?:hypothetic\w*|in theory|suppos\w*|imagin\w*|assum\w*|"
    r"in (?:another|a different|an alternative|an) implementation)\b", re.I
)


def _asserted_proposition(
    answer: str, pattern: str, *, timestamp_tie: re.Pattern | None = None, require_tie: bool = False
) -> re.Match | None:
    for match in re.finditer(pattern, answer, re.I):
        first = max(answer.rfind(mark, 0, match.start()) for mark in ".!?;\n") + 1
        prefix = answer[first:match.start()]
        suffix = re.match(r"[^.!?;\n]*", answer[match.end():]).group()
        clause = prefix + match.group() + suffix
        if re.search(r"\b(?:not|never|doesn.t|don.t|would|could|might|should)\b", prefix, re.I):
            continue
        if _HYPOTHETICAL.search(clause):
            continue
        if re.match(r"\s+(?:in order )?to\s+(?:ignore|discard|exclude|skip)\b", suffix, re.I):
            continue
        if timestamp_tie is not None:
            conditional = re.search(r"\b(?:if|when|whenever|unless|provided|in case)\b", clause, re.I)
            tied_here = timestamp_tie.search(clause)
            if conditional and not tied_here:
                continue
            if require_tie and not tied_here:
                previous_text = answer[:first].rstrip(".!?;\r\n ")
                previous_clause = re.split(r"[.!?;\n]", previous_text)[-1]
                if not timestamp_tie.search(previous_clause) or _HYPOTHETICAL.search(previous_clause):
                    continue
        return match
    return None


def _status_proposal(request: Request) -> Proposal | None:
    probe = request.probe
    if probe is None:
        return None
    answer = request.answer

    time = re.escape(probe.time)
    key = re.escape(probe.key)
    choose = r"\b(?:uses?|takes?|selects?|chooses?|picks?|comes? from|is (?:derived|taken) from)\s+(?:the\s+)?"
    key_term = rf"(?:event (?:row )?|row )?{key}\b"
    timestamp = rf"(?:timestamps?|event times?|{time})"
    timestamp_tie = re.compile(
        rf"\b(?:same|equal|matching|identical)\s+{timestamp}\b|"
        rf"\b{timestamp}\s+(?:(?:are|is)\s+)?(?:the\s+)?(?:same|equal|identical|match(?:es)?|ties?)\b"
        r"(?![ -]?break)", re.I
    )

    def selected_key(direction):
        choice = rf"(?:{direction})\s+{key_term}"
        return _asserted_proposition(
            answer, rf"{choose}(?:event\s+with\s+(?:the\s+)?)?{choice}|"
                    rf"\b{choice}\s+(?:wins|breaks|determines|supplies|sets|sorts last|is (?:chosen|selected|used))\b",
            timestamp_tie=timestamp_tie, require_tie=request.criterion == "event_status",
        )

    lower = selected_key("lowest|smallest|lower|smaller|earliest")
    higher = selected_key("highest|largest|higher|larger|greater|greatest|bigger|biggest")
    recent = rf"(?:latest|most recent|newest|highest)\s+(?:tracking\s+)?(?:event|timestamp|{time})\b"
    latest = _asserted_proposition(
        answer, rf"{choose}(?:event\s+with\s+(?:the\s+)?)?{recent}|"
                rf"\b{recent}\s+(?:determines|supplies|sets|is (?:chosen|selected|used))\b"
    )
    denied = _asserted_proposition(
        answer, r"\b(?:(?:(?:there (?:is|was)|has|uses|applies|implements)\s+no|"
                r"(?:does\s+not|doesn.t)\s+(?:have|use|apply)\s+(?:a|any))\s+tie[ -]?break(?:er|ing)|"
                r"tie[ -]?break(?:er|ing)\s+is\s+(?:absent|missing|unused|disabled))\b"
    )
    relation = "supported"
    if request.criterion == "event_fields":
        selected = [_asserted_proposition(answer, rf"\b{re.escape(field)}\b") for field in probe.fields]
        if not selected or not all(selected):
            return None
        matches = selected
    elif (lower or denied) and higher:
        return None
    elif lower or denied:
        relation, matches = "contradicted", [lower or denied]
    elif request.criterion == "event_tie" and higher:
        matches = [higher]
    elif request.criterion == "event_status" and latest:
        matches = [latest, higher] if higher else [latest]
        if not higher:
            relation = "incomplete"
    else:
        return None
    first = min(match.start() for match in matches)
    last = max(match.end() for match in matches)
    if relation == "incomplete":
        first, last = len(answer) - len(answer.lstrip()), len(answer.rstrip())
    elif request.criterion in {"event_status", "event_tie"}:
        # Include the full sentences containing the identified propositions.
        first = max(answer.rfind(boundary, 0, first) for boundary in ".!?\n") + 1
        sentence_tail = re.match(r"[^.!?\n]*[.!?]?", answer[last:])
        last += sentence_tail.end()
    return Proposal(request.turn, request.criterion, relation, request.source, (first, last))


@dataclass(frozen=True)
class Finding:
    turn: int
    question: str
    criterion: str | None
    relation: str
    source: Source | SourceExcerpt | CommitHunk | None = None
    quote: str = ""
    # False for a model-only "supported" verdict until a linked follow-up answer is also
    # supported (Test 2 and Test 2b, 2026-12-25: the M1 finalists accept most wrong answers).
    confirmed: bool = True
    function_name: str = ""
    linked_turn: int | None = None
    # Why an unresolved answer was not judged further.
    note: str = ""
    # Something the interviewer should know about the answer itself.
    aside: str = ""
    # The words that spoke to the grader.
    aimed: str = ""
    judgement: Judgement | None = None
    # What it says is right, but the question stays open. Counts as level 1 of understanding, nowhere else.
    partial: bool = False
    # What the answer wants to build later. Shown beside the answer, counted nowhere.
    plan: object = None

    def evidence(self):
        code = [self.source.evidence()] if self.source is not None else []
        if getattr(self.source, "readme", None) is not None:   # an answer about the whole project was compared with this too
            code.append(self.source.readme.evidence())
        return code + ([{"type": "answer", "turn": self.turn, "quote": self.quote}] if self.quote else [])

    def text(self):
        return self._text() + self.aside

    def _places(self):
        readme = getattr(self.source, "readme", None)
        return self.source.pointer() if readme is None else f"{readme.pointer()}, {'the main files of the project ' if isinstance(self.source, Flow) else ''}and {self.source.pointer()}"

    def _text(self):
        if self.relation == "unresolved":
            compared = f" Compared with {self._places()}." if self.source is not None and not isinstance(self.source, ResumeSource) else ""
            return f"Turn {self.turn}. {self.note or NOT_CONFIRMED}{compared}"
        unresolved = NOT_CONFIRMED
        if self.criterion and self.criterion.startswith("event_"):
            result = {
                "supported": "Supported by the committed query.",
                "contradicted": "The answer conflicts with the committed query.",
                "incomplete": "Incomplete explanation. The latest event determines the status. The timestamp tie remains unresolved.",
                "unresolved": unresolved,
            }[self.relation]
        elif self.relation == "admission":
            result = "The candidate explicitly denied contributing to this project."
        elif self.function_name:
            result = {
                "supported": f"Explained {self.function_name} consistently with the committed code.",
                "contradicted": f"The answer conflicts with {self.function_name} in the committed code.",
            }.get(self.relation, unresolved)
        elif self.relation == "supported":
            result = ("Explained why a second sequential refund returns false."
                      if self.criterion == "duplicate" else "Explained the cancellation status gate.")
        elif self.relation == "contradicted":
            result = "The answer conflicts with the refund behavior in the committed code."
        else:
            result = unresolved
        if getattr(self.source, "readme", None) is not None:
            result = result.replace("the committed code", "the project's README and code")
        pointer = f" Evidence at {self._places()}." if self.source else ""
        if self.relation == "contradicted" and not self.confirmed and self.judgement is not None:
            result = "The answer may differ from the code. One check is not enough to say so, so it is not counted against the candidate."
        elif not self.confirmed and self.relation != "admission":
            result = "Unconfirmed model verdict: " + result
        return f"Turn {self.turn}. {result}{pointer}"


def scores_text(judged):
    text = f"Score: {round(100 * judged.correct)} of 100 for correctness ({round(100 * judged.mark)} or more confirms the answer)"
    if judged.complete is not None:
        text += f", {round(100 * judged.complete)} of 100 for completeness ({round(100 * judged.complete_mark)} or more answers the question)"
    return text + "."


def accept(request, proposal):
    if not isinstance(proposal, Proposal):
        return None
    if (proposal.turn != request.turn or proposal.criterion != request.criterion
            or proposal.source != request.source
            or proposal.relation not in {"supported", "contradicted", "incomplete"}):
        return None
    if proposal.relation == "incomplete" and request.criterion != "event_status":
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


def first_and_last(commits):
    """The first and the last commit by date."""
    return list(dict.fromkeys((min(commits, key=lambda entry: (entry.author_time, entry.commit)), max(commits, key=lambda entry: (entry.author_time, entry.commit)))))


_FIXED = re.compile(r"\b(?:fix(?:ed|es)?|debugged|resolved|repaired)\b", re.I)


def _clauses_fixed(claim):
    """"Fixed an overflow in replay and a hang in lookup" names two repairs."""
    return [part for part in re.split(r"\s+and\s+(?=an?\s)|;|,\s+(?=an?\s)", claim) if len(part.split()) > 1]


class Interviewer:
    def __init__(self, worker=None):
        self.worker = RuleWorker() if worker is None else worker
        self.turns = []
        self.pending = None
        self.started = False

    def start(self, resume, repos, job_description, build_results, mode):
        if mode not in {"copilot", "ai_only"}:
            raise ValueError("unsupported interview mode")
        getattr(self.worker, "decisions", []).clear()
        self.preparation = prepare(resume, repos, job_description, build_results)
        self.requirements = self.preparation.requirements
        self.projects = [project.brief for project in self.preparation.projects]
        self.sources = {}
        self.questions = {}
        self.spoken = {}   # each question as it is asked (guide.py). `questions` has the short form, which the judge reads
        self.probe = None
        self.opening = None
        # Two hand-reviewed questions from early development, for the tests of the harness connection only. No interview uses them:
        # every project gets the same general questions, with and without a model.
        for project in self.preparation.projects if os.environ.get("AI_INTERVIEWER_TEST_PROBES") and not self._trusted() else ():
            if project.repository is None:
                continue
            snapshot = project.repository.snapshot
            if project.probe is not None:
                self.probe = project.probe
                self.questions = self.probe.questions(project.brief["name"])
                self.sources = {"event_status": self.probe.latest, "event_tie": self.probe.latest}
                if self.probe.selection is not None:
                    self.sources["event_fields"] = self.probe.selection
                self.opening = "event_status"
                break
            self.sources = refund_sources({"name": snapshot.repo}, snapshot=snapshot)
            if self.sources:
                self.questions = dict(QUESTIONS)
                self.opening = "duplicate"
                source = self.sources[self.opening]
                fact = "The refund method checks cancellation and clears the paid amount after credit."
                project.brief["statements"].append({"text": fact, "evidence": [source.evidence()]})
                break
        self.code_functions = {}
        self.code_follow_ups = {}
        self.mode = mode
        # The harder question after a good answer, and the easier one after no answer.
        self.step_up = {}
        self.step_down = {}
        self.assessment_probes = {}
        self.areas = dict.fromkeys(self.questions, "understanding")
        self.suggested = None
        self.replaced = set()
        self._index_functions()
        self._find_claim_gaps(build_results)
        max_pairs = (QUESTION_LIMIT - len(self.questions)) // 2
        functions = select_functions(self.preparation, max_pairs=max_pairs, reserved_questions=self.questions.values())
        for index, function in enumerate(functions, 1):
            primary, follow = f"code:{index}", f"code:{index}:follow"
            self.questions[primary], self.questions[follow] = function.questions(index - 1)
            self.spoken[primary], self.spoken[follow] = function.spoken(index - 1)
            self.sources[primary] = self.sources[follow] = function.excerpt
            self.code_functions[primary] = self.code_functions[follow] = function.name
            self.code_follow_ups[primary] = follow
            self.areas[primary] = self.areas[follow] = "understanding"
        self._add_flows()
        self.schedule = self._add_assessment_probes(functions)
        self.schedule += self._add_account_questions(self.schedule)
        if len(self.schedule) < QUESTION_LIMIT:
            self.schedule += self._add_hardest_part()
        # A function of one or two lines is a poor start when something in the same project needs explaining.
        slight = {key for key in self.schedule if key.startswith("code:") and self.gaps.get(self._project_of(key))
                  and self.sources[key].last - self.sources[key].first < 2}
        self.schedule.sort(key=lambda key: key in slight)
        self._add_purpose_questions()
        self._spell_out_paths()
        self._name_constructors()
        if self.opening is None:
            self.opening = next(iter(self.schedule), None)
        self.turns, self.pending, self.started = [], None, True
        self.follow_up = None
        self.awaiting = {}
        plan_keys = dict.fromkeys(key for key in (self.opening, *self.schedule) if key is not None)
        plan = [{"area": self.areas[key], "focus": self.questions[key]} for key in list(plan_keys)[:QUESTION_LIMIT]]
        self._check_claims()
        self._describe_decisions()
        return {"summary": self._summary(), "projects": self.projects, "plan": plan}

    def _summary(self):
        """What the interviewer should know first. Each point is repeated with its evidence in the statements."""
        matched = [project for project in self.projects if project["repo"] is not None]
        parts = [NO_MODEL] if getattr(self, "model_error", None) else []
        if not self.requirements:
            parts.append("No requirement could be read from the job description, so job fit is not asked about.")
        if personal := getattr(self.preparation, "personal", ()):
            parts.append(f"{len(personal)} line{'s' * (len(personal) != 1)} of the job description {'ask' if len(personal) != 1 else 'asks'} who the candidate is (such as age, gender or place) and not what "
                         "they can do. Left out.")
        parts += [f"The résumé lists {len(self.projects)} project{'s' * (len(self.projects) != 1)}, {len(matched)} with a repository."]
        if len(matched) > 1:
            parts.append(f"Closest to the role: {matched[0]['name']}.")
        checks = []
        for project in self.preparation.projects:
            name, details = project.brief["name"], project.ownership
            points = [gap.headline() for gap in getattr(self, "gaps", {}).get(name, ())]
            if project.repository is None:
                points.append("no repository to check it against")
            points += [f"the {step} failed" for step in ("build", "run") if project.brief.get(f"{step}_status") == "failure" and f"the {step} failed" not in points][:1]
            if details is not None and details.commits and details.identity_known and not details.matched:
                points.append("no commit carries the candidate's full name")
            if project.repository is not None and not any(is_code(source.path) and source.text.strip() for source in project.repository.sources):
                points.append("no source code is committed")
            elif details is not None and details.bulk:
                points.append("most of the code arrived in one commit")
            if points:
                checks.append(f"{name}: {'; '.join(points[:3])}.")
        if checks:
            parts.append("Check first. " + " ".join(checks))
        elif matched:
            parts.append("The builds succeeded and nothing in the repositories speaks against the résumé."
                         if self.built and all(project.get("build_status") == "success" for project in matched)
                         else "Nothing in the repositories speaks against the résumé.")
        counts = Counter(claim["status"] for project in self.projects for claim in project.get("claims", ()))
        parts.append(f"Résumé claims: {counts['verified']} verified, {counts['contradicted']} contradicted, "
                     f"{counts['unverifiable']} left for the interview.")
        return " ".join(" ".join(parts).split())

    def _describe_decisions(self):
        """Add the key decisions the questions build on to the brief."""
        for project in self.preparation.projects:
            for _, detail in [(key, detail) for key, (name, detail) in self.assessment_probes.items()
                              if name == project.brief["name"] and not key.endswith(":follow")]:
                if isinstance(detail, (DesignChoice, Technique)) and is_code(detail.excerpt.source.path):
                    project.brief["statements"].append({"text": detail.statement(), "evidence": [detail.excerpt.evidence()]})
            hunk = project.ownership.hunk if project.ownership is not None else None
            if hunk is not None:
                project.brief["statements"].append({
                    "text": f"The change by the candidate with the most to explain: commit {hunk.commit[:8]}"
                            f"{f' of {hunk.date}' if hunk.date else ''} in {hunk.path}.", "evidence": [hunk.evidence()]})

    def _add_flows(self):
        """Start each project with the way through it. One of its functions becomes the follow-up of a vague answer."""
        leads, kinds, self.more_angles, waiting = {}, set(), [], []
        for index, project in enumerate(self.preparation.projects, 1):
            if project.repository is None:
                continue
            wrote = project.ownership.wrote if project.ownership is not None else lambda excerpt: True
            name, key = project.brief["name"], f"flow:{index}"
            others = dict(angles(name, project.repository.sources, wrote, max(0, len(leads) - 1)))
            # The first project is told from start to end. Each later one gets a kind of question that has not come yet.
            kind = next((kind for kind in others if kind not in kinds and (leads or kind != "limits")), None)   # no interview opens with the limits
            found = None if leads and kind else project_flow(project.repository.sources, wrote)
            if found is None and kind is not None:
                found = others[kind]
                kinds.add(kind)
            if found is not None:
                self._add_flow(key, name, found, len(leads))
                leads[key] = next((code for code in self.code_follow_ups if self._project_of(code) == name), None)
                waiting.append((key, name, others))
        while any(others for *_, others in waiting):   # what is left, one for each project in turn, and no kind twice
            for key, name, others in waiting:
                kind = next(iter(others), None)
                if kind is None:
                    continue
                angle = others.pop(kind)
                if kind not in kinds:
                    kinds.add(kind)
                    self._add_flow(f"{key}:{kind}", name, angle, 0)
                    self.more_angles.append(f"{key}:{kind}")
        self.code_follow_ups = {**leads, **self.code_follow_ups}

    def _add_flow(self, key, name, found, place):
        self.questions[key] = " ".join((found.asks or flow_question(name, found, place)).split())
        self.spoken[key] = flow_spoken(name, found, place)
        self.sources[key], self.areas[key] = found, "understanding"
        self.code_functions[key] = f"how {name} works"

    def _add_probe(self, area, project, source, texts, label, detail, spoken):
        index = len(self.assessment_probes)
        key, follow = f"{area}:{index}", f"{area}:{index}:follow"
        if any(" ".join(text.split()).casefold() in
               {" ".join(question.split()).casefold() for question in self.questions.values()}
               for text in texts):
            return None
        self.questions[key], self.questions[follow] = (" ".join(text.split()) for text in texts)
        self.spoken[key], self.spoken[follow] = (" ".join(text.split()) for text in spoken)
        for criterion in (key, follow):
            self.sources[criterion] = source
            self.areas[criterion] = area
            self.code_functions[criterion] = label
            self.assessment_probes[criterion] = (project, detail)
        self.code_follow_ups[key] = follow
        return key

    def _spell_out_paths(self):
        """Name a file in full where its short name fits another file of the project too.

        A tester explained src/input.rs, and was compared with the input.rs of an old experiment in another folder.
        """
        paths = {project.repository.snapshot.repo: [source.path for source in project.repository.sources]
                 for project in self.preparation.projects if project.repository is not None}
        for key, source in self.sources.items():
            path = source.path if isinstance(source, CommitHunk) else source.source.path if isinstance(source, SourceExcerpt) else ""
            repo = source.repo if isinstance(source, CommitHunk) else source.source.repo if path else None
            short = short_path(path) if path else ""
            if short and short != path and sum(other == short or other.endswith("/" + short) for other in paths.get(repo, ())) > 1:
                for texts in (table for table in (self.questions, self.spoken) if key in table):
                    texts[key] = re.sub(rf"(?<![\w/]){re.escape(short)}(?![\w/])", lambda _: path, texts[key])

    def _name_constructors(self):
        """Say whose constructor is meant. "Would constructor still cope?" names nothing that a person remembers."""
        sources = {(source.repo, source.path): source.lines for project in self.preparation.projects if project.repository is not None
                   for source in project.repository.sources}
        for key, text in self.spoken.items():   # the question of the reply without a model has no spoken form
            source = self.sources.get(key)
            if isinstance(source, CommitHunk):
                found = guide.class_around(sources.get((source.repo, source.path), ()))
            elif isinstance(source, SourceExcerpt):
                found = guide.class_around(source.source.lines, source.first)
            else:
                continue
            self.spoken[key] = guide.name_constructor(text, found)

    def _add_purpose_questions(self):
        """Level 1: what the project is for. Asked only when a how question got no answer."""
        for index, project in enumerate(self.preparation.projects, 1):
            keys = [key for key, function in self.sources.items() if key.startswith(("code:", "flow:"))
                    and project.repository is not None and function.source.repo == project.repository.snapshot.repo]
            described = next((item["evidence"][0] for item in project.brief["statements"]
                              if item["text"].startswith("The README describes")), None)
            if not keys or described is None:
                continue
            source = next(source for source in project.repository.sources if source.path == described["path"])
            first, last = described["start_line"], described["end_line"]
            key, name = f"what:{index}", project.brief["name"]
            self.questions[key] = f"In a sentence or two, what is {name} for, and who would use it?"
            self.spoken[key] = guide.purpose(name)
            self.sources[key] = SourceExcerpt(source, first, last, "\n".join(source.lines[first - 1:last]))
            self.areas[key] = "understanding"
            self.code_functions[key] = name
            self.step_down.update(dict.fromkeys(keys, key))

    def _add_attribution(self, project):
        """Ask what the candidate did. Used where no commit can be tied to them, and on an admission."""
        details, name = project.ownership, project.brief["name"]
        if details is None or not details.commits:
            return None
        witness = CommitHunk(details.repo, (details.possible or details.commits)[0].commit, "", "", ())
        account = " ".join(details.possible[0].author_name.split())[:60] if details.possible else ""
        others = f"{len(details.possible)} of the {len(details.commits)} commits in {name} are by \"{account}\"." if account else ""
        return self._add_probe("ownership", name, witness, (
            f"{others} Is that your account, and what did you build in those commits?" if account else f"What was your personal contribution to {name}?",
            f"For {name}, can you clarify whether you contributed any code or other work?"
        ), name, "attribution", guide.attribution(name, others))

    def _attribution_key(self, name):
        """The next unasked attribution question for a project, created when needed."""
        asked = {finding.criterion for finding in self.turns}
        keys = [key for key, (project, detail) in self.assessment_probes.items()
                if project == name and detail == "attribution"]
        if not keys:
            project = next((item for item in self.preparation.projects if item.brief["name"] == name), None)
            key = self._add_attribution(project) if project is not None else None
            return key
        return next((key for key in keys if key not in asked), None)

    def _add_hardest_part(self):
        """What only somebody who built it can tell. No code settles the answer, so it is recorded and never scored."""
        if self.mode == "ai_only":   # it cannot change the report, and nobody is there to listen
            return []
        project = next((item for item in self.preparation.projects if item.repository is not None and item.match.claims), None)
        if project is None:
            return []
        name = project.brief["name"]
        key = self._add_probe("ownership", name, ResumeSource(name, project.match.claims[0].quote), (
            f"Which part of {name} took you the longest to get right, and what made it hard?",
            f"What did you try first there, and how did you notice that it did not work?"), name, "account", guide.hardest(name))
        return [key] if key else []

    def _add_assessment_probes(self, functions):
        add = self._add_probe
        # One question about each project first: the way through it, or else one of its functions.
        understanding, others, seen = [], [], set()
        for key in self.code_follow_ups:
            name = self._project_of(key)
            (others if name in seen else understanding).append(key)
            seen.add(name)
        understanding += others
        ownership, design, job, gaps = [], [], [], []
        # A job-fit question about a function that is already asked about adds nothing.
        covered = {(function.excerpt.source.repo, function.excerpt.source.path, function.excerpt.first)
                   for function in functions}
        job_fallback, others_code = [], set()
        reserved_requirements = set()
        for project in self.preparation.projects:
            details = project.ownership
            if details is None:
                continue
            name = project.brief["name"]
            gap = next(iter(getattr(self, "gaps", {}).get(name, ())), None)
            if gap is not None and gap.excerpt is not None and len(gaps) < MAX_GAP_QUESTIONS:
                gaps.append(add("ownership", name, gap.excerpt, gap.questions(name), name, gap, gap.spoken(name)))
                if gap.kind not in {"credit", "team", "language", "missing", "build", "time"}:
                    # One question settles these. Who wrote what is worth a second one.
                    self.code_follow_ups.pop(gaps[-1], None)
            if details.hunk:
                hunk = details.hunk
                ownership.append(add("ownership", name, hunk, hunk.questions(len(ownership)), hunk.path, "hunk", hunk.spoken(len(ownership))))
            elif gap is None or gap.kind != "credit" or gap.excerpt is None or not gaps or self.assessment_probes.get(gaps[-1], (None,))[0] != name:
                # The question about another named author already asks what the candidate wrote.
                ownership.append(self._add_attribution(project))
            selected = [function for function in functions if function.excerpt.source.repo == details.repo]
            # What the candidate decided and put on the résumé comes before a small choice inside one function.
            choice = (technique(project, details.wrote) if project.repository is not None else None) or design_choice(project, selected)
            if choice:
                covered.add((details.repo, choice.excerpt.source.path, choice.excerpt.first))
                key = add("design_reasoning", name, choice.excerpt, choice.questions(name, len(design)) if isinstance(choice, Technique) else choice.questions(),
                          choice.function if isinstance(choice, Technique) else choice.name, choice,
                          choice.spoken(name, len(design)) if isinstance(choice, Technique) else choice.spoken())
                design.append(key)
                if key is not None:
                    about = choice.function if isinstance(choice, Technique) else choice.name
                    self.step_up[key] = add("design_reasoning", name, choice.excerpt, adaptation_questions(about, choice.excerpt), about, "adapt",
                                            adaptation_spoken(about, choice.excerpt))
            for requirement, excerpt in project.connections.items():
                if requirement in reserved_requirements:
                    continue
                place = (details.repo, excerpt.source.path, excerpt.first)
                if place in covered:
                    avoid = {(path, first) for repo, path, first in covered if repo == details.repo}
                    excerpt = requirement_links({requirement: self.requirements[requirement]},
                                                project.repository.sources, avoid=avoid, wrote=details.wrote).get(requirement, excerpt)
                asks = f'The role asks for "{_short_requirement(requirement)}".'
                said = f'The role asks for "{_short_requirement(requirement, SPOKEN_REQUIREMENT)}".'
                path = short_path(excerpt.source.path) + ("" if len(self.preparation.projects) == 1 else f" of {name}")
                function = enclosing_function(excerpt.source, excerpt.first)
                if excerpt.source.path.casefold().endswith("dockerfile"):
                    label = "Dockerfile"
                    texts = (f"{asks} In {path}, what does each step do, and why are the steps in this order?",
                             f"{asks} In {path}, which steps run again when only the source code changes, and why?")
                    spoken = guide.dockerfile(said, path)
                elif excerpt.source.path.casefold().endswith(".css"):
                    label = excerpt.source.path
                    texts = (f"{asks} In {path}, what do the layout rules from line {excerpt.first} to {excerpt.last} do for the page?",
                             f"{asks} In {path}, how would the page look without the rules from line {excerpt.first} to {excerpt.last}?")
                    spoken = guide.layout(said, path, excerpt.first, excerpt.last)
                elif function is not None and (function.excerpt.first, function.excerpt.last) == (excerpt.first, excerpt.last):
                    label = function.name
                    place = sum(key.startswith("job_fit") and not key.endswith(":follow") for key in self.questions)
                    texts = ((f"{asks} In {path}, how does {label} work, step by step?",
                              f"{asks} Pick one concrete input for {label} in {path}. What happens to it on the way, and what comes out?",
                              f"{asks} Explain {label} in {path} as in a code review: what does it take, what does it decide, and what does it leave behind?")[place % 3],
                             f"{asks} In {path}, what does {label} produce or change, and when?")
                    spoken = guide.job_function(said, label, path, place), guide.job_result(said, label, path)
                    above = "\n".join(excerpt.source.lines[max(0, excerpt.first - 5):excerpt.first])
                    if re.match(r"test(?:_|[A-Z])", label) or "#[test]" in above:
                        texts = (f"{asks} What does the test {label} in {path} check, step by step, and which mistake in the program would it catch?", texts[1])
                        spoken = guide.job_test(said, label, path), spoken[1]
                    if re.match(r"[Tt]est(?:_|[A-Z])", label) or "#[test]" in above:
                        spoken = spoken[0], guide.job_test_result(said, label, path)
                else:
                    # Loose lines of a script. Nobody remembers line numbers, so the question is about the file.
                    label = excerpt.source.path
                    first, last = max(1, excerpt.first - 15), min(len(excerpt.source.lines), excerpt.last + 35)
                    excerpt = SourceExcerpt(excerpt.source, first, last, "\n".join(excerpt.source.lines[first - 1:last]))
                    texts = (f"{asks} What is {path} for, and which steps does it go through?",
                             f"{asks} What goes into {path}, and what is different after it has run?")
                    spoken = guide.script(said, path)
                key = add("job_fit", name, excerpt, texts, label, requirement, spoken)
                if key is not None:
                    covered.add((details.repo, excerpt.source.path, excerpt.first))
                    reserved_requirements.add(requirement)
                    job_fallback.append(key)
                    if not details.wrote(excerpt):
                        others_code.add(key)   # a teammate's code shows little about the candidate, so it comes last
            if job_fallback and len(job) < len(self.preparation.projects):
                selected = next((key for key in job_fallback if self.assessment_probes[key][0] == name and key not in others_code), None)
                if selected is not None:
                    job.append(selected)
                    job_fallback.remove(selected)
        # Interleave the assessment areas and give each project a design question before using the remaining
        # turns for more requirements, and only then for more parts of the same projects.
        first, more = understanding[:len(seen)], understanding[len(seen):]
        # Only the first project's commit comes early. To remember a commit is harder than to explain a design.
        early, late = ownership[:1], [None, *ownership[1:]]
        columns = (gaps, early, design, job, first, late) if self.opening else (first, gaps, early, design, job, late)
        # Single functions fill what is left. More than one for a project feels like a test of memory.
        kept = Counter()
        more = [key for key in more if (kept.update([self._project_of(key)]) or kept[self._project_of(key)] <= 1)]
        ranked = sorted(job_fallback, key=lambda key: (key in others_code, self.requirements[self.assessment_probes[key][1]] != "must"))
        own = [key for key in ranked if key not in others_code]
        # Another kind of question first, one for each project in turn, then further requirements.
        mixed = [key for row in zip_longest(getattr(self, "more_angles", ()), own) for key in row if key is not None]
        return ([key for row in zip_longest(*columns) for key in row if key is not None] + mixed + more
                + [key for key in ranked if key in others_code])

    def suggest(self):
        self._require_started()
        if self.pending or len(self.turns) >= QUESTION_LIMIT:
            return {"question": None, "reason": "The reviewed interview has no further question."}
        criterion = getattr(self, "follow_up", None) if self.turns else getattr(self, "opening", None)
        if criterion is None:
            remaining = self._remaining()
            if getattr(self, "mode", None) == "ai_only" and self._enough(remaining):
                return {"question": None, "reason": "Every area and project has been asked about. "
                                                    "Another question would not change the report."}
            reserved = self._reserved_primaries(remaining)
            eligible = reserved if QUESTION_LIMIT - len(self.turns) <= len(reserved) else remaining
            criterion = next(iter(eligible), None)
        if criterion is None:
            return {"question": None, "reason": "The reviewed interview has no further question."}
        self.suggested = criterion
        source = self.sources[criterion]
        project = self._project_of(criterion)
        area = getattr(self, "areas", {}).get(criterion, "understanding")
        evidence = [source.evidence()]
        if area == "job_fit":
            _, requirement = self.assessment_probes[criterion]
            evidence.append({"type": "job_description", "quote": requirement})
        return {"question": self._asks(criterion), "reason": self._reason(criterion, area, project),
                "area": area, "project": project, "evidence": evidence}

    def _remaining(self):
        asked = {finding.criterion for finding in self.turns} | getattr(self, "replaced", set())
        keys = [key for key in getattr(self, "schedule", ()) if key not in asked]
        if not self._trusted():
            return keys
        if self._forgot_a_commit():   # they come last, so that the rest of the interview is about what the person can explain
            keys.sort(key=lambda key: self.assessment_probes.get(key, (None, None))[1] == "hunk")
        # A question about a requirement that another answer already showed would add nothing.
        still_open = self._open_requirements()
        settled = [key for key in keys if self.areas[key] == "job_fit" and self.assessment_probes[key][1] not in still_open]
        return [key for key in keys if key not in settled]

    def _reason(self, criterion, area, project):
        """One line on why this question comes now, from the last answer where there is one."""
        label = area.replace("_", " ")
        last = self.turns[-1] if self.turns else None
        if last is not None and criterion == getattr(self, "follow_up", None):
            if last.relation == "admission":
                return "The candidate said they did not write this project, so this gives them the chance to correct that."
            if criterion in self.step_down.values():
                return "The last answer did not explain how it works, so this starts from what the project is for."
            if criterion in self.step_up.values():
                return "The last answer gave a sound reason, so this asks how the design would adapt to a new constraint."
            if last.relation == "supported":
                return "The last answer fits the code, so this checks the same part from another side."
            if last.relation == "contradicted":
                return "The last answer conflicts with the code, so this asks about the same part again."
            return "The last answer was vague or could not be confirmed, so this goes deeper into the same part."
        if isinstance(self.sources[criterion], ResumeSource):
            return f"No supplied code shows this, so it asks for the candidate's own account of {project}. The answer is recorded and not scored."
        if area == "ownership":
            detail = self.assessment_probes[criterion][1]
            if isinstance(detail, ClaimGap):
                return detail.reason(project)
            return (f"Ownership of {project} is untested, and the current code no longer shows the earlier version."
                    if detail == "hunk" else f"No commit in {project} carries the candidate's full name or e-mail, so this asks them directly.")
        source = self.sources[criterion]
        opening = "Opens with" if last is None else "Moves on to"
        return f"{opening} {label}: " + {
            "understanding": (source.reason if getattr(source, "reason", "") else f"an author can follow {project} from start to end, and not only one function of it."
                              if isinstance(source, Flow) else f"can the candidate explain a part of {project} that fits the résumé and the role?"),
            "design_reasoning": f"can the candidate say why {project} is built this way?",
            "job_fit": f"does {project} show this requirement of the role?"}[area]

    def _enough(self, remaining):
        """AI-only mode: is everything settled that a question could still settle?"""
        recent = self.turns[-4:]
        if len(recent) == 4 and all(finding.note == NO_ANSWER for finding in recent):
            return True
        if self._reserved_primaries(remaining):
            return False
        for area in AREAS:
            turns = [finding for finding in self.turns if self.areas.get(finding.criterion) == area]
            if area == "job_fit" and self._trusted() and any(
                    self.areas[key] == area and self.requirements[self.assessment_probes[key][1]] == "must" for key in remaining):
                return False   # a must-have requirement can still be shown
            shown = any(finding.relation == "supported" and finding.confirmed for finding in turns)
            if not shown and len(turns) < 2 and any(self.areas[key] == area for key in remaining):
                return False
        return True

    def _add_account_questions(self, schedule):
        """Fill a short plan with questions about the résumé itself.

        A project without a repository, or one with little code, still has claims to talk about. No answer to these can be
        checked against code, so they are recorded and never counted for or against the candidate.
        """
        asks = []
        projects = [project for project in self.preparation.projects if project.match.claims]
        # An answer that nothing can confirm does not change the report. Without an interviewer, only a project that
        # would get no question at all gets these.
        alone = self.mode == "ai_only"
        thin = [project for project in projects if project.repository is None
                or sum(self._project_of(key) == project.brief["name"] for key in schedule) < (1 if alone else 3)]
        for project in thin:
            name, claims = project.brief["name"], project.match.claims
            figure = next((claim for claim in claims if project.repository is None and _FIGURE.search(claim.text)), None)
            if figure is not None:
                shown = " ".join(_FIGURE.search(figure.text).group().split())
                asks.append((0, "ownership", name, figure, name, (
                    f"Your résumé gives the figure \"{shown}\" for {name}. How did you measure it, on what machine and with what input?",
                    f"What is the slowest or weakest case of {name}, and how did you find it?"), (guide.figure(shown, name), guide.slowest(name))))
            told = [claim for claim in claims if claim is not figure and not re.match(r"[\w ]{0,20}(?:stack|tools?|technolog\w+)\s*:", claim.text, re.I)]
            claim = next(iter(told), claims[0])   # a list of tools is nothing to explain
            asks.append((1, "understanding", name, claim, name, (
                f"Your résumé says: \"{short_claim(claim.text)}\". How does that work in {name}, step by step?",
                f"Take one concrete input. What happens to it in that part of {name}?"), guide.claim(short_claim(claim.text), name)))
            asks.append((2, "design_reasoning", name, claims[-1], "design", (
                f"In {name}, which design decision mattered most, what else did you consider, and why did you reject it?",
                f"What would break first in {name} with a hundred times more data, and what would you change?"), guide.decision(name)))
        linked = {requirement for project in projects for requirement in project.connections}
        for requirement, priority in self.requirements.items():
            if requirement in linked or priority != "must" or not projects or alone or _EDUCATION.search(requirement):
                continue
            words = _stems(requirement)
            claim, project = max(((claim, project) for project in projects for claim in project.match.claims),
                                 key=lambda item: sum(self.rarity.get(stem, self.rarest) for stem in _stems(item[0].text) if stem in words and len(stem) > 3))
            asks.append((3, "job_fit", project.brief["name"], claim, requirement, (
                f'The role asks for "{_short_requirement(requirement)}". Where did you use it in your projects, and what did you do there yourself?',
                f"What went wrong with {_short_requirement(requirement)} there at first, and how did you find the cause?"), guide.skill(_short_requirement(requirement, SPOKEN_REQUIREMENT))))
        added = []
        for _, area, name, claim, detail, texts, spoken in sorted(asks, key=lambda ask: ask[0]):
            if len(schedule) + len(added) >= QUESTION_LIMIT:
                break
            added.append(self._add_probe(area, name, ResumeSource(name, claim.quote), texts, name, detail, spoken))
        return [key for key in added if key is not None]

    def _forgot_a_commit(self):
        return any(turn.note == NO_ANSWER and self.assessment_probes.get(turn.criterion, (None, None))[1] == "hunk" for turn in self.turns)

    def _reserved_primaries(self, remaining):
        """Protect one question per untested area, every project's ownership and two design questions."""
        areas = getattr(self, "areas", {})
        covered = self._tested_areas()
        designs = len({self._project_of(finding.criterion) for finding in self.turns
                       if areas.get(finding.criterion) == "design_reasoning"})
        reserved = []
        for key in remaining:
            if isinstance(self.sources.get(key), ResumeSource):
                continue   # it cannot be scored, so it never takes the place of a question that can
            area = areas[key]
            if area == "ownership" and self._forgot_a_commit() and self.assessment_probes[key][1] == "hunk":
                continue   # another commit is no use to somebody who could not say anything about the first one
            if area not in covered or area == "ownership" or (area == "design_reasoning" and designs < 2):
                reserved.append(key)
                covered.add(area)
                designs += area == "design_reasoning"
        return reserved

    def asked(self, question):
        self._require_started()
        if self.pending or len(self.turns) >= QUESTION_LIMIT:
            raise ValueError("cannot open another turn")
        if not isinstance(question, str) or not question.strip() or "\n" in question or "\r" in question:
            raise ValueError("question must be one nonempty line")
        normalized = " ".join(question.split()).casefold()
        questions = getattr(self, "questions", QUESTIONS)
        criterion = next((key for key, known in questions.items() if normalized in {known.casefold(), self._asks(key).casefold()}), None)
        if criterion is not None:
            question = questions[criterion]   # the judge reads the short form, with which its marks were chosen
        elif getattr(self, "preparation", None) is not None:
            criterion = self._bind_question(question, "")
        self.pending = (question, criterion)
        self._prepare_judge(question, criterion)
        return {}

    def _asks(self, criterion):
        """The question as it is asked."""
        return getattr(self, "spoken", {}).get(criterion) or getattr(self, "questions", QUESTIONS).get(criterion)

    def _prepare_judge(self, question, criterion):
        """Let the judge read the code while the candidate is still answering."""
        prepare = getattr(self.worker, "prepare", None)
        source = self.sources.get(criterion)
        detail = getattr(self, "assessment_probes", {}).get(criterion, (None, None))[1]
        if prepare is None or source is None or isinstance(source, ResumeSource) or detail == "attribution" or isinstance(detail, ClaimGap):
            return
        try:
            prepare(Request(len(self.turns) + 1, criterion, self._judged_question(criterion, question), "", source, getattr(self, "probe", None),
                            self.purpose(criterion)))
        except (OSError, TimeoutError, ValueError, RuntimeError):
            pass   # the notes are written again, or skipped, when the answer arrives

    def purpose(self, criterion):
        """What a good answer to this question has to do. This selects the judge's instructions."""
        if criterion.startswith("what:"):
            return "what"
        if criterion.startswith("flow:"):
            return "how"
        if criterion.startswith("own:") and isinstance(self.sources.get(criterion), CommitHunk):
            return "change"
        if criterion.startswith("own:") and not criterion.endswith(":follow"):
            return own_purpose(self.questions[criterion])
        detail = getattr(self, "assessment_probes", {}).get(criterion, (None, None))[1]
        if criterion.endswith(":follow"):
            return follow_purpose(detail, self.questions[criterion])
        if detail == "adapt":
            return "adapt"
        if detail == "hunk":
            return "change"
        if getattr(self, "areas", {}).get(criterion) == "design_reasoning":
            return "why"
        return follow_purpose(None, getattr(self, "questions", QUESTIONS).get(criterion, ""))

    def _judged_question(self, criterion, question):
        """The question as the judge reads it. A follow-up about "that" situation needs the earlier question."""
        question = without_change(question)
        if self.purpose(criterion) != "next":
            return question
        return f"{self.questions[criterion.removesuffix(':follow')]} Follow-up question: {question}"

    def record(self, candidate_answer):
        self._require_started()
        if self.pending is None or not isinstance(candidate_answer, str):
            raise ValueError("a recorded answer requires a pending question and text")
        question, criterion = self.pending
        turn = len(self.turns) + 1
        settled = getattr(self.worker, "choose_code", None) is not None and criterion is not None
        if (getattr(self, "preparation", None) is not None and not settled
                and (criterion is None or criterion.startswith("own:"))):
            # The answer's own words often settle which code the interviewer meant.
            for table in (self.questions, self.spoken, self.sources, self.areas, self.code_functions, self.code_follow_ups):
                for key in [key for key in table if key.startswith(f"own:{turn}") and key.removeprefix(f"own:{turn}") in {"", ":follow"}]:
                    del table[key]
            criterion = self._bind_question(question, candidate_answer)
        criterion = self._bind_admission(criterion, candidate_answer)
        source = self.sources.get(criterion)
        finding, incomplete, judgement, off_question, plan, broken, proposal = None, None, None, False, None, False, None
        said = any(map(str.isalnum, candidate_answer))   # "..." and "?!" are no answer
        repeats = guide.only_repeats(candidate_answer, getattr(self, "questions", QUESTIONS).get(criterion, question), self._asks(criterion) or "")
        probe = getattr(self, "assessment_probes", {}).get(criterion)
        detail = probe[1] if probe else None
        if detail == "attribution":
            if explicit_admission(candidate_answer):
                finding = Finding(turn, question, criterion, "admission", source, candidate_answer.strip(), False)
        elif isinstance(detail, ClaimGap):
            # What the repository shows about the claim is already known. The answer cannot change it.
            if candidate_answer.strip() and not _NO_ANSWER.fullmatch(candidate_answer):
                finding = Finding(turn, question, criterion, "unresolved", source, _opening_quote(candidate_answer),
                                  note=detail.result(candidate_answer, self._paths(source.source.repo)))
        elif source is not None and not isinstance(source, ResumeSource) and said and not repeats:
            request = Request(turn, criterion, self._judged_question(criterion, question), candidate_answer, source, getattr(self, "probe", None),
                              self.purpose(criterion))
            try:
                proposal = self.worker.propose(request)
                judgement, plan = getattr(proposal, "judgement", None), getattr(proposal, "plan", None)
                if (self._trusted() and proposal is not None and proposal.relation == "incomplete" and judgement is not None
                        and judgement.complete is not None and judgement.complete < PARTIAL_FROM):
                    off_question, judgement = True, None
                elif self._trusted() and proposal is not None and proposal.relation == "incomplete":
                    incomplete = (f"What the answer says fits the code, but it leaves the question open. A full answer says "
                                  f"{ANSWER_NEEDS[request.purpose]}.")
                else:
                    finding = accept(request, proposal)
            except (OSError, TimeoutError, ValueError, RuntimeError):
                finding = None
                broken = True
            broken = broken or getattr(proposal, "failed", False)
        if finding is None:
            note = (NO_ANSWER if not said or _NO_ANSWER.fullmatch(candidate_answer) else ONLY_REPEATS if repeats else MODEL_FAILED if broken else NO_CODE if isinstance(source, ResumeSource) else OWN_ACCOUNT if detail == "attribution"
                    else NOT_ABOUT_CODE if source is None else ONLY_PLANS if getattr(plan, "only", False) else OFF_QUESTION if off_question else incomplete if incomplete else NOT_CONFIRMED_BY_MATCH if criterion.startswith("own:")
                    else NOT_CONFIRMED)
            quote = _opening_quote(candidate_answer)
            if detail == "attribution" and note == OWN_ACCOUNT:
                project = next(item for item in self.preparation.projects if item.brief["name"] == probe[0])
                compared = account_against_history(candidate_answer, project.ownership)
                if compared is not None:
                    note, source = compared[0], replace(source, commit=compared[1])
            finding = Finding(turn, question, criterion, "unresolved", source if quote else None, quote, note=note,
                              partial=bool(incomplete and quote))
        code_functions = getattr(self, "code_functions", {})
        if criterion in code_functions:
            finding = replace(finding, function_name=code_functions[criterion])
        model_verdict = getattr(self.worker, "model_verdict", not isinstance(self.worker, RuleWorker))
        # The notes judge checks that the question itself was answered. Older judges only check that a sentence is
        # true, so their support waits for a second answer about the same part.
        trusted = self._trusted()
        if (detail == "hunk" and finding.relation == "supported" and not trusted
                and not claim_terms_grounded(finding.quote, source)):
            finding = replace(finding, relation="unresolved")
        # Evidence for the interviewer's own question is found by matching words, so a model's "no" stays provisional.
        found = criterion is not None and criterion.startswith("own:")
        # In the first interview with a real candidate the model called five of ten partly right answers a conflict.
        # One such call is a hint. It counts only when a second answer about the same part conflicts as well.
        if finding.relation == "contradicted" and model_verdict and (trusted or probe is not None or found):
            finding = replace(finding, confirmed=False)
            earlier = getattr(self, "doubts", {}).pop(criterion, None)
            if trusted and earlier is not None:
                self.turns[earlier] = replace(self.turns[earlier], confirmed=True, linked_turn=turn)
                finding = replace(finding, confirmed=True, linked_turn=self.turns[earlier].turn)
        if ((finding.relation == "supported" and (model_verdict or probe is not None) and not trusted)
                or finding.relation == "admission"):
            finding = replace(finding, confirmed=False)
            confirms = getattr(self, "awaiting", {}).pop(criterion, None)
            if confirms is not None:
                earlier = self.turns[confirms]
                distinct = " ".join(earlier.quote.casefold().split()) != " ".join(finding.quote.casefold().split())
                if earlier.relation == finding.relation and (probe is None or distinct or detail == "attribution"):
                    self.turns[confirms] = replace(earlier, confirmed=True, linked_turn=turn)
                    finding = replace(finding, confirmed=True, linked_turn=earlier.turn)
        finding = replace(finding, judgement=judgement, plan=plan)
        about = "" if isinstance(source, ResumeSource) else getattr(source, "text", "")
        about = f"{question}\n{about}" if isinstance(about, str) else question
        if split_answer(candidate_answer, about)[1]:
            finding = replace(finding, aside=TO_GRADER, aimed=aimed_part(candidate_answer, about))
        self.turns.append(finding)
        self.pending = None
        follow_up = self._next_question(criterion, finding)
        self.follow_up = follow_up
        if not finding.confirmed and finding.relation in {"supported", "admission"}:
            # Any later question on the same part can confirm this answer, whichever is asked.
            siblings = {follow_up, getattr(self, "code_follow_ups", {}).get(criterion),
                        getattr(self, "step_up", {}).get(criterion)} - {None}
            self.awaiting = {**getattr(self, "awaiting", {}), **dict.fromkeys(siblings, len(self.turns) - 1)}
        if trusted and finding.relation == "contradicted" and not finding.confirmed:
            siblings = {follow_up, getattr(self, "code_follow_ups", {}).get(criterion)} - {None}
            self.doubts = {**getattr(self, "doubts", {}), **dict.fromkeys(siblings, len(self.turns) - 1)}
        return {"assessment": self._explained(finding), "follow_up": self._asks(follow_up),
                "evidence": finding.evidence()}

    def _explained(self, finding):
        """The feedback: result, scores, the model's reading of the code, what it shows about the person, and where the interview stands."""
        judged = finding.judgement
        plan = finding.plan.shown(reason=self.mode == "copilot") if finding.plan is not None else ""
        if judged is None:
            return "\n".join(filter(None, (finding.text(), plan)))
        lines = [replace(finding, aside="").text(), scores_text(judged)]
        if judged.parts:
            lines.append("What the answer says, part by part: " + "; ".join(judged.parts) + ".")
        # In AI-only mode the candidate reads the feedback, and the next question can be about the same code.
        # Notes about a change that nobody has made yet are guesses: 7 of 7 that a reviewer read were wrong or beside the point.
        if judged.reading and self.mode == "copilot" and self.purpose(finding.criterion) not in {"adapt", "next"}:
            where = f" ({finding.source.pointer()})" if finding.source is not None else ""
            lines.append(f"The model's reading of the code, to compare with the lines themselves{where}: {judged.reading}")
        lines.append(self._meaning(finding))
        lines.append(plan)
        lines.append(self._standing())
        return "\n".join(filter(None, lines)) + finding.aside

    def _meaning(self, finding):
        """What this one answer shows about the person."""
        purpose = self.purpose(finding.criterion)
        if finding.relation == "supported" and finding.confirmed:
            level = self._question_level(finding)
            public = " The README tells much of this too, so a question about one part shows more." if getattr(finding.source, "readme", None) else ""
            return f"What it shows: level {level} of 4, the candidate {LEVEL_MEANS[level]}.{public} {NEXT_LEVEL[level]}"
        if finding.partial:
            return f"What it shows: level 1 of 4 so far. The candidate knows a part of it, and the follow-up can show the rest."
        if finding.relation == "contradicted" and finding.confirmed:
            return ("What it shows: two answers about this part differ from the code, so the candidate probably has a different picture of it. "
                    "Ask them to walk through the cited lines before you conclude anything.")
        if finding.relation == "contradicted":
            return "What it shows: nothing yet. Read the cited lines, or ask the candidate to walk through them. The model can be wrong here."
        return f"What it shows: nothing for or against the candidate yet. A clear answer says {ANSWER_NEEDS[purpose]}."

    def _standing(self):
        """Where the interview stands, from the same rules as the final report."""
        report = self.report()
        areas = [area.replace("_", " ") + (" not shown yet" if skill["level"] is None else f" level {skill['level']}")
                 for area, skill in report["skills"].items()]
        fit = sum(item["level"] is not None for item in report["job_fit"])
        scored = [item.judgement.correct for item in self.turns if item.judgement is not None]
        return (f"So far: {', '.join(areas)}; {fit} of {len(report['job_fit'])} job requirements shown; "
                f"average score {round(100 * sum(scored) / len(scored))} over {len(scored)} judged {'answer' if len(scored) == 1 else 'answers'}.")

    def _next_question(self, criterion, finding):
        """Raise the level after a good answer, go deeper after a vague one, ease off after none."""
        if len(self.turns) >= QUESTION_LIMIT:
            return None
        asked = {item.criterion for item in self.turns}
        reviewed = {"duplicate": "status", "event_status": "event_tie"}.get(criterion)
        step_up, step_down = getattr(self, "step_up", {}), getattr(self, "step_down", {})
        deeper = getattr(self, "code_follow_ups", {}).get(criterion)
        if reviewed is not None:
            choices = [] if finding.relation == "supported" and finding.confirmed else [reviewed]
        elif finding.relation == "supported":
            # Level 4 needs to be shown once. After that a question on another requirement is worth more.
            adapted = any(item.relation == "supported" and item.criterion in step_up.values() for item in self.turns)
            choices = [None if adapted else step_up.get(criterion), *([] if finding.confirmed else [deeper])]
        elif finding.relation == "admission":
            choices = [] if finding.confirmed else [deeper]
        elif finding.note == NO_ANSWER:
            choices = [step_down.get(criterion)]
        else:
            # One more question about the same part is enough. Testers got three in a row about one function.
            again = self._trusted() and len(self.turns) > 1 and getattr(self, "code_follow_ups", {}).get(self.turns[-2].criterion) == criterion
            choices = [None if again else deeper, step_down.get(criterion)]
        if any(self.areas.get(item.criterion) == "understanding" and item.relation == "supported"
               for item in self.turns if getattr(self, "areas", None)):
            choices = [key for key in choices if key not in step_down.values()]
        key = next((key for key in choices if key in self.sources and key not in asked), None)
        if key is not None and reviewed is None and getattr(self, "schedule", None):
            if len(self.turns) + len(self._reserved_primaries(self._remaining())) >= QUESTION_LIMIT:
                return None
        return key

    def _index_functions(self):
        """Index every function in the matched repositories, for questions we did not write."""
        self.function_index = []
        spread = Counter()
        for project in self.preparation.projects:
            if project.repository is None:
                continue
            for source in project.repository.sources:
                for function in function_pool(source, min_lines=1):
                    # The signature and any comment sit just above the body.
                    above = "\n".join(source.lines[max(0, function.excerpt.first - 5):function.excerpt.first - 1])
                    stems = _stems(f"{source.path}\n{above}\n{function.excerpt.text}")
                    for stem, count in _stems(function.name).items():
                        stems[stem] += 3 * count
                    self.function_index.append((function, stems, sum(stems.values())))
                    spread.update(stems.keys())
        total = len(self.function_index)
        self.average_length = sum(length for *_, length in self.function_index) / total if total else 0.0
        self.rarity = {stem: log(1 + (total - count + 0.5) / (count + 0.5)) for stem, count in spread.items()}
        self.rarest = log(1 + (total + 0.5) / 0.5)

    def claim_excerpts(self, claim, repo):
        """The functions that best match a resume claim: BM25 over the project's own code, at most three."""
        wanted = _stems(claim)
        scored = []
        for position, (function, stems, length) in enumerate(self.function_index):
            if function.excerpt.source.repo != repo or function.excerpt.last - function.excerpt.first < 1:
                continue
            value = sum(self.rarity[stem] * stems[stem] * 2.2 / (stems[stem] + 1.2 * (0.25 + 0.75 * length / self.average_length))
                        for stem in wanted if stem in stems)
            if value:
                scored.append((-value, position, function))
        chosen = []
        for _, _, function in sorted(scored, key=lambda item: item[:2])[:3]:
            source, first = function.excerpt.source, function.excerpt.first
            last = min(function.excerpt.last, first + 44)
            chosen.append(SourceExcerpt(source, first, last, "\n".join(source.lines[first - 1:last])))
        return chosen

    def _find_claim_gaps(self, build_results):
        """Compare the résumé's technologies, authorship and figures with each repository."""
        self.gaps, self.own_part = {}, set()
        builds = {item["repo"]: item for item in build_results if not no_build(item)}
        self.built = bool(builds)
        for project in self.preparation.projects:
            if project.repository is None or not self.preparation.resume_text:
                continue
            repo, brief = project.repository.snapshot.repo, project.brief

            def nearest(text):
                return self.claim_excerpts(text, repo)

            for claim, claimed, recorded, line in test_counts(project.match.claims, builds.get(repo, {})):
                if claimed == recorded:
                    logged = {"type": "build", "repo": repo, "quote": line}
                    brief["statements"].append({"text": f"The supplied log confirms the {claimed} tests on the résumé.",
                                                "evidence": [{"type": "resume", "quote": claim.quote}, logged]})
                    for item in brief["claims"]:
                        if item["claim"] == claim.text:
                            item["evidence"] = _unique_evidence([*item["evidence"], logged])
            shares = claim_shares(project, project.match.claims, nearest)
            if claimed_parts_are_own(shares, project.match.claims):
                self.own_part.add(brief["name"])
            for item in shares:
                if item.share >= MAJORITY:
                    brief["statements"].append({
                        "text": f"Of the {item.total} lines that best match \"{item.claim.text.rstrip('.')}\", {item.own} come from the "
                                "candidate's commits.",
                        "evidence": [{"type": "resume", "quote": item.claim.quote}, item.excerpt.evidence()]})
            found = find_gaps(project, project.match.claims, builds.get(repo, {}),
                              candidate_names(self.preparation.resume_text, project.match.urls), nearest, shares,
                              dated_heading(self.preparation.resume_text, project.match.name))
            self.gaps[brief["name"]] = [gap for gap, _ in found]
            for gap, planned in reversed(found):   # the most telling gap ends up first in the brief
                if gap.kind == "build":   # the build result is a statement of its own
                    continue
                quotes = [{"type": "resume", "quote": claim.quote} for claim in gap.claims]
                cited = [excerpt.evidence() for excerpt in planned or ([gap.excerpt] if gap.excerpt else [])]
                # Nothing was found, so the evidence is where it was looked for.
                searched = [{"type": "commit", "repo": repo, "commit": project.repository.snapshot.commit}]
                statement = quotes + (cited if gap.kind in {"planned", "credit", "team", "language", "missing", "told"} else
                                      project.ownership.commit_evidence(first_and_last(project.ownership.commits)) if gap.kind == "time" else searched)
                brief["statements"].insert(0, {"text": gap.text, "evidence": _unique_evidence(statement)})
                for claim in brief["claims"]:
                    # Of a team gap, only the claim on the whole project is contradicted by the numbers.
                    if any(claim["claim"] == item.text for item in gap.claims) and not (gap.kind == "team" and not whole_claim(claim["claim"])):
                        claim["evidence"] = _unique_evidence([*claim["evidence"], *cited])
                        # The model must not verify a claim whose main part is known to be missing.
                        if gap.contradicted or claim["status"] == "verified":
                            claim["status"] = "contradicted" if gap.contradicted else "unverifiable"

    def _gap_claims(self, project):
        """The claims of a project that a fixed check has already settled or left open."""
        return {claim.text for gap in getattr(self, "gaps", {}).get(project, ()) for claim in gap.claims}

    def _check_claims(self):
        """Look for code that shows each resume claim the fixed checks left open."""
        shows = getattr(self.worker, "shows_claim", None)
        if shows is None:
            return
        for prepared, project in zip(self.preparation.projects, self.projects):
            # Code in the repository shows what it does. It does not show that the candidate "created" or "designed" it when no commit
            # is theirs or the project names another author, so such a claim stays open.
            details = prepared.ownership
            if (details is not None and details.commits and details.identity_known and not details.matched
                    or any(gap.kind == "credit" for gap in self.gaps.get(project["name"], ()))):
                continue
            for claim in project.get("claims", ()):
                if (project["repo"] is None or claim["status"] != "unverifiable"
                        or claim["claim"] in self._gap_claims(project["name"])):
                    continue
                if _FIXED.search(claim["claim"]) and details is not None:
                    # The code of today shows no repaired bug. The commit that speaks of it is cited for the interviewer to open. Its message
                    # is the candidate's own word, so the claim stays open.
                    claim["evidence"] = _unique_evidence([*claim["evidence"], *details.commit_evidence(self._fixing_commits(claim["claim"], prepared))])
                    continue
                excerpts = self.claim_excerpts(claim["claim"], project["repo"])
                code = "\n\n".join(f"{excerpt.source.path}:\n{excerpt.text}" for excerpt in excerpts)
                if excerpts and shows(claim["claim"], code):
                    claim["status"] = "verified"
                    claim["evidence"] = _unique_evidence([*claim["evidence"], *(excerpt.evidence() for excerpt in excerpts)])

    @staticmethod
    def _fixing_commits(claim, project):
        """The candidate's commits whose messages speak of the repaired thing: for each part of the claim the closest one."""
        try:
            subjects = project.repository.snapshot.subjects(project.ownership.matched)
        except GitReadError:
            return []
        entries, found = {entry.commit: entry for entry in project.ownership.matched}, []
        for part in _clauses_fixed(claim):
            words = {stem for stem in _stems(part) if len(stem) > 3 and not _FIXED.search(stem)}
            best = max(subjects, key=lambda commit: len(words & _stems(subjects[commit]).keys()), default=None)
            if best is not None and len(words & _stems(subjects[best]).keys()) >= 2 and best in entries and entries[best] not in found:
                found.append(entries[best])
        return found

    @staticmethod
    def _same_place(source, excerpt):
        if isinstance(source, CommitHunk):
            return source.repo == excerpt.source.repo and source.path == excerpt.source.path
        return (isinstance(source, SourceExcerpt) and source.source.repo == excerpt.source.repo and source.source.path == excerpt.source.path
                and source.first <= excerpt.last and excerpt.first <= source.last)

    def _named_function(self, question, answer):
        """The function that a question names together with its file, or a part of it when the function is long."""
        text = " ".join(question.split())

        def mentions(word):
            return re.search(rf"(?<![\w/.-]){re.escape(word)}(?![\w/-])", text) is not None

        paths = {}
        for function, _, _ in self.function_index:
            source = function.excerpt.source
            place = (source.repo, source.path)
            if place not in paths:
                paths[place] = (3 if mentions(f"{source.repo}/{source.path}") else 2 if mentions(source.path)
                                else 1 if mentions(PurePosixPath(source.path).name) else 0)
        nearest = max(paths.values(), default=0)
        if not nearest:
            return None
        about, found = _stems(f"{question} {answer[:4000]}").keys(), []
        for position, (function, stems, _) in enumerate(self.function_index):
            source = function.excerpt.source
            if paths[source.repo, source.path] != nearest:
                continue
            if is_part(function.name):
                exact = function.name.removeprefix("the ") in text
                rank = 0 if exact else 2 if mentions(function.name.rpartition('" in ')[2]) else None
            else:
                rank = 1 if mentions(function.name.rpartition("::")[2]) else None
            if rank is not None:
                found.append((rank, -sum(self.rarity[stem] for stem in about & stems.keys()), position))
        return self.function_index[min(found)[2]][0] if found else None

    def _find_function(self, question, answer):
        """The function a question is about, or None when the wording does not settle it.

        BM25 (k1 1.2, b 0.75) over the question, with the answer's words at half weight. The three
        limits were chosen on 30 written questions and 20 off-topic ones (2026-12-27).
        """
        words = {word for word in re.findall(r"[A-Za-z_$][\w$]*", question)
                 if "_" in word.strip("_") or re.search(r"[a-z][A-Z]", word)}
        words |= set(re.findall(r"([A-Za-z_$][\w$]*)\(\)", question))
        subject = _stems(question).keys()
        named = [(-len(subject & stems.keys()), position) for position, (function, stems, _) in enumerate(self.function_index)
                 if function.name.rpartition("::")[2] in words]
        if named:
            return self.function_index[min(named)[1]][0]
        weights = dict.fromkeys(_stems(answer[:4000]), 0.5) | dict.fromkeys(subject, 1.0)

        def score(stems, length, weighted):
            return sum(weight * self.rarity[stem] * stems[stem] * 2.2
                       / (stems[stem] + 1.2 * (0.25 + 0.75 * length / self.average_length))
                       for stem, weight in weighted.items() if stem in stems)

        ranked = sorted((-score(stems, length, weights) * (0.8 if weak_name(function.name) else 1.0), position)
                        for position, (function, stems, length) in enumerate(self.function_index) if subject & stems.keys())
        if not ranked:
            return None
        choose = getattr(self.worker, "choose_code", None)
        if choose is not None:
            # The words alone put the right function among the first few. The model reads those and picks one, or none.
            nearest = [self.function_index[position][0] for _, position in ranked[:4]]
            try:
                chosen = choose(question, [self._labelled(function) for function in nearest])
                return nearest[chosen] if chosen is not None else None
            except Exception:   # without the model's choice, fall back to the limits below
                pass
        function, stems, length = self.function_index[ranked[0][1]]
        shared = subject & stems.keys()
        total = sum(self.rarity.get(stem, self.rarest) for stem in subject)
        if (len(shared) < 2 or sum(self.rarity[stem] for stem in shared) < 0.15 * total
                or score(stems, length, dict.fromkeys(shared, 1.0)) < 5):
            return None
        return function

    @staticmethod
    def _labelled(function):
        """A function with its path and signature, cut to 40 lines, for the model to choose from."""
        source, first = function.excerpt.source, function.excerpt.first
        return f"{source.path}\n" + "\n".join(source.lines[max(0, first - 3):min(function.excerpt.last, first + 38)])

    def _reworded(self, question, criterion):
        """Whether this is the question that was just suggested with small changes: a few words added, left out or replaced.

        Most of either text has to be in the other one. A function, file or commit that the suggestion does not name makes it another question.
        """
        known = self.spoken.get(criterion)
        if known is None:
            return False
        said, known = (re.sub(r" \[(?:The change|To remind you), .*", "", " ".join(text.split())) for text in (question, known))
        names = [set(re.findall(r"[\w-]+(?:[./_][\w-]+)+|\b[a-z]+[A-Z]\w*|\"[^\"]+\"|\b_\w+", text)) for text in (said, known)]
        label = self.code_functions.get(criterion, "")
        if names[0] - names[1] or label in known and not re.search(rf"(?<!\w){re.escape(label)}(?!\w)", said):
            return False
        said, clause, known = (re.findall(r"\w+", text.casefold()) for text in (said, known.partition(":")[0], known))
        # Only the beginning: "Could you give me an overview of all the tests of Notes?" or "Walk me through Notes."
        if any(said[front:] == known[:len(said) - front] and (len(said) - front >= 6 or len(said) - front >= 4 and said[front:] == clause) for front in range(7)):
            return True
        words, subject = set(said), set(known)
        shared = len(words & subject)
        return shared >= 0.8 * min(len(words), len(subject)) and shared >= 0.4 * len(subject)

    def _bind_question(self, question, answer):
        """Tie a reworded question, or the interviewer's own, to what its answer can be checked against."""
        asked = {finding.criterion for finding in self.turns}
        suggested = getattr(self, "suggested", None)
        if _ABOUT_AUTHORSHIP.search(question):
            names = [project["name"] for project in self.projects if project["repo"]]
            named = [name for name in names if name.casefold() in question.casefold()]
            current = self._project_of(suggested)
            name = next(iter(named or ([current] if current else names)), None)
            return self._attribution_key(name) if name else None
        if (named := re.search(r"\bcommit\s+([0-9a-f]{7,40})\b", question, re.I)) and (key := self._bind_commit(named[1].lower(), question)):
            return key
        if _ABOUT_BUILD.search(question):   # "Why did the build of emberkv fail?"
            if key := self._gap_key(question, lambda gap: gap.kind in {"build", "missing"}):
                return key
        # "Did you really use Redis?" is about the résumé claim, and no function can answer it.
        if key := self._gap_key(question, lambda gap: gap.kind in {"planned", "absent", "open", "figure", "told", "language", "missing", "time"}
                                and any(re.search(rf"(?<!\w){re.escape(topic.strip(chr(34)))}(?!\w)", question, re.I) for topic in gap.topics)):
            return key
        if suggested not in asked and self._reworded(question, suggested):
            return suggested
        words, matches = _stems(question).keys(), []
        named = self._named_function(question, answer)
        design = own_purpose(question) in {"adapt", "why"}
        for key, known in self.questions.items():
            if self.sources.get(key) is not None and design != (self.purpose(key) in {"adapt", "next", "why", "change"}):
                continue   # "Why is Notes built this way?" is not "What is Notes for?", although the words are nearly the same
            if named is not None and not self._same_place(self.sources.get(key), named.excerpt):
                continue   # similar words about other code
            subject = _stems(known).keys()
            # A reviewed rule checks one exact question, so its rewording has to be closer.
            needed = 0.75 if key in QUESTIONS or key.startswith("event_") else 0.6
            if key not in asked and len(subject) >= 2 and len(words & subject) >= needed * len(subject):
                matches.append((-len(words & subject) / len(subject), key != suggested, key))
        if matches:
            return min(matches, key=lambda match: match[:2])[2]
        function = named or self._find_function(question, answer)
        key, area = f"own:{len(self.turns) + 1}", "design_reasoning" if own_purpose(question) in {"adapt", "why"} else "understanding"
        if function is None:
            # "How would you change it for ten times more users?" names no code. It is about what was just discussed, or the whole project.
            source = self._discussed(question) if area == "design_reasoning" and not _ABOUT_CAREER.search(question) else None
            if source is None:
                return None
            self.questions[key], self.sources[key], self.areas[key] = " ".join(question.split()), source[1], area
            self.code_functions[key] = source[0]
            return key
        follow_text = function.questions()[1]
        follow = next((known for known, text in self.questions.items() if text.casefold() == follow_text.casefold()), None)
        self.questions[key] = " ".join(question.split())
        if follow is None:
            follow = f"{key}:follow"
            self.questions[follow], self.spoken[follow] = follow_text, guide.name_constructor(
                function.spoken()[1], guide.class_around(function.excerpt.source.lines, function.excerpt.first))
        for criterion in (key, follow):
            self.sources.setdefault(criterion, function.excerpt)
            self.code_functions.setdefault(criterion, function.name)
            self.areas.setdefault(criterion, area if criterion == key else "understanding")
        if follow not in asked:
            self.code_follow_ups[key] = follow
        return key

    def _discussed(self, question):
        """(what it is, code) that a question about the design means when it names no function: the last answer's code, or the way through the project."""
        names = [project["name"] for project in self.projects if project["repo"]]
        named = next((name for name in names if name.casefold() in question.casefold()), None)
        if named is None and not _ABOUT_WORK.search(question):
            return None   # "Why do you like programming?"
        last = self.turns[-1] if self.turns else None
        if last is not None and isinstance(last.source, SourceExcerpt) and last.function_name and (named is None or named == self._project_of(last.criterion)):
            return last.function_name, last.source
        name = named or (self._project_of(last.criterion) if last is not None and last.criterion else None) or next(iter(names), None)
        key = next((key for key, source in self.sources.items() if key.startswith(("flow:", "code:")) and not key.endswith(":follow")
                    and isinstance(source, SourceExcerpt) and self._project_of(key) == name), None)
        return (self.code_functions[key], self.sources[key]) if key is not None else None

    def _gap_key(self, question, fits):
        """The unasked question about a résumé check that fits, of the project that the question names if it names one. It is added when the plan has none."""
        asked = {finding.criterion for finding in self.turns}
        found = sorted(((name.casefold() not in question.casefold(), place, name, gap) for name, gaps in getattr(self, "gaps", {}).items()
                       for place, gap in enumerate(gaps) if fits(gap)), key=lambda item: item[:3])
        for _, _, name, gap in found:
            planned = next((key for key, (_, detail) in self.assessment_probes.items() if detail is gap and not key.endswith(":follow")), None)
            if planned is None and gap.excerpt is not None:
                planned = self._add_probe("ownership", name, gap.excerpt, gap.questions(name), name, gap, gap.spoken(name))
            if planned is not None and planned not in asked:
                return planned
        return None

    def _bind_commit(self, start, question):
        """A question that names a commit is compared with that commit, not with the code of today."""
        for key, source in self.sources.items():
            if (isinstance(source, CommitHunk) and source.text and source.commit.startswith(start) and not key.endswith(":follow") and not key.startswith("own:")
                    and short_path(source.path) in question and key not in {finding.criterion for finding in self.turns}):
                return key
        for project in self.preparation.projects:
            entry = next((entry for entry in getattr(project.ownership, "commits", ()) if entry.commit.startswith(start)), None)
            if entry is None or project.repository is None:
                continue
            hunk = named_hunk(project.repository.snapshot, entry, question)
            if hunk is not None:
                key = f"own:{len(self.turns) + 1}"
                self.questions[key], self.sources[key] = " ".join(question.split()), hunk
                self.code_functions[key], self.areas[key] = hunk.path, "understanding"
                return key
        return None

    def _paths(self, repo):
        project = next(item for item in self.preparation.projects
                       if item.repository is not None and item.repository.snapshot.repo == repo)
        return [source.path for source in project.repository.sources]

    def _project_of(self, criterion):
        source = self.sources.get(criterion)
        if source is None:
            return None
        if isinstance(source, ResumeSource):
            return source.project
        repo = source.repo if isinstance(source, (Source, CommitHunk)) else source.source.repo
        return next((project["name"] for project in self.projects if project["repo"] == repo), None)

    def _bind_admission(self, criterion, answer):
        """Treat "I did not write this project" as an admission, whichever question it answers."""
        probe = getattr(self, "assessment_probes", {}).get(criterion)
        if (getattr(self, "preparation", None) is None or (probe and probe[1] == "attribution")
                or not explicit_admission(answer, about_authorship=False)):
            return criterion
        name = self._project_of(criterion) or self._project_of(getattr(self, "suggested", None))
        key = self._attribution_key(name) if name else None
        if key is None:
            return criterion
        self.replaced.add(criterion)
        return key

    def notes(self):
        self._require_started()
        notes = {"verified": [], "contradicted": [], "unclear": []}
        for finding in self.turns:
            group = {"supported": "verified", "contradicted": "contradicted",
                     "admission": "contradicted"}.get(finding.relation, "unclear")
            if not finding.confirmed:
                group = "unclear"
            detail = getattr(self, "assessment_probes", {}).get(finding.criterion, (None, None))[1]
            text, evidence = finding.text(), finding.evidence()
            if isinstance(detail, ClaimGap) and detail.contradicted:
                # By the repository, whatever the answer was.
                group, text = "contradicted" if finding.quote else "unclear", f"Turn {finding.turn}. {detail.text}{finding.aside}"
                evidence = evidence or [detail.excerpt.evidence()]
            notes[group].append({"text": text, "evidence": evidence})
        covered = self._tested_areas()
        remaining = [area.replace("_", " ") for area in ("understanding", "ownership", "design_reasoning", "job_fit")
                     if area not in covered]
        text = f"{len(self.turns)} of {QUESTION_LIMIT} questions answered."
        if remaining:
            text += f" Untested areas: {', '.join(remaining)}."
        notes["unclear"].append({"text": text, "evidence": []})
        return notes

    def _trusted(self):
        return getattr(self.worker, "checks_the_question", False)

    def _question_level(self, finding):
        """The level of the skill scale that a confirmed answer to this question shows."""
        key = finding.criterion
        purpose = self.purpose(key)
        if purpose == "what":
            return 1
        if purpose in {"how", "case", "example"}:
            return 2
        if self._trusted():
            return {"change": 3, "why": 3, "adapt": 4, "next": 4}[purpose]
        # A judge that only checks facts cannot tell a reason from a description.
        detail = self.assessment_probes.get(key, (None, None))[1]
        return 3 if purpose == "why" and detail.explains(finding.quote) else 2

    def _shown(self, active):
        """Confirmed answers with the level each shows and the conversation and code behind it."""
        shown = []
        for finding in active.values():
            if finding.relation != "supported":
                continue
            evidence = finding.evidence()
            if finding.linked_turn is not None:
                evidence += self.turns[finding.linked_turn - 1].evidence()
            shown.append((self._question_level(finding), _unique_evidence(evidence), finding))
        return shown

    def _partly_shown(self):
        """Right but incomplete answers about how the code works: they describe it, which is level 1 of understanding."""
        return [(1, item.evidence(), item) for item in self.turns if item.partial and item.criterion
                and getattr(self, "areas", {}).get(item.criterion, "understanding") == "understanding"]

    def _extend_fit(self, fit_turns, tested_requirements, levels, shown, tested):
        """Let answers from every area count for the requirements that their code or their area shows."""
        for requirement in self.requirements:
            heading = requirement.partition(":")[0]
            area = next((area for pattern, area in _AREA_REQUIREMENTS if pattern.search(heading)), None)
            found = [(level, evidence) for level, evidence, item in shown if self._demonstrates(requirement, item.criterion)]
            if area is not None and area in tested:
                tested_requirements.add(requirement)
                if levels[area]["level"] is not None:
                    found.append((levels[area]["level"], levels[area]["evidence"]))
            if self._trusted() and any(self._demonstrates(requirement, item.criterion) for item in self.turns if item.criterion):
                tested_requirements.add(requirement)
            if found:
                best = max(found, key=lambda item: item[0])
                tested_requirements.add(requirement)
                if best[0] > fit_turns.get(requirement, (0, []))[0]:
                    fit_turns[requirement] = best

    def _demonstrates(self, requirement, criterion):
        """Does the code behind this question show the requirement?"""
        source = self.sources.get(criterion)
        if source is None or isinstance(source, ResumeSource) or self.purpose(criterion) == "what":
            return False
        path = REFUND_PATH if isinstance(source, Source) else getattr(getattr(source, "source", source), "path", "")
        # The signature above an excerpt often holds the telling word, such as do_POST.
        above = source.source.lines[max(0, source.first - 4):source.first - 1] if isinstance(source, SourceExcerpt) else ()
        return demonstrates(requirement, path, "\n".join([*above, source.text]))

    def _open_requirements(self):
        """Must-have and nice-to-have requirements that no confirmed answer shows yet."""
        shown = [finding for finding in self.turns if finding.relation == "supported" and finding.confirmed]
        asked = {self.assessment_probes[finding.criterion][1] for finding in shown if self.areas.get(finding.criterion) == "job_fit"}
        return {requirement for requirement in self.requirements if requirement not in asked
                and not any(self._demonstrates(requirement, finding.criterion) for finding in shown)}

    def _tested_areas(self):
        areas = getattr(self, "areas", {})
        tested = {areas.get(finding.criterion, "understanding") for finding in self.turns if finding.criterion}
        if self._trusted() and any(self._demonstrates(requirement, finding.criterion)
                                   for requirement in self.requirements for finding in self.turns if finding.criterion):
            tested.add("job_fit")
        return tested

    def report(self):
        self._require_started()
        if self.pending:
            raise ValueError("finish the pending turn before reporting")
        active = {}
        latest_probes = {}
        support = {}
        conflicts = {}
        for finding in self.turns:
            if finding.criterion in getattr(self, "assessment_probes", {}):
                latest_probes[finding.criterion] = finding
            if not finding.confirmed:
                continue
            if finding.relation == "supported":
                support[finding.criterion] = finding
            elif finding.relation == "contradicted" and finding.criterion in support:
                previous = support[finding.criterion]
                conflicts[finding.criterion] = {"text": f"Turn {finding.turn} conflicts with turn {previous.turn}.",
                                                "evidence": previous.evidence() + finding.evidence()}
            if finding.relation in {"supported", "contradicted", "admission"}:
                active[finding.criterion] = finding

        probes = getattr(self, "assessment_probes", {})
        tested = self._tested_areas()
        shown = self._shown(active)
        levels = {}
        for area in ("ownership", "understanding", "design_reasoning"):
            level, evidence = max(((level, evidence) for level, evidence, item in [*shown, *self._partly_shown()]
                                   if getattr(self, "areas", {}).get(item.criterion, "understanding") == area),
                                  key=lambda found: found[0], default=(None, []))
            levels[area] = {"level": level, "evidence": evidence}
        # The scale builds up: explaining how a project works, and then why or how it would adapt, is a deeper
        # understanding of that same project.
        if levels["understanding"]["level"] == 2:
            explained = {self._project_of(item.criterion) for level, _, item in shown
                         if getattr(self, "areas", {}).get(item.criterion) == "understanding" and level == 2}
            deeper = [(level, evidence) for level, evidence, item in shown if level >= 3
                      and self.areas.get(item.criterion) == "design_reasoning" and self._project_of(item.criterion) in explained]
            if deeper:
                level, evidence = max(deeper, key=lambda found: found[0])
                levels["understanding"] = {"level": level, "evidence": _unique_evidence(
                    levels["understanding"]["evidence"] + evidence)}
        best = next((item for level, _, item in shown
                     if getattr(self, "areas", {}).get(item.criterion, "understanding") == "understanding"), None)

        prepared = getattr(self, "preparation", None)
        repositories = {project.brief["name"]: project for project in prepared.projects} if prepared else {}
        heuristics = [
            _heuristic("Interview question budget", len(self.turns), QUESTION_LIMIT, "Actual completed turns.",
                       "PROTOCOL.md"),
            _heuristic("Understanding level", levels["understanding"]["level"] or "unassessed",
                       "1 what it is for, 2 how a part works, 3 or 4 when a why or adapt answer about the same project is also confirmed",
                       "Highest level with a confirmed answer.", "REPORT_FORMAT.md skill scale"),
            _heuristic("Conflicts confirmed by a second answer", len([item for item in active.values() if item.relation == "contradicted" and item.linked_turn]),
                       "2 answers about the same part", "One answer that differs from the code counts for nothing. A denial of authorship also needs two answers.",
                       "Interviews with testers, 28 December 2026: 5 of 10 single conflicts were wrong")
            if self._trusted() else
            _heuristic("Linked assessment confirmation", len([item for item in active.values() if item.linked_turn]),
                       "Both turns in the same probe with distinct supported statements for technical credit",
                       "Single model judgments are provisional.", "ClaimWorker results and architecture design"),
            _heuristic("Right but incomplete answers", sum(item.partial for item in self.turns), f"completeness from {round(100 * PARTIAL_FROM)} of 100",
                       "Level 1 of understanding at most. Below the mark the answer is not scored.", "Limits check in doc/AI_INTERVIEWER_VERSION2_2026-12-28.md"),
        ]
        attribution = {}
        admissions = {}
        fit_turns = {}
        tested_requirements = {probes[item.criterion][1] for item in self.turns
                               if item.criterion in probes and self.areas[item.criterion] == "job_fit"}
        for level, evidence, finding in shown:
            key = finding.criterion
            if key not in probes:
                continue
            project, detail = probes[key]
            if detail == "hunk":
                # One good answer about a commit is not enough to call someone the author.
                others = [item for _, _, item in shown if item is not finding and self._project_of(item.criterion) == project]
                if finding.linked_turn is not None or others:
                    attribution.setdefault(project, _unique_evidence(
                        evidence + [entry for item in others[:1] for entry in item.evidence()]))
            elif self.areas[key] == "job_fit" and level > fit_turns.get(detail, (0, []))[0]:
                fit_turns[detail] = level, evidence
        for finding in active.values():
            if finding.relation == "admission" and finding.linked_turn is not None:
                admissions[probes[finding.criterion][0]] = _unique_evidence(
                    finding.evidence() + self.turns[finding.linked_turn - 1].evidence())
        self._extend_fit(fit_turns, tested_requirements, levels, shown, tested)

        # The reviewed status rubric can also establish the SQL query portion
        # of a requirement, when the role explicitly asks about subqueries.
        if any(item.criterion == "event_status" for item in self.turns):
            status_turn = active.get("event_status")
            for requirement in self.requirements:
                if not re.search(r"\bSQL\b", requirement, re.I) or not re.search(r"\bsubquer", requirement, re.I):
                    continue
                tested_requirements.add(requirement)
                if status_turn is not None and status_turn.relation == "supported":
                    fit_turns.setdefault(requirement, (2, status_turn.evidence()))

        projects, unattributed, open_projects = [], [], {}
        for project in self.projects:
            name = project["name"]
            outcome = {"name": name, "repo": project["repo"], "verdict": "Inconclusive", "evidence": []}
            details = repositories.get(name)
            if details is not None:
                must, nice = details.priority
                heuristics.append(_heuristic(f"Job requirement connections for {name}",
                                             f"{must} must-have, {nice} nice-to-have", "none",
                                             "Must-have count, nice-to-have count, then résumé order.",
                                             "CPU preparation relevance rule"))
                outcome["coverage"] = project["coverage"]
                outcome["match_reason"] = project["match_reason"]
                outcome["claims"] = project.get("claims", [])
                if details.repository is not None:
                    outcome["timeline"] = timeline(details.repository)
                    commits = dict.fromkeys(outcome["timeline"].get(key) for key in ("first_commit", "last_commit"))
                    outcome["evidence"] = [{"type": "commit", "repo": project["repo"], "commit": commit}
                                           for commit in commits if commit is not None]
                for label, observed, cutoff, result in details.claim_audit:
                    heuristics.append(_heuristic(f"{name}: {label}", observed, cutoff, result,
                                                 "Résumé count versus committed definitions or supplied unittest log"))
                for gap in self.gaps.get(name, ()):
                    heuristics.append(_heuristic(f"{name}: résumé check, {', '.join(gap.topics)}", gap.raw,
                                                 "any match counts as shown", gap.text, "claim_gaps.py fixed checks"))
                if details.ownership is not None:
                    ownership = details.ownership
                    positive, negative = attribution.get(name, []), admissions.get(name, [])
                    decision, history = ownership.assess(bool(positive), bool(negative), own_part=name in self.own_part)
                    credit = next((gap for gap in self.gaps.get(name, ()) if gap.kind == "credit"), None)
                    if decision == "Author" and credit is not None:
                        # Commits and good answers cannot show who first wrote code that names another author.
                        decision, history = "Inconclusive", [credit.excerpt.evidence()]
                        positive = history + positive
                    outcome["verdict"] = decision
                    outcome["ownership"] = ownership.metrics()
                    if decision == "Author":
                        outcome["evidence"] = _unique_evidence(history + positive)
                    elif decision == "Not Author":
                        outcome["evidence"] = _unique_evidence(history + negative)
                    else:
                        outcome["evidence"] = _unique_evidence(outcome["evidence"] + positive + negative)
                    if decision == "Inconclusive" and ownership.identity_known and ownership.commits and not ownership.matched:
                        unattributed.append(name)
                    heuristics.extend(_heuristic(f"{name}: {label}", observed, cutoff, result,
                                                 "Own policy, not measured: chosen before the first test and unchanged since. Pinned Git evidence")
                                      for label, observed, cutoff, result in ownership.audit())
                    heuristics.append(_heuristic(f"{name}: scoped project verdict", decision,
                                                 "Complete strong identity history and supported linked probe, "
                                                 "or complete other-author history and clarified denial",
                                                 decision, "Architecture and verification, scoped attribution policy"))
            if outcome["verdict"] == "Inconclusive" and details is not None:
                asked = any(self._project_of(item.criterion) == name for item in self.turns if item.criterion)
                open_projects[name] = ("no repository was supplied" if details.repository is None else details.ownership.open_reason(bool(attribution.get(name)), asked)
                                       if details.ownership is not None else "its repository could not be read")
            projects.append(outcome)

        fit = []
        for requirement in self.requirements:
            sources = [project.connections[requirement].evidence() for project in repositories.values()
                       if requirement in project.connections]
            level, evidence = fit_turns.get(requirement, (None, []))
            citations = evidence if evidence else sources
            if citations:
                citations = [{"type": "job_description", "quote": requirement}, *citations]
            fit.append({"requirement": requirement, "level": level, "evidence": _unique_evidence(citations)})
            outcome = ("Shown by a confirmed answer about the cited code."
                       if level else "Asked; no demonstrated level." if requirement in tested_requirements
                       else "Untested; code connection only." if sources else "Untested; no code connection found.")
            heuristics.append(_heuristic(f"Job fit: {requirement}",
                                         f"{len(sources)} repository links; {level or 'no level'}",
                                         "Level of the best confirmed answer about code that shows this requirement", outcome,
                                         "Preparation design and report skill scale"))

        # An unresolved listed project is conservatively treated as potentially
        # material. A refuted material attribution takes precedence.
        negative = [project for project in projects if project["verdict"] == "Not Author"]
        if negative:
            overall, decisive = "Not Author", negative
        elif projects and all(project["verdict"] == "Author" for project in projects):
            overall, decisive = "Author", projects
        else:
            overall, decisive = "Inconclusive", []
        heuristics.extend([
            _heuristic("Ownership level", levels["ownership"]["level"] or "unassessed",
                       "3 what a change by the candidate replaced and why, 2 what the changed code does", "Contribution scope assessed separately.",
                       "REPORT_FORMAT.md"),
            _heuristic("Design reasoning level", levels["design_reasoning"]["level"] or "unassessed",
                       "2 what the construct does, 3 the reason for it, 4 how it would adapt to a new constraint",
                       "Highest level with a confirmed answer.", "REPORT_FORMAT.md skill scale"),
            _heuristic("Overall verdict", ", ".join(f"{item['name']}: {item['verdict']}" for item in projects) or "no projects",
                       "Refuted material project implies Not Author; all listed projects corroborated imply Author; otherwise Inconclusive",
                       overall, "REPORT_FORMAT.md and Architecture and verification, verdict aggregation"),
        ])
        status = []
        for area, skill in levels.items():
            label = area.replace("_", " ")
            if skill["level"] is not None:
                status.append(f"{label} level {skill['level']}")
            elif area in tested:
                status.append(f"{label} asked, but no answer was confirmed")
            else:
                status.append(f"{label} untested")
        fit_count = sum(item["level"] is not None for item in fit)
        summary = (f"{overall}. " + (", ".join(
            f"{item['name']} ({item['verdict']})" for item in projects) + ". " if projects else "")
            + ". ".join(item.capitalize() for item in status) + ". "
            + f"Job fit demonstrated for {fit_count} of {len(fit)} requirements. "
              f"{len(tested_requirements) - fit_count} more were asked about without a confirmed answer, and "
              f"{len(fit) - len(tested_requirements)} were not asked about."
            + (f" {NO_MODEL}" if getattr(self, "model_error", None) else "")
            + (f" The language model failed at {failed} answer{'s' * (failed != 1)}, which nobody checked." if (failed := sum(item.note == MODEL_FAILED for item in self.turns)) else "")
            + ("" if any(probes.get(item.criterion, ("", ""))[1] == "adapt" for item in self.turns)
               else " Adapting to new constraints was not tested."))
        against = [item for item in self.turns if item.relation == "contradicted" and item.confirmed]
        if against:
            summary += (f" {len(against)} answers conflict with the code (turns {', '.join(str(item.turn) for item in against)}).")
        for name, why in open_projects.items() if overall == "Inconclusive" else ():
            if name in unattributed:   # said in full below
                continue
            summary += f" {name} stays open: {why}."
        if unattributed:
            summary += (f" No commit in {' or '.join(unattributed)} carries the candidate's name or e-mail, and the interview "
                        "did not settle why.")
        for project in projects:
            against = [topic for gap in getattr(self, "gaps", {}).get(project["name"], ()) if gap.kind in {"planned", "absent"}
                       for topic in gap.topics]
            team = next((gap for gap in getattr(self, "gaps", {}).get(project["name"], ()) if gap.kind == "team"), None)
            credit = next((gap for gap in getattr(self, "gaps", {}).get(project["name"], ()) if gap.kind == "credit"), None)
            if against:
                summary += f" The résumé claims {', '.join(against)} for {project['name']}, which the repository does not have."
            if team is not None:
                summary += f" In {project['name']}, {team.raw}."
            if credit is not None:
                summary += f" {project['name']} names {credit.topics[0]} as its author, which leaves its ownership open."
        scored = [item for item in self.turns if item.judgement is not None]
        if scored:
            summary += (" Scores for correctness: " + ", ".join(f"turn {item.turn} {round(100 * item.judgement.correct)}" for item in scored)
                        + f"; average {round(100 * sum(item.judgement.correct for item in scored) / len(scored))} of 100.")
            for item in scored:
                heuristics.append(_heuristic(
                    f"Turn {item.turn} answer", scores_text(item.judgement).removeprefix("Score: ").rstrip("."),
                    f"{round(100 * item.judgement.mark)} for correctness and {round(100 * item.judgement.complete_mark)} for completeness",
                    "Confirmed" if item.relation == "supported" and item.confirmed else "Right but incomplete" if item.partial
                    else "Conflicts with the code" if item.relation == "contradicted" and item.confirmed
                    else "May differ from the code" if item.relation == "contradicted" else "Not confirmed",
                    "Notes judge. " + ("Graded with the code alone, without the model's notes. Mark for proposals chosen on 132 questions and decided on 80 others, doc/AI_INTERVIEWER_VERSION21_2026-12-29.md, issue 7b and group C"
                                       if self.purpose(item.criterion) in {"adapt", "next"} else
                                       "Marks chosen and decided on labelled answers, doc/AI_INTERVIEWER_VERSION2_2026-12-28.md, stage 4")))
        heuristics += [_heuristic(*row) for row in getattr(self.worker, "decisions", ())]
        planned = [item for item in self.turns if item.plan is not None]
        if planned:
            summary += (" Plans the candidate named, checked by the model and counted nowhere: "
                        + "; ".join(f"turn {item.turn} {item.plan.verdict or 'not settled'}" for item in planned) + ".")
        for item in self.turns:
            if item.aimed:
                summary += (f" In turn {item.turn} a part of the answer spoke to the grader: {json.dumps(item.aimed, ensure_ascii=False)}. "
                            "It was ignored. It changed no level, verdict or rank. A person should read it before drawing a conclusion.")
        if best:
            summary += f" {best.text()}"
        if conflicts:
            summary += " " + " ".join(conflict["text"] for conflict in conflicts.values())
        return {
            "verdict": overall,
            "evidence": _unique_evidence(item for project in decisive for item in project["evidence"]),
            "summary": summary,
            "projects": projects,
            "conflicts": list(conflicts.values()),
            "skills": levels,
            "job_fit": fit,
            "heuristics": heuristics,
        }

    def rank(self, job_description, reports):
        priorities = requirements(read_text(job_description["path"]))
        ownership_weight = {"Author": Fraction(1), "Inconclusive": Fraction(1, 2), "Not Author": Fraction(0)}
        skill_order = ("ownership", "design_reasoning", "understanding")
        max_level = 4
        must = [name for name, priority in priorities.items() if priority == "must"]
        nice = [name for name, priority in priorities.items() if priority == "nice"]
        ordered = []
        audit = []
        origin = "Architecture and verification ranking policy and REPORT_FORMAT.md"
        for verdict, weight in ownership_weight.items():
            audit.append(_heuristic(f"Ownership weight for {verdict}", str(weight), "additive",
                                    "Ownership verdict contribution to the placement score.", origin))
        audit.extend([
            _heuristic("Must-have bucket weight", 1, f"{max_level} per requirement",
                       "Normalized must-have levels added to the ownership weight.", origin),
            _heuristic("Nice-to-have bucket weight", 0, f"{max_level} per requirement",
                       "Normalized nice-to-have levels break ties after must-have coverage.", origin),
            _heuristic("Job fit of a refuted candidate", 0, "verdict Not Author", "Levels shown about work of others count for nothing.", origin),
            _heuristic("Skill level tie-break", ", ".join(skill_order), "evidenced levels; null contributes 0",
                       "Break remaining ties lexicographically before candidate ID.", origin),
        ])
        def placed(entry, verdict=None):
            """The sort key of one report, optionally with another ownership verdict."""
            report = entry["report"]
            levels = {item["requirement"]: item["level"] or 0
                      for item in report["job_fit"] if item.get("evidence")}
            must_total = sum(levels.get(name, 0) for name in must)
            nice_total = sum(levels.get(name, 0) for name in nice)
            must_fit = Fraction(must_total, max_level * len(must)) if must else Fraction(0)
            nice_fit = Fraction(nice_total, max_level * len(nice)) if nice else Fraction(0)
            covered = sum(levels.get(name, 0) > 0 for name in must)
            if verdict is None:
                verdict = report["verdict"]
                if verdict != "Inconclusive" and not report.get("evidence"):
                    verdict = "Inconclusive"
            skills = report.get("skills", {})
            if verdict == "Not Author":   # what someone knows about work that is not theirs shows no fit for the job
                levels, nice_fit, must_fit, covered = {}, Fraction(0), Fraction(0), 0
            skill_levels = tuple((skills.get(name, {}).get("level") or 0)
                                 if skills.get(name, {}).get("evidence") and verdict != "Not Author" else 0 for name in skill_order)
            total = must_fit + ownership_weight[verdict]
            key = (-total, -covered, -nice_fit, *(-level for level in skill_levels), entry["candidate"])
            return key, verdict, total, levels, covered, skill_levels

        keys = {entry["candidate"]: placed(entry)[0] for entry in reports}
        for entry in reports:
            name = entry["candidate"]
            key, verdict, total, levels, covered, skill_levels = placed(entry)
            shown = [f"{_short_requirement(item)} (level {levels[item]})" for item in must if levels.get(item)]
            extra = [f"{_short_requirement(item)} (level {levels[item]})" for item in nice if levels.get(item)]
            parts = [{"Author": "Ownership confirmed", "Not Author": "Ownership refuted",
                      "Inconclusive": "Ownership Inconclusive, counted half"}[verdict]]
            parts.append(f"shows {covered} of {len(must)} must-have requirements"
                         + (f": {', '.join(shown)}" if shown else "") if must else "the role lists no must-have requirement")
            if extra:
                parts.append(f"also shows {', '.join(extra)}")
            skills = [f"{label.replace('_', ' ')} {level}" for label, level in zip(skill_order, skill_levels) if level]
            if verdict == "Not Author":
                parts[1:] = ["what they explained is about work that is not theirs, so it counts for no requirement"]
            elif skills:
                parts.append(f"skill levels: {', '.join(skills)}")
            reason = "; ".join(parts) + f". Score {float(total):.2f} of 2."
            if verdict == "Inconclusive" and len(reports) > 1:
                others = [other for candidate, other in keys.items() if candidate != name]
                best, worst = (1 + sum(other < placed(entry, option)[0] for other in others) for option in ("Author", "Not Author"))
                position = 1 + sum(other < key for other in others)
                reason += (" The open question does not change this position." if best == worst == position else
                           f" The open question matters here: place {best} if ownership is confirmed, place {worst} if it is refuted.")
            same = [candidate for candidate, other in keys.items() if candidate != name and other[:-1] == key[:-1]]
            if same:
                reason += f" Equal evidence to {', '.join(sorted(same))}; listed by candidate id."
            ordered.append((key, {"candidate": name, "reason": " ".join(reason.split())}))
        return {"ranking": [item for _, item in sorted(ordered)], "heuristics": audit}

    def _require_started(self):
        if not self.started:
            raise ValueError("start an interview first")


def main():
    # AI_INTERVIEWER_ARTIFACTS selects the model-backed adapter (rules first, then the
    # sentence-level claim check); without it the rule-only adapter runs, as before.
    if os.environ.get("AI_INTERVIEWER_ARTIFACTS"):
        from ai_interviewer.llm.adapter import ModelInterviewer
        interviewer = ModelInterviewer()
        print("Judge model:", interviewer.model_error or "loaded", file=sys.stderr, flush=True)
    else:
        interviewer = Interviewer()
    allowed = {"start", "suggest", "asked", "record", "notes", "report", "rank"}
    for line in sys.stdin:
        try:
            request = json.loads(line)
            method = request["method"]
            if method == "ready":   # answered once the model is loaded
                print(json.dumps({"result": {}}), flush=True)
                continue
            if method not in allowed:
                raise ValueError("unknown method")
            response = {"result": getattr(interviewer, method)(**request["params"])}
        except (AttributeError, KeyError, OSError, TypeError, ValueError) as error:
            response = {"error": {"message": str(error)}}
        # ASCII escapes keep any answer text, even broken Unicode, safe on the pipe.
        print(json.dumps(response, ensure_ascii=True, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
