#!/usr/bin/env python3
"""Audit requirement citations across a design doc set.

Checks three things mechanically:
  1. every CODE-Rn citation resolves to an existing requirement
  2. every requirement is cited by at least one verification step
  3. citations whose claim text barely overlaps the target requirement are
     listed for human review (the script proves existence, not meaning)

Conventions assumed:
  * a document declares its code on a line containing '_Code: XXX'
  * requirements are '#### Rn' headings, the rule on the following line
  * verification steps are 'n. text' lines under a Verification heading
  * cross-document citations are written CODE-Rn

Usage:
    python3 audit_citations.py <design-dir> [--quiet]

Exit code 1 if anything is unresolved or uncited.
"""
import re
import sys
import pathlib

STOP = set("""the a an of and or to must be is are in on for with that this its it as at by from not no
each every any all if then than which who whom whose was were been being do does did doing have has had
having will would shall should may might can could into over under within without per also only when where
while under above below between during before after both same other such any more most less least""".split())


def load(directory):
    docs = {}
    for p in sorted(pathlib.Path(directory).rglob("*.md")):
        if "_tools" in p.parts or p.name.startswith("."):
            continue
        text = p.read_text(encoding="utf-8")
        m = re.search(r"^\s*[*_]?Code:\s*([A-Z]{2,4})", text, re.M)
        if not m:
            continue
        docs[m.group(1)] = {"path": p, "text": text}
        docs[m.group(1)]["reqs"] = {
            int(r.group(1)): re.sub(r"\s+", " ", r.group(2)).strip()
            for r in re.finditer(r"^#{4,6} R(\d+)\s*\n+([^\n]+)", text, re.M)
        }
    return docs


def words(t):
    return {w for w in re.findall(r"[a-z]{4,}", t.lower()) if w not in STOP}


def verification_steps(text):
    """Numbered lines inside the verification section, sub-headings included.

    A group heading under the plan is part of the plan; only a heading at the
    same or a higher level closes it. Treating every heading as the end of the
    section silently empties a plan that has been grouped.
    """
    out, level = [], None
    for line in text.splitlines():
        m = re.match(r"^(#{1,6})\s", line)
        if m:
            if level is None:
                if re.search(r"verification", line, re.I):
                    level = len(m.group(1))
            elif len(m.group(1)) <= level:
                level = None
            continue
        if level is not None and re.match(r"^\d+\.\s", line):
            out.append(line)
    return out


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    quiet = "--quiet" in sys.argv
    docs = load(sys.argv[1])
    if not docs:
        print("no documents found (expected a '_Code: XXX' line)")
        return 2

    problems = 0
    review = []
    total_cites = 0

    for code, doc in docs.items():
        text = doc["text"]
        for m in re.finditer(r"\b([A-Z]{2,4})-R(\d+)\b", text):
            target, num = m.group(1), int(m.group(2))
            if target == code:
                if num not in doc["reqs"]:
                    print(f"UNRESOLVED  {code} -> {target}-R{num} (own document)  ({doc['path'].name})")
                    problems += 1
                continue
            total_cites += 1
            if target not in docs:
                print(f"UNRESOLVED  {code} -> {target}-R{num}: {target} is not in this set, audit the whole set together")
                problems += 1
                continue
            if num not in docs[target]["reqs"]:
                print(f"UNRESOLVED  {code} -> {target}-R{num}  ({doc['path'].name})")
                problems += 1
                continue
            ctx = text[max(0, m.start() - 200): m.end() + 100]
            overlap = len(words(ctx) & words(docs[target]["reqs"][num]))
            span = max(1, len(words(docs[target]["reqs"][num])))
            review.append((overlap / span, code, target, num, docs[target]["reqs"][num]))

        # requirements cited by no verification step
        steps = " ".join(verification_steps(text))
        cited = {int(n) for n in re.findall(r"\bR(\d+)\b", steps)}
        uncited = sorted(set(doc["reqs"]) - cited)
        if uncited:
            print(f"UNCITED     {code}: R{', R'.join(map(str, uncited))} appear in no verification step")
            problems += len(uncited)

    print(f"\n{docs.__len__()} documents, {total_cites} cross-document citations")
    if review and not quiet:
        print("\nweakest semantic overlap (read these, the script only proves the id exists):")
        for score, code, target, num, req in sorted(review)[:6]:
            print(f"  [{score:.2f}] {code} cites {target}-R{num}: {req[:90]}")
    print(f"\nissues: {problems}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
