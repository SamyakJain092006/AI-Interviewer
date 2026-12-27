"""M0 baseline: measure the current adapter on every sample candidate.

Runs the official harness as a subprocess, so the adapter is exercised exactly
as the harness exercises it. Writes one folder per run, plus:

  env.json       machine, Python, GPU and preinstalled-package facts
  summary.json   one record per run, ranking and repro results
  summary.md     the same as readable tables

Usage, from the repository root:

  python3 -m tests.m0_baseline.run_baseline --kit vendor/starter-kit --out runs/m0-baseline

The output folder must not exist yet. Nothing here reads verifier labels.
"""

import argparse
import importlib.metadata
import json
import os
import platform
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
SCRIPTS = HERE / "scripts"
ADAPTER = f"{REPO_ROOT / 'ai_interviewer' / 'interviewer.py'}:Interviewer"
RUN_TIMEOUT = 1800

# (label, mode, script, use the shared ranking job description)
CONFIGS = (
    ("copilot-follow", "copilot", "follow_suggestions.json", False),
    ("copilot-own", "copilot", "own_questions.json", False),
    ("ai-only", "ai_only", "follow_suggestions.json", False),
    ("rank-set", "ai_only", "follow_suggestions.json", True),
)
REPRO = (("candidate_01", "ai_only", "follow_suggestions.json"),
         ("candidate_02", "copilot", "own_questions.json"))
PACKAGES = ("torch", "transformers", "accelerate", "bitsandbytes", "llama_cpp_python",
            "vllm", "sentence-transformers", "outlines", "numpy", "huggingface-hub")


def harness(kit, args, log):
    """Run the harness in a child process and return (exit code, peak RSS in MiB, seconds)."""
    began = time.perf_counter()
    with open(log, "w") as handle:
        child = subprocess.Popen([sys.executable, "-m", "harness", *args], cwd=kit,
                                 stdout=handle, stderr=subprocess.STDOUT)
        deadline = began + RUN_TIMEOUT
        while True:
            pid, status, usage = os.wait4(child.pid, os.WNOHANG)
            if pid:
                break
            if time.perf_counter() > deadline:
                child.kill()
                pid, status, usage = os.wait4(child.pid, 0)
                break
            time.sleep(0.05)
    code = os.waitstatus_to_exitcode(status)
    # Linux reports ru_maxrss in KiB.
    return code, round(usage.ru_maxrss / 1024, 1), round(time.perf_counter() - began, 3)


def load(path):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return None


def summarize(folder):
    transcript = load(folder / "transcript.json") or {}
    calls = transcript.get("calls") or []
    asked = [c for c in calls if c.get("method") == "asked"]
    suggestions = [c for c in calls if c.get("method") == "suggest"]
    records = [c for c in calls if c.get("method") == "record"]
    first = suggestions[0].get("result") if suggestions else None
    first_question = (first or {}).get("question") if isinstance(first, dict) else None
    brief = load(folder / "brief.json") or {}
    claims = {}
    statements = 0
    for project in brief.get("projects") or []:
        statements += len(project.get("statements") or [])
        for claim in project.get("claims") or []:
            claims[claim.get("status")] = claims.get(claim.get("status"), 0) + 1
    report = load(folder / "report.json") or {}
    skills = report.get("skills") or {}
    job_fit = report.get("job_fit") or []
    feedback = [(c.get("result") or {}).get("assessment") for c in records]
    latency = load(folder / "latency.json") or {}
    others = [v.get("max_seconds", 0) for k, v in (latency.get("methods") or {}).items() if k != "start"]
    validation = load(folder / "validation.json") or {}
    return {
        "failure": transcript.get("failure"),
        "run_warnings": len(transcript.get("run_warnings") or []),
        "questions_asked": len(asked),
        "first_suggestion_is_null": bool(suggestions) and first_question is None,
        "records": len(records),
        "distinct_feedback": len(set(filter(None, feedback))),
        "brief_projects": len(brief.get("projects") or []),
        "brief_statements": statements,
        "claims": claims,
        "plan_items": len(brief.get("plan") or []),
        "verdict": report.get("verdict"),
        "project_verdicts": [p.get("verdict") for p in report.get("projects") or []],
        "skill_levels_set": sum(1 for v in skills.values() if (v or {}).get("level") is not None),
        "job_fit_levels_set": sum(1 for item in job_fit if item.get("level") is not None),
        "job_fit_items": len(job_fit),
        "heuristics": len(report.get("heuristics") or []),
        "start_seconds": latency.get("start_seconds"),
        "max_other_seconds": max(others) if others else None,
        "time_violations": len(latency.get("violations") or []),
        "valid": validation.get("valid"),
        "problems": len(validation.get("problems") or []),
        "warnings": len(validation.get("warnings") or []),
    }


def package_versions():
    found = {}
    for name in PACKAGES:
        try:
            found[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            found[name] = None
    return found


def command(args):
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=30).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None


