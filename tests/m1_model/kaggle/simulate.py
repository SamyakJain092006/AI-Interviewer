"""Run the generated measurement notebook cells locally with FakeBackend."""

from argparse import ArgumentParser
import hashlib
import json
from pathlib import Path
import shutil
from zipfile import ZipFile

from .package_support import ARCHIVE, CODE_MANIFEST, sha256_file, stage_code


def _fixture_artifacts(folder, part, models):
    folder.mkdir(parents=True, exist_ok=False)
    name = f"fixture/{part}.txt"
    path = folder / name
    path.parent.mkdir()
    data = f"local package verification fixture for {part}\n".encode()
    path.write_bytes(data)
    (folder / "ARTIFACTS.json").write_text(json.dumps({
        "format": 1, "part": part, "models": models,
        "files": [{"name": name, "source_url": None, "revision": "fake",
                   "size": len(data), "sha256": hashlib.sha256(data).hexdigest()}],
    }))
    return path


def simulate(package, out):
    out.mkdir(parents=True, exist_ok=False)
    notebook = json.loads((package / "m1_measure_kaggle.ipynb").read_text())
    code = [(index, "".join(cell["source"])) for index, cell in enumerate(notebook["cells"])
            if cell["cell_type"] == "code"]
    archived, unpacked = (out / "input-archived", out / "input-unpacked")
    archived.mkdir()
    shutil.copyfile(package / ARCHIVE, archived / ARCHIVE)
    stage_code(archived, unpacked / "code", sha256_file(package / CODE_MANIFEST))
    runtime = out / "artifacts-runtime"
    group = out / "artifacts-WA-3"
    _fixture_artifacts(runtime, "runtime", [])
    group_file = _fixture_artifacts(group, "WA-3", ["M-A", "M-B"])
    digests = set()
    results = {}
    for phase, inputs in (("smoke", archived), ("full", unpacked), ("stage_s", archived),
                          ("broken", unpacked)):
        work = out / phase
        if phase == "broken":
            group_file.write_bytes(b"corrupt")
        selected = "smoke" if phase == "broken" else phase
        namespace = {"PHASE": selected, "FAKE": True, "WORK": work, "INPUT": inputs,
                     "ARTIFACT_DATASET_ROOTS": [runtime, group]}
        for index, source in code:
            exec(compile(source, f"measurement notebook cell {index}", "exec"), namespace)
        zip_path = Path(namespace["zip_path"])
        with ZipFile(zip_path) as archive:
            if archive.testzip() is not None:
                raise ValueError("corrupt result zip")
            with archive.open("setup.json") as stream:
                setup = json.load(stream)
            if phase == "broken":
                assert not setup["ok"] and "mismatch" in setup["error"], setup
                assert "phase-exit.json" not in archive.namelist()
                results[phase] = {"rejected_corruption": True, "zip": str(zip_path)}
                continue
            assert setup["ok"] and setup["install_route"] == "local-fake-skip", setup
            assert setup["models"] == ["M-A", "M-B"], setup
            assert [row["part"] for row in setup["artifact_parts"]] == ["WA-3", "runtime"], setup
            with archive.open("phase-exit.json") as stream:
                status = json.load(stream)
            assert status["exit"] == 0, (status, (namespace["OUT"] / f"{phase}.log").read_text())
            with archive.open(f"{phase}/summary.json") as stream:
                summary = json.load(stream)
        assert summary["mode"] == "FakeBackend simulation" and summary["cases"] == 96
        assert summary["robustness"] == {"valid": 4, "total": 4}
        assert summary["blocked_network_events"] == 0
        assert set(summary["arms"]) == {"rules", "M-A-F", "M-A-C", "M-B-F", "M-B-C"}
        for name, arm in summary["arms"].items():
            if phase == "full":
                assert all(tier["calls"] == 32 for tier in arm["tiers"].values()), arm
            if name != "rules":
                expected = {"smoke": 5, "stage_s": 32, "full": 560}
                assert arm["all_calls"]["calls"] == expected[phase], arm
                assert arm["all_calls"]["schema"]["valid"] == expected[phase], arm
                if phase == "stage_s":
                    assert set(arm["reproducibility"]) == {"in_process", "restart"}, arm
                    assert arm["injections"]["compared"] == 2, arm
                    assert all(result == {"valid": 8, "total": 8}
                               for result in arm["reproducibility"].values()), arm
                if phase == "full":
                    assert set(arm["reproducibility"]) == {"in_process", "restart", "reordered"}, arm
                    assert arm["injections"]["compared"] == 40, arm
        if phase != "smoke":
            for model in summary["model_results"].values():
                assert model["start"]["ten_questions"] == {
                    "valid": 2 if phase == "stage_s" else 20,
                    "total": 2 if phase == "stage_s" else 20,
                }, model
        digests.add(summary["case_sha256"])
        results[phase] = {"cases": summary["selected_cases"], "zip": str(zip_path)}
    assert len(digests) == 1, digests
    (out / "verification.json").write_text(json.dumps({"case_sha256": digests.pop(),
                                                       "phases": results}, indent=2) + "\n")
    return results


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--package", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    simulate(args.package.resolve(), args.out.resolve())


if __name__ == "__main__":
    main()
