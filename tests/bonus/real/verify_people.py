"""Test B: does the verification tell true claims from false ones on real repositories?

usage: BONUS_GITHUB_TOKEN=... python3 -m tests.bonus.real.verify_people FACTS.json OUT.json
The truth comes from GitHub's language statistics, the authors' own package files and the files listed in each commit:
  own       the owner claims a language with at least 5% of the bytes, or a declared library
  absent    the owner claims something that is in neither
  stranger  the owner of another repository claims this one
  helper    somebody with a few commits claims a language of files they never touched
"""

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sys
from time import monotonic

from ai_interviewer.assessment import LANGUAGES
from bonus.profiles import Profile, least
from bonus.signals import language
from bonus.transport import GitHub, Incomplete, Transport
from bonus.verify import verify_repository
from bonus.vocabulary import entry_for

# The technologies that real job ads name most often, from the development half of the job ads.
ASKED = ("Python", "Java", "JavaScript", "TypeScript", "C++", "C#", "Go", "Rust", "Ruby", "PHP", "Kotlin", "SQL", "React", "Angular", "Vue.js", "Node.js", "Django",
         "Flask", "FastAPI", "Spring", "Docker", "Kubernetes", "Terraform", "Redis", "PostgreSQL", "MySQL", "MongoDB", "GraphQL", "gRPC", "Kafka", "TensorFlow", "PyTorch")


def library(package):
    """The vocabulary entry a package name stands for, or None."""
    name = package.casefold()
    parts = [name, re.sub(r"/v\d+$", "", name).rsplit("/", 1)[-1], name.rsplit(":", 1)[-1], name.split("/")[0].lstrip("@")]
    entry = next((entry for entry in map(entry_for, parts) if entry), None)
    return entry["name"] if entry and entry["kind"] != "language" else None


def package(name):
    """The short name somebody would write in a job ad."""
    name = re.sub(r"/v\d+$", "", name).rsplit(":", 1)[-1]
    return name.split("/")[0].lstrip("@") if name.startswith("@") else name.rsplit("/", 1)[-1]


def packages(row, rows):
    """Up to four declared packages, and four that only other projects of the same language declare."""
    order = lambda names: sorted(names, key=lambda term: hashlib.sha256(f"{row['repo']} {term}".encode()).hexdigest())
    own = {package(name) for name in row["dependencies"]}
    used = {package(name) for name in row.get("imported", row["dependencies"])}
    if not own:
        return [], []
    others = {package(name) for one in rows if one["searched"] == row["searched"] for name in one["dependencies"]}
    squeezed = {re.sub(r"[^a-z0-9]", "", name.casefold()) for name in own}
    strange = {name for name in others if not any(re.sub(r"[^a-z0-9]", "", name.casefold())[:5] in one for one in squeezed)}
    return order(used)[:4], order(strange)[:4]


def claims(row):
    total = sum(row["languages"].values()) or 1
    known = set(LANGUAGES.values())
    true = [name for name, size in row["languages"].items() if size / total >= 0.05 and name in known]
    libraries = sorted({name for name in map(library, row["dependencies"]) if name})
    if "imported" in row:   # declared, and a plain text search finds it on an import line
        libraries = [name for name in libraries if any(library(one) == name for one in row["imported"])]
    near = {name.casefold() for name in [*row["languages"], *libraries]}
    words = " ".join(row["dependencies"]).casefold()
    absent = [term for term in ASKED if term.casefold() not in near and re.sub(r"\W|js$|sql$", "", term.casefold()) not in words
              and not (term == "Docker" and "Dockerfile" in row["languages"]) and not (term == "Node.js" and {"JavaScript", "TypeScript"} & set(row["languages"]))
              and not (term == "SQL" and any("SQL" in name for name in row["languages"]))]
    if "endings" in row:   # GitHub's statistics leave out examples and documentation
        absent = [term for term in absent if not (set(language(term) or ()) & set(row["endings"]))]
    absent.sort(key=lambda term: hashlib.sha256(f"{row['repo']} {term}".encode()).hexdigest())
    return true, libraries, absent[:8]