def environment(out):
    meminfo = {}
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            key, value = line.split(":", 1)
            meminfo[key] = value.strip()
    except OSError:
        pass
    try:
        socket.create_connection(("pypi.org", 443), timeout=3).close()
        network = True
    except OSError:
        network = False
    usage = shutil.disk_usage(out)
    return {
        "python": sys.version,
        "platform": platform.platform(),
        "cpu_count": os.cpu_count(),
        "mem_total": meminfo.get("MemTotal"),
        "mem_available": meminfo.get("MemAvailable"),
        "disk_free_gib": round(usage.free / 2**30, 1),
        "git": command(["git", "--version"]),
        "nvidia_smi": command(["nvidia-smi", "--query-gpu=index,name,memory.total,driver_version",
                               "--format=csv"]),
        "cuda_banner": command(["nvidia-smi"]),
        "nvcc": command(["nvcc", "--version"]),
        "packages": package_versions(),
        "network_reachable": network,
        "kaggle": bool(os.environ.get("KAGGLE_KERNEL_RUN_TYPE")),
    }


def table(rows, columns):
    lines = ["| " + " | ".join(columns) + " |", "|" + "---|" * len(columns)]
    for row in rows:
        lines.append("| " + " | ".join(str(row.get(c, "")) for c in columns) + " |")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--kit", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    options = parser.parse_args()
    kit = options.kit.resolve()
    out = options.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    (out / "runs").mkdir()
    env = environment(out)
    (out / "env.json").write_text(json.dumps(env, indent=2))
    print(f"Python {sys.version.split()[0]} | GPU: {env['nvidia_smi'] or 'none'}", flush=True)

    candidates = sorted(p.name for p in (kit / "candidates").iterdir() if (p / "candidate.json").is_file())
    rows = []
    for candidate in candidates:
        for label, mode, script, shared_jd in CONFIGS:
            folder = out / "runs" / f"{candidate}-{label}"
            args = ["run", "--class", ADAPTER, "--candidate", str(kit / "candidates" / candidate),
                    "--mode", mode, "--script", str(SCRIPTS / script), "--out", str(folder)]
            if shared_jd:
                args += ["--job-description", str(kit / "ranking" / "job_description.md")]
            code, rss, seconds = harness(kit, args, out / "runs" / f"{candidate}-{label}.log")
            row = {"candidate": candidate, "config": label, "mode": mode, "exit": code,
                   "peak_rss_mib": rss, "wall_seconds": seconds, **summarize(folder)}
            rows.append(row)
            print(f"{candidate} {label}: exit {code}, asked {row['questions_asked']}, "
                  f"verdict {row['verdict']}", flush=True)

    rank_runs = [str(out / "runs" / f"{c}-rank-set") for c in candidates]
    rankings = []
    for attempt in (1, 2):
        folder = out / f"ranking-{attempt}"
        code, rss, seconds = harness(kit, ["rank", "--class", ADAPTER, "--out", str(folder),
                                           "--runs", *rank_runs], out / f"ranking-{attempt}.log")
        reply = load(folder / "ranking.json") or {}
        rankings.append({"attempt": attempt, "exit": code, "peak_rss_mib": rss, "seconds": seconds,
                         "ranking": reply.get("ranking")})
    identical = rankings[0]["ranking"] == rankings[1]["ranking"]

    repros = []
    for candidate, mode, script in REPRO:
        folder = out / f"repro-{candidate}-{mode}"
        code, rss, seconds = harness(kit, ["repro", "--class", ADAPTER, "--candidate",
                                           str(kit / "candidates" / candidate), "--mode", mode,
                                           "--script", str(SCRIPTS / script), "--out", str(folder)],
                                     out / f"repro-{candidate}-{mode}.log")
        result = load(folder / "repro.json") or {}
        repros.append({"candidate": candidate, "mode": mode, "exit": code,
                       "identical": result.get("identical", result.get("same"))})

    summary = {"adapter": ADAPTER.replace(str(REPO_ROOT) + os.sep, ""), "runs": rows,
               "rankings": rankings, "rank_identical_across_runs": identical, "repro": repros}
    (out / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False))

    columns = ["candidate", "config", "exit", "questions_asked", "first_suggestion_is_null",
               "distinct_feedback", "claims", "brief_statements", "verdict", "skill_levels_set",
               "job_fit_levels_set", "job_fit_items", "start_seconds", "max_other_seconds",
               "peak_rss_mib", "problems", "warnings"]
    ranking_lines = [f"{i + 1}. {item['candidate']}: {item['reason']}"
                     for i, item in enumerate(rankings[0]["ranking"] or [])]
    text = "\n\n".join([
        "# M0 baseline",
        f"Python `{sys.version.split()[0]}`. GPU: `{env['nvidia_smi'] or 'none'}`. "
        f"Network reachable: `{env['network_reachable']}`.",
        "## Interviews", table(rows, columns),
        "## Ranking (shared job description)", "\n".join(ranking_lines) or "(no ranking)",
        f"Identical across two rank runs: `{identical}`. Exit codes: "
        f"{[r['exit'] for r in rankings]}.",
        "## Reproducibility", table(repros, ["candidate", "mode", "exit", "identical"]),
    ])
    (out / "summary.md").write_text(text + "\n")
    print(f"\nWrote {out / 'summary.md'}")


if __name__ == "__main__":
    main()
