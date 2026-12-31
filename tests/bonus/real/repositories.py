"""Collect public repositories with facts from GitHub that do not come from this tool. Results stay on this computer.

usage: BONUS_GITHUB_TOKEN=... python3 -m tests.bonus.real.repositories OUT.json PER_LANGUAGE [SKIP]
Facts: language bytes (Linguist), the packages that the authors' own manifests declare, contributors, files each small contributor touched.
"""

import base64
import json
import os
from pathlib import Path
import re
import sys
import tomllib
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

LANGUAGES = ("Python", "JavaScript", "TypeScript", "Java", "Go", "Rust", "C++", "C#", "Ruby", "Kotlin")


def get(path, **params):
    request = Request("https://api.github.com" + path + ("?" + urlencode(params) if params else ""), headers={
        "Authorization": "Bearer " + os.environ["BONUS_GITHUB_TOKEN"], "Accept": "application/vnd.github+json", "User-Agent": "Python",
        "X-GitHub-Api-Version": "2026-03-10"})
    try:
        with urlopen(request, timeout=20) as reply:
            return json.load(reply)
    except HTTPError as error:
        if error.code in {403, 404, 409, 422, 500, 503}:
            return None
        raise


_MANIFEST = re.compile(r"(?:^|/)(?:package\.json|requirements[\w.-]*\.txt|pyproject\.toml|go\.mod|Cargo\.toml|pom\.xml|build\.gradle(?:\.kts)?|Gemfile|[\w.-]+\.csproj|[\w.-]+\.gemspec)$")
_ASIDE = re.compile(r"(?:^|/)(?:node_modules|vendor|examples?|samples?|tests?|docs?|benchmarks?|fixtures|templates?)/", re.I)


def declared(path, text):
    """Names of the packages a manifest asks for, without those only needed for development where the file says so."""
    name = path.rsplit("/", 1)[-1]
    try:
        if name == "package.json":
            data = json.loads(text)
            return [*data.get("dependencies", {}), *data.get("peerDependencies", {})]
        if name in {"pyproject.toml", "Cargo.toml"}:
            data = tomllib.loads(text)
            if name == "Cargo.toml":
                return [*data.get("dependencies", {}), *data.get("workspace", {}).get("dependencies", {})]
            rows = data.get("project", {}).get("dependencies", [])
            return [re.split(r"[\s\[<>=!~;]", row)[0] for row in rows] + [k for k in data.get("tool", {}).get("poetry", {}).get("dependencies", {}) if k != "python"]
    except (ValueError, AttributeError, TypeError):
        return []
    if name.endswith(".txt"):
        return [re.split(r"[\s\[<>=!~;@]", row)[0] for row in text.splitlines() if re.match(r"[A-Za-z]", row)]
    if name == "go.mod":
        return [found[1] for found in re.finditer(r"^\s*(?:require\s+)?([\w.-]+\.[a-z]+/\S+)\s+v\S+(?!.*// indirect)", text, re.M) if "// indirect" not in found[0]]
    if name == "pom.xml":
        return [f"{group}:{artifact}" for group, artifact in re.findall(r"<dependency>\s*<groupId>([^<]+)</groupId>\s*<artifactId>([^<]+)<", text)]
    if name.startswith("build.gradle"):
        return re.findall(r"""(?:implementation|api|compile|runtimeOnly)\s*\(?\s*["']([\w.-]+:[\w.-]+)""", text)
    if name.endswith(".csproj"):
        return re.findall(r'<PackageReference\s+Include="([^"]+)"', text)
    return re.findall(r"""^\s*(?:gem|\w+\.add_(?:runtime_)?dependency)\s*\(?["']([\w-]+)["']""", text, re.M)


def direct_dependencies(repo):
    tree = (get(f"/repos/{repo}/git/trees/HEAD", recursive=1) or {}).get("tree", [])
    paths = sorted((row["path"] for row in tree if row["type"] == "blob" and _MANIFEST.search(row["path"]) and not _ASIDE.search(row["path"])),
                   key=lambda path: (path.count("/"), path))[:6]
    found = set()
    for path in paths:
        data = get(f"/repos/{repo}/contents/{quote(path)}") or {}
        if data.get("encoding") == "base64":
            found.update(declared(path, base64.b64decode(data["content"]).decode("utf-8", "replace")))
    return sorted(found)


def describe(item):
    repo, owner = item["full_name"], item["owner"]
    people = [one for one in get(f"/repos/{repo}/contributors", per_page=100) or [] if one.get("type") == "User"]
    total = sum(one["contributions"] for one in people)
    own = next((one["contributions"] for one in people if one["id"] == owner["id"]), 0)
    if own < 30 or own < 0.8 * total:
        return None
    others = []
    for one in [one for one in people if one["id"] != owner["id"] and one["contributions"] <= 5][:2]:
        files = set()
        for commit in get(f"/repos/{repo}/commits", author=one["login"], per_page=5) or []:
            files.update(file["filename"] for file in (get(f"/repos/{repo}/commits/{commit['sha']}") or {}).get("files", []) if file["additions"])
        if files:
            others.append({"login": one["login"], "id": one["id"], "files": sorted(files)})
    return {"repo": repo, "owner": {"login": owner["login"], "id": owner["id"]}, "own_share": round(own / total, 2),
            "languages": get(f"/repos/{repo}/languages"), "dependencies": direct_dependencies(repo), "others": others}


def main(out, each, skip=0):
    rows, owners = [], set()
    for language in LANGUAGES:
        found = get("/search/repositories", q=f'language:"{language}" stars:3..300 size:50..20000 pushed:>=2026-07-01 fork:false archived:false',
                    sort="updated", per_page=60)["items"]
        taken = 0
        for item in found[int(skip):]:
            if taken == int(each):
                break
            if item["owner"]["type"] != "User" or item["owner"]["id"] in owners:
                continue
            row = describe(item)
            if row is not None:
                owners.add(item["owner"]["id"])
                rows.append({"searched": language, **row})
                taken += 1
        print(language, taken, flush=True)
        Path(out).write_text(json.dumps(rows, indent=1) + "\n")


if __name__ == "__main__":
    main(*sys.argv[1:])
