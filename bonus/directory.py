"""Validate a public directory issue and its explicit consent."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import re

from ai_interviewer.injection import split_answer

from .privacy import EMAIL

PURPOSE = "Public code evidence for the AI Interviewer demo"
CONSENT = "I am the owner of this account and I agree"
LOGIN = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?\Z")
_REPO = re.compile(r"([A-Za-z0-9-]{1,39})/([A-Za-z0-9_.-]{1,100})\Z")
_FIELDS = ("Purpose", "Valid until", "Public repositories", "Skills", "Account ownership and consent")


def repository_name(value):
    match = _REPO.fullmatch(value) if isinstance(value, str) else None
    if match and LOGIN.fullmatch(match[1]) and match[2] not in {".", ".."}:
        return value
    return None


def timestamp(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", value):
        raise ValueError("invalid timestamp")
    return datetime.fromisoformat(value[:-1] + "+00:00")


@dataclass(frozen=True)
class Record:
    number: int
    account: int
    login: str
    valid_until: date
    repositories: tuple[str, ...]
    version: datetime


def parse_record(issue, now):
    try:
        user = issue["user"]
        number = issue["number"]
        login, account = user["login"], user["id"]
        editor = issue.get("last_edited_by")
        if (type(number) is not int or number < 1 or type(account) is not int or account < 1
                or user["type"] != "User" or not LOGIN.fullmatch(login) or issue["state"] != "open"
                or "pull_request" in issue or issue.get("performed_via_github_app") is not None
                or (editor is not None and (type(editor.get("id")) is not int or editor["id"] != account))
                or "opt-in" not in {label["name"] for label in issue["labels"]}):
            return None
        created = timestamp(issue["created_at"])
        # REST issues do not reliably expose their body editor. Reject detectable edits.
        if created != timestamp(issue["updated_at"]) or created > now:
            return None
        body = issue["body"]
        if len(body) > 4096 or EMAIL.search(body):
            return None
        chunks = re.split(r"(?m)^### ([^\n]+)\n", body.replace("\r\n", "\n").strip())
        if chunks[0] or tuple(chunks[1::2]) != _FIELDS:
            return None
        purpose, until, repos, skills, consent = (value.strip() for value in chunks[2::2])
        if (purpose != PURPOSE or consent not in {f"- [x] {CONSENT}", f"- [X] {CONSENT}"}
                or not re.fullmatch(r"\d{4}-\d\d-\d\d", until)):
            return None
        expiry = date.fromisoformat(until)
        if not now.astimezone(timezone.utc).date() <= expiry <= created.date() + timedelta(days=89):
            return None
        names = tuple(line.strip() for line in repos.splitlines())
        if not (1 <= len(names) <= 3 and all(repository_name(name) for name in names)
                and len({name.casefold() for name in names}) == len(names)):
            return None
        plain, altered = split_answer(skills)
        if altered or not plain or plain == "_No response_" or len(plain) > 500:
            return None
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError):
        return None
    return Record(number, account, login, expiry, names, created)
