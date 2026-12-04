"""Proc-protocol plumbing: one JSON line in on stdin, JSON lines out on stdout. Logs go to stderr, never to stdout."""
import json
import sys


class ProcError(Exception):
    """code: config_error (wrong config, no retry), transient_error (retry later), system_error (bug or broken data)."""

    def __init__(self, code, message, retry_after_sec=None):
        super().__init__(message)
        self.code = code
        self.retry_after_sec = retry_after_sec


def emit(obj):
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def progress(message, percent=None):
    emit({"type": "progress", "percent": percent, "message": message})


def log(message):
    print(message, file=sys.stderr, flush=True)


def serve(actions):
    """Reads lines until EOF; answers each with exactly one result or error line. Returns the exit code."""
    exit_code = 0
    for line in sys.stdin:
        if not line.strip():
            continue
        message = json.loads(line)
        action = message.get("_action")
        params = {k: v for k, v in message.items() if not k.startswith("_")}
        if action == "terminate":
            emit({"type": "result", "data": {"cleaned": True}})
            break
        handler = actions.get("run" if action == "execute" else action)
        try:
            if handler is None:
                raise ProcError("config_error", f"unknown action '{action}'")
            emit({"type": "result", "data": handler(params)})
            exit_code = 0
        except ProcError as e:
            error = {"type": "error", "code": e.code, "message": str(e)}
            if e.code == "transient_error" and e.retry_after_sec:
                error["data"] = {"retryAfterSec": e.retry_after_sec}
            emit(error)
            exit_code = 1
        except Exception as e:  # a bug: report it, never crash silently
            emit({"type": "error", "code": "system_error", "message": f"{type(e).__name__}: {e}"})
            exit_code = 1
    return exit_code
