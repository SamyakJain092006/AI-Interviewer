"""Wave A extension: registry consistency, per-group fetch parts and multi-part staging."""

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from ai_interviewer.llm.config import MODELS, REGISTRY, RUNTIME
from tests.m1_model.kaggle.fetch import RUNTIME_PART, assert_kaggle_safe, part_models, parts
from tests.m1_model.kaggle.install import check_pins
from tests.m1_model.kaggle.package_support import stage_artifacts

ROOT = Path(__file__).resolve().parents[1]
CANDIDATES = json.loads((ROOT / "doc/archive/prompts/M1_MODEL_CANDIDATES.json").read_text())


def _part(folder, part, models, files=None):
    folder.mkdir(parents=True)
    records = []
    for name, data in (files or {f"fixture/{part}.txt": part.encode()}).items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        records.append({"name": name, "size": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                        "revision": "fixture", "source_url": None})
    (folder / "ARTIFACTS.json").write_text(json.dumps(
        {"format": 1, "part": part, "models": models, "files": records}))
    return folder


class RegistryTests(unittest.TestCase):
    def test_every_model_has_a_group_and_matches_the_candidate_pins(self):
        candidates = {row["key"]: row for row in CANDIDATES["models"]}
        for model_id, pin in MODELS.items():
            if pin["group"] == "M1B-Q":
                continue  # M1b quant-down files; checked in test_m1b_quant_entries_differ_only_in_the_file
            row = candidates[pin["candidate_key"]]
            self.assertEqual(pin["group"], row["dataset_group"], model_id)
            self.assertEqual((pin["gguf_repo"], pin["gguf_revision"], pin["gguf"], pin["gguf_sha256"]),
                             (row["gguf_repo"], row["gguf_sha"], row["file"], row["sha256"]), model_id)
            self.assertEqual((pin["tokenizer_repo"], pin["tokenizer_revision"]),
                             (row["repo"], row["repo_sha"]), model_id)
            self.assertIn(pin["chat_template_file"], pin["tokenizer_files"], model_id)
            self.assertFalse(pin["enable_thinking"], model_id)

    def test_waves_a_and_b_are_complete_and_each_group_fits_kaggle_disk(self):
        # Intern-S1-mini's pinned tokenizer needs trust_remote_code, which the renderer
        # never enables (render check 2026-12-21, runs/m1-wave-b-pins/render-check).
        unusable = {"intern-s1-mini"}
        every = {row["key"] for row in CANDIDATES["models"]}
        screened = {m: p for m, p in MODELS.items() if p["group"] != "M1B-Q"}
        self.assertEqual({pin["candidate_key"] for pin in screened.values()}, every - unusable)
        self.assertEqual(len(screened), 27)
        for name, group in REGISTRY["groups"].items():
            self.assertEqual(group["models"], sorted(m for m, p in MODELS.items() if p["group"] == name))
            self.assertLessEqual(group["gguf_bytes"], 14_000_000_000, name)

    def test_m1b_quant_entries_differ_only_in_the_file(self):
        # Approved by Samyak 2026-12-24: one quant level down for the two tuned models.
        expected = {"mellum2.1-12b-a2.5b-mxfp4": ("mellum2.1-12b-a2.5b", 7_029_535_840),
                    "granite4.2-3b-q6k": ("granite4.2-3b", 3_006_359_072)}
        self.assertEqual(REGISTRY["groups"]["M1B-Q"]["models"], sorted(expected))
        for model_id, (base, size) in expected.items():
            pin, origin = MODELS[model_id], MODELS[base]
            self.assertEqual(pin["gguf_bytes"], size)
            changed = {key for key in pin if pin[key] != origin.get(key)}
            self.assertEqual(changed, {"gguf", "gguf_bytes", "gguf_sha256", "group", "candidate_key", "role"})

    def test_runtime_is_the_cuda_13_wheel(self):
        self.assertEqual((RUNTIME["wheel_release"], RUNTIME["wheel_bytes"]), ("v0.3.37-cu130", 893_584_876))
        self.assertEqual(RUNTIME["wheel_sha256"],
                         "04dd342691e03dec2d4f9f666e750f7e3168e2946998204756b7624fac3504a6")


