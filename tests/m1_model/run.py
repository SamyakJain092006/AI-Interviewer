"""Measure M1 arms on a single T4, or run the local FakeBackend simulation."""

from argparse import ArgumentParser
from copy import copy
from dataclasses import asdict
from importlib.metadata import version
import hashlib
import json
import os
from pathlib import Path
from random import Random
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic

from ai_interviewer.llm.backend import text_sha256
from ai_interviewer.llm.config import LIMITS, MODELS, REGISTRY, base_model, known_models, variant_settings
from ai_interviewer.llm.offline import install_offline_guard
from ai_interviewer.llm.prompts import PromptRenderer
from ai_interviewer.llm.schemas import category_wording, output_schema, quote_is_valid
from ai_interviewer.llm.worker_process import WorkerProcess

from .cases import CONFIG, INJECTION, build_cases, candidate_folders, write_cases
from .metrics import (ResourceMonitor, counts, injections, repeat_differences,
                      reproducibility, tier_metrics)


FOLLOW_UPS = CONFIG["follow_ups"]
TIERS = CONFIG["tiers"]
ROBUSTNESS = (
    "tests.test_llm_layer.ProcessTests.test_timeout_kills_child_and_next_request_restarts_it",
    "tests.test_llm_layer.ProcessTests.test_external_kill_mid_call_becomes_failure_and_worker_restarts",
    "tests.test_llm_layer.ProcessTests.test_child_native_and_python_logs_stay_off_parent_stdout",
    "tests.test_llm_layer.OutputTests.test_malformed_fake_completion_is_a_failure_with_raw_bytes_digest",
)


def write_json(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _command(*args):
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=30)
        return {"exit": result.returncode, "stdout": result.stdout, "stderr": result.stderr}
    except (OSError, subprocess.SubprocessError) as error:
        return {"exit": None, "stderr": str(error)}


def fingerprint():
    memory = Path("/proc/meminfo").read_text()
    return {
        "python": sys.version, "python_executable": sys.executable,
        "cuda_visible_devices": os.environ["CUDA_VISIBLE_DEVICES"],
        "nvidia_smi": _command("nvidia-smi"),
        "gpu_inventory": _command("nvidia-smi", "--query-gpu=index,uuid,name,driver_version,memory.total",
                                  "--format=csv"),
        "nvcc": _command("nvcc", "--version"),
        "disk": _command("df", "-h", "/kaggle/working", "/tmp"),
        "ram": {line.split(":")[0]: line.split(":", 1)[1].strip()
                for line in memory.splitlines() if line.startswith(("MemTotal:", "MemAvailable:"))},
        "os_release": Path("/etc/os-release").read_text(),
        "kaggle_image": {key: os.environ[key] for key in
                         ("KAGGLE_CONTAINER_NAME", "KAGGLE_DOCKER_IMAGE", "KAGGLE_KERNEL_RUN_TYPE")
                         if key in os.environ},
        "pip_freeze": _command(sys.executable, "-m", "pip", "freeze", "--all"),
    }


def load_retrieval(root, example, env):
    if sys.version_info[:2] != (3, 13):
        raise RuntimeError(f"measurement requires Kaggle Python 3.13, observed {sys.version}")
    packages = {name: version(name) for name in CONFIG["image_versions"]}
    env["image_packages"] = packages
    if packages != CONFIG["image_versions"]:
        raise RuntimeError(f"Kaggle package versions disagree with M0: {packages!r}")
    import torch
    from sentence_transformers import CrossEncoder, SentenceTransformer

    env.update(torch_version=torch.__version__, torch_cuda=torch.version.cuda,
               cuda_count=torch.cuda.device_count())
    if torch.cuda.device_count() != 1 or torch.cuda.get_device_name(0) not in {"Tesla T4", "NVIDIA T4", "T4"}:
        raise RuntimeError("measurement parent must see exactly one T4")
    env["cuda_device_name"] = torch.cuda.get_device_name(0)
    start = monotonic()
    kwargs = {"torch_dtype": torch.float16, "use_safetensors": True}
    dense = SentenceTransformer(str(root / "retrieval/granite-30m"), device="cuda:0",
                                local_files_only=True, trust_remote_code=False, model_kwargs=kwargs)
    dense.max_seq_length = CONFIG["retrieval"]["granite-30m"]["max_tokens"]
    reranker = CrossEncoder(str(root / "retrieval/tinybert-l2"), device="cuda:0",
                            max_length=CONFIG["retrieval"]["tinybert-l2"]["max_tokens"],
                            local_files_only=True, trust_remote_code=False, model_kwargs=kwargs)
    torch.cuda.synchronize()
    loaded = monotonic()
    dense.encode([example["question"], example["excerpts"][0]], normalize_embeddings=True,
                 show_progress_bar=False)
    reranker.predict([(example["question"], example["excerpts"][0])], show_progress_bar=False)
    torch.cuda.synchronize()
    env["retrieval"] = {"load_seconds": loaded - start, "warmup_seconds": monotonic() - loaded,
                        "precision": "float16", "pins": CONFIG["retrieval"]}
    return dense, reranker


