#!/usr/bin/env python3
"""Search this context's knowledgebase vector index.

Baseline context reads `/project/.agent/agentdb.sqlite3`; a mounted project reads
`/workspace/.agent/agentdb.sqlite3`. `python3 tooling/scripts/kb_paths.py` prints
which one applies.

The implementation lives in the `skill-marketplace` submodule and pins `DB_PATH`
to `/project/...` at module level. This wrapper imports it, overrides `DB_PATH`,
and calls `search()`. Ranking, the exact-term boost and the `--context`
interpolation stay in the submodule. Only the argument parser is mirrored here,
because the submodule's parser sits under its `if __name__ == "__main__"` guard.
"""
from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from kb_paths import db_path, skill_impl  # noqa: E402

SKILL = skill_impl("search-kb")
REAL = SKILL / "search-kb-memory.py" if SKILL else None


def load_impl(path: Path):
    spec = importlib.util.spec_from_file_location("search_kb_impl", path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"ERROR: cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main() -> int:
    if REAL is None or not REAL.is_file():
        print("ERROR: the search-kb skill is not available.", file=sys.stderr)
        print("  Skills come from a private repo cloned into the checkout:", file=sys.stderr)
        print("    git clone <private-skills-url> /project/agent-skills", file=sys.stderr)
        print("  Check: python3 tooling/scripts/kb_paths.py skills", file=sys.stderr)
        return 1

    parser = argparse.ArgumentParser(
        description="Search this context's knowledgebase vector index."
    )
    parser.add_argument("query", nargs="+", help="Natural language query")
    parser.add_argument("-n", "--namespace", help="Filter to namespace")
    parser.add_argument("-l", "--limit", type=int, default=5, help="Number of results (default: 5)")
    parser.add_argument("--context", help="Context text or @filepath for re-ranking")
    args = parser.parse_args()

    db = db_path()
    if not db.is_file():
        print(f"ERROR: no index at {db}", file=sys.stderr)
        print("  Build it: python3 tooling/scripts/load-kb-to-memory.py", file=sys.stderr)
        print("  Paths:    python3 tooling/scripts/kb_paths.py", file=sys.stderr)
        return 1

    module = load_impl(REAL)
    module.DB_PATH = db
    ctx = module.load_context(args.context) if args.context else None
    module.search(" ".join(args.query), args.namespace, args.limit, ctx)
    return 0


if __name__ == "__main__":
    sys.exit(main())
