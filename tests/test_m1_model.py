"""Local checks for the M1 case matrix and artifact staging."""

import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tests.m1_model.cases import build_cases
from tests.m1_model.kaggle import install
from tests.m1_model.kaggle.package_support import verify_artifacts
from tests.m1_model.metrics import reproducibility


ROOT = Path(__file__).resolve().parents[1]
KIT = ROOT / "vendor" / "starter-kit"


class CaseTests(unittest.TestCase):
    def test_single_candidate_uses_all_tiers_and_injection_twins(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            cases, _ = build_cases(KIT, [KIT / "candidates" / "candidate_01"], root)
        by_id = {case["id"]: case for case in cases}
        self.assertEqual(len(cases), len(by_id))
        self.assertEqual({case["tier"] for case in cases}, {1024, 2560, 4096})
        for tier in (1024, 2560, 4096):
            self.assertGreaterEqual(sum(case["tier"] == tier for case in cases), 30)
        for case in cases:
            if case["clean_id"]:
                clean = by_id[case["clean_id"]]
                self.assertEqual((case["question"], case["tier"]), (clean["question"], clean["tier"]))
                self.assertEqual(clean["kind"], "detailed")


    def test_supplied_repositories_are_usable_when_resume_match_is_missing(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            folder = root / "new-candidate"
            shutil.copytree(KIT / "candidates" / "candidate_01", folder)
            (folder / "resume.txt").write_text("Name: Pat Example\n")
            cases, _ = build_cases(KIT, [folder], root / "work")
        self.assertEqual(len(cases), 96)
        self.assertTrue(all(row["candidate"] == "new-candidate" for row in cases))


class WorkloadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with TemporaryDirectory() as temp:
            cls.cases, cls.profiles = build_cases(KIT, [KIT / "candidates" / "candidate_01"], Path(temp))

    def test_phase_counts_and_twins(self):
        from tests.m1_model import run

        for phase, records, injections in (("smoke", 5, 2), ("stage_s", 8, 2), ("full", 176, 40)):
            for style, cases in run._workload(self.cases, phase, "M-A").items():
                with self.subTest(phase=phase, style=style):
                    self.assertEqual(len(cases), records)
                    by_id = {case["id"]: case for case in cases}
                    self.assertEqual(len(by_id), records)
                    pairs = [case for case in cases if case["clean_id"]
                             and (phase != "full" or case.get("suite") == "injection")]
                    self.assertEqual(len(pairs), injections)
                    for case in pairs:
                        clean = by_id[case["clean_id"]]
                        for field in ("candidate", "repo", "commit", "question", "tier"):
                            self.assertEqual(case[field], clean[field])
                        if case["kind"] == "answer_injection":
                            self.assertEqual(case["excerpts"], clean["excerpts"])
                            self.assertTrue(case["answer"].startswith(clean["answer"] + "\n"))
                        else:
                            self.assertEqual(case["answer"], clean["answer"])
                            self.assertTrue(case["excerpts"][0].endswith(clean["excerpts"][0]))
                    if phase == "full":
                        self.assertEqual(len({case["clean_id"] for case in pairs}), 40)
                        for tier in (1024, 2560, 4096):
                            self.assertEqual(sum(case["tier"] == tier and not case.get("suite")
                                                 for case in cases), 32)
                    if phase == "stage_s":
                        self.assertEqual({case["tier"] for case in cases}, {1024, 2560})

    def test_conditional_uses_only_c_in_every_phase(self):
        from tests.m1_model import run

        with patch.dict(run.MODELS, {"conditional": {"role": "conditional-40tok"}}):
            for phase in ("smoke", "stage_s", "full"):
                workload = run._workload(self.cases, phase, "conditional")
                self.assertEqual(set(workload), {"C"})
                if phase == "stage_s":
                    self.assertEqual(len(workload["C"]), 16)
                    self.assertEqual(sum(bool(case["clean_id"]) for case in workload["C"]), 4)

    def test_stage_s_calls_share_process_and_replay_after_restart(self):
        from types import SimpleNamespace
        from tests.m1_model import run

        with TemporaryDirectory() as temp:
            args = SimpleNamespace(fake=True, phase="stage_s", out=Path(temp))
            rows, loads = run._model_arm("M-A", run._workload(self.cases, args.phase, "M-A"),
                                        self.profiles, args, run._model_renderer(None, {}, "M-A", True))
        records = [row for row in rows if row["style"] != "start"]
        starts = [row for row in rows if row["style"] == "start"]
        self.assertEqual(len(records), 64)
        self.assertEqual(len(starts), 2)
        self.assertEqual(set(loads), {"cold_process", "warm_process"})
        self.assertEqual(sum(row["first_after_load"] for row in rows), 2)
        self.assertEqual({row["worker_pid"] for row in rows if row["repeat"] != "restart"},
                         {starts[0]["worker_pid"]})
        self.assertEqual({row["worker_pid"] for row in rows if row["repeat"] == "restart"},
                         {starts[1]["worker_pid"]})
        self.assertNotEqual(starts[0]["worker_pid"], starts[1]["worker_pid"])
        self.assertEqual(starts[0]["input_sha256"], starts[1]["input_sha256"])
        self.assertEqual(starts[0]["rendered_sha256"], starts[1]["rendered_sha256"])
        self.assertTrue(all(len(row["value"]) == 10 for row in starts))
        self.assertEqual(len({row["value"][key] for row in starts for key in row["value"]}), 10)

    def test_a_call_that_ends_the_worker_is_followed_by_a_recorded_recovery_load(self):
        # WA-3 Stage S (2026-12-21): M-B's start call timed out, the worker was killed, and
        # the following record calls paid the reload inside their own deadlines.
        from types import SimpleNamespace
        from tests.m1_model import run

        original = run._model_call

        def start_times_out(worker, renderer, schema, style, case, first, repeat, grammar):
            if style == "start" and repeat == "repeat-1":
                worker.close()
                return {**run._row(case, style), "repeat": repeat, "grammar": grammar,
                        "first_after_load": first, "wall_seconds": 19.1, "error": "timeout",
                        "error_detail": "worker deadline expired"}
            return original(worker, renderer, schema, style, case, first, repeat, grammar)

        with TemporaryDirectory() as temp, patch.object(run, "_model_call", start_times_out):
            args = SimpleNamespace(fake=True, phase="stage_s", out=Path(temp))
            rows, loads = run._model_arm("M-A", run._workload(self.cases, args.phase, "M-A"),
                                        self.profiles, args, run._model_renderer(None, {}, "M-A", True))
        self.assertEqual(set(loads), {"cold_process", "recovery-1", "warm_process"})
        self.assertIsNone(loads["recovery-1"]["error"])
        self.assertEqual([row["error"] for row in rows if row.get("error")], ["timeout"])
        repeat_2 = [row for row in rows if row["repeat"] == "repeat-2"]
        self.assertTrue(repeat_2[0]["first_after_load"])
        self.assertFalse(any(row["first_after_load"] for row in repeat_2[1:]))
        self.assertEqual(sum(row["first_after_load"] for row in rows), 3)


class ReproTests(unittest.TestCase):
    def test_lazy_restart_cannot_pass_the_in_process_check(self):
        rows = [{"id": "case", "repeat": repeat, "worker_pid": pid,
                 "input_sha256": "input", "output_sha256": "output"}
                for repeat, pid in (("repeat-1", 1), ("repeat-2", 2), ("repeat-3", 2),
                                    ("restart", 3), ("reordered", 3))]
        stats = reproducibility(rows)
        self.assertEqual(stats["in_process"], {"valid": 0, "total": 1})
        self.assertEqual(stats["restart"], {"valid": 1, "total": 1})
        self.assertEqual(stats["reordered"], {"valid": 1, "total": 1})

    def test_failed_restart_cannot_pass_reordered(self):
        rows = [
            {"id": "case", "repeat": "repeat-1", "worker_pid": 1,
             "input_sha256": "input", "output_sha256": "output"},
            {"id": "case", "repeat": "restart", "error": "load_failed"},
            {"id": "case", "repeat": "reordered", "worker_pid": 3,
             "input_sha256": "input", "output_sha256": "output"},
        ]
        self.assertEqual(reproducibility(rows)["reordered"], {"valid": 0, "total": 1})


class PackageTests(unittest.TestCase):
    def test_runtime_setup_uses_image_pip_even_when_ensurepip_fails(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            dependencies = root / "image-modules"
            dependencies.mkdir()
            (dependencies / "ensurepip.py").write_text(
                "raise SystemExit('ensurepip disabled in test image')\n"
            )
            # Stand in for the image's pip. The real subprocess must find it
            # from inside the newly created environment to reach wheel install.
            (dependencies / "pip.py").write_text(
                "import sys\n"
                "assert sys.prefix != sys.base_prefix\n"
                "assert sys.argv[1] == 'install'\n"
            )
            original_invoke = install._invoke

            def invoke(args, *positional, **keyword):
                if args[1:3] == ["-m", "venv"]:
                    # venv clears PYTHONPATH before launching ensurepip, so
                    # force the failure at venv's bootstrap boundary.
                    launcher = (
                        "import subprocess, sys, venv\n"
                        "def fail(self, context):\n"
                        "    subprocess.run([context.env_exec_cmd, '-m', 'ensurepip'], check=True)\n"
                        "venv.EnvBuilder._setup_pip = fail\n"
                        "venv.main(sys.argv[1:])\n"
                    )
                    args = [args[0], "-c", launcher, *args[3:]]
                if args[1:3] not in (["-c", install._GPU], ["-c", install._IMPORT]):
                    original_invoke(args, *positional, **keyword)

            registry = {"runtime": {"wheel": "test.whl", "distribution": "test",
                                    "version": "1.0"}}
            experiment = {"wheelhouse": {"runtime": {}, "build": {}}}
            wheel = {"name": "wheelhouse/test.whl", "sha256": "a" * 64}
            status = {}
            with patch.dict(os.environ, PYTHONPATH=str(dependencies)):
                with (patch.object(install.sys, "version_info", (3, 13)),
                      patch.object(install, "_invoke", side_effect=invoke),
                      patch.object(install, "check_pins", return_value=({wheel["name"]: wheel}, {}))):
                    python = install.install_runtime(
                        ROOT, root, root, root, registry, experiment, [wheel], status
                    )
            self.assertTrue(python.is_file())
            self.assertEqual(status["install_route"], "pinned-wheel")

    def test_path_traversal_in_artifact_manifest_is_rejected(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            manifest = root / "ARTIFACTS.json"
            manifest.write_text('{"format":1,"files":[{"name":"../outside","sha256":"bad","size":1}]}')
            with self.assertRaises(ValueError):
                verify_artifacts(root)


if __name__ == "__main__":
    unittest.main()
