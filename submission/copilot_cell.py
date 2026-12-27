import atexit
import os
import subprocess
import sys

KIT = str(SRC / "vendor/starter-kit")
if not os.environ.get("STARTER_KIT_DIR"):
    os.environ["STARTER_KIT_DIR"] = KIT
if KIT not in sys.path:
    sys.path.insert(0, KIT)


class MyCopilot:
    """The seven harness methods, answered by the interviewer in its own process.

    The interviewer runs in the pinned environment built above, which is separate from the
    notebook kernel. The harness talks to this object; this object passes each call on as one
    JSON line, the same standard input/output protocol the harness itself defines.
    """

    def __init__(self):
        environment = dict(os.environ)
        environment["PYTHONPATH"] = str(SRC)
        environment["PYTHONUNBUFFERED"] = "1"
        environment["AI_INTERVIEWER_MODEL"] = "glm4-9b-0414"
        # Without a usable model the interviewer still runs, on its rules alone.
        environment["AI_INTERVIEWER_ARTIFACTS"] = str(ROOT / "unavailable" if setup_error else ARTIFACTS)
        self._process = subprocess.Popen(
            [str(PYTHON), "-m", "ai_interviewer.interviewer"], cwd=str(SRC), env=environment,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8")
        atexit.register(self.close)

    def _call(self, method, **params):
        try:
            self._process.stdin.write(json.dumps({"method": method, "params": params}) + "\n")
            self._process.stdin.flush()
            line = self._process.stdout.readline()
        except (BrokenPipeError, ValueError) as error:
            raise RuntimeError(f"the interviewer process has stopped before {method}") from error
        if not line:
            raise RuntimeError(f"the interviewer process stopped during {method}")
        reply = json.loads(line)
        if "error" in reply:
            raise RuntimeError(reply["error"]["message"])
        return reply["result"]

    def close(self):
        """Stop the interviewer and free the GPU."""
        if self._process.poll() is None:
            try:
                self._process.stdin.close()
                self._process.wait(timeout=5)
            except (OSError, subprocess.TimeoutExpired):
                self._process.kill()
                self._process.wait()
        self._process.stdout.close()

    def start(self, resume, repos, job_description, build_results, mode):
        return self._call("start", resume=resume, repos=repos, job_description=job_description,
                          build_results=build_results, mode=mode)

    def suggest(self):
        return self._call("suggest")

    def asked(self, question):
        return self._call("asked", question=question)

    def record(self, candidate_answer):
        return self._call("record", candidate_answer=candidate_answer)

    def notes(self):
        return self._call("notes")

    def report(self):
        report = self._call("report")
        self.close()
        return report

    def rank(self, job_description, reports):
        ranking = self._call("rank", job_description=job_description, reports=reports)
        self.close()
        return ranking


# "Save Version" on Kaggle runs without a keyboard. Only then, and only when nothing was supplied
# from outside, use the kit's demo script so that the saved version shows a complete interview.
if (os.environ.get("KAGGLE_KERNEL_RUN_TYPE") == "Batch"
        and not os.environ.get("HARNESS_SCRIPT") and not os.environ.get("HARNESS_RANK_RUNS")):
    os.environ["HARNESS_SCRIPT"] = os.path.join(KIT, "examples", "scripts", "demo_script.json")
print("Candidate:", os.environ.get("HARNESS_CANDIDATE") or "the kit's first sample candidate")
print("Interview script:", os.environ.get("HARNESS_SCRIPT") or "none, you type the questions and answers")
print("Mode:", os.environ.get("HARNESS_MODE") or "copilot")
