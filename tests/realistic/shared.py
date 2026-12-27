"""Client for serve_many.py, usable as a harness system object."""

import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent


class Server:
    def __init__(self, python, environment):
        self.process = subprocess.Popen([str(python), str(HERE / "serve_many.py")], env=environment, text=True,
                                        encoding="utf-8", stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    def call(self, method, **params):
        self.process.stdin.write(json.dumps({"method": method, "params": params}) + "\n")
        self.process.stdin.flush()
        line = self.process.stdout.readline()
        if not line:
            raise RuntimeError(f"the shared interviewer stopped during {method}")
        reply = json.loads(line)
        if "error" in reply:
            raise RuntimeError(reply["error"]["message"])
        return reply["result"]

    def close(self):
        self.process.stdin.close()
        self.process.wait(timeout=30)


class Interview:
    """One interview on a shared server. Remembers the question in play for a simulated candidate."""

    def __init__(self, server):
        self.server, self.question, self.turns = server, None, []

    def start(self, **params):
        return self.server.call("start", **params)

    def suggest(self):
        return self.server.call("suggest")

    def asked(self, question):
        self.question = question
        return self.server.call("asked", question=question)

    def record(self, candidate_answer):
        return self.server.call("record", candidate_answer=candidate_answer)

    def notes(self):
        return self.server.call("notes")

    def report(self):
        self.turns = self.server.call("_turns")
        return self.server.call("report")

    def rank(self, **params):
        return self.server.call("rank", **params)
