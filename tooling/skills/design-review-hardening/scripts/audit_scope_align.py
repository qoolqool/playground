#!/usr/bin/env python3
"""Audit alignment against the requirements spine, in both directions.

The other audits prove that an id exists. After a renumbering, every id exists
and many are wrong: a reference in the running text still names the rule that used to live at
that number. This script is the back-to-back pass for that state. It checks:

  1. the spine's own citations — display against anchor, and every bare R-number
     resolving to a rule that exists;
  2. self-references — a rule citing itself, which is what a renumber leaves
     behind when a cross-reference lands on its own heading;
  3. every other document's coded citations to the spine — path, anchor,
     display against anchor, and a doubled target filename;
  4. coverage — every rule asserted by at least one verification step, and every
     step carrying at least one tag;
  5. figure labels — the R-numbers drawn inside the delivered figures, checked
     against the rules that exist and against the caption that describes them.

    python3 audit_scope_align.py 02-design [--spine 00-programme-governance/01-production-scope.md]
                                            [--show 20]

Run from the directory that contains the design set.
"""
from __future__ import annotations

import argparse
import glob
import html
import os
import re
import sys

SPINE_DEFAULT = "00-programme-governance/01-production-scope.md"
RULE_HEAD = re.compile(r'^#{4,6} R(\d+)[ \t]*$', re.M)
SELF_LINK = re.compile(r'\[R(\d+)\]\(#r(\d+)\)')
BARE_REF = re.compile(r'(?<![-A-Za-z#/0-9])R(\d+)\b')
CODED_LINK = re.compile(r'\[([A-Z]{2,4})-R(\d+)\]\(([^)]+?\.md)#r(\d+)\)')
IMAGE = re.compile(r'!\[[^\]]*\]\((\.\./archify/[^)?]+)')
CAPTION = re.compile(r'^_Figure \d+\..*$', re.M)


def rules(path: str) -> dict[int, str]:
    text = open(path, encoding="utf-8").read()
    i = text.index("## Requirements")
    tail = text.find("## Proposed design", i)
    section = text[i: tail if tail != -1 else len(text)]
    parts = RULE_HEAD.split(section)
    return {int(parts[k]): " ".join(parts[k + 1].split()) for k in range(1, len(parts), 2)}


