"""Second source: public GitHub accounts whose own setting "Available for hire" is on.

The setting says that a person is open to work. It is not consent to this tool, so a run keeps the account name, links to public
code and the setting, contacts nobody, and leaves the decision to a person. GitHub shows the setting only to requests with a token.
Stars and followers never order or judge anybody.
"""

from dataclasses import dataclass
from datetime import timedelta
from itertools import product, zip_longest
from pathlib import PurePosixPath
import re

from ai_interviewer.assessment import LANGUAGES

from .directory import LOGIN, repository_name
from .signals import language
from .transport import Incomplete

SEARCHES = 4          # GitHub allows 30 searches a minute with a token
ASKED = 16            # accounts whose setting is read: about one in four had it on in the trial of 28 December 2026
FOUND, LEADS, READ = 100, 50, 10   # with batched queries: results per search, accounts whose history is counted, accounts whose code is read
CHECKED = 4           # accounts whose code is read, so that a run stays below 50 calls and 120 seconds
ACTIVE_DAYS = 180     # old projects say little about what a person can do now
STARS = "3..300"      # keeps out empty and very large projects; not a sign of quality
SIZE_KB = "50..20000"
OWN_COMMITS = 30      # enough history to ask about
OWN_SHARE = 0.80      # mostly one person's work, so that the lines can be theirs
CODE_FILES = (5, 400)
LANGUAGE_LINES = 20   # one line is no evidence that somebody knows a language
_SKIPPED = re.compile(r"(?:^|/)(?:node_modules|vendor|dist|build|third_party|target)/")
_TEST = re.compile(r"(?:^|/)(?:tests?|__tests__|spec)/|(?:^|/)test_|[._](?:test|spec)\.|Test\.java$")


@dataclass(frozen=True)
class Profile:
    account: int
    login: str
    repositories: tuple[str, ...]


def least(term):
    return LANGUAGE_LINES if language(term) else 1


def queries(requirements, today):
    """At most four searches from the checkable requirements, must-haves first."""
    wanted = [item for priority in ("must", "unspecified", "good") for item in requirements
              if item["kind"] == "code" and item["priority"] == priority]
    terms = list(dict.fromkeys(term for item in wanted for term in item["technologies"] if term not in item["excluded"]))
    languages = [term for term in terms if language(term)][:3]
    practices = [term for term in terms if not language(term)][:3]
    pairs = list(product(languages, practices)) if languages and practices else [(term, None) for term in languages] or [(None, term) for term in practices]
    limits = f"stars:{STARS} size:{SIZE_KB} pushed:>={today - timedelta(days=ACTIVE_DAYS)} fork:false archived:false"
    return [" ".join(filter(None, (f'"{practice}" in:name,description,topics,readme' if practice else "",
                                   f'language:"{language}"' if language else "", limits)))
            for language, practice in pairs[:SEARCHES]]


def _owners(api, requirements, today):
    """Accounts in the order of the results, one search after the other in turn."""
    lists = []
    for query in queries(requirements, today):
        reply = api.object("/search/repositories", q=query, sort="updated", per_page=30)
        if reply.get("incomplete_results") is not False or not isinstance(reply.get("items"), list):
            raise Incomplete("incomplete_search")
        lists.append(reply["items"])
    owners = {}
    for item in (item for row in zip_longest(*lists) for item in row if item is not None):
        owner, name = item.get("owner"), item.get("full_name")
        licence = item.get("license")
        if (isinstance(owner, dict) and owner.get("type") == "User" and type(owner.get("id")) is int and LOGIN.fullmatch(str(owner.get("login")))
                and repository_name(name) and item.get("fork") is False and isinstance(licence, dict)
                and licence.get("spdx_id") not in (None, "NOASSERTION")):
            owners.setdefault(owner["id"], (owner["login"], []))[1].append(name)
    return owners


def available(api, account, login):
    user = api.object(f"/user/{account}")
    return (user.get("id") == account and user.get("type") == "User" and user.get("hireable") is True
            and str(user.get("login", "")).casefold() == login.casefold())


def mostly_own(api, repo, account):
    people, _ = api.get(f"/repos/{repo}/contributors", per_page=100)
    if not isinstance(people, list) or not all(isinstance(one, dict) and type(one.get("contributions")) is int for one in people):
        raise Incomplete("invalid_api_response")
    own = sum(one["contributions"] for one in people if one.get("id") == account)
    return own >= OWN_COMMITS and own >= OWN_SHARE * sum(one["contributions"] for one in people)


