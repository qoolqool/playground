#!/usr/bin/env python3
"""Run the knowledgebase vector search (search-kb Tier 1).

Thin pass-through to the submodule implementation so the documented path
`python3 /project/tooling/scripts/search-kb-memory.py` stays stable.

The submodule script owns the behaviour: argument parsing, the `--context`
interpolation (0.7 * query + 0.3 * context) and the exact-term boost. This file
only forwards argv, replays stdout/stderr, and returns the same exit code. It
runs as a real file rather than a symlink so a submodule pointer change or a
fresh checkout cannot leave a dangling target.
"""
import subprocess
import sys
from pathlib import Path

REAL_SCRIPT = Path(
    "/project/tooling/skill-marketplace/plugins/distill-rag-bridge/"
    "skills/search-kb/search-kb-memory.py"
)


def main() -> int:
    if not REAL_SCRIPT.is_file():
        print(f"ERROR: search implementation not found: {REAL_SCRIPT}", file=sys.stderr)
        print(
            "  Run: git submodule update --init tooling/skill-marketplace",
            file=sys.stderr,
        )
        return 1

    try:
        proc = subprocess.run(
            [sys.executable, str(REAL_SCRIPT)] + sys.argv[1:],
            capture_output=True,
            text=True,
        )
    except OSError as exc:  # pragma: no cover - missing interpreter or permissions
        print(f"ERROR: could not run {REAL_SCRIPT}: {exc}", file=sys.stderr)
        return 1

    sys.stdout.write(proc.stdout)
    sys.stderr.write(proc.stderr)
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main())
