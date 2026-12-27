"""Offline wheel setup and source fallback, embedded in the measurement notebook."""

import os
from pathlib import Path
import subprocess
import sys
from time import monotonic

from .package_support import sha256_file


_PIP = """import runpy,sys
from ai_interviewer.llm.offline import install_offline_guard
install_offline_guard()
sys.argv = ['pip', *sys.argv[1:]]
runpy.run_module('pip', run_name='__main__')
"""
_GPU = """from ai_interviewer.llm.backend import visible_t4
from ai_interviewer.llm.offline import install_offline_guard
install_offline_guard()
print(visible_t4())
"""
_IMPORT = """from ai_interviewer.llm.offline import install_offline_guard
install_offline_guard()
import llama_cpp
from importlib.metadata import version
assert llama_cpp.llama_supports_gpu_offload(), 'llama.cpp has no GPU backend'
print('Installed llama-cpp-python', version('llama-cpp-python'))
"""


def _invoke(args, src, log, *, env=None, timeout=1800):
    with log.open("a", encoding="utf-8") as output:
        output.write("\n$ " + " ".join(map(str, args)) + "\n")
        output.flush()
        completed = subprocess.run(args, cwd=src, env=env, stdout=output,
                                   stderr=subprocess.STDOUT, timeout=timeout)
    if completed.returncode:
        raise RuntimeError(f"command exited {completed.returncode}. See {log.name}.")


def check_pins(records, registry, experiment):
    runtime = registry["runtime"]
    by_name = {row["name"]: row for row in records}
    wheel_path = f"wheelhouse/{runtime['wheel']}"
    wheel = by_name[wheel_path]
    if (wheel["size"], wheel["sha256"], wheel["revision"]) != (
        runtime["wheel_bytes"], runtime["wheel_sha256"], runtime["wheel_release"]
    ):
        raise ValueError("wheel manifest disagrees with the model registry")
    source = [row for row in records if row["name"].startswith("source/")]
    if (len(source) != 1 or source[0]["sha256"] != runtime["source_sha256"]
            or source[0]["revision"] != runtime["version"]):
        raise ValueError("source distribution disagrees with the model registry")
    present = sorted({name.split("/")[1] for name in by_name if name.startswith("models/")})
    unknown = [model_id for model_id in present if model_id not in registry["models"]]
    if not present or unknown:
        raise ValueError(f"attached model artifacts are missing or unregistered: {unknown or 'none'}")
    for model_id in present:
        pin = registry["models"][model_id]
        gguf = by_name[f"models/{model_id}/{pin['gguf']}"]
        if (gguf["size"], gguf["sha256"], gguf["revision"]) != (
            pin["gguf_bytes"], pin["gguf_sha256"], pin["gguf_revision"]
        ):
            raise ValueError(f"{model_id} GGUF manifest disagrees with the registry")
        prefix = f"models/{model_id}/tokenizer/"
        selected = {name[len(prefix):]: row["revision"] for name, row in by_name.items()
                    if name.startswith(prefix)}
        if selected != dict.fromkeys(pin["tokenizer_files"], pin["tokenizer_revision"]):
            raise ValueError(f"{model_id} tokenizer artifacts disagree with the registry")
    for key, pin in experiment["retrieval"].items():
        prefix = f"retrieval/{key}/"
        selected = {name[len(prefix):]: row["revision"] for name, row in by_name.items()
                    if name.startswith(prefix)}
        if not set(pin["required"]).issubset(selected) or set(selected.values()) != {pin["revision"]}:
            raise ValueError(f"retrieval artifact manifest disagrees with the {key} pin")
    return by_name, source[0]


def lock_lines(records, folder, pins):
    wheels = [row for row in records if row["name"].startswith(folder + "/") and "project" in row]
    actual = {row["project"]: row["revision"] for row in wheels}
    if actual != pins or len(wheels) != len(pins):
        raise ValueError(f"{folder} dependencies disagree with the exact version pins")
    return [f"{row['project']}=={row['revision']} --hash=sha256:{row['sha256']}"
            for row in sorted(wheels, key=lambda row: row["project"].casefold())]