def well_kept(paths):
    """A README, tests, and a size that can be read."""
    code = [path for path in paths if PurePosixPath(path).suffix.casefold() in LANGUAGES and not _SKIPPED.search(path)]
    return (CODE_FILES[0] <= len(code) <= CODE_FILES[1] and any(_TEST.search(path) for path in code)
            and any(path.casefold().startswith("readme") for path in paths))


_SEARCH = """query($q: String!, $n: Int!) { search(type: REPOSITORY, query: $q, first: $n) { nodes { ... on Repository {
nameWithOwner isFork licenseInfo { spdxId } owner { __typename ... on User { id databaseId login isHireable } } } } } }"""


def _leads(api, requirements, today, funnel):
    """Accounts that are open to work, in the order of how many of the searches found them, then of the results."""
    leads, seen, unlicensed = {}, set(), 0
    for query in queries(requirements, today):
        nodes = (api.graph(_SEARCH, q=query + " sort:updated", n=FOUND).get("search") or {}).get("nodes")
        if not isinstance(nodes, list):
            raise Incomplete("incomplete_search")
        for node in filter(None, nodes):
            owner, name = node.get("owner") or {}, node.get("nameWithOwner")
            if owner.get("__typename") != "User" or type(owner.get("databaseId")) is not int or not LOGIN.fullmatch(str(owner.get("login"))):
                continue
            seen.add(owner["databaseId"])
            if owner.get("isHireable") is not True or not repository_name(name) or node.get("isFork") is not False:
                continue
            if (node.get("licenseInfo") or {}).get("spdxId") in (None, "NOASSERTION"):
                unlicensed += 1
                continue
            lead = leads.setdefault(owner["databaseId"], {"login": owner["login"], "node": owner["id"], "repositories": {}})
            lead["repositories"][name] = lead["repositories"].get(name, 0) + 1
    funnel.update(accounts_found=len(seen), open_to_work_with_a_licensed_project=len(leads))
    return sorted(leads.items(), key=lambda item: -max(item[1]["repositories"].values()))


def _mostly_own(api, leads):
    """{account: repository} for the first repository of each account that is mostly the account's own work. One call for 25 of them."""
    asked = [(account, name, lead["node"]) for account, lead in leads for name in sorted(lead["repositories"], key=lambda name: -lead["repositories"][name])[:2]]
    own = {}
    for start in range(0, len(asked), 25):
        part = asked[start:start + 25]
        fields = " ".join(f'r{n}: repository(owner: {_quoted(name.split("/")[0])}, name: {_quoted(name.split("/")[1])}) {{ defaultBranchRef {{ target {{ ... on Commit {{ '
                          f'all: history {{ totalCount }} own: history(author: {{ id: {_quoted(node)} }}) {{ totalCount }} }} }} }} }}' for n, (_, name, node) in enumerate(part))
        data = api.graph(f"query {{ {fields} }}")
        for n, (account, name, _) in enumerate(part):
            target = ((data.get(f"r{n}") or {}).get("defaultBranchRef") or {}).get("target") or {}
            mine, total = ((target.get(key) or {}).get("totalCount", 0) for key in ("own", "all"))
            if account not in own and mine >= OWN_COMMITS and mine >= OWN_SHARE * total:
                own[account] = name
    return own


def _quoted(text):
    if not re.fullmatch(r"[A-Za-z0-9_.=+/-]+", text):
        raise Incomplete("invalid_repository")
    return f'"{text}"'


def profiles(api, requirements, today, funnel=None):
    """Yield accounts that are open to work and have a project that is mostly their own. `funnel` counts who drops out where."""
    if not hasattr(api.transport, "query"):
        yield from _profiles_one_by_one(api, requirements, today)
        return
    funnel = {} if funnel is None else funnel
    leads = _leads(api, requirements, today, funnel)[:LEADS]
    own = _mostly_own(api, leads)
    funnel.update(mostly_their_own_work=len(own), code_read=0)
    for account, lead in leads:
        if account in own and funnel["code_read"] < READ:
            funnel["code_read"] += 1
            yield Profile(account, lead["login"], (own[account],))


def _profiles_one_by_one(api, requirements, today):
    """The same with single calls, at most CHECKED accounts."""
    yielded = 0
    for account, (login, names) in list(_owners(api, requirements, today).items())[:ASKED]:
        if yielded == CHECKED:
            return
        if not available(api, account, login):
            continue
        name = next((name for name in dict.fromkeys(names[:2]) if mostly_own(api, name, account)), None)
        if name is not None:
            yielded += 1
            yield Profile(account, login, (name,))
