"""Auditable Python network guard for M1 measurement processes."""

import json
import os
from pathlib import Path
import socket
import sys

from .config import RUNTIME


OFFLINE_ENV = {
    "HF_HUB_OFFLINE": "1",
    "TRANSFORMERS_OFFLINE": "1",
    "HF_HUB_DISABLE_TELEMETRY": "1",
    "CUDA_VISIBLE_DEVICES": RUNTIME["cuda_visible_devices"],
    "CUDA_DEVICE_ORDER": RUNTIME["cuda_device_order"],
}
AUDIT_LOG_ENV = "AI_INTERVIEWER_M1_AUDIT_LOG"
_SOCKET_EVENTS = {"socket.connect", "socket.sendto", "socket.sendmsg"}
_installed = False


def install_offline_guard(log_path: Path | None = None) -> None:
    """Install once in each process, before optional dependencies are imported."""
    global _installed
    os.environ.update(OFFLINE_ENV)
    if log_path is not None:
        os.environ[AUDIT_LOG_ENV] = str(log_path.resolve())
    if _installed:
        return

    def audit(event, args):
        if event != "socket.getaddrinfo" and (
            event not in _SOCKET_EVENTS or args[0].family == socket.AF_UNIX
        ):
            return
        entry = json.dumps({"event": event, "pid": os.getpid()}) + "\n"
        destination = os.environ.get(AUDIT_LOG_ENV)
        if destination:
            with open(destination, "a", encoding="utf-8") as log:
                log.write(entry)
        else:
            sys.stderr.write(entry)
        raise PermissionError(f"M1 offline guard blocked {event}")

    sys.addaudithook(audit)
    _installed = True
