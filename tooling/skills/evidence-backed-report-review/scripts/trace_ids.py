#!/usr/bin/env python3
"""Trace identifiers, grades, verdicts, counts and figures between a report and
its evidence register (both markdown).

The output is a list of candidates for a human to confirm, not verdicts.

Default identifier scheme (override with options):
  run records     W-01, L-12, B-03, Q-02   (letter, hyphen, two digits)
  contradictions  C1 .. C99
  defects         D1 .. D99
  findings        F1 .. F99  (defined in the report's own tables)

Usage:
  trace_ids.py report.md register.md
  trace_ids.py report.md register.md --grep "26 ms" --grep "54x"
  trace_ids.py report.md register.md --run-prefixes WLBQ --finding-prefix F
"""
import argparse
import re
import sys
from collections import Counter

NUM_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
    "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17,
    "eighteen": 18, "nineteen": 19, "twenty": 20,
}
GRADE_RANK = {"A": 0, "B": 1, "C": 2, "D": 3}
LIMITED_VERDICTS = {"invalid", "withdrawn", "not exercised"}


def parse_tables(text):
    """Return a list of (header, body_rows, first_line_number)."""
    tables, cur, start = [], [], 0
    for i, line in enumerate(text.splitlines(), 1):
        if line.strip().startswith("|"):
            if not cur:
                start = i
            cur.append(line)
        else:
            if cur:
                tables.append((cur, start))
                cur = []
    if cur:
        tables.append((cur, start))
    out = []
    for lines, start in tables:
        rows = [[c.strip() for c in l.strip().strip("|").split("|")] for l in lines]
        if len(rows) < 2:
            continue
        sep = re.fullmatch(r"[\s:\-|]+", lines[1].strip())
        body = rows[2:] if sep else rows[1:]
        out.append((rows[0], body, start))
    return out


def load_register(text, id_re):
    rows, verdict_defs = {}, set()
    for header, body, _ in parse_tables(text):
        h = [x.lower() for x in header]
        if h[:2] == ["verdict", "meaning"]:
            verdict_defs = {r[0].lower() for r in body if r}
            continue
        for r in body:
            if not r or not id_re.fullmatch(r[0]):
                continue
            rec = {"id": r[0], "text": " | ".join(r[1:])}
            for name in ("grade", "verdict", "campaign", "question"):
                if name in h and h.index(name) < len(r):
                    rec[name] = r[h.index(name)]
            rows[r[0]] = rec
    return rows, verdict_defs


def report_findings(text, fprefix, run_re):
    """Return [(finding_id, evidence_cell)] from tables with ID and Evidence columns."""
    found = []
    for header, body, _ in parse_tables(text):
        h = [x.lower() for x in header]
        if "id" in h and "evidence" in h:
            ei = h.index("evidence")
            for r in body:
                if r and re.fullmatch(rf"{fprefix}\d+", r[0]) and ei < len(r):
                    found.append((r[0], r[ei]))
    return found


def first_lines(text, pattern):
    """Map each match of pattern to the first line number it appears on."""
    seen = {}
    for i, line in enumerate(text.splitlines(), 1):
        for m in re.finditer(pattern, line):
            seen.setdefault(m.group(0), i)
    return seen


