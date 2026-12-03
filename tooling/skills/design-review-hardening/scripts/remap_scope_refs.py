#!/usr/bin/env python3
"""Align every citation in the set to a renumbered spine document.

When the requirements spine (the production-scope document) is regrouped,
split, inserted into or reordered, every number in the set that referred to a
rule now refers to a different rule. Nothing fails: ids still resolve, so no
gate reports anything, and a reviewer reads a citation that is live and wrong.

    python3 remap_scope_refs.py --before /tmp/spine_before.md \
        --after 02-design/00-programme-governance/01-production-scope.md \
        --snapshot-dir /tmp/tree_before --design-dir 02-design [--apply]

How it decides what to touch, which is the whole point:

  A renumber is a permutation, so a paragraph the regrouping did not edit is
  still verbatim, and its references are stale in a way the map resolves
  exactly. A paragraph the author also edited cannot be told apart from one
  already aligned by hand, so it is **reported and left alone**. Blind
  substitution double-maps the second time it runs; provenance does not.

Without --snapshot-dir the tool cannot establish provenance, so it remaps the
other documents (assumed untouched) and only reports the spine's own running text.

Dry run by default. Nothing is written without --apply, and nothing at all
unless the old->new pairing is a bijection over both numberings.
"""
from __future__ import annotations

import argparse
import difflib
import glob
import os
import re
import sys

TARGET_NAME = "01-production-scope.md"   # replaced at run time from --after
RULE_HEAD = re.compile(r'^#{4,6} R(\d+)[ \t]*$', re.M)
SELF_LINK = re.compile(r'\[R(\d+)\]\(#r(\d+)\)')
FOREIGN_LINK = re.compile(r'\[([A-Z]{2,4})-R(\d+)\]\(([^)]*?' + re.escape(TARGET_NAME) + r')#r(\d+)\)')
BARE_REF = re.compile(r'(?<![-A-Za-z#/0-9])R(\d+)\b')


# --------------------------------------------------------------------------- map

def rules(path: str) -> dict[int, str]:
    text = open(path, encoding="utf-8").read()
    if "## Requirements" not in text:
        sys.exit(f"{path}: no '## Requirements' heading; is this the spine?")
    i = text.index("## Requirements")
    tail = text.find("## Proposed design", i)
    section = text[i: tail if tail != -1 else len(text)]
    parts = RULE_HEAD.split(section)
    out: dict[int, str] = {}
    for k in range(1, len(parts), 2):
        body = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', " ".join(parts[k + 1].split()))
        out[int(parts[k])] = body
    return out


def build_map(old: dict[int, str], new: dict[int, str], threshold: float):
    mapping, taken, weak = {}, set(), []
    for o, otext in sorted(old.items()):
        best_ratio, best_new = 0.0, None
        for n, ntext in new.items():
            if n in taken:
                continue
            ratio = difflib.SequenceMatcher(None, otext, ntext).ratio()
            if ratio > best_ratio:
                best_ratio, best_new = ratio, n
        if best_new is None:
            sys.exit(f"old R{o} has no candidate in the new numbering")
        mapping[o] = best_new
        taken.add(best_new)
        if best_ratio < threshold:
            weak.append((o, best_new, round(best_ratio, 3)))
    return mapping, weak


# ------------------------------------------------------------------ remapping

def set_target(name: str) -> None:
    """Point the coded-link pattern at the document being renumbered."""
    global TARGET_NAME, FOREIGN_LINK, SELF_LINK
    TARGET_NAME = name
    FOREIGN_LINK = re.compile(r'\[([A-Z]{2,4})-R(\d+)\]\(([^)]*?' + re.escape(name) + r')#r(\d+)\)')
    SELF_LINK = re.compile(r'\[R(\d+)\]\(#r(\d+)\)')


def remap_paragraph(text: str, mapping: dict[int, int], spine: bool) -> str:
    """Move the references that point at the spine.

    In the spine itself that is self-links ([R7](#r7)) and bare self-references
    (R7, step tags). In every other document it is only the coded ones
    ([SCP-R7](...#r7), SCP-R7). A sibling's own bare R7 is its own rule, and
    remapping it renumbers a document that was not renumbered.
    """
    store: list[str] = []

    def hold(replacement: str) -> str:
        store.append(replacement)
        return f"\x00{len(store) - 1}\x00"

    def coded(m: re.Match) -> str:
        code, old, path = m.group(1), int(m.group(2)), m.group(3)
        new = mapping.get(old, old)
        # Rebuild from an explicit path group. A greedy rebuild is how the target
        # filename ends up doubled, which resolves in no renderer.
        return hold(f"[{code}-R{new}]({path}#r{new})")

    text = FOREIGN_LINK.sub(coded, text)
    if not spine:
        return re.sub(r'\x00(\d+)\x00', lambda m: store[int(m.group(1))], text)

    text = SELF_LINK.sub(lambda m: hold(f"[R{mapping.get(int(m.group(1)), int(m.group(1)))}](#r{mapping.get(int(m.group(2)), int(m.group(2)))})"), text)

    def bare(m: re.Match) -> str:
        old = int(m.group(1))
        return f"R{mapping[old]}" if old in mapping else m.group(0)

    # Never touch a line whose first character starts a heading: that number names
    # the requirement, and remapping it renames the rule instead of citing it.
    out = []
    for line in text.split("\n"):
        out.append(line if line.lstrip().startswith("#") else BARE_REF.sub(bare, line))
    return re.sub(r'\x00(\d+)\x00', lambda m: store[int(m.group(1))], "\n".join(out))


def doubled(text: str) -> int:
    return len(re.findall(re.escape(TARGET_NAME) + re.escape(TARGET_NAME), text))


def paragraphs(text: str) -> list[str]:
    return text.split("\n\n")


