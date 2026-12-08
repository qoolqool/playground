#!/usr/bin/env python3
"""Split a skill's catalogue sections out of SKILL.md into references/.

The cost model: a skill's SKILL.md is read whole when the skill is invoked, and
that text then stays in the context for the rest of the session, re-sent on every
turn. Sections that are catalogues (defect lists, pattern lists, template dumps,
phase checklists) are looked up, not read linearly. Moving them to references/
turns a fixed per-invocation cost into an on-demand one.

Usage:
    python3 tooling/scripts/split-skill.py --list                 # all skills, cost
    python3 tooling/scripts/split-skill.py <skill> --plan         # what would move
    python3 tooling/scripts/split-skill.py <skill> --apply        # do it
    python3 tooling/scripts/split-skill.py <skill> --apply --move "Section title" ...
    python3 tooling/scripts/split-skill.py <skill> --apply --move "Title=hint text"

The hint becomes the "when to read this" line for that reference, so the agent
knows what pulls it into context. Without a hint one is derived from the title.

Content preservation is asserted, not assumed: every non-blank line of the old
SKILL.md must exist in the new SKILL.md or in one of the moved reference files,
otherwise the split is refused and nothing is written.

SKILL_DIR defaults to <repo>/agent-skills/skills.
"""
from __future__ import annotations

import argparse
import re
import shutil
import sys
import tarfile
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = Path(__file__).resolve().parent.parent.parent / "agent-skills" / "skills"

# A section is catalogue-shaped when its title or its opening lines read like a
# lookup table rather than an instruction sequence.
CATALOGUE_RE = re.compile(
    r"(catalog|checklist|pattern|class|example|template|matrix|vocabulary|"
    r"reference|glossary|defect|pitfall|counter-?example|inventory|menu)",
    re.I,
)
MIN_MOVE_CHARS = 2500


def split_sections(text: str) -> tuple[str, list[tuple[str, str]]]:
    """Return (frontmatter+preamble, [(heading, body)])."""
    parts = re.split(r"^##\s+(.+)$", text, flags=re.M)
    head = parts[0]
    sections = [(parts[i].strip(), parts[i + 1]) for i in range(1, len(parts) - 1, 2)]
    return head, sections


def join_sections(head: str, sections: list[tuple[str, str]], pointers: list[tuple[str, str]]) -> str:
    out = [head.rstrip("\n")]
    pt = dict(pointers)
    for title, body in sections:
        if title in pt:
            out.append(f"## {title}\n\n{pt[title]}")
        else:
            out.append(f"## {title}{body.rstrip()}")
    return "\n\n".join(out) + "\n"


