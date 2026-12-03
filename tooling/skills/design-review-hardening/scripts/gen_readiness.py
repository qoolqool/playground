#!/usr/bin/env python3
"""Check a document's readiness table against its verification plan.

Which lens *chooses* a step is judgement -- the reviewer's rule is that a lens cites only
the steps that inject its failure or measure its bound -- so this tool never authors that
choice. It checks the part that is mechanical, and the part that drifts silently:

  coverage      every step is cited by at least one lens
  rule coverage every local rule appears as a tag on at least one step
  form          each cell's step list is ascending and free of duplicates
  map (optional) with --map {"Lens": [rules]}, every step a lens cites carries at least
                one tag belonging to that lens, and every mapped rule has a step

    check_readiness.py <doc.md>
    check_readiness.py <doc.md> --map lens.json
    check_readiness.py <doc.md> --emit-map      # bootstrap a map from the current cells

Exit codes: 0 clean, 1 problems, 2 unparsable input.
"""
import argparse
import json
import re
import sys

TAG = re.compile(r'(?<![A-Za-z0-9-])R(\d+)(?![0-9A-Za-z])')
ROW = re.compile(r'^\| ([^|]+?) \| Open \| (.*?) \| ([^|]+?) \|$')
READINESS = '## Production readiness'
STEPS_HEAD = '## Verification plan'
STEPS_TAIL = '## Rollout and migration'


def plan(text):
    i, j = text.find(STEPS_HEAD), text.find(STEPS_TAIL)
    if i < 0 or j < 0:
        sys.exit(2)
    steps, order = {}, []
    for m in re.finditer(r'^(\d+)\. (.*)$', text[i:j], re.M):
        n = int(m.group(1))
        steps[n] = [int(x) for x in TAG.findall(m.group(2))]
        order.append(n)
    return steps, order


def cells(text):
    out = []
    for line in text.split('\n'):
        m = ROW.match(line)
        if not m or line.count('|') < 5:
            continue
        body = m.group(2)
        sm = re.match(r'Verification steps? ([^.]*?),?\s+(with|which) ', body)
        if sm:
            out.append((m.group(1).strip(), [int(x) for x in re.findall(r'\d+', sm.group(1))]))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('doc')
    ap.add_argument('--map')
    ap.add_argument('--emit-map', action='store_true')
    a = ap.parse_args()

    text = open(a.doc, encoding='utf-8').read()
    steps, order = plan(text)
    rows = cells(text)
    if not steps or not rows:
        sys.exit(2)
    problems = []

    cited = {n for _, ns in rows for n in ns}
    for n in order:
        if n not in cited:
            problems.append(f'coverage: step {n} is cited by no lens')
    for n in sorted(cited - set(steps)):
        problems.append(f'coverage: a lens cites step {n}, which does not exist')

    tagged = {t for tags in steps.values() for t in tags}
    rules = {int(x) for x in re.findall(r'^###### R(\d+)$', text, re.M)}
    for r in sorted(rules - tagged):
        problems.append(f'rule coverage: R{r} is asserted by no step')
    for t in sorted(tagged - rules):
        problems.append(f'rule coverage: a step tags R{t}, which this document does not have')

    for lens, ns in rows:
        if ns != sorted(set(ns)):
            problems.append(f'form: {lens} lists steps out of order or duplicated: {ns}')

    if a.emit_map:
        mapping = {}
        for lens, ns in rows:
            first = {steps[n][0] for n in ns if n in steps and steps[n]}
            mapping[lens] = sorted(first)
        print(json.dumps(mapping, indent=2))
        return 1 if problems else 0

    if a.map:
        mapping = json.load(open(a.map, encoding='utf-8'))
        lens_of = {r: lens for lens, rs in mapping.items() for r in rs}
        for lens, ns in rows:
            mine = set(mapping.get(lens, []))
            for n in ns:
                if n in steps and not (set(steps[n]) & mine):
                    problems.append(
                        f'map: {lens} cites step {n}, whose tags {steps[n]} are not in that lens')
        for r, lens in lens_of.items():
            if r not in tagged:
                problems.append(f'map: {lens} claims R{r}, which no step asserts')

    for p in problems:
        print('PROBLEM', p)
    print(f'{len(steps)} steps, {len(rows)} lens rows, {len(rules)} rules, {len(problems)} problem(s)')
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
