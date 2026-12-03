#!/usr/bin/env python3
"""Compare every cross-document citation's claim with the rule it points at.

The check the skill asks a reader to perform by hand -- "cite the sentence, not the
subject; read the target text for the sub-claim" -- is mechanical enough to run on every
document of a set at once, which is what makes it a round-long gate rather than a
per-document favour.

For each `[CODE-Rn](path#rn)` citation it prints the citing clause, the target rule's
opening text, the share of the clause's vocabulary the target carries, and the clause's
terms the target does not mention. Low coverage or a long missing list is a citation to
read; it is not a verdict, because a rule can carry a claim in words the clause does not
reuse.

    compare_citations.py <design-dir> [--show N] [--min-overlap 0.3] [--doc PATH]

Exit codes: 0 always, unless --strict is given and any citation scores below --min-overlap.
"""
import argparse
import os
import re
import sys

LINK = re.compile(r'\[([A-Z]{2,4}-R\d+)\]\(([^)#]+)#r(\d+)\)')
STOP = set('''a an the and or of to in on at for from by with without into over under is are was
were be been being must should may can cannot not no only if then than that this these those it its
their there here each every any all some such as which where when while because so but also both
same other new one two three four per each'''.split())


def words(text):
    text = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', text)
    return [w for w in re.findall(r"[A-Za-z][A-Za-z0-9-]{2,}", text.lower()) if w not in STOP]


def rules_of(path):
    text = open(path, encoding='utf-8').read()
    return {int(m.group(1)): ' '.join(m.group(2).split())
            for m in re.finditer(r'^###### R(\d+)\n(.*?)(?=^###### |\n## |\Z)', text, re.M | re.S)}


def clause_before(text, pos):
    """The sentence or clause the citation is attached to, trimmed for display."""
    start = max(text.rfind('. ', 0, pos), text.rfind('\n', 0, pos), text.rfind('; ', 0, pos))
    return ' '.join(text[start + 1:pos].split())[-320:]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('design_dir')
    ap.add_argument('--show', type=int, default=25)
    ap.add_argument('--min-overlap', type=float, default=0.30)
    ap.add_argument('--doc')
    ap.add_argument('--strict', action='store_true')
    ap.add_argument('--suggest', action='store_true',
                    help='name the rule in the target document that matches the clause better')
    a = ap.parse_args()

    cache = {}
    rows = []
    thin = []
    for root, _, files in os.walk(a.design_dir):
        for name in sorted(files):
            if not name.endswith('.md'):
                continue
            path = os.path.join(root, name)
            rel = os.path.relpath(path, a.design_dir)
            if a.doc and a.doc not in rel:
                continue
            text = open(path, encoding='utf-8').read()
            for m in LINK.finditer(text):
                target = os.path.normpath(os.path.join(os.path.dirname(path), m.group(2)))
                if target not in cache:
                    cache[target] = rules_of(target) if os.path.exists(target) else {}
                rules = cache[target]
                n = int(m.group(3))
                if n not in rules:
                    rows.append((0.0, rel, text[:m.start()].count('\n') + 1, m.group(1),
                                 'MISSING', clause_before(text, m.start()), [], None))
                    continue
                clause = clause_before(text, m.start())
                line_text = text[text.rfind('\n', 0, m.start()) + 1:text.find('\n', m.start())]
                if line_text.lstrip().startswith('|') or clause.lstrip().startswith('|'):
                    thin.append((rel, text[:m.start()].count('\n') + 1, m.group(1),
                                 'table row: ' + ' '.join(text[text.rfind('\n', 0, m.start()) + 1:
                                                          text.find('\n', m.start())].split())[:110]))
                    continue
                claim = words(clause)
                if len(claim) < 4:
                    thin.append((rel, text[:m.start()].count('\n') + 1, m.group(1), clause))
                    continue
                have = set(words(rules[n]))
                shared = [w for w in claim if w in have]
                missing = [w for w in claim if w not in have]
                score = len(shared) / len(claim) if claim else 1.0
                better = None
                if a.suggest:
                    best = max(((len(set(words(t)) & set(claim)) / len(claim), k)
                                for k, t in rules.items() if k != n), default=(0, None))
                    if best[1] is not None and best[0] >= score + 0.25 and best[0] >= 0.5:
                        better = (best[1], best[0])
                rows.append((score, rel, text[:m.start()].count('\n') + 1, m.group(1),
                             rules[n][:220], clause, missing, better))

    rows.sort(key=lambda r: r[0])
    print(f'{len(rows)} comparable cross-document citations, {len(thin)} with a clause too thin to judge\n')
    for score, rel, line, tag, target, clause, missing, better in rows[:a.show]:
        print(f'{score:4.2f}  {rel}:{line}  {tag}')
        print(f'      clause: {clause}')
        print(f'      target: {target}')
        if missing:
            print(f'      absent from the target: {", ".join(missing[:12])}')
        if better:
            print(f'      BETTER MATCH: {tag.split("-")[0]}-R{better[0]} scores {better[1]:.2f} '
                  f'on the same clause — check which rule the clause means')
        print()
    if thin:
        print('citations with no clause to judge (table rows, and clauses whose meaning is in the antecedent):')
        for rel, line, tag, clause in thin[:10]:
            print(f'  {rel}:{line}  {tag}  {clause[:100]}')
    weak = [r for r in rows if r[0] < a.min_overlap]
    print(f'\n{len(weak)} citation(s) below {a.min_overlap:.2f}; read those at their targets')
    return 1 if (a.strict and weak) else 0


if __name__ == '__main__':
    sys.exit(main())