def install_runtime(src, artifacts, work, out, registry, experiment, records, status):
    runtime = registry["runtime"]
    by_name, source = check_pins(records, registry, experiment)
    wheel = by_name[f"wheelhouse/{runtime['wheel']}"]
    dependencies = lock_lines(records, "wheelhouse", experiment["wheelhouse"]["runtime"])
    build = lock_lines(records, "build-wheels", experiment["wheelhouse"]["build"])
    log = out / "install.log"
    environment = dict(os.environ, PIP_NO_INDEX="1", PIP_DISABLE_PIP_VERSION_CHECK="1",
                       PIP_NO_CACHE_DIR="1", PIP_CONFIG_FILE=os.devnull)
    venv = work / "venv"
    python = venv / "bin/python"
    if sys.version_info[:2] != (3, 13):
        raise RuntimeError(f"expected Kaggle Python 3.13, got {sys.version}")
    _invoke([sys.executable, "-c", _GPU], src, log, env=environment, timeout=60)
    # Kaggle provides pip in the image. Avoid the venv's ensurepip bootstrap.
    _invoke([sys.executable, "-m", "venv", "--system-site-packages", "--without-pip", str(venv)],
            src, log, env=environment, timeout=120)
    pip = [str(python), "-c", _PIP]

    def install(name, lines, links):
        lock = out / name
        lock.write_text("\n".join(lines) + "\n", encoding="ascii")
        arguments = pip + ["install", "--no-index", "--require-hashes", "--ignore-installed"]
        for path in links:
            arguments.extend(["--find-links", str(path)])
        _invoke([*arguments, "-r", str(lock)], src, log, env=environment, timeout=900)

    def probe():
        _invoke([str(python), "-c", _IMPORT], src, log, env=environment, timeout=90)

    def model_requirement(digest):
        return f"{runtime['distribution']}=={runtime['version']} --hash=sha256:{digest}"

    started = monotonic()
    try:
        install("wheel.lock", [*dependencies, model_requirement(wheel["sha256"])],
                [artifacts / "wheelhouse"])
        probe()
        status.update(wheel_ok=True, install_route="pinned-wheel")
    except (RuntimeError, subprocess.SubprocessError) as error:
        status.update(wheel_ok=False, wheel_error=str(error))
    finally:
        status["wheel_seconds"] = monotonic() - started
    if status["wheel_ok"]:
        return python

    started = monotonic()
    try:
        # Reclaim the prebuilt wheel's installed files before compiling the fallback.
        _invoke([*pip, "uninstall", "-y", runtime["distribution"]], src, log, env=environment, timeout=120)
        install("build.lock", build, [artifacts / "build-wheels"])
        build_dir = work / "built-wheels"
        build_dir.mkdir()
        sdist_name = Path(source["name"]).name.removesuffix(".pinned")
        sdist = work / "sdist" / sdist_name
        sdist.parent.mkdir()
        sdist.write_bytes((artifacts / source["name"]).read_bytes())
        if sha256_file(sdist) != source["sha256"]:
            raise RuntimeError("source distribution changed while staging the fallback build")
        for command in (["nvcc", "--version"], ["cmake", "--version"], ["c++", "--version"]):
            _invoke(command, src, log, env=environment, timeout=30)
        _invoke([*pip, "wheel", "--no-index", "--no-deps", "--no-build-isolation",
                 "--wheel-dir", str(build_dir), str(sdist)],
                src, log, env=dict(environment, CMAKE_ARGS=experiment["source_build_flags"],
                                   CMAKE_BUILD_PARALLEL_LEVEL="4"), timeout=2100)
        wheels = list(build_dir.glob("*.whl"))
        if len(wheels) != 1:
            raise RuntimeError("fallback source build did not produce one wheel")
        built = wheels[0]
        digest = sha256_file(built)
        status["built_wheel"] = {"name": built.name, "size": built.stat().st_size, "sha256": digest,
                                 "source_sha256": source["sha256"], "flags": experiment["source_build_flags"]}
        # Use the exact built wheel path so pip cannot select the pinned wheel.
        install("source-build.lock", [*dependencies, f"{built.as_uri()} --hash=sha256:{digest}"],
                [artifacts / "wheelhouse"])
        probe()
        status.update(fallback_ok=True, install_route="source-sm75")
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        status.update(fallback_ok=False, fallback_error=str(error))
        raise
    finally:
        status["fallback_seconds"] = monotonic() - started
    return python