class FetchPartTests(unittest.TestCase):
    def test_parts_are_runtime_then_each_group(self):
        self.assertEqual(parts(REGISTRY), (RUNTIME_PART, "M1B-Q", "WA-1", "WA-2", "WA-3", "WA-4",
                                           "WB-1", "WB-2", "WB-3", "WB-4", "WB-5", "WB-6"))
        self.assertEqual(part_models(REGISTRY, RUNTIME_PART), [])
        self.assertEqual(part_models(REGISTRY, "WA-3"), ["M-A", "M-B", "seed-coder-8b"])
        with self.assertRaises(ValueError):
            part_models(REGISTRY, "WB-9")

    def test_no_artifact_name_is_one_kaggle_would_unpack(self):
        # Kaggle expands archives when it builds a Dataset; the 2026-12-09 smoke run lost the
        # pinned source tarball that way. Pinned artifacts must use non-archive names.
        assert_kaggle_safe(["wheelhouse/x.whl", "models/a/b.gguf", "source/pkg-1.0.tar.gz.pinned"])
        for name in ("source/pkg-1.0.tar.gz", "x.zip", "y.tgz"):
            with self.assertRaises(ValueError):
                assert_kaggle_safe([name])


class StagingTests(unittest.TestCase):
    def test_runtime_and_group_merge_into_one_verified_view(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            runtime = _part(root / "in/runtime", "runtime", [])
            group = _part(root / "in/group", "WA-3", ["M-A"], {"models/M-A/x.gguf": b"weights"})
            merged, digest = stage_artifacts(root / "in", None, root / "view")
            self.assertEqual(merged["models"], ["M-A"])
            self.assertEqual([row["part"] for row in merged["parts"]], ["WA-3", "runtime"])
            self.assertEqual((root / "view/models/M-A/x.gguf").read_bytes(), b"weights")
            self.assertEqual(hashlib.sha256((root / "view/ARTIFACTS.json").read_bytes()).hexdigest(), digest)
            self.assertTrue((root / "view/models/M-A/x.gguf").is_symlink())
            del runtime, group

    def test_missing_runtime_duplicate_part_and_corruption_are_rejected(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            _part(root / "a/group", "WA-3", ["M-A"])
            with self.assertRaisesRegex(ValueError, "exactly one runtime"):
                stage_artifacts(root / "a", None, root / "view-a")
            _part(root / "b/one", "runtime", [])
            _part(root / "b/two", "runtime", [])
            with self.assertRaisesRegex(ValueError, "attached twice"):
                stage_artifacts(root / "b", None, root / "view-b")
            _part(root / "c/runtime", "runtime", [])
            bad = _part(root / "c/group", "WA-3", ["M-A"])
            (bad / "fixture/WA-3.txt").write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError, "mismatch"):
                stage_artifacts(root / "c", None, root / "view-c")

    def test_a_model_supplied_twice_is_rejected(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            _part(root / "d/runtime", "runtime", [])
            _part(root / "d/one", "WA-3", ["M-A"])
            _part(root / "d/two", "WA-4", ["M-A"])
            with self.assertRaisesRegex(ValueError, "two parts"):
                stage_artifacts(root / "d", None, root / "view-d")


class PinCheckTests(unittest.TestCase):
    def test_only_attached_models_are_checked_and_unknown_ones_rejected(self):
        experiment = {"retrieval": {}}
        wheel = {"name": f"wheelhouse/{RUNTIME['wheel']}", "size": RUNTIME["wheel_bytes"],
                 "sha256": RUNTIME["wheel_sha256"], "revision": RUNTIME["wheel_release"]}
        source = {"name": "source/llama_cpp_python-0.3.37.tar.gz.pinned", "size": 1,
                  "sha256": RUNTIME["source_sha256"], "revision": RUNTIME["version"]}

        def model_rows(model_id):
            pin = MODELS[model_id]
            rows = [{"name": f"models/{model_id}/{pin['gguf']}", "size": pin["gguf_bytes"],
                     "sha256": pin["gguf_sha256"], "revision": pin["gguf_revision"]}]
            rows += [{"name": f"models/{model_id}/tokenizer/{name}", "size": 1, "sha256": "0" * 64,
                      "revision": pin["tokenizer_revision"]} for name in pin["tokenizer_files"]]
            return rows

        check_pins([wheel, source, *model_rows("phi4-mini")], REGISTRY, experiment)
        stranger = {"name": "models/not-registered/x.gguf", "size": 1, "sha256": "0" * 64, "revision": "x"}
        with self.assertRaisesRegex(ValueError, "unregistered"):
            check_pins([wheel, source, *model_rows("phi4-mini"), stranger], REGISTRY, experiment)
        with self.assertRaisesRegex(ValueError, "missing"):
            check_pins([wheel, source], REGISTRY, experiment)


if __name__ == "__main__":
    unittest.main()