def check(repo, person, terms):
    api = GitHub(Transport())
    record = Profile(person["id"], person["login"], (repo,))
    began = monotonic()
    try:
        options, uncertain, allowed, notes = verify_repository(api, record, repo, tuple(terms), datetime(2008, 1, 1, tzinfo=timezone.utc), least=least)
        state = None
    except Incomplete as error:
        options, uncertain, allowed, notes, state = {}, False, False, set(), str(error)
    return {"found": {term: option[1] for term, option in options.items() if option[1]["attribution"] != "one_very_large_commit"},
            "ask": [term for term, option in options.items() if option[1]["attribution"] == "one_very_large_commit"], "uncertain": uncertain, "incomplete": state,
            "partial": any("too large" in note for note in notes), "calls": api.calls, "seconds": round(monotonic() - began, 1)}


def main(facts, out):
    rows, results = json.loads(Path(facts).read_text()), []
    for number, row in enumerate(rows):
        true, libraries, absent = claims(row)
        declared, foreign = packages(row, rows)
        libraries, absent = [*libraries, *(name for name in declared if name not in libraries)], [*absent, *foreign]
        stranger = rows[(number + 1) % len(rows)]["owner"]
        entry = {"repo": row["repo"], "languages": true, "libraries": libraries, "absent": absent,
                 "own": check(row["repo"], row["owner"], [*true, *libraries, *absent])}
        entry["stranger"] = check(row["repo"], stranger, [*true, *libraries])
        entry["helpers"] = []
        for one in row["others"]:
            touched = {LANGUAGES.get(Path(file).suffix.casefold()) for file in one["files"]}
            never = [name for name in true if name not in touched]
            if never:
                entry["helpers"].append({"never": never, **check(row["repo"], one, never)})
        results.append(entry)
        Path(out).write_text(json.dumps(results, indent=1) + "\n")
        print(number, row["repo"] if False else "-", len(entry["own"]["found"]), entry["own"]["incomplete"], entry["own"]["seconds"], flush=True)
    report(results)


def report(results):
    share = lambda x, y: f"{x}/{y}" + (f" = {100 * x / y:.0f}%" if y else "")
    read = [row for row in results if not row["own"]["incomplete"]]
    print("repositories", len(results), "read", len(read), "| not read:", [row["own"]["incomplete"] for row in results if row["own"]["incomplete"]])
    for kind in ("languages", "libraries", "absent"):
        print(f"own {kind}: supported", share(sum(term in row["own"]["found"] for row in read for term in row[kind]), sum(len(row[kind]) for row in read)))
    for kind in ("languages", "libraries", "absent"):
        print(f"own {kind}: found in one very large commit, to ask about", share(sum(term in row["own"].get("ask", ()) for row in read for term in row[kind]), sum(len(row[kind]) for row in read)))
    print("stranger claims passed", share(sum(len(row["stranger"]["found"]) for row in read), sum(len(row["languages"]) + len(row["libraries"]) for row in read)))
    helpers = [one for row in read for one in row["helpers"] if not one["incomplete"]]
    print("helper claims passed", share(sum(len(one["found"]) for one in helpers), sum(len(one["never"]) for one in helpers)))
    print("absent but passed:", [(term, row["own"]["found"][term]["file"]) for row in read for term in row["absent"] if term in row["own"]["found"]])
    print("libraries missed:", sorted({term for row in read for term in row["libraries"] if term not in row["own"]["found"]}))
    print("languages missed:", [(term, row["own"]["partial"], row["own"]["uncertain"]) for row in read for term in row["languages"] if term not in row["own"]["found"]])
    seconds = sorted(row["own"]["seconds"] for row in read)
    print("seconds median", seconds[len(seconds) // 2], "max", seconds[-1], "| calls max", max(row["own"]["calls"] for row in read))


if __name__ == "__main__":
    if sys.argv[1] == "report":
        report(json.loads(Path(sys.argv[2]).read_text()))
    else:
        main(*sys.argv[1:])