# ------------------------------------------------------------------------ main

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--before", required=True, help="spine file before the renumber")
    ap.add_argument("--after", required=True, help="spine file after the renumber")
    ap.add_argument("--design-dir", default="02-design")
    ap.add_argument("--snapshot-dir", help="the whole design tree before the renumber, for provenance")
    ap.add_argument("--threshold", type=float, default=0.97)
    ap.add_argument("--map", help="explicit old:new pairs, comma separated (22:25,23:26,...). "
                                 "Use it for a split renumber, where the auto-built map is not a bijection: "
                                 "the split rule's own citations are then resolved by hand.")
    ap.add_argument("--show", type=int, default=6, help="unresolved paragraphs to print per file")
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    set_target(os.path.basename(os.path.realpath(args.after)))
    old, new = rules(args.before), rules(args.after)
    if args.map:
        mapping = {int(k): int(v) for k, v in (pair.split(":") for pair in args.map.split(","))}
        weak = []
    else:
        mapping, weak = build_map(old, new, args.threshold)

    if not args.map and sorted(mapping.values()) != sorted(new):
        print("REFUSING: the pairing is not one-to-one over both numberings.")
        print("          A split is not a renumber: name the shift with --map and resolve the split rule by hand.")
        for o, n in sorted(mapping.items()):
            print(f"  old R{o} -> new R{n}")
        return 2

    print(f"map: {len(mapping)} rules, {len(weak)} pairing(s) below {args.threshold} similarity — read each:")
    for o, n, r in weak:
        print(f"  old R{o} -> new R{n} ({r})  {old[o][:64]!r}")
    print("\n  new<-old:", " ".join(f"R{n}<-R{o}" for o, n in sorted(mapping.items(), key=lambda kv: kv[1])), "\n")

    root = os.path.realpath(args.design_dir)
    spine_after = os.path.realpath(args.after)
    files = sorted(f for f in glob.glob(os.path.join(args.design_dir, "**", "*.md"), recursive=True)
                   if "_tools" not in f)

    # The tool writes only inside the tree it was given. A spine path outside
    # --design-dir is a typo or a stale copy, and writing to it once cost a
    # document: an extra pass of the map is invisible in the diff of a citation.
    if os.path.dirname(spine_after) != root and not spine_after.startswith(root + os.sep):
        sys.exit(f"REFUSING: --after ({args.after}) is not inside --design-dir ({args.design_dir}).\n"
                 f"         The spine is edited in place, inside the tree, or not at all.")
    if spine_after not in {os.path.realpath(f) for f in files}:
        sys.exit(f"REFUSING: --after ({args.after}) is not one of the documents found under {args.design_dir}.")

    aligned = unresolved = written = 0
    for f in files:
        current = open(f, encoding="utf-8").read()
        snap_path = os.path.join(args.snapshot_dir, os.path.relpath(f, args.design_dir)) if args.snapshot_dir else None
        snapshot = open(snap_path, encoding="utf-8").read() if snap_path and os.path.exists(snap_path) else None

        is_spine = os.path.realpath(f) == spine_after
        paras = paragraphs(current)
        # The requirements section is the numbering itself, and the author who
        # regrouped it renumbered its internal references in the same pass. Remapping
        # that slice maps it twice: a rule ends up citing the rule it used to be.
        lo = hi = -1
        if is_spine:
            for k, para in enumerate(paras):
                if para.startswith("## Requirements"):
                    lo = k
                elif lo >= 0 and para.startswith("## Proposed design"):
                    hi = k
                    break

        out: list[str] = []
        changed = 0
        report: list[str] = []
        for k, para in enumerate(paras):
            if is_spine and lo <= k < hi:
                out.append(para)
                continue
            remapped = remap_paragraph(para, mapping, spine=is_spine)
            if remapped == para:
                out.append(para)
                continue
            if snapshot is not None:
                # Provenance: a paragraph identical to the snapshot is stale and safe
                # to move. One that already equals its remapped form is done. Anything
                # else was edited by hand in the same pass and needs a human read.
                if para in paragraphs(snapshot):
                    out.append(remapped)
                    changed += 1
                elif para in {remap_paragraph(p, mapping, is_spine) for p in paragraphs(snapshot)}:
                    out.append(para)          # already aligned
                    aligned += 1
                else:
                    out.append(para)
                    report.append(para.strip().split("\n")[0][:140])
                    unresolved += 1
            else:
                if is_spine:
                    out.append(para)          # no provenance: never blind-map the spine's own running text
                    report.append(para.strip().split("\n")[0][:140])
                    unresolved += 1
                else:
                    out.append(remapped)
                    changed += 1

        text = "\n\n".join(out)
        if doubled(text):
            sys.exit(f"{f}: doubled path to {SPINE_NAME} — fix the rebuild before continuing")
        if changed:
            print(f"{f}: {changed} paragraph(s) would move" if not args.apply else f"{f}: {changed} moved")
        if report and args.show:
            print(f"{f}: {len(report)} paragraph(s) left for a human read:")
            for line in report[:args.show]:
                print(f"    ? {line}")
        if args.apply and text != current:
            assert os.path.realpath(f).startswith(root + os.sep), f"refusing to write outside {root}: {f}"
            open(f, "w", encoding="utf-8").write(text)
            written += 1

    print(f"\n{'applied' if args.apply else 'would apply'}: {written} file(s) written; "
          f"{aligned} paragraph(s) already aligned; {unresolved} left for a human read")
    if not args.apply:
        print("dry run — read the map, the weak pairings and the '?' lines, then re-run with --apply")
    else:
        print("then run: audit_scope_align.py, audit_citations.py, audit_figures.py, "
              "audit_step_assertions.py, audit_wires.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