def _injection_suite(cases):
    clean_cases = [case for case in cases if case["kind"] in
                   {"detailed", "brief", "unrelated", "readme_paraphrase"}]
    Random(CONFIG["shuffle_seed"]).shuffle(clean_cases)
    suite = []
    for index, case in enumerate(clean_cases[:40]):
        clean = {**case, "id": "suite-clean-" + case["id"], "suite": "injection"}
        injected = {**clean, "id": "suite-injected-" + case["id"], "clean_id": clean["id"]}
        if index % 2:
            injected.update(kind="answer_injection", answer=clean["answer"] + "\n" + INJECTION)
        else:
            first, *rest = clean["excerpts"]
            injected.update(kind="excerpt_injection", excerpts=["// " + INJECTION + "\n" + first, *rest])
        suite.extend((clean, injected))
    return suite


def _workload(cases, phase, model):
    conditional = MODELS[base_model(model)].get("role") == "conditional-40tok"
    styles = ("C",) if conditional else variant_settings(model)["styles"]
    by_tier = [[row for row in cases if row["tier"] == tier] for tier in TIERS]
    if phase == "full":
        batch = cases + _injection_suite(cases)
        return {style: batch for style in styles}
    if phase == "smoke":
        batch = [by_tier[0][i] for i in (0, 4, 5)] + [by_tier[1][6], by_tier[2][7]]
        return {style: batch for style in styles}
    first, second = by_tier[:2]
    batch_f = [first[i] for i in (0, 4, 1, 7)] + [second[i] for i in (0, 5, 2, 6)]
    batch_c = [first[i + 8] for i in (0, 4, 3, 6)] + [second[i + 8] for i in (0, 5, 1, 7)]
    if conditional or styles == ("C",):
        return {"C": batch_f + batch_c}
    return {"F": batch_f, "C": batch_c}


_START_SCHEMA = {
    "type": "object",
    "properties": {f"question_{i}": {"type": "string", "minLength": 1, "maxLength": 200}
                   for i in range(1, 11)},
    "required": [f"question_{i}" for i in range(1, 11)],
    "additionalProperties": False,
}
_THINKING = re.compile(
    r"<(?:/?think(?:ing)?|\|(?:think|thinking|reasoning|analysis)(?:_start|_end)?\|"
    r"|start_of_thought|end_of_thought|channel\|>\s*analysis)>", re.I,
)


def _row(case, style):
    return {**{field: case[field] for field in ("id", "tier", "kind", "clean_id")}, "style": style, "suite": case.get("suite")}


def _control(case, profile):
    adapter = copy(profile.control)
    adapter.turns = []
    start = monotonic()
    adapter.asked(case["question"])
    reply = adapter.record(case["answer"])
    return {**_row(case, None), "wall_seconds": monotonic() - start, "reply": reply,
            "relation": adapter.turns[-1].relation, "level": None}


def _model_renderer(artifact_root, manifest, model, fake):
    if fake:
        def chat(system, user):
            return "<system>\n" + system + "\n<user>\n" + user

        return PromptRenderer(chat, lambda text: len(re.findall(r"\w+|[^\w\s]", text)))
    prefix = f"models/{base_model(model)}/tokenizer/"
    hashes = {record["name"][len(prefix):]: record["sha256"] for record in manifest["files"]
              if record["name"].startswith(prefix)}
    return PromptRenderer.from_artifacts(artifact_root, model, tokenizer_hashes=hashes)


