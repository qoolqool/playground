#!/usr/bin/env python3
"""Audit markdown tables for structural damage.

Inserting a value into a table row is the edit most likely to produce a silent
defect: an extra cell shifts every column after it, and a renderer shows the row
misaligned or drops a column. Nothing else in this skill's checks reads table
structure, so a malformed row survives every citation, figure and readiness
audit.

Checks, per table:
  1. every row has the same cell count as its header
  2. the separator row matches the header
  3. no row carries an empty extra cell

Usage:
    python3 audit_tables.py <design-dir>

Exit code 1 on any malformed table.
"""
import re
import sys
import pathlib


def cells(line):
    """Cell count for a pipe-delimited row, tolerating a missing edge pipe."""
    body = line.strip()
    if body.startswith("|"):
        body = body[1:]
    if body.endswith("|"):
        body = body[:-1]
    # a pipe inside a code span is literal, not a delimiter
    body = re.sub(r"`[^`]*`", lambda m: m.group(0).replace("|", "\x00"), body)
    return body.count("|") + 1


SEP = re.compile(r"^\s*\|?[\s:-]*-[\s:|-]*\|?\s*$")


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    root = pathlib.Path(sys.argv[1])
    problems = tables = 0

    for p in sorted(root.rglob("*.md")):
        if "_tools" in p.parts or p.suffix == ".bak":
            continue
        lines = p.read_text(encoding="utf-8").splitlines()
        block, start, in_table = [], 0, False

        def close():
            nonlocal block, start, tables, problems
            if len(block) < 2:
                block = []
                return
            header = cells(block[0])
            tables += 1
            if not SEP.match(block[1]):
                print(f"NO SEPARATOR  {p.name}:{start + 1}: table starts without a separator row")
                problems += 1
            for offset, row in enumerate(block):
                n = cells(row)
                if n != header:
                    print(f"CELL COUNT    {p.name}:{start + offset + 1}: {n} cells, header has {header} :: {row.strip()[:90]}")
                    problems += 1
            block = []

        for i, line in enumerate(lines, 1):
            if line.strip().startswith("|"):
                if not in_table:
                    in_table, start, block = True, i, []
                block.append(line)
            else:
                if in_table:
                    close()
                in_table = False
        if in_table:
            close()

    print(f"\ntables checked: {tables}")
    print(f"issues: {problems}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
