"""Online-only artifact collection, embedded in the fetch notebook."""

import hashlib
import json
from pathlib import Path
import shutil
import sys
from urllib.parse import quote
from urllib.request import Request, urlopen


def _json(url):
    with urlopen(Request(url, headers={"User-Agent": "AI-Interviewer-M1"}), timeout=90) as response:
        return json.load(response)


def _hf_entries(repo, revision):
    url = f"https://huggingface.co/api/models/{repo}/tree/{revision}?recursive=true"
    entries = {}
    while url:
        with urlopen(Request(url, headers={"User-Agent": "AI-Interviewer-M1"}), timeout=90) as response:
            entries.update((row["path"], row) for row in json.load(response) if row["type"] == "file")
            link = response.headers.get("Link", "")
        url = next((part.split(">")[0].lstrip().removeprefix("<")
                    for part in link.split(",") if 'rel="next"' in part), None)
    return entries


def _hf_artifact(repo, revision, name, entry, destination, expected_sha256=None):
    lfs_digest = (entry.get("lfs") or {}).get("oid")
    if expected_sha256 is not None and lfs_digest != expected_sha256:
        raise ValueError(f"published GGUF hash disagrees with registry: {repo}/{name}")
    return {
        "name": destination, "size": entry["size"],
        "source_url": f"https://huggingface.co/{repo}/resolve/{revision}/{quote(name)}",
        "revision": revision, "sha256": lfs_digest,
        "git_blob": None if lfs_digest else entry["oid"],
    }


def _pypi(project, version, *, source=False):
    info = _json(f"https://pypi.org/pypi/{project}/{version}/json")
    if info["info"]["version"] != version:
        raise ValueError(f"PyPI returned a different version for {project}")
    if source:
        choices = [file for file in info["urls"] if file["packagetype"] == "sdist"]
        if len(choices) != 1:
            raise ValueError(f"expected one source distribution for {project}")
        file = choices[0]
    else:
        from packaging.tags import sys_tags
        from packaging.utils import parse_wheel_filename

        ranks = {tag: rank for rank, tag in enumerate(sys_tags())}
        choices = []
        for row in info["urls"]:
            if row["packagetype"] == "bdist_wheel" and not row.get("yanked"):
                tags = parse_wheel_filename(row["filename"])[3]
                rank = min((ranks[tag] for tag in tags if tag in ranks), default=None)
                if rank is not None:
                    choices.append((rank, row["filename"], row))
        if not choices:
            raise ValueError(f"no compatible wheel for {project}=={version}")
        file = min(choices)[2]
    return {"name": file["filename"], "size": file["size"], "source_url": file["url"],
            "revision": version, "sha256": file["digests"]["sha256"]}


RUNTIME_PART = "runtime"
PINNED_SUFFIX = ".pinned"
# File types Kaggle expands on Dataset creation. A pinned artifact must never use them.
KAGGLE_UNPACKS = (".zip", ".tar", ".tar.gz", ".tgz", ".gz", ".bz2", ".xz", ".7z")


def assert_kaggle_safe(names):
    unsafe = sorted(name for name in names if name.lower().endswith(KAGGLE_UNPACKS))
    if unsafe:
        raise ValueError(f"Kaggle would unpack these artifacts: {unsafe}")


def parts(registry):
    """Every fetchable part: the shared runtime, then one part per download group."""
    return (RUNTIME_PART, *sorted(registry["groups"]))


def part_models(registry, part):
    if part == RUNTIME_PART:
        return []
    if part not in registry["groups"]:
        raise ValueError(f"unknown artifact part {part!r}; choose one of {parts(registry)}")
    return sorted(model_id for model_id, pin in registry["models"].items() if pin["group"] == part)


def artifact_plan(registry, experiment, part=RUNTIME_PART):
    if part != RUNTIME_PART:
        yield from _model_plan(registry, part_models(registry, part))
        return
    runtime = registry["runtime"]
    wheel = runtime["wheel"]
    yield {
        "name": f"wheelhouse/{wheel}", "size": runtime["wheel_bytes"],
        "source_url": "https://github.com/abetlen/llama-cpp-python/releases/download/"
                      + runtime["wheel_release"] + "/" + wheel,
        "revision": runtime["wheel_release"], "sha256": runtime["wheel_sha256"],
    }
    for group, pins in experiment["wheelhouse"].items():
        directory = "wheelhouse" if group == "runtime" else "build-wheels"
        for project, version in sorted(pins.items()):
            row = _pypi(project, version)
            row["name"] = f"{directory}/{row['name']}"
            row["project"] = project
            yield row
    source = _pypi(runtime["distribution"], runtime["version"], source=True)
    if source["sha256"] != runtime["source_sha256"]:
        raise ValueError("pinned source distribution checksum disagrees with PyPI")
    # Kaggle unpacks .tar.gz/.zip files when it builds a Dataset, so store the source
    # distribution under a neutral suffix; install.py restores the real name before building.
    source["name"] = "source/" + source["name"] + PINNED_SUFFIX
    yield source
    for model_id, pin in experiment["retrieval"].items():
        repo, revision = pin["repo"], pin["revision"]
        entries = _hf_entries(repo, revision)
        missing = sorted(set(pin["required"]) - entries.keys())
        if missing:
            raise ValueError(f"missing pinned retrieval files for {model_id}: {missing}")
        for name, entry in sorted(entries.items()):
            if (name.endswith((".json", ".txt", ".safetensors")) and "/" not in name
                    or name == "1_Pooling/config.json"):
                yield _hf_artifact(repo, revision, name, entry, f"retrieval/{model_id}/{name}")