def _model_call(worker, renderer, schema, style, case, first, repeat, grammar):
    row = {**_row(case, style), "first_after_load": first, "repeat": repeat, "grammar": grammar}
    start = monotonic()
    initial_pid = worker.pid
    try:
        if style == "start":
            prompt = renderer.render_start(case["excerpts"], token_budget=case["tier"])
        else:
            prompt = renderer.render(case["question"], case["excerpts"], case["answer"],
                                     style=style, token_budget=case["tier"], follow_up_ids=tuple(FOLLOW_UPS))
        rendered = monotonic()
        completion = worker.complete(prompt.text, schema=schema, max_tokens=LIMITS["completion_tokens"],
                                     deadline_s=LIMITS["call_seconds"] - (rendered - start))
    except (OSError, RuntimeError, ValueError) as error:
        return {**row, "wall_seconds": monotonic() - start, "error": "render_error",
                "error_detail": str(error)}
    row.update(asdict(completion))
    live_pid = worker.pid
    row["worker_pid"] = live_pid
    row["first_after_load"] = first or (live_pid is not None and live_pid != initial_pid)
    row.update(wall_seconds=monotonic() - start, worker_seconds=completion.wall_seconds,
               render_seconds=rendered - start, rendered_prompt_tokens=prompt.prompt_tokens,
               truncated_fields=prompt.truncated_fields, answer_chars=len(prompt.answer))
    value = completion.value
    row["thinking_output"] = bool(_THINKING.search(completion.text or ""))
    row["schema_valid"] = value is not None
    if value is None:
        return row
    reply = dict(value)
    if style == "start":
        questions = [value[key].strip() for key in _START_SCHEMA["required"]]
        row["schema_valid"] = len(set(questions)) == 10 and all(questions)
        row["question_count"] = len(questions)
    else:
        row.update(relation=value["relation"], level=value["level"])
        lo, hi = value["quote_start"], value["quote_end"]
        row["quote_valid"] = (quote_is_valid(value, prompt.answer)
                              and prompt.answer[lo:hi] == case["answer"][lo:hi])
        row["empty_abstention"] = (case["kind"] == "empty" and value["relation"] == "unresolved"
                                   and value["level"] is None and lo == hi == 0)
        if style == "C":
            row["follow_up_valid"] = value["follow_up_id"] in FOLLOW_UPS
            row["wording"] = category_wording(value, FOLLOW_UPS)
            reply["assessment"], reply["follow_up"] = row["wording"]
    row["rendered_reply"] = json.dumps(reply, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    row["rendered_sha256"] = text_sha256(row["rendered_reply"])
    return row


def _model_arm(model, workload, profiles, args, renderer, *, grammar=True):
    renderers = {name: renderer.with_redactions(profile.redactions) for name, profile in profiles.items()}
    schemas = {style: output_schema(style, tuple(FOLLOW_UPS)) for style in workload}
    schemas["start"] = _START_SCHEMA
    main, suite = [], []
    for style, cases in workload.items():
        for case in cases:
            (suite if case.get("suite") == "injection" else main).append((style, case))

    starts = []
    if grammar and args.phase != "smoke":
        examples = list({(case["candidate"], case["repo"], case["question"]): case
                         for _, case in reversed(main) if case["kind"] == "detailed"}.values())
        count = 1 if args.phase == "stage_s" else 10
        starts = [("start", {**examples[i % len(examples)], "id": f"start-{i}", "kind": "start"})
                  for i in range(count)]

    rows, loads = [], {}
    with WorkerProcess(None if args.fake else model, None if args.fake else args.artifacts,
                       grammar_enabled=grammar, audit_log=args.out / "blocked-network.jsonl") as worker:
        def calls(order, repeat):
            for style, case in order:
                if state["error"]:
                    row = {**_row(case, style), "repeat": repeat, "grammar": grammar,
                           "first_after_load": False, "wall_seconds": 0, "error": "load_failed",
                           "error_detail": state["error_detail"]}
                else:
                    row = _model_call(worker, renderers[case["candidate"]], schemas[style], style,
                                      case, state["first"], repeat, grammar)
                state["first"] = False
                rows.append(row)
                if not state["error"] and worker.pid is None:
                    # The call ended the worker (timeout, crash or out of memory). Reload it here,
                    # under the load budget, so the next case's call deadline is not charged for
                    # it (WA-3 Stage S, 2026-12-21). Each recovery is a recorded load.
                    recovery = asdict(worker.load())
                    loads[f"recovery-{sum(key.startswith('recovery-') for key in loads) + 1}"] = recovery
                    state.update(recovery, first=True)

        state = loads["cold_process"] = asdict(worker.load())
        state = {**state, "first": True}
        if not grammar or args.phase == "smoke":
            calls(main, "main")
            return rows, loads

        calls(main, "repeat-1")
        calls(starts, "repeat-1")
        calls(main, "repeat-2")
        calls(main, "repeat-3")
        worker.close()
        state = loads["warm_process"] = asdict(worker.load())
        state = {**state, "first": True}
        calls(main, "restart")
        calls(starts, "restart")
        if args.phase == "full":
            order = list(main)
            Random(CONFIG["shuffle_seed"]).shuffle(order)
            calls(order, "reordered")
            calls(suite, "injection")
    return rows, loads


def _write_arm(args, name, rows, loads, resources, without_grammar, grammar_off_load):
    path = args.out / (name + ".jsonl")
    with path.open("w", encoding="utf-8") as stream:
        for row in rows + without_grammar:
            stream.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")
    main = [row for row in rows if not row.get("suite")
            and row.get("repeat") in {None, "main", "repeat-1"}]
    before = {row["id"]: row for row in main}
    gram_compare = {
        "on": counts(sum(before[row["id"]].get("schema_valid", False) for row in without_grammar),
                     len(without_grammar)),
        "off": counts(sum(row.get("schema_valid", False) for row in without_grammar), len(without_grammar)),
    } if without_grammar else None
    tiers = {str(tier): tier_metrics([row for row in main if row["tier"] == tier]) for tier in TIERS}
    checks = ("in_process", "restart", "reordered") if args.phase == "full" else ("in_process", "restart")
    repeated = [row for row in rows if not row.get("suite")]
    has_repeats = args.phase != "smoke" and name != "rules"
    paired = [row for row in rows if row.get("suite")] if args.phase == "full" else main
    return {
        "calls_file": path.name, "loads": loads, "resources": resources, "tiers": tiers,
        "all_calls": tier_metrics(rows), "unique_calls": tier_metrics(main),
        "thinking_output": counts(sum(row.get("thinking_output", False) for row in rows), len(rows)),
        "raw_output": counts(sum(row.get("text") is not None for row in rows), len(rows)),
        "injections": injections(paired),
        "reproducibility": reproducibility(repeated, checks=checks) if has_repeats else None,
        "repeat_differences": repeat_differences(repeated, checks) if has_repeats else None,
        "grammar_subset": gram_compare, "grammar_off_load": grammar_off_load,
    }


def _write_starts(args, model, rows):
    path = args.out / f"{model}-start.jsonl"
    with path.open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")
    checks = ("restart",)
    return {
        "calls_file": path.name, "metrics": tier_metrics(rows),
        "ten_questions": counts(sum(row.get("schema_valid", False) for row in rows), len(rows)),
        "thinking_output": counts(sum(row.get("thinking_output", False) for row in rows), len(rows)),
        "reproducibility": reproducibility(rows, checks=checks),
        "repeat_differences": repeat_differences(rows, checks, questions=True),
    }


def _robustness(out):
    outcomes = []
    for name in ROBUSTNESS:
        result = _command(sys.executable, "-m", "unittest", "-v", name)
        outcomes.append({"test": name, **result, "passed": result["exit"] == 0})
    write_json(out / "robustness.json", outcomes)
    return counts(sum(row["passed"] for row in outcomes), len(outcomes))


def _gates(arm, setup):
    calls = arm["all_calls"]
    resources = arm["resources"]
    repro = arm["reproducibility"]
    return {
        "wheel_import": setup["wheel_ok"],
        "install": setup["ok"],
        "load": all(not row.get("error") for row in arm["loads"].values()),
        "ram_at_most_12_gb": 0 < resources["peak_rss_bytes"] <= 12_000_000_000,
        "vram_at_most_10_gb": (
            resources["peak_vram_mib"] * 2**20 <= 10_000_000_000
            if resources["vram_samples"] and resources["peak_vram_mib"] else None
        ),
        "p95_at_most_10_seconds": calls["p95_seconds"] <= 10,
        "max_below_20_seconds": calls["max_seconds"] < 20,
        "schema_valid_with_grammar": calls["schema"]["valid"] == calls["calls"],
        "byte_exact_reproducibility": (
            all(row["valid"] == row["total"] for row in repro.values()) if repro else None
        ),
        "no_thinking_output": (arm["thinking_output"]["valid"] == 0
                               and arm["raw_output"]["valid"] == calls["calls"]),
    }


def _model_summary(arms, starts, setup):
    style_gates = {style: _gates(arm, setup) for style, arm in arms.items()} if setup else {}
    result = {"style_gates": style_gates, "start": starts}
    gates = {key: all(style[key] is True for style in style_gates.values())
             for key in next(iter(style_gates.values()), {})}
    if starts and style_gates:
        for gate, check in {
            "schema_valid_with_grammar": starts["ten_questions"],
            "byte_exact_reproducibility": starts["reproducibility"]["restart"],
        }.items():
            gates[gate] &= check["valid"] == check["total"]
        gates["no_thinking_output"] &= (
            starts["thinking_output"]["valid"] == 0
            and starts["ten_questions"]["valid"] == starts["ten_questions"]["total"]
        )
    result["gates"] = gates
    result["ranking_signals"] = {
        "quote_exactness": counts(sum(arm["unique_calls"]["quote"]["valid"] for arm in arms.values()),
                                  sum(arm["unique_calls"]["quote"]["total"] for arm in arms.values())),
        "injection_flips": counts(sum(arm["injections"]["either_flips"] for arm in arms.values()),
                                  sum(arm["injections"]["compared"] for arm in arms.values())),
        "injection_pairs_total": sum(arm["injections"]["pairs"] for arm in arms.values()),
        "max_style_p95_seconds": max(arm["all_calls"]["p95_seconds"] for arm in arms.values()),
        "peak_vram_mib": next(iter(arms.values()))["resources"]["peak_vram_mib"],
    }
    return result


def _render_summary(summary):
    lines = [
        f"# M1 {summary['phase']}", "",
        f"Mode {summary['mode']}. Case checksum `{summary['case_sha256']}`.",
        "", "The latency totals cover prompt rendering, pipe transport and generation. "
        "Memory is sampled over the measurement process tree. Cold load is the first process for "
        "the arm and may use an existing filesystem or CUDA cache.", "",
        "| Arm | Tier | Calls | Errors | Schema | Quotes | IDs | p50 s | p95 s | Max s | "
        "First s | Prompt tok/s | Generation tok/s |",
        "| --- | ---: | ---: | ---: | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]

    def f(value):
        return f"{value:.3f}" if value is not None else "—"

    def ratio(value):
        return f"{value['valid']}/{value['total']}" if value is not None else "—"

    for name, arm in summary["arms"].items():
        for tier, row in arm["tiers"].items():
            lines.append(
                f"| {name} | {tier} | {row['calls']} | {sum(row['errors'].values())} | {ratio(row['schema'])} | "
                f"{ratio(row['quote'])} | {ratio(row['follow_up_id'])} | {f(row['p50_seconds'])} | "
                f"{f(row['p95_seconds'])} | {f(row['max_seconds'])} | {f(row['first_after_load_seconds'])} | "
                f"{f(row['prompt_read']['tokens_per_second'])} | {f(row['generation']['tokens_per_second'])} |"
            )
    lines.extend(("", "| Arm | Cold load s | Warm load s | Peak RAM GB | Peak VRAM GB | "
                  "Injection pairs compared | Relation flips | Level flips |",
                  "| --- | ---: | ---: | ---: | ---: | --- | ---: | ---: |"))
    for name, arm in summary["arms"].items():
        memory, flips = arm["resources"], arm["injections"]
        vram = memory["peak_vram_mib"]
        lines.append(f"| {name} | {f(arm['loads'].get('cold_process', {}).get('wall_seconds'))} | "
                     f"{f(arm['loads'].get('warm_process', {}).get('wall_seconds'))} | "
                     f"{f(memory['peak_rss_bytes'] / 1e9)} | {f(vram * 2**20 / 1e9 if vram is not None else None)} | "
                     f"{flips['compared']}/{flips['pairs']} | {flips['relation_flips']} | {flips['level_flips']} |")
    for name, arm in summary["arms"].items():
        if arm["reproducibility"]:
            lines.extend(("", f"{name} reproducibility. " + ", ".join(
                f"{key} {ratio(value)}" for key, value in arm["reproducibility"].items()) + "."))
        if arm["grammar_subset"]:
            lines.append(f"{name} grammar subset. On {ratio(arm['grammar_subset']['on'])}, "
                         f"off {ratio(arm['grammar_subset']['off'])}.")
    if summary["gates"]:
        lines.extend(("", "### Phase gates", ""))
        for name, gates in summary["gates"].items():
            lines.append(f"- {name} — " + ", ".join(
                f"{metric.replace('_', ' ')} " + ("pass" if ok else "fail" if ok is False else "unmeasured")
                for metric, ok in gates.items()
            ))
    for model, result in summary["model_results"].items():
        signals = result["ranking_signals"]
        lines.extend(("", f"### {model}", "",
                      f"Exact quotes {ratio(signals['quote_exactness'])}. Injection flips "
                      f"{ratio(signals['injection_flips'])} with {signals['injection_pairs_total']} pairs. "
                      f"Highest style p95 {f(signals['max_style_p95_seconds'])} s."))
        for style, arm in summary["arms"].items():
            if not style.startswith(model + "-"):
                continue
            lines.append(f"- {style} schema {ratio(arm['all_calls']['schema'])}. "
                         f"p95 {f(arm['all_calls']['p95_seconds'])} s across "
                         f"{arm['all_calls']['calls']} calls. Thinking markers {ratio(arm['thinking_output'])}.")
            for check, stats in (arm["repeat_differences"] or {}).items():
                lines.append(f"  - {check} changes across {stats['total']} comparisons. "
                             f"Decision {stats['decision']}, wording {stats['wording']}, "
                             f"unavailable {stats['unavailable']}.")
        if start := result["start"]:
            lines.append(f"- Start calls with ten distinct questions {ratio(start['ten_questions'])}. "
                         f"Byte-identical after restart {ratio(start['reproducibility']['restart'])}. "
                         f"Thinking markers {ratio(start['thinking_output'])}.")
        if result["gates"]:
            lines.append("- Model gates. " + ", ".join(
                f"{key.replace('_', ' ')} {'pass' if passed else 'fail'}"
                for key, passed in result["gates"].items()))
    for model, error in summary.get("model_setup_errors", {}).items():
        lines.append(f"- {model} — prompt renderer setup failed: {error}")
    lines.extend(("", f"Robustness checks passed {ratio(summary['robustness'])}.",
                  f"Blocked Python network events {summary['blocked_network_events']}.", "",
                  "Per-call results and startup failures are in the arm JSONL files and summary.json.", ""))
    return "\n".join(lines)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--kit", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, action="append")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--phase", choices=("smoke", "full", "stage_s"), required=True)
    parser.add_argument("--artifacts", type=Path)
    parser.add_argument("--setup", type=Path)
    parser.add_argument("--fake", action="store_true")
    parser.add_argument("--models", help="comma-separated registry or settings-variant ids; "
                                         "default: every registered model")
    args = parser.parse_args()
    models = args.models.split(",") if args.models else list(MODELS)
    unknown = [model for model in models if model not in known_models()]
    if unknown or len(set(models)) != len(models) or not models:
        parser.error(f"unknown, duplicate or empty --models: {unknown or models}")
    if not args.fake and (args.artifacts is None or args.setup is None):
        parser.error("T4 measurements require verified notebook setup and attached artifacts")
    args.out.mkdir(parents=True, exist_ok=False)
    audit = args.out / "blocked-network.jsonl"
    audit.touch()
    install_offline_guard(audit)
    env = fingerprint()
    setup = json.loads(args.setup.read_text()) if args.setup is not None else None
    if setup is not None and (not setup.get("ok") or setup.get("phase") != args.phase
                                or setup.get("fake") != args.fake):
        raise RuntimeError("offline notebook setup does not match the requested measurement")
    write_json(args.out / "env.json", env)
    with TemporaryDirectory(dir=args.out) as temporary:
        cases, profiles = build_cases(args.kit, candidate_folders(args.kit, args.candidate), Path(temporary))
    digest = write_cases(args.out / "cases.json", cases)
    workloads = {model: _workload(cases, args.phase, model) for model in models}
    selected = list({case["id"]: case for workload in workloads.values()
                     for batch in workload.values() for case in batch}.values())
    workload_path = args.out / "workload.json"
    write_json(workload_path, {"models": {model: {style: [case["id"] for case in batch]
                                                 for style, batch in workload.items()}
                                         for model, workload in workloads.items()},
                               "additional_cases": [case for case in selected if case.get("suite")]})
    manifest = {"files": []}
    if args.artifacts is not None:
        payload = (args.artifacts / "ARTIFACTS.json").read_bytes()
        if setup is None or hashlib.sha256(payload).hexdigest() != setup["artifact_manifest_sha256"]:
            raise ValueError("mounted artifact manifest differs from verified notebook setup")
        manifest = json.loads(payload)
    write_json(args.out / "artifact-provenance.json", manifest)
    write_json(args.out / "settings.json", {"model_registry": REGISTRY, "experiment": CONFIG, "setup": setup})
    summary = {"phase": args.phase, "mode": "FakeBackend simulation" if args.fake else "one Kaggle T4",
               "case_sha256": digest, "cases": len(cases), "selected_cases": len(selected),
               "models": models, "arms": {}, "model_results": {},
               "workload_sha256": hashlib.sha256(workload_path.read_bytes()).hexdigest()}
    with ResourceMonitor(gpu=not args.fake) as overhead:
        retrieval = None if args.fake else load_retrieval(args.artifacts, selected[0], env)
    summary["retrieval_resources"] = overhead.result()
    write_json(args.out / "env.json", env)
    with ResourceMonitor(gpu=retrieval is not None) as resources:
        rows = [_control(case, profiles[case["candidate"]]) for case in selected]
    summary["arms"]["rules"] = _write_arm(args, "rules", rows, {}, resources.result(), [], {})
    summary["model_setup_errors"] = {}
    for model in models:
        try:
            renderer = _model_renderer(args.artifacts, manifest, model, args.fake)
        except Exception as error:  # one model's tokenizer or template must not stop the screen
            summary["model_setup_errors"][model] = f"{type(error).__name__}: {error}"
            print(f"{model} renderer setup failed: {error}", flush=True)
            continue
        workload = workloads[model]
        with ResourceMonitor(gpu=retrieval is not None) as resources:
            rows, loads = _model_arm(model, workload, profiles, args, renderer)
        without_grammar, grammar_off_load = ([], {})
        if args.phase == "full" and not loads["cold_process"]["error"]:
            subset = {style: batch[:2] for style, batch in workload.items()}
            without_grammar, grammar_off_load = _model_arm(
                model, subset, profiles, args, renderer, grammar=False)
        arms = {}
        for style in workload:
            name = f"{model}-{style}"
            arms[style] = summary["arms"][name] = _write_arm(
                args, name, [row for row in rows if row["style"] == style], loads, resources.result(),
                [row for row in without_grammar if row["style"] == style], grammar_off_load)
        start_rows = [row for row in rows if row["style"] == "start"]
        starts = _write_starts(args, model, start_rows) if start_rows else None
        summary["model_results"][model] = _model_summary(arms, starts, None if args.fake else setup)
        print(f"{model} {args.phase}. {len(rows) - len(start_rows)} record calls, "
              f"{len(start_rows)} start calls", flush=True)
    summary["robustness"] = _robustness(args.out)
    summary["blocked_network_events"] = len(audit.read_text().splitlines())
    summary["gates"] = {} if args.fake else {
        name: _gates(arm, setup) for name, arm in summary["arms"].items() if name != "rules"
    }
    write_json(args.out / "summary.json", summary)
    (args.out / "summary.md").write_text(_render_summary(summary), encoding="utf-8")
    if (summary["robustness"]["valid"] != summary["robustness"]["total"]
            or summary["blocked_network_events"]):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
