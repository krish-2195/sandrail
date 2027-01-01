"""The `search` tool's own process, started by ``sandrail/tools.py``.

Python can't stop a regular expression that is already running, and some patterns, such as
``(a+)+$``, would take years on a short line. So the search runs here, where it can be killed.

It runs as a plain script with ``python -I -S``, so it imports only the standard library and
nothing from the workspace. Reads a JSON request on stdin and writes a JSON answer to stdout.
"""

from __future__ import annotations

import faulthandler
import json
import re
import sys
from pathlib import Path


def search(request: dict) -> tuple[str, bool]:
    """The text for the model, and whether it is an error."""
    try:
        pattern = re.compile(request["pattern"])
    except (re.error, OverflowError, RecursionError) as exc:
        return f"invalid regular expression: {exc}", True
    base, root = Path(request["base"]), Path(request["root"])
    ignored, max_matches = set(request["ignored_dirs"]), request["max_matches"]
    matches: list[str] = []
    for p in [base] if base.is_file() else sorted(base.rglob("*")):
        rel_parts = p.relative_to(base).parts
        if any(part in ignored for part in rel_parts) or p.suffix == ".pyc":
            continue
        # A symlink inside the workspace can point to a file outside it.
        if not p.is_file() or not p.resolve().is_relative_to(root):
            continue
        data = p.read_bytes()
        if b"\0" in data:  # binary file
            continue
        # Split lines as read_file does, so the line numbers agree.
        for number, line in enumerate(data.decode("utf-8", errors="replace").splitlines(), start=1):
            if not pattern.search(line):
                continue
            if len(matches) >= max_matches:
                matches.append(f"... (truncated at {max_matches} matches)")
                return "\n".join(matches), False
            matches.append(f"{p.relative_to(root).as_posix()}:{number}: {line}")
    return "\n".join(matches) if matches else "(no matches)", False


def main() -> None:
    request = json.loads(sys.stdin.buffer.read())
    # Ends this process even in the middle of a match, in case Sandrail itself was killed
    # and can't do it.
    faulthandler.dump_traceback_later(request["give_up_after"], exit=True)
    try:
        output, is_error = search(request)
    except OSError as exc:
        output, is_error = f"{type(exc).__name__}: {exc}", True
    # ASCII only, so odd file names and any console encoding are safe.
    sys.stdout.write(json.dumps({"output": output, "is_error": is_error}))


if __name__ == "__main__":
    main()
