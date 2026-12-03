#!/usr/bin/env python3
"""Mechanical checks for a public prototype documentation set.

The script reports candidates. It does not judge whether a claim is true, a
procedure is safe, or a diagram is legible. Run it first, then use the manual
checklist in references/checklist.md.

Usage:
  check_public_docs.py ROOT
  check_public_docs.py ROOT --index SUMMARY.md --index llms.txt --require-status
  check_public_docs.py ROOT --archify-dir archify --deny-list ../deny-list.txt
"""
from __future__ import annotations

import argparse
import ipaddress
import json
import os
import re
import sys
import urllib.parse
from dataclasses import dataclass, asdict
from pathlib import Path

SKIP_DIRS = {".git", ".archify", ".docs-review", "node_modules", "_imported", "__pycache__"}
TEXT_EXT = {".md", ".txt", ".html", ".htm", ".svg", ".json", ".yml", ".yaml", ".css", ".js", ".py", ".sh", ".hcl", ".toml", ".xml", ".csv"}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"}
SHELL_LANGS = {"bash", "sh", "shell", "zsh", "console", "fish", "powershell", "cmd", "ps1"}
ALLOWED_IPV4 = [ipaddress.ip_network(x) for x in (
    "192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24", "127.0.0.1/32",
)]
ALLOWED_IPV6 = [ipaddress.ip_network(x) for x in ("2001:db8::/32", "::1/128")]
ALLOWED_HOST_SUFFIX = (".example.com", ".example.net", ".example.org", ".example", ".invalid", ".test", ".localhost")
ALLOWED_HOSTS = {"example.com", "example.net", "example.org", "localhost", "127.0.0.1", "::1"}
PROPER = {
    "Archify", "WireGuard", "DCUtR", "QUIC", "ICE", "NAT", "TLS", "HTTP", "HTTPS",
    "API", "JSON", "YAML", "SQL", "CLI", "SDK", "MCP", "HTML", "PNG", "SVG", "PDF",
    "URL", "URI", "UUID", "IPv4", "IPv6", "TCP", "UDP", "DNS", "RTT", "MTU", "SLA",
    "TPS", "WAN", "LAN", "VPN", "SPOF", "SFU", "OFI", "RFI", "CA", "ID", "IP", "SNI",
    "ALPN", "RTO", "TTL", "CIDR", "Docker", "Linux", "macOS", "Windows", "Kubernetes",
    "Nomad", "Confluence", "GitLab", "GitHub", "README", "CHANGELOG",
}
TITLE_TLDS = r"(?:com|net|org|io|dev|ai|cloud|app|co|uk|my|sg|internal|local)"
LOWERCASE_BRANDS = {"libp2p", "eBPF", "iOS", "macOS", "npm", "pnpm", "systemd", "kubectl", "iptables", "nftables"}


@dataclass
class Finding:
    level: str
    code: str
    path: str
    line: int | None
    message: str


def add(findings: list[Finding], level: str, code: str, path: Path, line: int | None, message: str, root: Path):
    try:
        rel = str(path.relative_to(root))
    except ValueError:
        rel = str(path)
    findings.append(Finding(level, code, rel, line, message))


def iter_files(root: Path):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".git"))
        for name in sorted(filenames):
            yield Path(dirpath) / name


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def fence_spans(text: str):
    """Return fenced code blocks and a mask with fences blanked for prose checks."""
    lines = text.splitlines()
    spans = []
    in_fence = False
    start = 0
    lang = ""
    buf = []
    for i, line in enumerate(lines, 1):
        m = re.match(r"^\s*```\s*([A-Za-z0-9_+.-]*)", line)
        if m and not in_fence:
            in_fence = True
            start = i
            lang = m.group(1).lower()
            buf = []
            continue
        if in_fence and re.match(r"^\s*```\s*$", line):
            spans.append((start, i, lang, "\n".join(buf)))
            in_fence = False
            lang = ""
            buf = []
            continue
        if in_fence:
            buf.append(line)
    return spans, lines


def prose_text(text: str) -> str:
    spans, lines = fence_spans(text)
    masked = list(lines)
    for start, end, _, _ in spans:
        for i in range(start - 1, end):
            if 0 <= i < len(masked):
                masked[i] = ""
    return "\n".join(masked)


def line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


LINK_RE = re.compile(r"(!?)\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")


def links(text: str):
    for m in LINK_RE.finditer(text):
        yield bool(m.group(1)), m.group(2), m.group(3), line_of(text, m.start())