def regions(path: str):
    text = open(path, encoding="utf-8").read()
    i = text.index("## Requirements")
    j = text.find("## Proposed design", i)
    return text[:i], text[i:j], text[j:]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("design_dir")
    ap.add_argument("--spine", default=SPINE_DEFAULT)
    ap.add_argument("--show", type=int, default=12)
    args = ap.parse_args()

    spine_path = os.path.join(args.design_dir, args.spine)
    if not os.path.exists(spine_path):
        sys.exit(f"no spine at {spine_path}")
    known = rules(spine_path)
    head, mid, tail = regions(spine_path)
    # A document other designs cite is audited the same way: only the coded links
    # whose path names this file are checked against its numbering. Filtering on a
    # hardcoded scope filename validated every sibling's ids against the wrong rule set.
    target = os.path.basename(spine_path)

    issues: list[str] = []
    advisories: list[str] = []

    # 1. the spine's own citations
    body = head + tail
    for m in SELF_LINK.finditer(body):
        display, anchor = int(m.group(1)), int(m.group(2))
        if display != anchor:
            issues.append(f"spine: [R{display}](#r{anchor}) — display and anchor disagree")
        if anchor not in known:
            issues.append(f"spine: [R{display}](#r{anchor}) — no rule R{anchor}")

    # 2. self-references left by a renumber
    rule_parts = RULE_HEAD.split(mid)
    for k in range(1, len(rule_parts), 2):
        num, text = int(rule_parts[k]), rule_parts[k + 1]
        for m in re.finditer(r'\[R(\d+)\]\(#r\d+\)|(?<![-A-Za-z#/0-9])R(\d+)\b', text):
            cites = int(m.group(1) or m.group(2))
            if cites == num:
                line = text[max(0, m.start() - 60):m.start() + 12].replace("\n", " ")
                issues.append(f"R{num} cites itself at …{line.strip()[-60:]!r}")

    # every bare reference in the spine's running text resolves
    for m in BARE_REF.finditer(re.sub(r'\[[A-Z]{2,4}-R\d+\]\([^)]*\)', '', body)):
        num = int(m.group(1))
        if num not in known:
            ctx = body[max(0, m.start() - 50):m.start()].replace("\n", " ")
            issues.append(f"spine: bare R{num} resolves to no rule at …{ctx.strip()[-50:]!r}")

    # 3. every coded citation from every document
    doubled = 0
    for f in sorted(glob.glob(os.path.join(args.design_dir, "**", "*.md"), recursive=True)):
        if "_tools" in f:
            continue
        text = open(f, encoding="utf-8").read()
        doubled += len(re.findall(re.escape(target) + re.escape(target), text))
        for m in CODED_LINK.finditer(text):
            code, display, path, anchor = m.group(1), int(m.group(2)), m.group(3), int(m.group(4))
            if not path.endswith(target):
                continue
            if display != anchor:
                issues.append(f"{f}: [{code}-R{display}]({path}#r{anchor}) — display and anchor disagree")
            if anchor not in known:
                issues.append(f"{f}: [{code}-R{display}]({path}#r{anchor}) — no rule R{anchor}")
            if not os.path.exists(os.path.normpath(os.path.join(os.path.dirname(f), path))):
                issues.append(f"{f}: [{code}-R{display}] — path does not resolve: {path}")
    if doubled:
        issues.append(f"{doubled} doubled target path(s): a URL that names its file twice resolves nowhere")

    # 4. coverage: every rule asserted, every step tagged
    # the plan is only the list between its own heading and the rollout list
    start = tail.find("## Verification plan")
    stop = tail.find("## Rollout and migration")
    if start == -1:
        sys.exit("spine has no '## Verification plan' heading")
    plan_region = tail[start: stop if stop != -1 else len(tail)]
    plan = {int(m.group(1)): m.group(2)
            for m in re.finditer(r'^(\d+)\. (.+)$', plan_region, re.M)}
    assert_sets = {}
    for n, text in plan.items():
        tags = {int(x) for x in re.findall(r'(?<![A-Za-z0-9-])R(\d+)(?![0-9])', text)}
        assert_sets[n] = tags
        if not tags:
            advisories.append(f"step {n} carries no requirement tag")
    covered = {t for tags in assert_sets.values() for t in tags}
    for num in sorted(known):
        if num not in covered:
            issues.append(f"R{num} is asserted by no verification step")

    # 5. figure labels against the rules that exist and against their captions
    for image in IMAGE.finditer(head + tail):
        rel = image.group(1)
        art = os.path.normpath(os.path.join(os.path.dirname(spine_path), rel))
        page = re.sub(r'\.(png|jpg|jpeg|svg)$', '', art) + ".html"
        if not os.path.exists(page):
            continue
        raw = open(page, encoding="utf-8").read()
        visible = re.sub(r'<(script|style)[^>]*>.*?</\1>', '', raw, flags=re.S)
        visible = html.unescape(re.sub(r'<[^>]+>', ' ', visible))
        labels = {int(m.group(1))
                  for m in re.finditer(r'(?<![A-Za-z0-9+-])R(\d+)(?![0-9])', visible)}
        if not labels:
            continue
        unknown = sorted(l for l in labels if l not in known)
        if unknown:
            issues.append(f"{os.path.basename(page)} draws R{unknown} but the spine has no such rule")
        # the caption sits under its figure, so it is the first one after the image
        after = (head + tail)[image.end():]
        cap = CAPTION.findall(after)
        if cap:
            cited = {int(x) for x in re.findall(r'(?<![A-Za-z0-9-])R(\d+)(?![0-9])', cap[0])}
            if cited and cited != labels:
                missing = sorted(labels - cited)
                extra = sorted(cited - labels)
                if missing or extra:
                    advisories.append(
                        f"{os.path.basename(page)}: drawn {sorted(labels)}, caption says {sorted(cited)}"
                        f"{' — caption omits ' + str(missing) if missing else ''}"
                        f"{' — caption names ' + str(extra) if extra else ''}")

    for line in issues[: args.show]:
        print("ISSUE   ", line)
    if len(issues) > args.show:
        print(f"        … {len(issues) - args.show} more issue(s)")
    for line in advisories[: args.show]:
        print("advisory", line)
    if len(advisories) > args.show:
        print(f"        … {len(advisories) - args.show} more advisory(ies)")
    print(f"\n{len(known)} rules, {len(plan)} steps, issues: {len(issues)}, advisories: {len(advisories)}")
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