def _model_plan(registry, model_ids):
    for model_id in model_ids:
        pin = registry["models"][model_id]
        for role, names, folder in (
            ("gguf", [pin["gguf"]], f"models/{model_id}"),
            ("tokenizer", pin["tokenizer_files"], f"models/{model_id}/tokenizer"),
        ):
            repo, revision = pin[f"{role}_repo"], pin[f"{role}_revision"]
            entries = _hf_entries(repo, revision)
            for name in names:
                row = _hf_artifact(repo, revision, name, entries[name], f"{folder}/{name}",
                                   pin["gguf_sha256"] if role == "gguf" else None)
                if role == "gguf" and row["size"] != pin["gguf_bytes"]:
                    raise ValueError(f"published GGUF size disagrees with registry: {model_id}")
                yield row


def _download(row, root):
    destination = root / row["name"]
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".part")
    sha256 = hashlib.sha256()
    sha1 = hashlib.sha1(f"blob {row['size']}\0".encode(), usedforsecurity=False)
    count = 0
    with urlopen(Request(row["source_url"], headers={"User-Agent": "AI-Interviewer-M1"}),
                 timeout=120) as response, temporary.open("wb") as stream:
        for block in iter(lambda: response.read(1024 * 1024), b""):
            count += len(block)
            if count > row["size"]:
                raise ValueError(f"download exceeded expected size: {destination}")
            sha256.update(block)
            if row.get("git_blob"):
                sha1.update(block)
            stream.write(block)
    if count != row["size"]:
        raise ValueError(f"download size mismatch: {destination}")
    published = row["sha256"]
    if published and not isinstance(published, str):
        raise ValueError(f"invalid source hash: {destination}")
    if published and sha256.hexdigest() != published:
        raise ValueError(f"download SHA-256 mismatch: {destination}")
    if row.get("git_blob") and sha1.hexdigest() != row["git_blob"]:
        raise ValueError(f"download Git blob mismatch: {destination}")
    if not published and not row.get("git_blob"):
        raise ValueError(f"publisher supplied no integrity metadata: {destination}")
    temporary.replace(destination)
    return {**row, "sha256": sha256.hexdigest()}


def fetch_artifacts(root, registry, experiment, part=RUNTIME_PART):
    if sys.version_info[:2] != (3, 13):
        raise RuntimeError(f"fetch wheelhouse in Kaggle Python 3.13, got {sys.version.split()[0]}")
    if root.exists() and any(root.iterdir()):
        raise FileExistsError(f"choose a fresh output directory: {root}")
    root.mkdir(parents=True, exist_ok=True)
    models = part_models(registry, part)
    plan = list(artifact_plan(registry, experiment, part))
    assert_kaggle_safe(row["name"] for row in plan)
    size = sum(row["size"] for row in plan)
    if size > 20_000_000_000 or shutil.disk_usage(root).free < size + 500_000_000:
        raise RuntimeError(f"insufficient storage for {size:,} bytes of artifacts")
    print(f"Part {part}: {len(plan)} pinned files, {size / 1e9:.2f} GB, models {models or 'none'}")
    records = []
    for row in plan:
        print(f"{row['size']:>12,}  {row['name']}", flush=True)
        records.append(_download(row, root))
    runtime = registry["runtime"]
    for folder, group in (() if part != RUNTIME_PART else (("wheelhouse", "runtime"), ("build-wheels", "build"))):
        selected = [row for row in records if row["name"].startswith(folder + "/") and "project" in row]
        lines = [f"{row['project']}=={row['revision']} --hash=sha256:{row['sha256']}"
                 for row in sorted(selected, key=lambda row: row["project"].casefold())]
        if group == "runtime":
            lines.append(f"{runtime['distribution']}=={runtime['version']} "
                         f"--hash=sha256:{runtime['wheel_sha256']}")
        name = f"locks/{group}.txt"
        target = root / name
        target.parent.mkdir(exist_ok=True)
        data = ("\n".join(lines) + "\n").encode("ascii")
        target.write_bytes(data)
        records.append({"name": name, "size": len(data), "source_url": None,
                        "revision": runtime["wheel_release"], "sha256": hashlib.sha256(data).hexdigest()})
    manifest = {"format": 1, "part": part, "models": models,
                "files": sorted(records, key=lambda row: row["name"])}
    (root / "ARTIFACTS.json").write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n")
    print(f"Verified {len(records)} files in {root}. Create one private Dataset from this folder "
          f"for part {part}.")
