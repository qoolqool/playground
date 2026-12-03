#!/usr/bin/env python3
"""Repo-level anonymity sweep for a public documentation tree.

Checks the working tree, image and HTML metadata, alt text and filenames, git
history, and commit identities against a deny-list kept outside the published
tree. The deny-list is the authoritative list of names, hosts, paths, tickets,
domains and tokens that must never appear.

Usage:
  anonymity_sweep.py ROOT --deny-list ../deny-list.txt
  anonymity_sweep.py ROOT --deny-list ../deny-list.txt --no-git

The script reports candidates for human review. It cannot prove anonymity.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import zlib
from dataclasses import dataclass, asdict
from pathlib import Path

SKIP_DIRS = {".git", ".archify", ".docs-review", "node_modules", "__pycache__"}
TEXT_EXT = {".md", ".txt", ".html", ".htm", ".svg", ".json", ".yml", ".yaml", ".css", ".js", ".py", ".sh", ".hcl", ".toml", ".xml", ".csv"}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"}
PERSONAL_MAIL = ("gmail.com", "yahoo.com", "hotmail.com", "outlook.com", "protonmail.com", "icloud.com")


@dataclass
class Finding:
    level: str
    code: str
    path: str
    line: int | None
    message: str


def add(findings, level, code, path, line, message, root):
    try:
        rel = str(Path(path).relative_to(root))
    except Exception:
        rel = str(path)
    findings.append(Finding(level, code, rel, line, message))


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def iter_files(root: Path):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".git"))
        for name in sorted(filenames):
            yield Path(dirpath) / name


def load_terms(path: Path, root: Path, findings):
    if not path.exists():
        add(findings, "error", "deny-list-missing", path, None, "deny-list file does not exist", root)
        return []
    if path.resolve().is_relative_to(root.resolve()):
        add(findings, "error", "deny-list-inside", path, None, "deny-list must live outside the published tree", root)
    terms = []
    for ln in read_text(path).splitlines():
        ln = ln.strip()
        if ln and not ln.startswith("#"):
            terms.append(ln)
    return terms


def png_text(path: Path) -> list[tuple[str, str]]:
    data = path.read_bytes()
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return []
    out = []
    pos = 8
    while pos + 8 <= len(data):
        length = int.from_bytes(data[pos:pos + 4], "big")
        typ = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + length]
        try:
            if typ == b"tEXt":
                key, _, val = chunk.partition(b"\x00")
                out.append((key.decode("latin-1", "ignore"), val.decode("latin-1", "ignore")))
            elif typ == b"zTXt":
                key, _, rest = chunk.partition(b"\x00")
                if rest:
                    raw = zlib.decompress(rest[1:])
                    out.append((key.decode("latin-1", "ignore"), raw.decode("latin-1", "ignore")))
            elif typ == b"iTXt":
                key, _, rest = chunk.partition(b"\x00")
                if len(rest) >= 2:
                    comp_flag = rest[0]
                    body = rest[2:]
                    _lang, _, body = body.partition(b"\x00")
                    _trans, _, body = body.partition(b"\x00")
                    if comp_flag:
                        body = zlib.decompress(body)
                    out.append((key.decode("latin-1", "ignore"), body.decode("utf-8", "ignore")))
            elif typ == b"eXIf":
                out.append(("eXIf", f"{len(chunk)} bytes of EXIF data"))
        except Exception:
            out.append((typ.decode("latin-1", "ignore"), f"{len(chunk)} bytes, undecoded"))
        pos += 12 + length
        if typ == b"IEND":
            break
    return out


def html_metadata(path: Path) -> list[tuple[str, str]]:
    text = read_text(path)
    head = re.search(r"<head\b[^>]*>(.*?)</head>", text, re.I | re.S)
    if head:
        text = head.group(1)
    out = []
    for m in re.finditer(r"<title[^>]*>(.*?)</title>", text, re.I | re.S):
        out.append(("title", re.sub(r"<[^>]+>", " ", m.group(1))))
    for m in re.finditer(r"<meta\b[^>]*>", text, re.I | re.S):
        tag = m.group(0)
        key = re.search(r"(?:name|property)=[\"']([^\"']+)[\"']", tag, re.I)
        val = re.search(r"content=[\"']([^\"']*)[\"']", tag, re.I)
        if key and val:
            out.append((key.group(1), val.group(1)))
    for m in re.finditer(r"<(?:desc|description)[^>]*>(.*?)</(?:desc|description)>", text, re.I | re.S):
        out.append(("description", re.sub(r"<[^>]+>", " ", m.group(1))))
    return out


def svg_metadata(path: Path) -> list[tuple[str, str]]:
    text = read_text(path)
    out = []
    for tag in ("title", "desc"):
        for m in re.finditer(rf"<{tag}[^>]*>(.*?)</{tag}>", text, re.I | re.S):
            out.append((tag, re.sub(r"<[^>]+>", " ", m.group(1))))
    if re.search(r"<metadata\b", text, re.I):
        out.append(("metadata", "SVG metadata element present"))
    return out


def git(root: Path, *args: str) -> tuple[int, str]:
    try:
        p = subprocess.run(["git", "-C", str(root), *args], text=True, capture_output=True, timeout=120)
        return p.returncode, p.stdout.strip()
    except Exception as exc:
        return 1, str(exc)


def check_git(root: Path, terms: list[str], findings, run_git: bool):
    if not run_git:
        return
    rc, out = git(root, "rev-parse", "--is-inside-work-tree")
    if rc != 0 or out != "true":
        add(findings, "warning", "git-absent", root, None, "not a git work tree, history not checked", root)
        return
    rc, out = git(root, "log", "--all", "--format=%an%x09%ae")
    ids = sorted(set(x for x in out.splitlines() if x.strip()))
    for ident in ids:
        if any(t.lower() in ident.lower() for t in terms):
            add(findings, "error", "git-identity-deny", root, None, f"deny-list term in commit identity: {ident}", root)
        if any(m in ident.lower() for m in PERSONAL_MAIL):
            add(findings, "warning", "git-personal-email", root, None, f"personal email in commit metadata: {ident}", root)
    if ids:
        add(findings, "info", "git-identities", root, None, "review commit identities: " + "; ".join(ids[:20]), root)
    for term in terms:
        rc, out = git(root, "log", "--all", "-S", term, "--oneline", "--", ".")
        if rc == 0 and out:
            add(findings, "error", "git-history-deny", root, None, f"term appears in history: {term} ({out.splitlines()[0]})", root)
    rc, out = git(root, "log", "--all", "--name-only", "--format=")
    for name in set(out.splitlines()):
        name = name.strip()
        if name and any(t.lower() in name.lower() for t in terms):
            add(findings, "error", "git-filename-deny", root, None, f"deny-list term in historical path: {name}", root)


def check_tree(root: Path, terms: list[str], findings):
    for path in iter_files(root):
        rel = str(path.relative_to(root))
        for term in terms:
            if term.lower() in rel.lower():
                add(findings, "error", "filename-deny", path, None, f"deny-list term in filename: {term}", root)
        suffix = path.suffix.lower()
        if suffix in TEXT_EXT:
            text = read_text(path)
            low = text.lower()
            for term in terms:
                if term.lower() in low:
                    line = low[:low.index(term.lower())].count("\n") + 1
                    add(findings, "error", "text-deny", path, line, f"deny-list term in text: {term}", root)
            for m in re.finditer(r"!\[([^\]]*)\]\(([^)]+)\)", text):
                blob = (m.group(1) + " " + m.group(2)).lower()
                for term in terms:
                    if term.lower() in blob:
                        line = text[:m.start()].count("\n") + 1
                        add(findings, "error", "alt-deny", path, line, f"deny-list term in alt text or image path: {term}", root)
        if suffix == ".png":
            for key, val in png_text(path):
                blob = f"{key} {val}".lower()
                for term in terms:
                    if term.lower() in blob:
                        add(findings, "error", "png-metadata-deny", path, None, f"deny-list term in PNG metadata: {term}", root)
                if key in {"Title", "Author", "Description", "Comment", "Software", "Creation Time"}:
                    add(findings, "warning", "png-metadata", path, None, f"PNG metadata present: {key}={val[:120]}", root)
        if suffix in {".html", ".htm", ".svg"}:
            meta = html_metadata(path) if suffix in {".html", ".htm"} else svg_metadata(path)
            for key, val in meta:
                blob = f"{key} {val}".lower()
                for term in terms:
                    if term.lower() in blob:
                        add(findings, "error", "html-metadata-deny", path, None, f"deny-list term in HTML/SVG metadata: {term}", root)
                if key in {"title", "author", "description"}:
                    add(findings, "warning", "html-metadata", path, None, f"HTML/SVG metadata present: {key}={val[:120]}", root)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root", nargs="?", default=".")
    ap.add_argument("--deny-list", required=True)
    ap.add_argument("--no-git", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    root = Path(args.root).resolve()
    deny = Path(args.deny_list).resolve()
    findings = []
    terms = load_terms(deny, root, findings)
    if not terms:
        add(findings, "error", "deny-list-empty", deny, None, "deny-list has no terms; the sweep would prove nothing", root)
    if terms:
        check_tree(root, terms, findings)
        check_git(root, terms, findings, not args.no_git)
    findings.sort(key=lambda f: ({"error": 0, "warning": 1, "info": 2}[f.level], f.path, f.line or 0))
    errors = sum(1 for f in findings if f.level == "error")
    warnings = sum(1 for f in findings if f.level == "warning")
    if args.json:
        print(json.dumps({"root": str(root), "errors": errors, "warnings": warnings,
                          "findings": [asdict(f) for f in findings]}, indent=2))
    else:
        for f in findings:
            loc = f"{f.path}:{f.line}" if f.line else f.path
            print(f"{f.level.upper():7} {loc}  [{f.code}] {f.message}")
        print(f"\n{errors} errors, {warnings} warnings, {len(findings)} findings")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
