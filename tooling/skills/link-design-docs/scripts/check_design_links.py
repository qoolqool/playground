#!/usr/bin/env python3
"""Mechanical integrity checks for a folder of design docs.

Checks:
  1. every doc has date / type / status (YAML properties, bold lines as fallback)
  2. every relative markdown link resolves (file exists)
  3. the index lists every doc, and every index entry exists
  4. relation lines point at existing docs
  5. relations are reciprocal (Depends on <-> Required by, Supersedes <-> Superseded by)
  6. local IDs (R1, D3...) cited across docs are qualified (doc#R1), reported as warnings

Usage:
  python check_design_links.py <design_dir> [--index ../00-reading-order.md] [--json]

With no --index, README.md inside the design directory is used; if it is absent,
00-reading-order.md beside the design directory is used (the SCDLT layout).
Exit code 1 when any error is found (warnings do not fail).
"""
import argparse
import json
import re
import sys
from pathlib import Path

LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
REL_RE = re.compile(
    r"^\s*(?:[-*]\s*)?(Depends on|Required by|Supersedes|Superseded by)\s*:\s*(.*)$",
    re.IGNORECASE,
)
HEADER_FIELDS = ("Date", "Type", "Status")
RECIPROCAL = {
    "depends on": "required by",
    "required by": "depends on",
    "supersedes": "superseded by",
    "superseded by": "supersedes",
}


def header_fields(text):
    # YAML properties first (the SCDLT docs use them); bold lines are a fallback.
    if text.startswith("---\n"):
        end = text.find("\n---\n", 4)
        if end > 0:
            block = text[4:end]
            try:
                import yaml
                data = yaml.safe_load(block) or {}
                if isinstance(data, dict):
                    return {str(k).strip().lower(): str(v).strip() for k, v in data.items()}
            except Exception:
                pass
            found = {}
            for line in block.splitlines():
                m = re.match(r"^([A-Za-z_][A-Za-z0-9_ -]*):\s*(.+)$", line.strip())
                if m:
                    found[m.group(1).strip().lower()] = m.group(2).strip()
            return found
    found = {}
    for line in text.splitlines()[:25]:
        m = re.match(r"^\**\s*([A-Za-z ]+?)\s*:\**\s*(.+)$", line.strip())
        if m:
            found[m.group(1).strip().lower()] = m.group(2).strip()
    return found


def strip_code(text):
    return re.sub(r"```.*?```", "", text, flags=re.DOTALL)


def resolve(base, target):
    target = target.split("#", 1)[0]
    if not target or re.match(r"^[a-z]+://", target) or target.startswith("mailto:"):
        return None
    return (base.parent / target).resolve()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("design_dir")
    ap.add_argument("--index", default=None)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    root = Path(a.design_dir).resolve()
    if a.index:
        index_path = (root / a.index).resolve()
    else:
        local = root / "README.md"
        sibling = root.parent / "00-reading-order.md"
        index_path = local.resolve() if local.exists() else sibling.resolve()
    docs = sorted(p for p in root.rglob("*.md") if p.resolve() != index_path)
    errors, warnings = [], []

    if not index_path.exists():
        errors.append(f"index missing: {index_path.name}")
        index_text = ""
    else:
        index_text = index_path.read_text(encoding="utf-8")

    rels = {}  # (doc, kind) -> set(target paths)
    for d in docs:
        text = d.read_text(encoding="utf-8")
        name = d.relative_to(root)
        hdr = header_fields(text)
        for f in HEADER_FIELDS:
            if f.lower() not in hdr:
                errors.append(f"{name}: header field missing: {f}")
        body = strip_code(text)
        for m in LINK_RE.finditer(body):
            t = resolve(d, m.group(1))
            if t is not None and not t.exists():
                errors.append(f"{name}: broken link -> {m.group(1)}")
        for line in body.splitlines():
            m = REL_RE.match(line)
            if not m:
                continue
            kind = m.group(1).lower()
            for lm in LINK_RE.finditer(m.group(2)):
                t = resolve(d, lm.group(1))
                if t is None:
                    continue
                if not t.exists():
                    errors.append(f"{name}: relation '{kind}' target missing -> {lm.group(1)}")
                    continue
                rels.setdefault((d.resolve(), kind), set()).add(t)
        # unqualified cross-doc ID citations: "see R4 in <doc>" is hard to detect;
        # flag docs that link to another doc and cite bare IDs near that link
        for line in body.splitlines():
            if LINK_RE.search(line) and re.search(r"\b[RD]\d+\b", line) and not re.search(r"#[RD]\d+", line):
                if not REL_RE.match(line):
                    warnings.append(f"{name}: line cites a doc and a bare ID, qualify as doc#ID: {line.strip()[:90]}")

    # index coverage
    index_targets = set()
    for m in LINK_RE.finditer(strip_code(index_text)):
        t = resolve(index_path, m.group(1))
        if t is None:
            continue
        if not t.exists():
            errors.append(f"{index_path.name}: entry points to missing file -> {m.group(1)}")
        else:
            index_targets.add(t)
    for d in docs:
        if d.resolve() not in index_targets:
            errors.append(f"{d.relative_to(root)}: not listed in {index_path.name} (orphan)")

    # reciprocity
    for (doc, kind), targets in rels.items():
        back = RECIPROCAL[kind]
        for t in targets:
            if doc not in rels.get((t, back), set()):
                errors.append(
                    f"{doc.relative_to(root)}: '{kind}' {t.relative_to(root)} but that doc has no '{back}' line back"
                )

    result = {"docs": len(docs), "errors": errors, "warnings": warnings}
    if a.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"{len(docs)} design docs checked under {root}")
        for e in errors:
            print(f"ERROR   {e}")
        for w in warnings:
            print(f"WARN    {w}")
        if not errors and not warnings:
            print("OK: header, links, index and relations are consistent")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
