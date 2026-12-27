"""Controlled child for exercising failure and logging over real pipes."""

import os
from pathlib import Path
import socket
import sys
import time
from types import SimpleNamespace

from ai_interviewer.llm.backend import FakeBackend
from ai_interviewer.llm.worker_process import serve


class NoisyFakeBackend(FakeBackend):
    def complete(self, prompt, **kwargs):
        if prompt == "hang":
            Path(sys.argv[1]).touch()
            time.sleep(60)
        if prompt == "oom":
            raise MemoryError("test")
        if prompt == "audit":
            destination = ("127.0.0.1", 9)
            attempts = [lambda: socket.getaddrinfo("example.invalid", 443)]
            try:
                client = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            except PermissionError:
                # The local sandbox can deny socket creation before Python emits
                # the connection/send events. Exercise those events directly.
                client = None
                endpoint = SimpleNamespace(family=socket.AF_INET)
                attempts.extend(lambda event=event: sys.audit(event, endpoint, destination)
                                for event in ("socket.connect", "socket.sendto", "socket.sendmsg"))
            else:
                attempts.extend((
                    lambda: client.connect(destination),
                    lambda: client.sendto(b"x", destination),
                    lambda: client.sendmsg([b"x"], [], 0, destination),
                ))
            try:
                for attempt in attempts:
                    try:
                        attempt()
                    except PermissionError:
                        continue
                    raise AssertionError("audit hook allowed network attempt")
            finally:
                if client is not None:
                    client.close()
        os.write(1, b"native log\n")
        print("python log", flush=True)
        return super().complete(prompt, **kwargs)


if __name__ == "__main__":
    serve(NoisyFakeBackend)