def slugify(heading: str) -> str:
    s = re.sub(r"\{#[^}]+\}", "", heading)
    s = re.sub(r"`([^`]*)`", r"\1", s)
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    s = s.strip().lower()
    s = re.sub(r"[^\w\s-]", "", s)
    s = re.sub(r"[\s_]+", "-", s)
    return s.strip("-")


def anchors(path: Path) -> set[str]:
    text = read_text(path)
    out = set(re.findall(r"<a\s+[^>]*(?:id|name)=\"([^\"]+)\"", text, re.I))
    out.update(re.findall(r"\{#([A-Za-z0-9_.:-]+)\}", text))
    seen: dict[str, int] = {}
    for line in text.splitlines():
        m = re.match(r"^(#{1,6})\s+(.*)$", line)
        if m:
            base = slugify(m.group(2))
            n = seen.get(base, 0)
            seen[base] = n + 1
            out.add(base if n == 0 else f"{base}-{n}")
    return out


def check_index(root: Path, pages: list[Path], index_files: list[Path], findings: list[Finding]):
    if not index_files:
        return
    page_set = {p.resolve() for p in pages}
    indexed: set[Path] = set()
    for idx in index_files:
        if not idx.exists():
            add(findings, "error", "index-missing", idx, None, "index file does not exist", root)
            continue
        text = read_text(idx)
        for _, _, target, line in links(text):
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            p = (idx.parent / urllib.parse.unquote(target.split("#")[0])).resolve()
            if p.suffix.lower() != ".md":
                continue
            if not p.exists():
                add(findings, "error", "index-target-missing", idx, line, f"index target does not exist: {target}", root)
                continue
            indexed.add(p)
    for p in pages:
        if p.resolve() not in indexed:
            add(findings, "error", "page-unindexed", p, 1, "page is not linked from any index", root)


def check_links(root: Path, files: list[Path], findings: list[Finding]):
    for path in files:
        text = read_text(path)
        for _, _, target, line in links(text):
            if target.startswith(("http://", "https://", "mailto:", "tel:")):
                continue
            raw_target, _, frag = target.partition("#")
            if not raw_target:
                target_path = path
            elif raw_target.startswith("/"):
                target_path = (root / urllib.parse.unquote(raw_target.lstrip("/"))).resolve()
            else:
                target_path = (path.parent / urllib.parse.unquote(raw_target)).resolve()
            if raw_target and not target_path.exists():
                add(findings, "error", "link-missing", path, line, f"local target does not exist: {target}", root)
                continue
            if frag and target_path.exists() and target_path.suffix.lower() == ".md":
                if frag not in anchors(target_path):
                    add(findings, "warning", "anchor-missing", path, line, f"anchor not found: {target}", root)


def check_style(root: Path, files: list[Path], findings: list[Finding]):
    for path in files:
        text = read_text(path)
        prose = prose_text(text)
        for pat, code, msg in [
            (r"[—–]", "em-dash", "em dash or en dash"),
            (r"[“”‘’]", "curly-quote", "curly quote"),
        ]:
            for m in re.finditer(pat, prose):
                add(findings, "error", code, path, line_of(prose, m.start()), msg, root)
        for m in re.finditer(r"\b(?:we|our|us|my|me)\b|\bI\b(?![/A-Za-z])", prose):
            add(findings, "warning", "first-person", path, line_of(prose, m.start()), f"first-person wording: {m.group(0)}", root)
        for line_no, line in enumerate(text.splitlines(), 1):
            m = re.match(r"^(#{1,6})\s+(.*)$", line)
            if not m:
                continue
            title = re.sub(r"\{#[^}]+\}", "", m.group(2)).strip()
            words = re.findall(r"[A-Za-z][A-Za-z0-9'’.-]*", title)
            if not words:
                continue
            if not words[0][0].isupper() and words[0] not in LOWERCASE_BRANDS:
                add(findings, "warning", "heading-case", path, line_no, f"heading does not start with a capital: {title}", root)
            for w in words[1:]:
                if w in PROPER or w.isupper():
                    continue
                if w[0].isupper():
                    add(findings, "warning", "heading-case", path, line_no, f"heading may be title case: {title}", root)
                    break


def check_shell(root: Path, files: list[Path], findings: list[Finding]):
    for path in files:
        text = read_text(path)
        spans, _ = fence_spans(text)
        for start, _, lang, body in spans:
            if lang in SHELL_LANGS:
                add(findings, "warning", "shell-fence", path, start,
                    "shell fence: confirm every line has a placeholder and no complete invocation would succeed", root)
            if lang in {"text", "ascii"} and re.search(r"─|│|┌|┐|└|┘|├|┤|┼", body):
                add(findings, "warning", "box-drawing", path, start,
                    "box-drawing characters in a text diagram: align the block or use Archify", root)


