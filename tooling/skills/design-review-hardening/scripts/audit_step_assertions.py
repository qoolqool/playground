#!/usr/bin/env python3
"""Count assertion clauses per verification step, and flag the bundled ones.

A step that carries several independent outcomes cannot attribute a failure,
cannot be cited precisely, and cannot be split later without a renumbering.
Reviewers ask for these splits one step per round; this lists them first.

Heuristic, not grammar. A high count is a prompt to read the step and decide:
an enumeration ("confirm a burn, a redemption and a refund are refused") is
one assertion with several members, not three. Read before splitting.

Also flags the refusal-plus-continuation shape: a step that both refuses an
operation and follows its continuation is a split candidate regardless of

A refusal's own payload is not a continuation: "retry-after" names the delay
the refusal carries, so it is excluded from the retry marker. A step whose only
retry is the delay inside the refusal is not a split candidate.
count, because its citation can only cover half of what the step does.

Usage:
    python3 audit_step_assertions.py <design-dir> [--show N] [--max-checks N]

Exit code 0 always: this is advisory.
"""
import re
import sys
import pathlib


def verification_steps(text):
    """Numbered lines inside the verification section, sub-headings included."""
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
        if level is not None:
            mm = re.match(r"^(\d+)\.\s+(.*)$", line)
            if mm:
                out.append((int(mm.group(1)), mm.group(2)))
    return out


def checks(body):
    """Count assertion clauses: each confirm and each semicolon-split."""
    confirms = len(re.findall(r"\bconfirm", body, re.I))
    semis = body.count(";")
    return confirms + semis


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    root = pathlib.Path(sys.argv[1])
    show = 12
    if "--show" in sys.argv:
        show = int(sys.argv[sys.argv.index("--show") + 1])
    max_checks = 4
    if "--max-checks" in sys.argv:
        max_checks = int(sys.argv[sys.argv.index("--max-checks") + 1])

    rows = []
    for p in sorted(root.rglob("*.md")):
        if "_tools" in p.parts or p.name.startswith("."):
            continue
        text = p.read_text(encoding="utf-8")
        code = re.search(r"^\s*[*_]Code:\s*([A-Z]{2,4})", text, re.M)
        if not code:
            continue
        for num, body in verification_steps(text):
            n = checks(body)
            refusal_then = bool(re.search(r"\brefus", body, re.I)) and bool(
                re.search(r"\bretry(?!-after)|\bthen\b", body, re.I))
            if n >= max_checks or refusal_then:
                rows.append((n, refusal_then, code.group(1), num, body))

    rows.sort(key=lambda r: (-r[0], r[2], r[3]))
    print(f"== steps with >= {max_checks} assertion clauses, or refusal plus continuation: {len(rows)}")
    for n, refusal_then, code, num, body in rows[:show]:
        tag = "  refusal+continuation" if refusal_then else ""
        print(f"  {code} step {num}: {n} checks{tag}  {body[:100]}...")
    by_doc = {}
    for n, _, code, _, _ in rows:
        by_doc[code] = by_doc.get(code, 0) + 1
    print("\nper document:", ", ".join(f"{k} {v}" for k, v in sorted(by_doc.items(), key=lambda x: -x[1])))
    if rows and len(rows) > show:
        print(f"\n({len(rows) - show} more not shown; raise --show to read them all)")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:
        import os
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        sys.exit(0)
