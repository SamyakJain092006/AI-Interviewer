"""Build vocabulary.json from two public lists: GitHub Linguist (languages, MIT) and github/explore (topics, CC BY 4.0).

usage: python3 -m bonus.build_vocabulary languages.yml EXPLORE_FOLDER ENGLISH.dic EXPLORE_COMMIT
An entry is a technology with a home page or a release. "plain" marks names that are also English words (Go, Express, Flask),
which only count when they are written with a capital letter.
"""

import json
from pathlib import Path
import re
import sys

_ROW = re.compile(r"^([a-z_]+):\s*(.*)$")
# Topics that are companies, events, games or general ideas, not something that code uses.
_LEFT_OUT = {"github", "google", "microsoft", "facebook", "twitter", "amazon", "apple", "youtube", "discord", "slack", "telegram", "reddit", "spotify",
             "instagram", "netflix", "minecraft", "hacktoberfest", "steam", "whatsapp", "gitlab", "bitbucket", "stackoverflow", "wikipedia", "windows",
             "macos", "ios", "chrome", "firefox", "chromium", "gmail", "notion", "zoom", "trello", "jira", "ibm", "nasa", "roblox", "twitch",
             "algorithm", "api", "library", "framework", "documentation", "database", "testing", "security", "monitoring", "language", "project",
             "agile", "covid-19", "climate-change", "climate-change-mitigation", "hackerrank", "codechef", "coursera", "bitcoin", "ethereum", "nvidia", "advent-of-code"}


def topics(folder):
    for page in sorted(Path(folder, "topics").glob("*/index.md")):
        head = page.read_text(encoding="utf-8").split("---")[1]
        row = {found[1]: found[2].strip().strip("\"'") for found in map(_ROW.match, head.splitlines()) if found}
        name, slug = row.get("display_name"), row.get("topic", page.parent.name)
        if name and slug not in _LEFT_OUT and (row.get("github_url") or (row.get("released") and row.get("url"))):
            yield name, [slug, *filter(None, (alias.strip() for alias in row.get("aliases", "").split(",")))]


def languages(path):
    name, kind, block, found = None, None, None, {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line and not line[0].isspace() and line.endswith(":") and not line.startswith(("#", "-")):
            name, block = line[:-1].strip("\"'"), None
            found[name] = {"type": None, "aliases": [], "extensions": []}
        elif name and line.startswith("  type: "):
            found[name]["type"] = line[8:].strip()
        elif name and re.match(r"  [a-z_]+:", line):
            block = line.strip().rstrip(":")
        elif name and block in {"aliases", "extensions"} and line.startswith("  - "):
            found[name][block].append(line[4:].strip().strip("\"'"))
    return {name: row for name, row in found.items() if row["type"] in {"programming", "markup"}}


def main(linguist, explore, dictionary, commit):
    english = {line.split("/")[0].strip().casefold() for line in Path(dictionary).read_text(encoding="utf-8", errors="ignore").splitlines()}
    def plain(name):
        word = name.casefold()
        stems = [word, *(word[:-len(end)] + more for end in ("ing", "ed", "er") if word.endswith(end) for more in ("", "e")),
                 *(word[:-len(end)] for end in ("s", "es", "ly") if word.endswith(end))]
        return any(stem in english for stem in stems if len(stem) > 2 or stem == word)
    entries = {}
    def add(name, names, kind, extensions=()):
        key = re.sub(r"[^a-z0-9+#]", "", name.casefold())
        entry = entries.setdefault(key, {"name": name, "names": [], "kind": kind, "extensions": list(extensions)})
        for each in (name, *names):
            if (len(each) > 1 or each in "CR") and each.casefold() not in {old.casefold() for old in entry["names"]}:
                entry["names"].append(each)
    for name, row in languages(linguist).items():
        add(name, row["aliases"], "language", row["extensions"])
    for name, names in topics(explore):
        add(name, names, "technology")
    rows = [{**entry, "plain": [name for name in entry["names"] if plain(name)]}
            for _, entry in sorted(entries.items())]
    out = {"sources": ["github-linguist/linguist languages.yml, MIT", f"github/explore topics, CC BY 4.0, commit {commit}"], "entries": rows}
    Path(__file__).with_name("vocabulary.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(len(rows), "entries,", sum(row["kind"] == "language" for row in rows), "languages")


if __name__ == "__main__":
    main(*sys.argv[1:])
