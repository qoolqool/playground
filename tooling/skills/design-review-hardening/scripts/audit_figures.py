#!/usr/bin/env python3
"""Audit figures against the documents that embed them.

Checks:
  1. every figure a document embeds exists on disk
  2. every requirement id in a figure caption resolves in the owning document
     (or in the target document, when written as CODE-Rn)
  3. every requirement id inside a figure's source candidate (cards, labels)
     resolves in the document that embeds it

The candidate lookup is a convenience: when Archify candidate JSON is available
under .archify/, the script also checks the text baked into the drawing, which
captions cannot reveal.

Usage:
    python3 audit_figures.py <design-dir> [--candidates <dir>]

Exit code 1 on any mismatch.
"""
import json
import re
import sys
import pathlib

CAPTION = re.compile(r"^_Figure\s+\d+\.\s*(.+?)_\s*$")
EMBED = re.compile(r"\(\.\./archify/([A-Za-z0-9._-]+)\.png\)")
BARE = re.compile(r"\bR(\d+)\b")
CODED = re.compile(r"\b([A-Z]{2,4})-R(\d+)\b")


def bare_ids(text):
    """R numbers not already part of a CODE-Rn citation."""
    out = []
    for m in BARE.finditer(text):
        prefix = text[max(0, m.start() - 5):m.start()]
        if re.search(r"[A-Z]{2,4}-$", prefix):
            continue
        out.append(int(m.group(1)))
    return out


def load(directory):
    docs = {}
    for p in sorted(pathlib.Path(directory).rglob("*.md")):
        if "_tools" in p.parts:
            continue
        text = p.read_text(encoding="utf-8")
        m = re.search(r"^\s*[*_]?Code:\s*([A-Z]{2,4})", text, re.M)
        if not m:
            continue
        docs[m.group(1)] = {
            "path": p,
            "text": text,
            "reqs": {int(m.group(1)) for m in re.finditer(r"^#{4,6} R(\d+)\s*$", text, re.M)},
        }
    return docs


def candidates(roots):
    out = {}
    for root in roots:
        for f in pathlib.Path(root).rglob("candidate*.json"):
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
            except Exception:
                continue
            output = (d.get("meta") or {}).get("output", "")
            if output:
                out.setdefault(pathlib.Path(output).stem, []).append(f)
    return out


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    directory = sys.argv[1]
    cand_roots = ["/workspace/.archify"]
    if "--candidates" in sys.argv:
        cand_roots = [sys.argv[sys.argv.index("--candidates") + 1]]

    docs = load(directory)
    cands = candidates(cand_roots)
    problems = 0
    figures = 0

    for code, doc in sorted(docs.items()):
        lines = doc["text"].splitlines()
        for i, line in enumerate(lines):
            embed = EMBED.search(line)
            if not embed:
                continue
            figures += 1
            slug = embed.group(1)
            png = doc["path"].parent / ".." / "archify" / f"{slug}.png"
            if not png.exists():
                print(f"MISSING PNG  {code}: {slug}.png")
                problems += 1

            caption = ""
            for follow in lines[i:i + 3]:
                m = CAPTION.match(follow.strip())
                if m:
                    caption = m.group(1)
                    break
            for m in CODED.finditer(caption):
                target, num = m.group(1), int(m.group(2))
                if target in docs and num not in docs[target]["reqs"]:
                    print(f"CAPTION      {code}: caption cites {target}-R{num}, which does not exist")
                    problems += 1
            for num in bare_ids(caption):
                if num not in doc["reqs"]:
                    print(f"CAPTION      {code}: caption cites R{num}, which does not exist")
                    problems += 1

            for f in cands.get(slug, [])[-1:]:
                blob = f.read_text(encoding="utf-8")
                for m in CODED.finditer(blob):
                    target, num = m.group(1), int(m.group(2))
                    if target in docs and num not in docs[target]["reqs"]:
                        print(f"FIGURE CARD  {code}: {slug} cites {target}-R{num}, which does not exist")
                        problems += 1
                try:
                    data = json.loads(blob)
                except Exception:
                    continue
                for card in data.get("cards") or []:
                    for item in card.get("items", []):
                        for num in bare_ids(item):
                            if num not in doc["reqs"]:
                                print(f"FIGURE CARD  {code}: {slug} cites R{num}, which does not exist")
                                problems += 1

    print(f"\n{docs.__len__()} documents, {figures} embedded figures")
    if not cands:
        print("note: no Archify candidates found, so only captions were checked")
    print(f"issues: {problems}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
