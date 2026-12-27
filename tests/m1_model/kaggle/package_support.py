"""Standard-library staging shared by the builder and generated notebooks."""

import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import tarfile


ARCHIVE = "ai-interviewer-m1.tar.gz"
CODE_MANIFEST = "MANIFEST.json"
ARTIFACT_MANIFEST = "ARTIFACTS.json"


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def safe_name(name):
    if not isinstance(name, str) or "\\" in name or "\x00" in name:
        raise ValueError(f"invalid manifest path: {name!r}")
    path = PurePosixPath(name)
    if path.is_absolute() or not path.parts or ".." in path.parts or path.as_posix() != name:
        raise ValueError(f"unsafe manifest path: {name!r}")
    return path


def input_file(root, name):
    files = sorted(path for path in root.rglob(name) if path.is_file())
    if len(files) != 1:
        raise ValueError(f"expected one {name} in {root}, found {len(files)}")
    return files[0]


def _checked_file(root, name, digest, size=None):
    relative = safe_name(name)
    path = root.joinpath(*relative.parts)
    if not path.resolve().is_relative_to(root.resolve()) or not path.is_file():
        raise ValueError(f"missing or unsafe input file: {name}")
    if size is not None and path.stat().st_size != size:
        raise ValueError(f"size mismatch: {name}")
    if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise ValueError(f"invalid SHA-256: {name}")
    if sha256_file(path) != digest:
        raise ValueError(f"SHA-256 mismatch: {name}")
    return path


def read_manifest(payload, expected_sha256):
    if hashlib.sha256(payload).hexdigest() != expected_sha256:
        raise ValueError("code manifest SHA-256 mismatch")
    files = json.loads(payload)
    if not isinstance(files, dict) or not files or len(files) > 4096:
        raise ValueError("expected a nonempty code manifest")
    for name in files:
        safe_name(name)
    return files


def stage_code(input_root, destination, manifest_sha256):
    """Validate every member, whether Kaggle supplies a tar or unpacked files."""
    archives = sorted(input_root.rglob(ARCHIVE))
    if len(archives) > 1:
        raise ValueError("ambiguous code archives")
    destination.mkdir(parents=True, exist_ok=False)
    if not archives:
        manifest_path = input_file(input_root, CODE_MANIFEST)
        payload = manifest_path.read_bytes()
        files = read_manifest(payload, manifest_sha256)
        for name, digest in files.items():
            source = _checked_file(manifest_path.parent, name, digest)
            target = destination / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
    else:
        with tarfile.open(archives[0], "r:gz") as archive:
            members = {}
            total = 0
            for member in archive:
                safe_name(member.name)
                if not member.isfile() or member.name in members:
                    raise ValueError(f"unexpected archive member: {member.name}")
                total += member.size
                if total > 64 * 1024 * 1024 or len(members) >= 4097:
                    raise ValueError("code archive exceeds staging limit")
                members[member.name] = member
            index = members.pop(CODE_MANIFEST, None)
            if index is None or index.size > 4 * 1024 * 1024:
                raise ValueError("missing or oversized code manifest")
            payload = archive.extractfile(index).read()
            files = read_manifest(payload, manifest_sha256)
            if files.keys() != members.keys():
                raise ValueError("archive and manifest disagree")
            for name, member in members.items():
                target = destination / name
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.extractfile(member) as source, target.open("xb") as sink:
                    shutil.copyfileobj(source, sink)
                _checked_file(destination, name, files[name])
    (destination / CODE_MANIFEST).write_bytes(payload)
    return destination


def verify_artifacts(root):
    """Verify every listed file and reject undeclared files in executable/data folders."""
    payload = (root / ARTIFACT_MANIFEST).read_bytes()
    manifest = json.loads(payload)
    if manifest["format"] != 1 or not manifest["files"]:
        raise ValueError("unsupported or empty artifact manifest")
    records = {}
    for record in manifest["files"]:
        name, size, digest = (record[key] for key in ("name", "size", "sha256"))
        if name in records or type(size) is not int or size < 0:
            raise ValueError(f"duplicate or invalid artifact: {name}")
        _checked_file(root, name, digest, size)
        records[name] = record
    actual = {path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file()}
    if actual - {ARTIFACT_MANIFEST} != records.keys():
        raise ValueError("artifact directory and manifest disagree")
    return manifest, hashlib.sha256(payload).hexdigest()


def stage_artifacts(input_root, explicit_roots, view):
    """Verify every attached artifact part and expose them as one read-only view.

    Each Kaggle Dataset holds one part: the shared `runtime`, or one model
    download group. Every part is verified in place, then linked into `view`
    with a merged manifest so the rest of the pipeline sees a single tree.
    """
    roots = ([Path(root).resolve() for root in explicit_roots] if explicit_roots else
             sorted({path.parent for path in Path(input_root).rglob(ARTIFACT_MANIFEST) if path.is_file()}))
    if not roots:
        raise ValueError(f"no {ARTIFACT_MANIFEST} found; attach the runtime and model Datasets")
    parts, files, models = [], {}, []
    for root in roots:
        manifest, digest = verify_artifacts(root)
        part, listed = manifest.get("part"), manifest.get("models", [])
        if not isinstance(part, str) or not isinstance(listed, list):
            raise ValueError(f"artifact manifest without a part label: {root}")
        if any(row["part"] == part for row in parts):
            raise ValueError(f"artifact part attached twice: {part}")
        overlap = set(listed).intersection(models)
        if overlap:
            raise ValueError(f"models supplied by two parts: {sorted(overlap)}")
        for record in manifest["files"]:
            if record["name"] in files:
                raise ValueError(f"file supplied by two parts: {record['name']}")
            files[record["name"]] = (root, record)
        parts.append({"part": part, "models": sorted(listed), "manifest_sha256": digest,
                      "mount": str(root), "files": len(manifest["files"])})
        models.extend(listed)
    labels = [row["part"] for row in parts]
    if labels.count("runtime") != 1 or len(labels) < 2:
        raise ValueError(f"attach exactly one runtime part and at least one model part, got {labels}")
    view.mkdir(parents=True, exist_ok=False)
    for name, (root, _record) in sorted(files.items()):
        target = view.joinpath(*safe_name(name).parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.symlink_to(root.joinpath(*safe_name(name).parts))
    merged = {"format": 1, "part": "merged", "models": sorted(models),
              "parts": sorted(parts, key=lambda row: row["part"]),
              "files": [record for _root, record in (files[name] for name in sorted(files))]}
    payload = (json.dumps(merged, sort_keys=True, indent=2) + "\n").encode()
    (view / ARTIFACT_MANIFEST).write_bytes(payload)
    return merged, hashlib.sha256(payload).hexdigest()
