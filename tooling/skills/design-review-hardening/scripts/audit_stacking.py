#!/usr/bin/env python3
"""Find stacked clauses: sentences that pile subordination onto one noun.

A stacked sentence reads as smooth to its author because every clause was
added while editing. To a reader it fails at the point where a second relative
clause lands on the same noun, or a third subordinator opens before the first
has closed. The tell is a long sentence carrying several connectives.

Heuristic, not grammar. A flag is a prompt to read the sentence, not a defect
on its own.

Usage:
    python3 audit_stacking.py <design-dir> [--show N] [--min-words N]

Exit code 0 always: this is advisory. Read the list and decide.
"""
import re
import sys
import pathlib

CONNECTIVES = [
    r"\bwhich\b", r"\bwhere\b", r"\bwhose\b", r"\bthat\b(?= the )", r"\bso that\b",
    r"\bbecause\b", r"\bwhile\b", r"\brather than\b", r"\bsuch that\b", r"\balthough\b",
    r"\bunless\b", r"\bwhereas\b", r"\bin that\b",
]


def sentences(text):
    """Yield (line number, sentence) for lines of running text only."""
    for i, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if not s or s.startswith(("#", "|", ">", "- **R", "_Figure", "*Code", "_Code", "```")):
            continue
        if s.startswith("- ") and s.count("**R") == 0 and len(s.split()) < 12:
            continue
        # generated dependency lists are link runs, not running text
        if re.match(r"^- (Depends on|Required by|Supersedes|Superseded by):", s):
            continue
        body = s.lstrip("- ").strip()
        is_step = bool(re.match(r"^\d+\.\s", body))
        # a leading number is not a sentence break, so keep it with its sentence
        body = re.sub(r"^(\d+)\.\s+", r"\1) ", body) if is_step else body
        for sent in re.split(r"(?<=[.!?])\s+(?=[A-Z“\"])", body):
            if len(sent.split()) >= 6:
                yield i, sent, is_step


def score(sent):
    hits = sum(len(re.findall(c, sent, re.I)) for c in CONNECTIVES)
    ands = len(re.findall(r"\band\b", sent))
    return hits + max(0, ands - 1)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    root = pathlib.Path(sys.argv[1])
    show = 12
    if "--show" in sys.argv:
        show = int(sys.argv[sys.argv.index("--show") + 1])
    min_words = 38
    if "--min-words" in sys.argv:
        min_words = int(sys.argv[sys.argv.index("--min-words") + 1])

    rows = []
    for p in sorted(root.rglob("*.md")):
        if "_tools" in p.parts or p.suffix == ".bak":
            continue
        code = re.search(r"^\s*[*_]Code:\s*([A-Z]{2,4})", p.read_text(encoding="utf-8"), re.M)
        if not code:
            continue
        for line, sent, is_step in sentences(p.read_text(encoding="utf-8")):
            words, links = len(sent.split()), score(sent)
            if words >= min_words and links >= 2:
                rows.append((words, links, code.group(1), line, sent, is_step))

    running = [r for r in rows if not r[5]]
    steps = [r for r in rows if r[5]]
    for title, bucket in (("running text and requirements", running), ("numbered steps", steps)):
        bucket.sort(key=lambda r: (-r[1], -r[0]))
        print(f"\n== {title}: {len(bucket)}")
        for words, links, code, line, sent, _ in bucket[:show]:
            print(f"  {code}:{line}  {words}w  {links} links  {sent[:110]}...")
    by_doc = {}
    for words, links, code, line, sent, _ in rows:
        by_doc[code] = by_doc.get(code, 0) + 1
    print("\nper document:", ", ".join(f"{k} {v}" for k, v in sorted(by_doc.items(), key=lambda x: -x[1])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
