import atexit
import os
import subprocess
import sys
import threading
from time import monotonic

KIT = str(SRC / "vendor/starter-kit")
if not os.environ.get("STARTER_KIT_DIR"):
    os.environ["STARTER_KIT_DIR"] = KIT
if KIT not in sys.path:
    sys.path.insert(0, KIT)
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))
from ai_interviewer import display as display_replies


class MyCopilot:
    """The seven harness methods, answered by the interviewer in its own process.

    The interviewer runs in the pinned environment built above, which is separate from the
    notebook kernel. The harness talks to this object; this object passes each call on as one
    JSON line, the same standard input/output protocol the harness itself defines.
    """

    _closing = None

    def __init__(self):
        if MyCopilot._closing is not None:
            MyCopilot._closing.join()   # let an earlier interview give the GPU back first
        started = monotonic()
        environment = dict(os.environ)
        environment["PYTHONPATH"] = str(SRC)
        environment["PYTHONUNBUFFERED"] = "1"
        environment["AI_INTERVIEWER_MODEL"] = "glm4-9b-0414"
        if os.environ.get("HARNESS_RANK_RUNS"):
            # The ranking follows fixed rules on the finished reports. It needs no model and no GPU.
            environment.pop("AI_INTERVIEWER_ARTIFACTS", None)
        else:
            # Without a usable model the interviewer still runs, on its rules alone.
            environment["AI_INTERVIEWER_ARTIFACTS"] = str(ROOT / "unavailable" if setup_error else ARTIFACTS)
        self._process = subprocess.Popen(
            [str(PYTHON), "-m", "ai_interviewer.interviewer"], cwd=str(SRC), env=environment,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8")
        atexit.register(self.close)
        self._call("ready")
        print(f"Interviewer ready after {monotonic() - started:.0f} s", flush=True)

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
                self._process.wait(timeout=10)
            except (OSError, ValueError, subprocess.TimeoutExpired):
                self._process.kill()
                self._process.wait()
        self._process.stdout.close()

    def _close_later(self):
        """Give the reply back at once and shut the model down behind it."""
        MyCopilot._closing = threading.Thread(target=self.close)
        MyCopilot._closing.start()

    @staticmethod
    def _show(make, *arguments):
        """The same reply once more, formatted for reading. The harness gets and prints the reply itself, unchanged."""
        try:
            display_replies.show(make(*arguments))
        except Exception:   # never let the display disturb an interview
            pass

    def start(self, resume, repos, job_description, build_results, mode):
        brief = self._call("start", resume=resume, repos=repos, job_description=job_description,
                           build_results=build_results, mode=mode)
        self._mode, self._turn = mode, 1
        self._folders = {repo["name"]: repo["path"] for repo in repos}
        self._show(display_replies.brief_html, brief)
        return brief

    def suggest(self):
        suggestion = self._call("suggest")
        # In AI-only mode the person at the keyboard plays the candidate and must not see the code, except a change of
        # their own that the question is about.
        self._show(lambda: display_replies.suggestion_html(
            suggestion, self._turn, display_replies.code_behind(suggestion, self._folders) if self._mode == "copilot" else "",
            display_replies.change_behind(suggestion, self._folders)))
        return suggestion

    def asked(self, question):
        return self._call("asked", question=question)

    def record(self, candidate_answer):
        feedback = self._call("record", candidate_answer=candidate_answer)
        self._turn += 1
        self._show(display_replies.feedback_html, feedback)
        return feedback

    def notes(self):
        notes = self._call("notes")
        self._show(display_replies.notes_html, notes)
        return notes

    def report(self):
        report = self._call("report")
        self._close_later()
        self._show(display_replies.report_html, report)
        return report

    def rank(self, job_description, reports):
        ranking = self._call("rank", job_description=job_description, reports=reports)
        self._close_later()
        self._show(display_replies.ranking_html, ranking)
        return ranking


# "Save Version" on Kaggle runs without a keyboard. Only then, and only when nothing was supplied
# from outside, use the kit's demo script so that the saved version shows a complete interview.
if (os.environ.get("KAGGLE_KERNEL_RUN_TYPE") == "Batch"
        and not os.environ.get("HARNESS_SCRIPT") and not os.environ.get("HARNESS_RANK_RUNS")):
    os.environ["HARNESS_SCRIPT"] = os.path.join(KIT, "examples", "scripts", "demo_script.json")
print("Candidate:", os.environ.get("HARNESS_CANDIDATE") or "not set yet; without a setting, the kit's first sample candidate")
print("Interview script:", os.environ.get("HARNESS_SCRIPT") or "none, you type the questions and answers")
print("Mode:", os.environ.get("HARNESS_MODE") or "copilot")
