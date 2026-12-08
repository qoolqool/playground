#!/usr/bin/env python3
"""Load this context's knowledgebase into its own vector index.

Run from the baseline it indexes `/project/knowledgebase` into
`/project/.agent/agentdb.sqlite3`. Run in a mounted project it indexes
`/workspace/knowledgebase` into `/workspace/.agent/agentdb.sqlite3`.
`kb_paths.py` is the only place that decides; run it to see the answer.

The implementation lives in the `skill-marketplace` submodule and pins
`KB`/`DB_PATH` to `/project/...` at module level. This wrapper imports it,
overrides the two globals, and calls `store_all()`. Chunking, the embedding cache
and the SQL stay in the submodule; only the destinations change.

This file is a real file, not a symlink. Do not replace it with one: writing
through a symlink here would edit the submodule instead of this repo.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from kb_paths import context_root, db_path, kb_dir, skill_impl  # noqa: E402

SKILL = skill_impl("distill-and-index")
REAL = SKILL / "load-kb-to-memory.py" if SKILL else None


def load_impl(path: Path):
    spec = importlib.util.spec_from_file_location("load_kb_impl", path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"ERROR: cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main() -> int:
    if REAL is None or not REAL.is_file():
        print("ERROR: the distill-and-index skill is not available.", file=sys.stderr)
        print("  Skills come from a private repo cloned into the checkout:", file=sys.stderr)
        print("    git clone <private-skills-url> /project/agent-skills", file=sys.stderr)
        print("  Check: python3 tooling/scripts/kb_paths.py skills", file=sys.stderr)
        return 1

    kb = kb_dir()
    db = db_path()
    if not kb.is_dir():
        print(f"ERROR: no knowledgebase at {kb}", file=sys.stderr)
        print("  A mounted project needs one: run project-setup 10_scaffold.", file=sys.stderr)
        return 1

    module = load_impl(REAL)
    module.KB = kb
    module.DB_PATH = db
    db.parent.mkdir(parents=True, exist_ok=True)

    print(f"context:  {context_root()}")
    print(f"  kb:     {kb}")
    print(f"  index:  {db}")
    return module.store_all()


if __name__ == "__main__":
    sys.exit(main())
