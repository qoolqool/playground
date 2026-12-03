#!/usr/bin/env python3
"""Audit the step references quoted in a document's evidence tables.

Readiness and evidence tables cite verification steps by number, and an
inserted step shifts every later reference. That drift is invisible to a
reader and was the most repeated defect in a long review cycle.

Checks, per document:
  1. every step number quoted in a readiness/evidence table exists
  2. the referenced step actually cites at least one requirement

Usage:
    python3 audit_readiness_refs.py <design-dir>

Exit code 1 on any mismatch.
"""
import re
import sys
import pathlib

STEP = re.compile(r"^\d+\.\s")


def verification_steps(text):
    """Body and citation of each numbered step inside the verification section.

    A sub-heading inside the plan groups steps; only a heading at the same or a
    higher level closes the section.
    """
    steps, level = {}, None
    for line in text.splitlines():
        h = re.match(r"^(#{1,6})\s", line)
        if h:
            if level is None:
                if re.search(r"verification", line, re.I):
                    level = len(h.group(1))
            elif len(h.group(1)) <= level:
                level = None
            continue
        if level is None:
            continue
        mm = re.match(r"^(\d+)\.\s+(.*)$", line)
        if mm:
            steps[int(mm.group(1))] = mm.group(2)
    return steps


def step_refs(cell):
    """Numbers quoted after the word step or steps, ranges expanded."""
    out = []
    for m in re.finditer(r"\bsteps?\b", cell):
        before = cell[max(0, m.start() - 12):m.start()].lower()
        if "rollout" in before:
            continue
        # The window must be wide enough to cover a lens's full step
        # enumeration. A shorter window truncates the list mid-way and
        # reports the tail as uncovered when it is cited a few lines on.
        # The stop words, not the window, are the real boundary of the running text.
        tail = cell[m.end():m.end() + 400]
        stop = re.search(r"\b(?:against|with|and the|from the|of the)\b", tail)
        if stop:
            tail = tail[:stop.start()]
        for a, b, single in re.findall(r"(\d+)\s*(?:to|-|–)\s*(\d+)|(\d+)", tail):
            if a and b:
                lo, hi = int(a), int(b)
                if lo <= hi and hi - lo < 40:
                    out.extend(range(lo, hi + 1))
            elif single:
                out.append(int(single))
    return sorted(set(out))


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    root = pathlib.Path(sys.argv[1])
    problems = checked = 0

    for p in sorted(root.rglob("*.md")):
        if "_tools" in p.parts or p.suffix == ".bak":
            continue
        text = p.read_text(encoding="utf-8")
        code = re.search(r"^\s*[*_]Code:\s*([A-Z]{2,4})", text, re.M)
        if not code:
            continue
        steps = verification_steps(text)
        if not steps:
            continue
        code = code.group(1)

        rows, inside = [], False
        for line in text.splitlines():
            if re.match(r"^#{1,6}\s", line):
                inside = bool(re.search(r"readiness|evidence", line, re.I))
                continue
            if inside and line.startswith("|") and "step" in line.lower():
                rows.append(line)

        for row in rows:
            for num in step_refs(row):
                checked += 1
                if num not in steps:
                    print(f"MISSING STEP  {code}: table cites step {num}, which does not exist ({p.name})")
                    problems += 1
                elif "(R" not in steps[num]:
                    print(f"UNCITED STEP  {code}: table cites step {num}, which cites no requirement ({p.name})")
                    problems += 1

    print(f"\nstep references checked in evidence tables: {checked}")

    # coverage: a step no evidence table cites is evidence nobody is waiting for
    uncovered = 0
    no_convention = []
    for p in sorted(root.rglob("*.md")):
        if "_tools" in p.parts or p.suffix == ".bak":
            continue
        text = p.read_text(encoding="utf-8")
        code = re.search(r"^\s*[*_]Code:\s*([A-Z]{2,4})", text, re.M)
        if not code:
            continue
        steps = verification_steps(text)
        if not steps:
            continue
        cited_nums = set()
        inside = False
        for line in text.splitlines():
            if re.match(r"^#{1,6}\s", line):
                inside = bool(re.search(r"readiness|evidence", line, re.I))
                continue
            if inside and line.startswith("|") and "step" in line.lower():
                cited_nums.update(step_refs(line))
        if not cited_nums:
            # this document does not map evidence to steps, so coverage cannot be judged
            no_convention.append(code.group(1))
            continue
        missing = sorted(set(steps) - cited_nums)
        if missing:
            print(f"UNCOVERED     {code.group(1)}: steps {missing} are cited by no evidence table")
            uncovered += len(missing)

    print(f"steps cited by no evidence table: {uncovered} (advisory: read them, then either map them to a lens or confirm they are redundant)")
    if no_convention:
        print(f"documents with no step-level evidence mapping (coverage not judged): {len(no_convention)} -> {', '.join(no_convention)}")
    print(f"issues: {problems}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