def allowed_ip(ip: ipaddress._BaseAddress) -> bool:
    if ip.version == 4:
        return any(ip in n for n in ALLOWED_IPV4)
    return any(ip in n for n in ALLOWED_IPV6)


def allowed_host(host: str) -> bool:
    host = host.lower().strip("[]")
    if host in ALLOWED_HOSTS:
        return True
    return any(host.endswith(s) for s in ALLOWED_HOST_SUFFIX)


def check_network(root: Path, files: list[Path], findings: list[Finding]):
    ipv4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
    ipv6 = re.compile(r"\b(?:[0-9A-Fa-f]{1,4}:){2,7}[0-9A-Fa-f]{0,4}\b")
    for path in files:
        text = read_text(path)
        for m in ipv4.finditer(text):
            try:
                ip = ipaddress.ip_address(m.group(0))
            except ValueError:
                continue
            if not allowed_ip(ip):
                add(findings, "error", "ip-nonreserved", path, line_of(text, m.start()), f"IP outside documentation ranges: {ip}", root)
        for m in ipv6.finditer(text):
            try:
                ip = ipaddress.ip_address(m.group(0))
            except ValueError:
                continue
            if not allowed_ip(ip):
                add(findings, "error", "ip-nonreserved", path, line_of(text, m.start()), f"IPv6 outside documentation ranges: {ip}", root)
        for m in re.finditer(r"https?://[^\s)>\"']+", text):
            host = (urllib.parse.urlsplit(m.group(0)).hostname or "").lower()
            if host and not allowed_host(host):
                add(findings, "warning", "url-host", path, line_of(text, m.start()), f"URL host outside reserved example namespaces: {host}", root)
        bare = re.compile(rf"(?<![\w@/])([a-z0-9](?:[a-z0-9-]{{0,61}}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{{0,61}}[a-z0-9])?)*\.{TITLE_TLDS})(?![\w-])", re.I)
        for m in bare.finditer(text):
            host = m.group(1).lower()
            if host.endswith((".md", ".png", ".html", ".svg", ".json")):
                continue
            if not allowed_host(host):
                add(findings, "warning", "hostname", path, line_of(text, m.start()), f"hostname outside reserved example namespaces: {host}", root)


def check_leftovers(root: Path, findings: list[Finding]):
    patterns = [
        re.compile(r"(^|/)candidate\.json$"),
        re.compile(r"\.finalize\.json$"),
        re.compile(r"\.browser-check\.json$"),
        re.compile(r"\.delivery\.json$"),
        re.compile(r"\.receipt\.json$"),
        re.compile(r"(^|/)receipts?($|/)"),
        re.compile(r"\.(log|raw|pcap|har)$", re.I),
        re.compile(r"(^|/)review-[^/]+/"),
    ]
    for path in iter_files(root):
        rel = str(path.relative_to(root))
        if any(p.search(rel) for p in patterns):
            add(findings, "error", "leftover", path, None, "authoring or review artifact in the published tree", root)


def check_archify(root: Path, files: list[Path], archify_dir: Path | None, findings: list[Finding]):
    if archify_dir is None:
        archify_dir = root / "archify"
    if archify_dir.exists():
        htmls = sorted(archify_dir.glob("*.html"))
        for html in htmls:
            for suffix in ("-light.png", "-dark.png"):
                png = html.with_name(html.stem + suffix)
                if not png.exists():
                    add(findings, "error", "archify-png-missing", html, None, f"missing {png.name}", root)
        for png in sorted(archify_dir.glob("*.png")):
            stem = re.sub(r"-(light|dark)$", "", png.stem)
            html = archify_dir / (stem + ".html")
            if not html.exists():
                add(findings, "error", "archify-html-missing", png, None, f"PNG has no matching HTML: {html.name}", root)
    for path in files:
        text = read_text(path)
        for line_no, line in enumerate(text.splitlines(), 1):
            if "archify/" not in line or "![" not in line:
                continue
            for _, alt, target, _ in links(line):
                if not target.startswith("archify/") or not target.endswith(("-light.png", "-dark.png")):
                    continue
                if not alt.strip():
                    add(findings, "error", "alt-empty", path, line_no, "image has empty alt text", root)
                stem = re.sub(r"-(light|dark)\.png$", "", target)
                html = stem + ".html"
                if not (path.parent / html).exists():
                    add(findings, "error", "archify-link-missing", path, line_no, f"image does not link to {html}", root)
            if re.search(r"!\[[^\]]*\]\(archify/[^)]+-(?:light|dark)\.png\)", line) and not re.search(r"\[!\[[^\]]*\]\([^)]+\)\]\([^)]+\.html\)", line):
                add(findings, "warning", "archify-bare-image", path, line_no, "archify PNG is not linked to its HTML", root)


