#!/usr/bin/env python3
"""Resolve where the knowledge product and the index live for this context.

Two contexts exist:

- **baseline** (`/project`): the tooling repo on its own, when no project is
  mounted. Product at `/project/knowledgebase`, index at
  `/project/.agent/agentdb.sqlite3`.
- **project** (`/workspace`): a project mounted with `bootstrap.sh --project`.
  Product at `/workspace/knowledgebase`, index at `/workspace/.agent/agentdb.sqlite3`.
  The project's knowledge never lands in the baseline.

The rule is one line: if `/workspace` is a different directory from the baseline,
the context is the project. Otherwise it is the baseline.

The `skill-marketplace` implementations pin `/project/knowledgebase` and
`/project/.agent/agentdb.sqlite3` at module level. `load-kb-to-memory.py` and
`search-kb-memory.py` in this directory import those modules, override the two
globals from here, and call them. This file is the only place that decides.

    python3 tooling/scripts/kb_paths.py          # human summary
    python3 tooling/scripts/kb_paths.py kb       # one path
    python3 tooling/scripts/kb_paths.py json     # everything

Override for tests with `ICM_PROJECT_DIR`, `ICM_BASELINE_DIR` and `SKILLS_DIR`.
`SKILLS_DIR` defaults to `<repo>/agent-skills`, where the private skills clone
lives. It is allowed to be absent: nothing here requires it to exist.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

BASELINE = Path(os.environ.get("ICM_BASELINE_DIR") or Path(__file__).resolve().parents[2])
PROJECT = Path(os.environ.get("ICM_PROJECT_DIR") or "/workspace")


def project_mounted(baseline: Path | None = None) -> Path | None:
    """The mounted project, or None when /workspace is the baseline itself."""
    base = Path(baseline) if baseline else BASELINE
    project = Path(os.environ.get("ICM_PROJECT_DIR") or "/workspace")
    if not project.is_dir():
        return None
    try:
        if project.resolve() == base.resolve() or os.path.samefile(project, base):
            return None
    except OSError:
        return None
    return project.resolve()


def context_root(baseline: Path | None = None) -> Path:
    """Where the product lives for the current context."""
    return project_mounted(baseline) or Path(baseline or BASELINE).resolve()


def kb_dir(baseline: Path | None = None) -> Path:
    return context_root(baseline) / "knowledgebase"


def db_path(baseline: Path | None = None) -> Path:
    return context_root(baseline) / ".agent" / "agentdb.sqlite3"


def skills_dir(baseline: Path | None = None) -> Path:
    """The private skills clone, inside the checkout.

    Clone it to `<repo>/agent-skills`. It is gitignored in this repo, and its
    absence is a supported state: no custom skills, everything else works.
    """
    override = os.environ.get("SKILLS_DIR")
    if override:
        return Path(override)
    return Path(baseline or BASELINE).resolve() / "agent-skills"


def skill_impl(name: str, baseline: Path | None = None) -> Path | None:
    """Locate a skill directory by name.

    Order: the private clone (marketplace layout, then flat), then whatever is
    still checked into this repo. The last two are a transition path for
    checkouts made before the skill corpus moved out; they disappear once
    `tooling/skills/` holds only its README.
    """
    base = Path(baseline) if baseline else BASELINE.resolve()
    root = skills_dir(base)
    candidates: list[Path] = []
    if root.is_dir():
        candidates += sorted(root.glob(f"plugins/*/skills/{name}"))
        candidates += [root / "skills" / name, root / name]
    candidates += [base / "tooling" / "skills" / name]
    candidates += sorted((base / "tooling" / "skill-marketplace").glob(f"plugins/*/skills/{name}"))
    for candidate in candidates:
        if candidate.is_dir():
            return candidate.resolve()
    return None


def docs_dir(baseline: Path | None = None) -> Path:
    """Project docs live in the project; baseline docs live in `doc/`."""
    root = context_root(baseline)
    return root / "docs" if project_mounted(baseline) else root / "doc"


def summary(baseline: Path | None = None) -> dict[str, str]:
    mounted = project_mounted(baseline)
    return {
        "context": "project" if mounted else "baseline",
        "root": str(context_root(baseline)),
        "knowledgebase": str(kb_dir(baseline)),
        "index": str(db_path(baseline)),
        "docs": str(docs_dir(baseline)),
        "skills": str(skills_dir(baseline)) if skills_dir(baseline).is_dir() else "absent",
    }


def main(argv: list[str]) -> int:
    what = argv[1] if len(argv) > 1 else "all"
    if what == "json":
        print(json.dumps(summary(), indent=2))
        return 0
    if what == "kb":
        print(kb_dir())
        return 0
    if what == "db":
        print(db_path())
        return 0
    if what == "root":
        print(context_root())
        return 0
    if what == "docs":
        print(docs_dir())
        return 0
    if what == "skills":
        target = skills_dir()
        print(target if target.is_dir() else "absent")
        return 0
    if what == "all":
        for key, value in summary().items():
            print(f"{key:>13}: {value}")
        return 0
    print(f"usage: {argv[0]} [all|kb|db|root|docs|skills|json]", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
