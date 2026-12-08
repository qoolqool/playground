#!/usr/bin/env python3
"""Check that every file path the ICM docs name actually exists.

A router that points at a file which is not there is a dead end, and a dead end
found by a new agent costs a whole session. This is the mechanical half of the
walk test; the other half is a human reading the router and following it once.

    python3 factory/checks/doc_links.py
    python3 factory/checks/doc_links.py --root .   # explicit root

Exit codes: 0 all references resolve, 1 one or more do not.

Not checked, on purpose: bare filenames that only make sense in the surrounding
prose (`index.md`, `check.md`), directory shorthand (`decisions/`, `agent/`), runtime artefacts a stage will create
(`output/*.md`, `check.md`), placeholders (`<slug>`), and shell commands.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

DOC_GLOBS = (
    "README.md", "AGENTS.md", "CONTEXT.md", "rules/**/*.md",
    "factory/**/*.md", "sequences/**/*.md",
)
TOP_LEVEL = {
    ".agent", ".pi", "doc", "docs", "dev", "factory", "knowledgebase", "rules",
    "samples", "scripts", "sequences", "tooling",
}
SKIP_EXACT = {".md", "SKILL.md", "MIGRATION.md"}
# Runtime mounts. They exist in the container only when the host mounts them, and
# a missing one is a supported state, so they are not link rot.
SKIP_ABSOLUTE = {"/skills"}
SKIP_PREFIXES = ("agent/", "human:", "process:", "python3 ", "kb ", "git ", "docker ", "podman ")
TOKEN = re.compile(r"`([^`\n]+)`")
PLACEHOLDER = re.compile(r"[<>*]")


def candidate_docs(root: Path) -> list[Path]:
    docs: list[Path] = []
    for pattern in DOC_GLOBS:
        docs += [p for p in root.glob(pattern) if p.is_file()]
    return sorted(set(docs))


def looks_like_path(token: str) -> bool:
    if not token or " " in token or PLACEHOLDER.search(token):
        return False
    if token in SKIP_EXACT or token in SKIP_ABSOLUTE or token.startswith(SKIP_PREFIXES):
        return False
    if token.endswith("/"):
        return False          # directory shorthand in prose
    if token.startswith("./") or "output/" in token or token.endswith("check.md"):
        return False          # created per run by the stage, not a reference
    if token.startswith(("http://", "https://", "~/")):
        return False          # URL or host path
    if token.startswith("/"):
        # Container paths under /project are real references and are checked.
        # Other absolutes (/skills) are runtime mounts; see SKIP_ABSOLUTE.
        return token.startswith("/project/")
    if "/" not in token:
        return False          # bare filenames depend on prose context; not checked
    head = token.split()[0].rstrip(",")
    if head.startswith("../"):
        return True           # relative to this document
    return head.split("/")[0] in TOP_LEVEL


def resolve(doc: Path, token: str, root: Path) -> bool:
    head = token.split()[0].rstrip(",")
    options = [doc.parent / head]
    if head.split("/")[0] in TOP_LEVEL:
        options.append(root / head)
    return any(option.resolve().exists() for option in options)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    args = parser.parse_args()
    root = args.root.resolve()

    docs = candidate_docs(root)
    unresolved: list[str] = []
    checked = 0
    for doc in docs:
        for raw in TOKEN.findall(doc.read_text(encoding="utf-8")):
            token = raw.strip()
            if not looks_like_path(token):
                continue
            checked += 1
            if not resolve(doc, token, root):
                unresolved.append(f"{doc.relative_to(root)}: {token}")

    print(f"doc_links: {checked} references across {len(docs)} documents")
    for item in unresolved:
        print(f"  unresolved {item}")
    print("doc_links:", "pass" if not unresolved else f"fail ({len(unresolved)})")
    return 0 if not unresolved else 1


if __name__ == "__main__":
    sys.exit(main())