def section(title):
    print(f"\n## {title}\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("report")
    ap.add_argument("register")
    ap.add_argument("--run-prefixes", default="WLBQ", help="letters used for run records (default WLBQ)")
    ap.add_argument("--finding-prefix", default="F")
    ap.add_argument("--contradiction-prefix", default="C")
    ap.add_argument("--defect-prefix", default="D")
    ap.add_argument("--grep", action="append", default=[], help="string to locate in the report (repeatable)")
    args = ap.parse_args()

    report = open(args.report, encoding="utf-8").read()
    register = open(args.register, encoding="utf-8").read()

    run = rf"[{args.run_prefixes}]-\d{{2}}"
    cid = rf"{args.contradiction_prefix}\d{{1,3}}"
    did = rf"{args.defect_prefix}\d{{1,3}}"
    any_id = rf"\b(?:{run}|{cid}|{did})\b"
    run_re, any_re = re.compile(run), re.compile(any_id)

    rows, verdict_defs = load_register(register, re.compile(rf"(?:{run}|{cid}|{did})"))
    runs = {k: v for k, v in rows.items() if run_re.fullmatch(k)}
    cs = {k for k in rows if re.fullmatch(cid, k)}
    ds = {k for k in rows if re.fullmatch(did, k)}

    print("# Trace report")
    print(f"\nRegister: {len(runs)} run records, {len(cs)} contradictions, {len(ds)} defects.")
    by_prefix = Counter(k[0] for k in runs)
    print("Runs by prefix: " + ", ".join(f"{p}={n}" for p, n in sorted(by_prefix.items())))

    # 1. Identifiers cited in the report but not defined in the register
    section("1. Identifiers cited in the report but not defined in the register")
    cited = first_lines(report, any_id)
    missing = sorted(k for k in cited if k not in rows)
    for k in missing:
        print(f"- {k} (first at report line {cited[k]})")
    if not missing:
        print("None.")

    # 2. Register rows never cited by the report
    section("2. Register rows never cited by the report (informational)")
    unused = sorted(k for k in rows if k not in cited)
    print(", ".join(unused) if unused else "None.")

    # 3. Finding evidence vs register grade and verdict
    section("3. Finding evidence cells against register grade and verdict")
    ev_re = re.compile(rf"((?:{run})(?:\s*,\s*(?:{run}))*)\s*\(([A-D])\)")
    finds = report_findings(report, args.finding_prefix, run_re)
    flagged = 0
    for fid, cell in finds:
        cited_runs = run_re.findall(cell)
        for r in cited_runs:
            rec = runs.get(r)
            if rec is None:
                print(f"- {fid}: cites {r}, which has no register row")
                flagged += 1
                continue
            verdict = rec.get("verdict", "").lower()
            if verdict in LIMITED_VERDICTS:
                print(f"- {fid}: cites {r}, whose verdict is {rec.get('verdict')}")
                flagged += 1
        for m in ev_re.finditer(cell):
            group, fgrade = m.group(1), m.group(2)
            grades = [runs[r].get("grade", "") for r in run_re.findall(group) if r in runs]
            grades = [g for g in grades if g in GRADE_RANK]
            if not grades:
                continue
            worst = max(grades, key=lambda g: GRADE_RANK[g])
            if fgrade != worst:
                kind = "finding grade is better than the worst cited run" if GRADE_RANK[fgrade] < GRADE_RANK[worst] else "finding grade is lower than the cited run"
                print(f"- {fid}: finding grade ({fgrade}) vs register ({', '.join(grades)}) for {group}: {kind}")
                flagged += 1
    if not flagged:
        print("None." if finds else "No finding tables with ID and Evidence columns were found.")

    # 4. Topic check helper: print question beside each finding's cited run
    section("4. Cited run's question, for the topic check (read these)")
    for fid, cell in finds:
        for r in dict.fromkeys(run_re.findall(cell)):
            q = runs.get(r, {}).get("question", "")
            if q:
                print(f"- {fid} -> {r}: {q}")

    # 5. Stated counts against actual counts
    section("5. Stated counts in the report against the register")
    noun_actual = {
        "defects": len(ds), "defect": len(ds),
        "disagreements": len(cs), "contradictions": len(cs),
        "run records": len(runs),
    }
    words = "|".join(NUM_WORDS)
    pat = re.compile(rf"\b(\d+|{words})\s+(?:such\s+)?(defects|disagreements|contradictions|run records)\b", re.I)
    any_hit = False
    for i, line in enumerate(report.splitlines(), 1):
        for m in pat.finditer(line):
            n = m.group(1).lower()
            stated = int(n) if n.isdigit() else NUM_WORDS[n]
            noun = m.group(2).lower()
            actual = noun_actual[noun]
            flag = "OK" if stated == actual else "MISMATCH"
            print(f"- line {i}: \"{m.group(0)}\" stated {stated}, register {actual} [{flag}]")
            any_hit = True
    if not any_hit:
        print("No count phrases matched. Compare per-track counts by hand against the summary above.")

    # 6. Register internal consistency
    section("6. Register internal consistency")
    issues = 0
    for k, rec in rows.items():
        verdict = rec.get("verdict", "").lower()
        grade = rec.get("grade", "")
        if verdict and verdict_defs and verdict not in verdict_defs:
            print(f"- {k}: verdict \"{rec['verdict']}\" is not in the verdict definitions")
            issues += 1
        if verdict in LIMITED_VERDICTS and grade not in ("C", "D", ""):
            print(f"- {k}: verdict {rec['verdict']} but grade {grade}")
            issues += 1
        if grade == "D" and verdict and verdict != "not run":
            print(f"- {k}: grade D but verdict {rec['verdict']}")
            issues += 1
        if verdict == "not run" and grade not in ("D", ""):
            print(f"- {k}: verdict Not run but grade {grade}")
            issues += 1
    for d in sorted(ds):
        refs = [k for k, rec in rows.items() if k != d and re.search(rf"\b{d}\b", rec["text"])]
        if not refs:
            print(f"- {d}: no other register row cites this defect")
            issues += 1
    if verdict_defs:
        dist = Counter(rec.get("verdict", "") for rec in runs.values())
        print("\nVerdicts in use: " + ", ".join(f"{v}={n}" for v, n in sorted(dist.items())))
    if not issues:
        print("None.")

    # 7. Figures in the report that appear nowhere in the register
    section("7. Figures in the report with no match in the register (candidates)")
    fig = r"\b\d{1,3}(?:,\d{3})+\b|\b\d+ of \d+\b|\b\d+(?:\.\d+)?\s?(?:ms|Gbit/s|Mbit/s|kbit/s)\b"
    norm = lambda s: re.sub(r"\s+", "", s.lower())
    reg_norm = norm(register)
    figs = first_lines(report, fig)
    orphans = [(v, k) for k, v in figs.items() if norm(k) not in reg_norm]
    for line, k in sorted(orphans):
        print(f"- \"{k}\" (report line {line})")
    if not orphans:
        print("None.")
    print("\nSome of these are legitimate conversions (4,385 ms as 4.4 seconds) or constants. Confirm each.")

    # 8. Requested searches
    if args.grep:
        section("8. Requested searches in the report")
        lines = report.splitlines()
        for needle in args.grep:
            hits = [i for i, l in enumerate(lines, 1) if needle.lower() in l.lower()]
            print(f"- \"{needle}\": " + (", ".join(f"line {i}" for i in hits) if hits else "no occurrences"))
            for i in hits[:6]:
                print(f"    {i}: {lines[i-1].strip()[:140]}")


if __name__ == "__main__":
    sys.exit(main())
