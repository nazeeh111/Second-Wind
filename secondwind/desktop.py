"""One request and one response per line on a private pair of pipes."""

import os
import sys
from pathlib import Path

from .api import Workspace, html_file
from .journal import canonical
from .schema import check, loads


def communicate(root, incoming, output):
    workspace = Workspace(root / "notebook.sqlite3", root / "inbox")
    workspace.start()
    try:
        for line in incoming:
            try:
                check(len(line) <= 16 * 1024 * 1024, "Request too large.")
                msg = loads(line)
                check(isinstance(msg, dict) and isinstance(msg.get("url"), str), "Invalid request.")
                if msg["url"] == "document":
                    value = html_file()
                else:
                    value = workspace.call(msg["url"], msg.get("body"))
                answer = canonical({"value": value})
            except Exception as exc:
                answer = canonical({"error": str(exc) or type(exc).__name__})
            print(answer, flush=True, file=output)
    finally:
        workspace.close()


if __name__ == "__main__":
    os.umask(0o077)
    communicate(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".state"), sys.stdin, sys.stdout)