def check_status(root: Path, files: list[Path], index_files: list[Path], findings: list[Finding]):
    skip = {p.resolve() for p in index_files}
    for path in files:
        if path.resolve() in skip:
            continue
        text = read_text(path)
        has_status = bool(re.search(r"\*\*Status\.\*\*|^Status\s*[:.]", text, re.M)) or bool(re.search(r"^status\s*:", text, re.M))
        has_rev = bool(re.search(r"\*\*Written against\.\*\*|Written against revision", text, re.I)) or bool(re.search(r"^revision\s*:", text, re.M))
        if not has_status:
            add(findings, "error", "status-missing", path, 1, "no visible page status", root)
        if not has_rev:
            add(findings, "error", "revision-missing", path, 1, "no written-against revision line", root)


def check_deny(root: Path, files: list[Path], deny: Path | None, findings: list[Finding]):
    if deny is None:
        return
    if not deny.exists():
        add(findings, "error", "deny-list-missing", deny, None, "deny-list file does not exist", root)
        return
    if deny.resolve().is_relative_to(root.resolve()):
        add(findings, "error", "deny-list-inside", deny, None, "deny-list must live outside the published tree", root)
    terms = [ln.strip() for ln in read_text(deny).splitlines() if ln.strip() and not ln.strip().startswith("#")]
    for path in files:
        text = read_text(path).lower()
        for term in terms:
            if term.lower() in text:
                add(findings, "error", "deny-term", path, None, f"deny-list term found: {term}", root)
        if any(term.lower() in str(path).lower() for term in terms):
            add(findings, "error", "deny-filename", path, None, f"deny-list term in filename: {path.name}", root)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root", nargs="?", default=".")
    ap.add_argument("--index", action="append", default=[], help="index file, repeatable")
    ap.add_argument("--archify-dir", default=None)
    ap.add_argument("--deny-list", default=None)
    ap.add_argument("--require-status", action="store_true", help="require visible status and written-against revision on every page")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    root = Path(args.root).resolve()
    if not root.exists():
        print(f"root does not exist: {root}", file=sys.stderr)
        return 2

    all_files = list(iter_files(root))
    md_files = [p for p in all_files if p.suffix.lower() == ".md"]
    text_files = [p for p in all_files if p.suffix.lower() in TEXT_EXT]
    index_files = [Path(x) if Path(x).is_absolute() else root / x for x in args.index]
    if not index_files:
        for name in ("SUMMARY.md", "llms.txt"):
            p = root / name
            if p.exists():
                index_files.append(p)

    index_set = {p.resolve() for p in index_files}
    pages = [p for p in md_files if p.resolve() not in index_set]
    findings: list[Finding] = []
    check_index(root, pages, index_files, findings)
    check_links(root, md_files, findings)
    check_style(root, md_files, findings)
    check_shell(root, md_files, findings)
    check_network(root, md_files, findings)
    check_leftovers(root, findings)
    arch_dir = None
    if args.archify_dir:
        arch_dir = Path(args.archify_dir)
        if not arch_dir.is_absolute():
            arch_dir = root / arch_dir
    check_archify(root, md_files, arch_dir, findings)
    if args.require_status:
        check_status(root, md_files, index_files, findings)
    check_deny(root, md_files, Path(args.deny_list) if args.deny_list else None, findings)

    findings.sort(key=lambda f: ({"error": 0, "warning": 1, "info": 2}[f.level], f.path, f.line or 0))
    errors = sum(1 for f in findings if f.level == "error")
    warnings = sum(1 for f in findings if f.level == "warning")
    if args.json:
        print(json.dumps({"root": str(root), "errors": errors, "warnings": warnings, "findings": [asdict(f) for f in findings]}, indent=2))
    else:
        for f in findings:
            loc = f"{f.path}:{f.line}" if f.line else f.path
            print(f"{f.level.upper():7} {loc}  [{f.code}] {f.message}")
        print(f"\n{errors} errors, {warnings} warnings, {len(findings)} findings")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
