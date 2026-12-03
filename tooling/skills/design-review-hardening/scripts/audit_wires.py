#!/usr/bin/env python3
"""Wire closure report: every cross-document citation with its target text.

A wire is a CODE-Rn citation from one design document into another. The
citation audit proves the target id exists; it cannot prove the target carries
the claim. That proof is a read, and this script assembles the reading list:
each wire printed beside the sentence that cites it and the requirement it
cites, so the closure pass is one read-through instead of a hunt.

An open wire at submission becomes a review round spent on your references.
Read every entry, confirm the target sentence carries the claim, and quote it
in the round report.

Usage:
    python3 audit_wires.py <design-dir> [--context N]

Exit code 0 always: this is a reading list, not a verdict. A wire whose
target prints "(TARGET MISSING)" is a broken reference and belongs to
audit_citations.py; every other wire prints the target rule text so the
claim can be read against the citing sentence.
"""
import re
import sys
import pathlib


def load(directory):
    docs = {}
    for p in sorted(pathlib.Path(directory).rglob("*.md")):
        if "_tools" in p.parts or p.name.startswith("."):
            continue
        text = p.read_text(encoding="utf-8")
        m = re.search(r"^\s*[*_]?Code:\s*([A-Z]{2,4})", text, re.M)
        if not m:
            continue
        # the set's requirement form is an H6 heading with the rule on the
        # next line; the bullet form is kept for a document that still uses it
        reqs = {}
        for r in re.finditer(r"^###### R(\d+)\n(.*?)(?=^###### |\n## |\Z)", text, re.M | re.S):
            reqs[int(r.group(1))] = re.sub(r"\s+", " ", r.group(2)).strip()
        for r in re.finditer(r"^- \*\*R(\d+)\.\*\*\s*(.+)$", text, re.M):
            reqs.setdefault(int(r.group(1)), re.sub(r"\s+", " ", r.group(2)).strip())
        docs[m.group(1)] = {"path": p, "text": text, "reqs": reqs}
    return docs


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    context = 140
    if "--context" in sys.argv:
        context = int(sys.argv[sys.argv.index("--context") + 1])
    docs = load(sys.argv[1])
    if not docs:
        print("no documents found (expected a '_Code: XXX' line)")
        return 2

    per_doc = {}
    for code, doc in sorted(docs.items()):
        text = doc["text"]
        for m in re.finditer(r"\b([A-Z]{2,4})-R(\d+)\b", text):
            target, num = m.group(1), int(m.group(2))
            if target == code:
                continue
            ctx = re.sub(r"\s+", " ", text[max(0, m.start() - context): m.end() + 60]).strip()
            if target in docs and num in docs[target]["reqs"]:
                req = docs[target]["reqs"][num]
            else:
                req = "(TARGET MISSING: no such rule)"
            per_doc.setdefault(code, []).append((target, num, ctx, req))

    total = sum(len(v) for v in per_doc.values())
    print(f"{len(docs)} documents, {total} cross-document wires\n")
    for code, wires in sorted(per_doc.items()):
        print(f"== {code} ({len(wires)} wires)")
        seen = set()
        for target, num, ctx, req in wires:
            key = (target, num, ctx)
            if key in seen:
                continue
            seen.add(key)
            print(f"  {target}-R{num}")
            print(f"    cites: ...{ctx}...")
            print(f"    target: {req[:220]}")
        print()
    print("Read each target against its citing sentence. Quote the confirming")
    print("sentence in the round report; an unresolved claim is class 48, and it")
    print("is yours to raise, not the reviewer's.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:
        import os
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        sys.exit(0)
