#!/usr/bin/env python3
"""Return a FTS5 skill shortlist for a query.

Reads the query from stdin, writes JSON to stdout. This is the retriever the
`before_agent_start` hook calls, so the hook and the offline evaluation use the
same code path.

    echo "turn this into slides" | python3 route.py --k 8
    {"query": "...", "shortlist": ["ppt-master", ...], "k": 8, "catalog_size": 31}

Exit codes: 0 on success, 1 on error (message on stderr). An empty shortlist is
a normal result, not an error: the hook decides whether to pass all skills.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from manifest import read_manifest  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]

DEFAULT_SKILL_DIRS = [
    REPO_ROOT / "agent-skills" / "skills",   # private clone, gitignored
    Path("/project/tooling/skills"),         # local drop-in, kept for compatibility
    Path.home() / ".pi" / "agent" / "skills",
]

DEFAULT_K = 8

STOPWORDS = frozenset(
    """
    a an the of to for and or in on at with is are was were be been being do does
    did i me my we our you your it its this that these those can could should would
    will what which who how when where why not no need want help make made using use
    used from by as if then than there here about into over under
    """.split()
)

TOKEN_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.+-]*")


def skill_dirs() -> list[Path]:
    override = os.environ.get("SKILL_ROUTER_SKILL_DIRS")
    if override:
        return [Path(part) for part in override.split(os.pathsep) if part]
    return DEFAULT_SKILL_DIRS


def parse_frontmatter(text: str) -> tuple[str | None, str]:
    match = re.search(r"^---\n(.*?)\n---", text, re.S)
    if not match:
        return None, ""
    fm = match.group(1)
    name_match = re.search(r"^name:\s*[\"']?([^\"'\n]+)", fm, re.M)
    desc_match = re.search(r"description:\s*(.*?)(?=\n[a-zA-Z-]+:|\Z)", fm, re.S)
    name = name_match.group(1).strip().strip("\"'") if name_match else None
    desc = " ".join(desc_match.group(1).split()) if desc_match else ""
    return name, desc.lstrip(">").strip().strip("\"'")


def query_terms(text: str) -> list[str]:
    terms: list[str] = []
    for raw in TOKEN_RE.findall(text.lower()):
        token = raw.strip(".-_+")
        if len(token) < 2 or token in STOPWORDS:
            continue
        if token not in terms:
            terms.append(token)
    return terms[:48]


def load_catalog() -> list[tuple[str, str]]:
    catalog: list[tuple[str, str]] = []
    seen: set[str] = set()
    for root in skill_dirs():
        if not root.is_dir():
            continue
        for skill_md in sorted(root.glob("*/SKILL.md")):
            name, description = parse_frontmatter(skill_md.read_text(errors="ignore"))
            if not name or not description or name in seen:
                continue
            seen.add(name)
            parts = [name.replace("-", " "), description]
            manifest = read_manifest(name, skill_md)
            if manifest and not manifest.exclude_from_routing:
                parts.extend(manifest.intents)
            catalog.append((name, " ".join(parts)))
    return catalog


def retrieve(catalog: list[tuple[str, str]], query: str, k: int) -> list[str]:
    if k <= 0:
        return []
    db = sqlite3.connect(":memory:")
    try:
        db.execute(
            "CREATE VIRTUAL TABLE skills USING fts5("
            "name UNINDEXED, body, tokenize='porter unicode61')"
        )
        db.executemany(
            "INSERT INTO skills (name, body) VALUES (?, ?)", catalog
        )
        terms = query_terms(query)
        if not terms:
            return []
        match = " OR ".join(f'"{term}"' for term in terms)
        rows = db.execute(
            "SELECT name FROM skills WHERE skills MATCH ? ORDER BY bm25(skills) LIMIT ?",
            (match, k),
        ).fetchall()
        return [row[0] for row in rows]
    finally:
        db.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Return a FTS5 skill shortlist for a query.")
    parser.add_argument("--k", type=int, default=DEFAULT_K)
    parser.add_argument("--query", help="Query text. Defaults to reading stdin.")
    args = parser.parse_args()

    query = args.query if args.query is not None else sys.stdin.read()
    query = (query or "").strip()
    if not query:
        print("route.py: empty query", file=sys.stderr)
        return 1

    catalog = load_catalog()
    if not catalog:
        # Skills come from a private clone mounted at runtime. Absent skills are
        # a supported state, so report an empty catalog and succeed: the hook
        # then passes everything (active mode) or logs nothing to shortlist.
        print(
            "route.py: no skills found (private skills clone not cloned into agent-skills/?)",
            file=sys.stderr,
        )
        json.dump(
            {"query": query, "shortlist": [], "k": args.k, "catalog_size": 0},
            sys.stdout,
        )
        sys.stdout.write("\n")
        return 0

    shortlist = retrieve(catalog, query, args.k)
    json.dump(
        {
            "query": query,
            "shortlist": shortlist,
            "k": args.k,
            "catalog_size": len(catalog),
        },
        sys.stdout,
    )
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