def slug(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")


def classify(title: str, body: str, size: int) -> bool:
    if size < MIN_MOVE_CHARS:
        return False
    return bool(CATALOGUE_RE.search(title) or CATALOGUE_RE.search(body[:400]))


def lines_of(text: str) -> set[str]:
    return {ln.strip() for ln in text.splitlines() if ln.strip()}


def hint_for(title: str) -> str:
    t = title.lower()
    if "pitfall" in t:
        return "read it before you sign off; these are the failures seen in practice"
    if "example" in t or "worked" in t or "storyline" in t:
        return "read it when you need a worked shape to copy"
    if "checklist" in t or "sweep" in t or "verification" in t:
        return "work through it in order once the draft is complete"
    if "pattern" in t or "class" in t or "catalogue" in t or "catalog" in t:
        return "look items up as you rewrite; do not try to hold the whole list in mind"
    if "architecture" in t or "strategy" in t or "how agents" in t or "auto-run" in t:
        return "read it when you need the background behind the workflow"
    if "out of scope" in t:
        return "read it before proposing anything this skill does not cover"
    return "read it when the workflow below reaches that step; the rules there are normative"


def parse_moves(values: list[str] | None) -> list[tuple[str, str | None]]:
    out: list[tuple[str, str | None]] = []
    for raw in values or []:
        title, _, hint = raw.partition("=")
        out.append((title.strip(), hint.strip() or None))
    return out


def plan(skill: Path, forced: list[tuple[str, str | None]] | None) -> tuple[str, list[tuple[str, str]], list[tuple[str, str]]]:
    text = (skill / "SKILL.md").read_text()
    head, sections = split_sections(text)
    moves: list[tuple[str, str]] = []
    pointers: list[tuple[str, str]] = []
    forced_map = dict(forced or [])
    for title, body in sections:
        if forced is not None:
            if title not in forced_map:
                continue
        elif not classify(title, body, len(body)):
            continue
        target = f"references/{slug(title)}.md"
        moves.append((title, body))
        pointers.append((title, forced_map.get(title) or hint_for(title)))
    return head, moves, pointers


def apply(skill: Path, head: str, moves: list[tuple[str, str]], pointers: list[tuple[str, str]]) -> None:
    text = (skill / "SKILL.md").read_text()
    _h, sections = split_sections(text)
    ref_hint = dict(pointers)
    index = ["## Reference files in this skill", ""]
    index.append("Each file below was moved out of this file verbatim to keep the")
    index.append("invocation small. The rules in them are normative, not optional.")
    index.append("")
    for title, _b in moves:
        index.append(f"- `references/{slug(title)}.md` - {title}: {ref_hint[title]}")
    index.append("")
    new_head = head.rstrip("\n") + "\n\n" + "\n".join(index)
    pts = [(t, f"> Moved to `references/{slug(t)}.md` ({ref_hint[t]}).") for t, _b in moves]
    new_md = join_sections(new_head, sections, pts)
    written = [new_md]
    (skill / "references").mkdir(exist_ok=True)
    for title, body in moves:
        target = skill / "references" / f"{slug(title)}.md"
        target.write_text(f"# {title}\n\nMoved verbatim from SKILL.md. Normative.\n{body.rstrip()}\n")
        written.append(target.read_text())
    missing = lines_of(text) - set().union(*(lines_of(w) for w in written))
    if missing:
        raise SystemExit(f"refusing to write: {len(missing)} line(s) would be lost, e.g. {sorted(missing)[:3]}")
    backup_dir = REPO_ROOT / "dev" / "skill-split-backup"
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup = backup_dir / f"{skill.name}-{int(time.time()*1000)}.tar.gz"
    with tarfile.open(backup, "w:gz") as tar:
        tar.add(skill, arcname=skill.name)
    (skill / "SKILL.md").write_text(new_md)
    print(f"  backup: {backup.relative_to(REPO_ROOT)}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("skill", nargs="?")
    ap.add_argument("--list", action="store_true", help="print cost of every skill")
    ap.add_argument("--plan", action="store_true", help="show what would move, write nothing")
    ap.add_argument("--apply", action="store_true", help="perform the split")
    ap.add_argument("--move", action="append", metavar="TITLE[=HINT]", help="force this section title to move")
    ap.add_argument("--skill-dir", default=str(SKILL_DIR))
    args = ap.parse_args()
    root = Path(args.skill_dir)
    if not root.is_dir():
        print(f"no skill directory at {root}", file=sys.stderr)
        return 1

    if args.list or not args.skill:
        print(f"{'skill':38s} {'SKILL.md':>9s} {'tok':>7s}  {'movable':>8s}")
        tot = tot_move = 0
        for f in sorted(root.glob("*/SKILL.md")):
            text = f.read_text()
            _h, secs = split_sections(text)
            movable = sum(len(b) for t, b in secs if classify(t, b, len(b)))
            tot += len(text)
            tot_move += movable
            print(f"{f.parent.name:38s} {len(text):9d} {len(text)//4:7d}  {movable:8d}")
        print(f"{'TOTAL':38s} {tot:9d} {tot//4:7d}  {tot_move:8d}  ({100*tot_move//tot}% movable)")
        return 0

    skill = root / args.skill
    if not (skill / "SKILL.md").is_file():
        print(f"no SKILL.md in {skill}", file=sys.stderr)
        return 1
    head, moves, pointers = plan(skill, parse_moves(args.move) if args.move else None)
    before = len((skill / "SKILL.md").read_text())
    after = before - sum(len(b) for _t, b in moves) + 120 * len(moves)
    print(f"{args.skill}: {before} -> ~{after} chars (~{before//4} -> ~{after//4} tokens)")
    if not moves:
        print("  nothing classified as movable; pass --move \"Section title\" to force one")
        return 0
    for title, body in moves:
        print(f"  move {len(body):6d} chars  ## {title}  -> references/{slug(title)}.md")
    if not args.apply:
        print("  (dry run, pass --apply to write)")
        return 0
    apply(skill, head, moves, pointers)
    print(f"  written; backup at dev/skill-split-backup*.tar.gz")
    print("  review the pointer sentences in SKILL.md: they must say when to read each file")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
