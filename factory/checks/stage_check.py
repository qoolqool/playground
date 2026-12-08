#!/usr/bin/env python3
"""ICM stage gate.

One gate per stage. A gate reads the stage's output, decides pass / fail / skip,
writes `check.md` beside the stage contract, and exits non-zero when the stage
must not hand off.

    python3 factory/checks/stage_check.py knowledge 20_validate
    python3 factory/checks/stage_check.py --status          # all sequences
    python3 factory/checks/stage_check.py --status knowledge

Exit codes: 0 pass, 1 fail, 2 skip. `check.md` line 1 is the same word, so a
pipeline script can read the file and a human can read it too.

Gates are read-only apart from the two files they write (`check.md` and, for
20_validate, `output/validate-report.md`). A gate never repairs an entry, never
runs an indexer and never submits anything.
"""
from __future__ import annotations

import argparse
import datetime
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Callable

DEFAULT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PROJECT = Path("/workspace")
RESERVED_FILENAMES = {"index.md", "log.md"}
EXIT = {"pass": 0, "fail": 1, "skip": 2}

Gate = Callable[[Path, Path], tuple[str, str, list[str]]]


def now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def rel(root: Path, path: Path) -> str:
    try:
        return str(path.relative_to(root))
    except ValueError:
        return str(path)


# --------------------------------------------------------------------------
# shared readers
# --------------------------------------------------------------------------

def load_type_map(root: Path) -> dict[str, str]:
    """Read the checked type -> directory table from the vocabularies file."""
    path = root / "factory" / "vocabularies" / "knowledge-types.md"
    mapping: dict[str, str] = {}
    if not path.is_file():
        return mapping
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) < 2:
            continue
        folder = cells[1].strip("`")
        if not folder.endswith("/"):
            continue
        kind = cells[0].strip("`")
        if not kind:
            continue
        mapping[kind] = folder.rstrip("/")
    return mapping


def kb_paths_module(root: Path):
    """Import the shared path resolver, or None when it is not reachable.

    The resolver owns the one rule about which context owns the product. If it is
    missing, gates fall back to the baseline root so a checkout without
    `tooling/scripts/` still fails loudly rather than silently validating nothing.
    """
    scripts = root / "tooling" / "scripts"
    if not (scripts / "kb_paths.py").is_file():
        return None
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    import kb_paths  # noqa: PLC0415 - resolved at call time against --root

    return kb_paths


def context_root(root: Path) -> Path:
    """Where the product lives: the mounted project, else the baseline."""
    module = kb_paths_module(root)
    if module is None:
        return root
    return module.context_root(baseline=root)


def kb_root(root: Path) -> Path:
    return context_root(root) / "knowledgebase"


def bundle_entries(root: Path) -> list[Path]:
    """Every OKF concept document in this context's knowledgebase."""
    bundle = kb_root(root)
    if not bundle.is_dir():
        return []
    return sorted(
        p for p in bundle.rglob("*.md") if p.name not in RESERVED_FILENAMES
    )


def read_frontmatter(path: Path) -> dict:
    text = path.read_text(encoding="utf-8", errors="ignore")
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    if end == -1:
        return {}
    import yaml  # noqa: PLC0415 - optional dependency, fail at use not import

    try:
        data = yaml.safe_load(text[3:end])
    except yaml.YAMLError:
        return {}
    return data if isinstance(data, dict) else {}


def target_okf_version(root: Path) -> str | None:
    """The version this pipeline targets, from factory/okf/version.txt."""
    path = root / "factory" / "okf" / "version.txt"
    if not path.is_file():
        return None
    version = path.read_text(encoding="utf-8").strip()
    return version or None


def declared_okf_version(bundle: Path) -> str | None:
    """The version a bundle declares in its root index.md frontmatter."""
    index = bundle / "index.md"
    if not index.is_file():
        return None
    text = index.read_text(encoding="utf-8", errors="ignore")
    if not text.startswith("---"):
        return None
    end = text.find("\n---", 3)
    if end == -1:
        return None
    match = re.search(r"^okf_version:\s*[\"']?([^\"'\s]+)", text[3:end], re.M)
    return match.group(1) if match else None


def parse_key_values(path: Path) -> dict[str, str]:
    """Read `- key: value` lines from a receipt. Later keys overwrite earlier."""
    out: dict[str, str] = {}
    if not path.is_file():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped.startswith("- ") or ": " not in stripped:
            continue
        key, _, value = stripped[2:].partition(": ")
        out[key.strip()] = value.strip()
    return out


def parse_manifest_entries(path: Path) -> list[str]:
    """Read the `## Entries` list of a distill manifest."""
    if not path.is_file():
        return []
    entries: list[str] = []
    in_entries = False
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped.startswith("## "):
            in_entries = stripped.lower().startswith("## entries")
            continue
        if in_entries and stripped.startswith("- "):
            candidate = stripped[2:].strip()
            if candidate and not candidate.startswith("knowledgebase/"):
                return []
            entries.append(candidate)
    return [entry for entry in entries if entry]


def indexing_enabled() -> bool:
    return os.environ.get("DISTILL_INDEX_ENABLED", "0").strip() == "1"


def mounted_project(root: Path) -> Path | None:
    """The mounted project, or None when /workspace is the baseline itself."""
    project = Path(os.environ.get("ICM_PROJECT_DIR", str(DEFAULT_PROJECT)))
    if not project.is_dir():
        return None
    try:
        if project.resolve() == root or os.path.samefile(project, root):
            return None
    except OSError:
        return None
    return project


# --------------------------------------------------------------------------
# gates
# --------------------------------------------------------------------------

def gate_distill(root: Path, stage: Path) -> tuple[str, str, list[str]]:
    manifest = stage / "output" / "distill-manifest.md"
    if not manifest.is_file():
        return "fail", f"no manifest at {rel(root, manifest)}", [
            "write one from factory/templates/distill-manifest.md",
        ]

    entries = parse_manifest_entries(manifest)
    if not entries:
        return "fail", "manifest lists no entries under '## Entries'", [
            "an entry per line, prefixed '- ', starting with knowledgebase/",
            "if this run produced nothing, say so in '## Skipped' instead",
        ]

    context = context_root(root)
    index_path = kb_root(root) / "index.md"
    index_text = index_path.read_text(encoding="utf-8") if index_path.is_file() else ""
    bundle = kb_root(root)

    details: list[str] = [f"context: {context}"]
    missing: list[str] = []
    unlinked: list[str] = []
    for entry in entries:
        target = context / entry
        if not target.is_file():
            missing.append(entry)
            continue
        try:
            linked_as = target.relative_to(bundle).as_posix()
        except ValueError:
            linked_as = target.name
        if f"({linked_as})" not in index_text and f"({target.name})" not in index_text:
            unlinked.append(entry)

    if missing:
        details.append("listed but absent in " + str(context) + ": " + ", ".join(missing))
    if unlinked:
        details.append("present but not linked from " + rel(root, index_path) + ": " + ", ".join(unlinked))
    if missing or unlinked:
        return "fail", f"{len(entries)} entries recorded, {len(missing)} absent, {len(unlinked)} unlinked", details

    return "pass", f"{len(entries)} entries recorded, present, and linked from index.md", details


def split_frontmatter(text: str) -> tuple[str | None, str]:
    """Return (frontmatter text, body). None when the file has no block.

    OKF v0.3 §4: the file must start with a line that is exactly `---`, and the
    block ends at the next such line. A file without one is not a concept
    (§3.2), not a malformed document.
    """
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, text
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            return "\n".join(lines[1:index]), "\n".join(lines[index + 1:])
    return None, text


RFC3339 = re.compile(
    r"^\d{4}-\d{2}-\d{2}"                      # full-date
    r"(?:[Tt ]\d{2}:\d{2}:\d{2}(?:\.\d+)?"
    r"(?:[Zz]|[+-]\d{2}:\d{2}))?$"              # date-time with an offset
)
STATUS_VALUES = {"draft", "stable", "deprecated"}
PATH_FIELDS = ("resource", "computation", "superseded_by")
PATH_MAP_FIELDS = ("executor", "attester")


def timestamp_problem(value: object) -> str | None:
    """§5: RFC 3339 date-time with an offset, or a date only (start of day UTC)."""
    if hasattr(value, "isoformat"):
        text = value.isoformat()
        if "T" in text and not (text.endswith("Z") or "+" in text or "-" in text[10:]):
            return "date-time without a UTC offset"
        return None
    if not isinstance(value, str):
        return "not a string or YAML timestamp"
    if not RFC3339.match(value.strip()):
        return "not RFC 3339 (date-time with offset, or date only)"
    return None


def iter_bundle(bundle: Path):
    """Classify bundle files per §3.2: concepts, non-concepts, malformed."""
    concepts, others, malformed = [], [], []
    for path in sorted(bundle.rglob("*.md")):
        parts = path.relative_to(bundle).parts
        if any(part.startswith(".") for part in parts):
            continue                                   # §3.2: dot-paths excluded
        if path.name in RESERVED_FILENAMES:
            continue                                   # §3.1: never concepts
        text = path.read_text(encoding="utf-8", errors="ignore")
        fm_raw, _body = split_frontmatter(text)
        if fm_raw is None:
            others.append((path, "no frontmatter"))
            continue
        try:
            import yaml  # noqa: PLC0415

            meta = yaml.safe_load(fm_raw)
        except Exception as exc:  # noqa: BLE001 - any YAML error is a conformance error
            malformed.append((path, f"frontmatter does not parse: {exc}"))
            continue
        if not isinstance(meta, dict):
            malformed.append((path, "frontmatter is not a YAML mapping"))
            continue
        if not str(meta.get("type") or "").strip():
            others.append((path, "no type"))
            continue
        concepts.append((path, meta))
    return concepts, others, malformed


def gate_validate(root: Path, stage: Path) -> tuple[str, str, list[str]]:
    bundle = kb_root(root)
    if not bundle.is_dir():
        return "fail", f"no knowledgebase at {bundle}", [
            "baseline: create knowledgebase/ and index.md",
            "project: run project-setup 10_scaffold, which writes the skeleton",
        ]

    type_map = load_type_map(root)
    concepts, others, malformed = iter_bundle(bundle)

    errors: list[str] = []
    warnings: list[str] = []

    # Bundle version (§8.1, §12)
    target = target_okf_version(root)
    declared = declared_okf_version(bundle)
    if target is None:
        errors.append("factory/okf/version.txt is missing")
    elif declared is None:
        errors.append(
            f"{rel(root, bundle)}/index.md does not declare okf_version (target {target})"
        )
    elif declared != target:
        errors.append(
            f"bundle declares okf_version {declared}, factory/okf/version.txt says {target}"
        )
    index_meta = read_frontmatter(bundle / "index.md") if (bundle / "index.md").is_file() else {}
    for key in ("title", "description"):
        if not str(index_meta.get(key) or "").strip():
            warnings.append(f"bundle index.md has no {key} (§8.1 recommends it)")

    for path, why in malformed:
        errors.append(f"{rel(root, path)}: {why}")
    for path, why in others:
        warnings.append(f"{rel(root, path)}: not a concept ({why}), skipped")

    for path, meta in concepts:
        where = rel(root, path)
        kind = str(meta.get("type", "")).strip()

        # This pipeline's own requirements, on top of OKF conformance.
        for key in ("title", "description"):
            if not str(meta.get(key) or "").strip():
                warnings.append(f"{where}: no {key}")
        status = str(meta.get("status") or "").strip()
        if not status:
            errors.append(f"{where}: missing status")
        elif status not in STATUS_VALUES:
            # §5.4: an unknown status is not stable. Advisory, because §11.2 keeps
            # unknown vocabulary values rather than rejecting them.
            warnings.append(f"{where}: status {status!r} is not one of {sorted(STATUS_VALUES)}")

        generated = meta.get("generated")
        if not isinstance(generated, dict) or not str(generated.get("by") or "").strip():
            errors.append(f"{where}: missing generated.by")

        expected = type_map.get(kind)
        if expected and path.parent.name != expected:
            errors.append(f"{where}: type {kind} belongs in {expected}/")

        # Timestamps (§5): every timestamp-valued key is RFC 3339.
        stamps: list[tuple[str, object]] = []
        if isinstance(generated, dict) and "at" in generated:
            stamps.append(("generated.at", generated["at"]))
        verified = meta.get("verified")
        events = verified if isinstance(verified, list) else ([verified] if verified else [])
        for number, event in enumerate(events, 1):
            if isinstance(event, dict) and "at" in event:
                stamps.append((f"verified[{number}].at", event["at"]))
        if "stale_after" in meta:
            stamps.append(("stale_after", meta["stale_after"]))
        for source in meta.get("sources") or []:
            if isinstance(source, dict) and "last_modified" in source:
                stamps.append(("sources[].last_modified", source["last_modified"]))
        for key, value in stamps:
            problem = timestamp_problem(value)
            if problem:
                errors.append(f"{where}: {key} {problem}")

        # Attested Computation (§10.2, §10.3)
        if kind == "Attested Computation":
            if not str(meta.get("runtime") or "").strip():
                warnings.append(f"{where}: Attested Computation without runtime is not attestable")
            if not meta.get("attester"):
                warnings.append(f"{where}: Attested Computation without attester is not attestable")
            for number, param in enumerate(meta.get("parameters") or [], 1):
                if not isinstance(param, dict) or not param.get("name") or not param.get("type"):
                    errors.append(f"{where}: parameters[{number}] needs name and type")

        # Lifecycle (§5.4)
        if meta.get("superseded_by") and status != "deprecated":
            warnings.append(f"{where}: superseded_by is only meaningful with status: deprecated")

        # Path fields (§6): a leading / is bundle-relative, not a host path.
        for key in PATH_FIELDS:
            value = meta.get(key)
            if isinstance(value, str) and value.startswith("/") and not value.startswith("//"):
                if not (bundle / value.lstrip("/")).exists():
                    warnings.append(
                        f"{where}: {key} {value!r} is bundle-relative and does not resolve; "
                        "a host path needs a file:// URL"
                    )
        for key in PATH_MAP_FIELDS:
            holder = meta.get(key)
            value = holder.get("resource") if isinstance(holder, dict) else None
            if isinstance(value, str) and value.startswith("/") and not (bundle / value.lstrip("/")).exists():
                warnings.append(
                    f"{where}: {key}.resource {value!r} is bundle-relative and does not resolve; "
                    "a host path needs a file:// URL"
                )
        for source in meta.get("sources") or []:
            value = source.get("resource") if isinstance(source, dict) else None
            if isinstance(value, str) and value.startswith("/") and not (bundle / value.lstrip("/")).exists():
                warnings.append(
                    f"{where}: sources[].resource {value!r} is bundle-relative and does not resolve; "
                    "a host path needs a file:// URL"
                )

        # Trust tier (§5.3): only current verifications count.
        if isinstance(generated, dict) and generated.get("at") and events:
            generated_at = str(generated.get("at"))
            current = [
                str(event.get("at"))
                for event in events
                if isinstance(event, dict) and event.get("at")
                and str(event.get("at")) >= generated_at
            ]
            if not current:
                warnings.append(
                    f"{where}: no verification is current (all verified.at precede generated.at), "
                    "so the concept is unverified until someone confirms it again"
                )

    report = stage / "output" / "validate-report.md"
    report.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Validate report", "",
        f"- at: {now()}",
        f"- okf_version_target: {target or 'missing'}",
        f"- okf_version_declared: {declared or 'missing'}",
        f"- concepts: {len(concepts)}",
        f"- non_concepts: {len(others)}",
        f"- malformed: {len(malformed)}",
        f"- errors: {len(errors)}",
        f"- warnings: {len(warnings)}",
        "", "## Errors", "",
    ]
    lines += [f"- {item}" for item in errors] or ["- none"]
    lines += ["", "## Warnings", ""]
    lines += [f"- {item}" for item in warnings] or ["- none"]
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")

    details = [
        f"context: {context_root(root)}",
        f"bundle: {bundle}",
        f"report: {rel(root, report)}",
        f"{len(concepts)} concepts, {len(others)} skipped files",
    ]
    if warnings:
        details.append(f"{len(warnings)} warnings (non-blocking)")
    if errors:
        details += [f"error: {item}" for item in errors[:20]]
        return "fail", f"{len(errors)} errors across {len(concepts)} concepts", details
    return "pass", f"{len(concepts)} concepts, 0 errors, {len(warnings)} warnings", details


def gate_index(root: Path, stage: Path) -> tuple[str, str, list[str]]:
    if not indexing_enabled():
        return "skip", "DISTILL_INDEX_ENABLED is not 1, indexing is dormant", [
            "the stage contract in 30_index/CONTEXT.md explains the flag",
            "no check.md from a skipped stage authorises 40_submit",
        ]
    receipt = stage / "output" / "index-receipt.md"
    facts = parse_key_values(receipt)
    required = ("context", "entries_in_bundle", "entries_in_index", "embedding_model")
    missing = [key for key in required if key not in facts]
    if missing:
        return "fail", f"receipt missing {', '.join(missing)}", [
            f"write {rel(root, receipt)} from factory/templates/receipt.md",
        ]
    try:
        in_bundle = int(facts["entries_in_bundle"])
        in_index = int(facts["entries_in_index"])
    except ValueError:
        return "fail", "receipt counts are not integers", [str(facts)]
    actual = len(bundle_entries(root))
    if in_bundle != actual:
        return "fail", f"receipt says {in_bundle} entries, bundle holds {actual}", [
            "re-run the indexer and rewrite the receipt",
        ]
    if in_index < in_bundle:
        return "fail", f"{in_index} of {in_bundle} entries reached the index", [
            "the indexer reported success but lost entries; check its output",
        ]
    return "pass", f"{in_index}/{in_bundle} {facts['context']} entries indexed with {facts['embedding_model']}", []


def gate_submit(root: Path, stage: Path) -> tuple[str, str, list[str]]:
    if not indexing_enabled():
        return "skip", "DISTILL_INDEX_ENABLED is not 1, submission is dormant", [
            "40_submit never runs without 30_index passing first",
        ]
    receipt = stage / "output" / "submit-receipt.md"
    facts = parse_key_values(receipt)
    required = ("context", "accepted", "duplicate", "errors", "server_health")
    missing = [key for key in required if key not in facts]
    if missing:
        return "fail", f"receipt missing {', '.join(missing)}", [
            f"write {rel(root, receipt)} from factory/templates/receipt.md",
        ]
    if facts["server_health"].lower() != "ok":
        return "fail", f"server_health is {facts['server_health']!r}", ["run kb health and record the result"]
    try:
        accepted = int(facts["accepted"])
        duplicate = int(facts["duplicate"])
        errors = int(facts["errors"])
    except ValueError:
        return "fail", "receipt counts are not integers", [str(facts)]
    bundled = len(bundle_entries(root))
    if errors:
        return "fail", f"{errors} entries rejected by the server", ["read the submit output, fix, resubmit"]
    if accepted + duplicate < bundled:
        return "fail", f"{accepted + duplicate} of {bundled} entries accounted for", [
            "a partial submit is not a submit; resubmit before handing off",
        ]
    return "pass", f"{accepted} accepted, {duplicate} duplicate, 0 errors, server ok ({facts['context']})", []


def gate_scaffold(root: Path, stage: Path) -> tuple[str, str, list[str]]:
    project = mounted_project(root)
    if project is None:
        return "skip", "no project mounted; /workspace is the baseline", [
            "start the container with --project <name>, then re-run",
        ]

    router = project / "AGENTS.md"
    if not router.is_file():
        return "fail", f"no project router at {router}", [
            "copy factory/templates/project-agent-router.md into the project",
        ]

    text = router.read_text(encoding="utf-8", errors="ignore")
    problems: list[str] = []
    details: list[str] = []

    placeholders = sorted(set(re.findall(r"\{\{[^}]+\}\}", text)))
    if placeholders:
        problems.append("placeholders survived: " + ", ".join(placeholders))
    for required in ("/project/AGENTS.md", "/project/sequences/knowledge/", "/project/rules/CONTEXT.md"):
        if required not in text:
            problems.append(f"does not name {required}")

    gitignore = project / ".gitignore"
    if not gitignore.is_file():
        problems.append("no .gitignore in the project")
    else:
        ignored = gitignore.read_text(encoding="utf-8", errors="ignore")
        for needed in (".pi/", ".agent/", "knowledgebase/", "dev/"):
            if needed not in ignored:
                problems.append(f".gitignore does not cover {needed}")

    bundle = project / "knowledgebase"
    if not bundle.is_dir():
        problems.append("no knowledgebase/ in the project")
    elif not (bundle / "index.md").is_file():
        problems.append("knowledgebase/ has no index.md")
    elif not (bundle / "decisions").is_dir():
        problems.append("knowledgebase/ has no decisions/ folder")

    if not (project / "docs").is_dir():
        details.append("note: no docs/ yet; project docs belong there, not in the baseline")

    if (project / "factory").is_dir():
        problems.append("carries its own factory/; the baseline is canonical")
    if (project / "rules").is_dir():
        details.append("note: project has rules/, keep it project-specific and point at it from AGENTS.md")

    if problems:
        return "fail", f"{len(problems)} problems in {router}", details + [f"problem: {p}" for p in problems]
    return "pass", f"{rel(root, router) if router.is_relative_to(root) else router} delegates to the baseline, no placeholders", details


def gate_verify(root: Path, stage: Path) -> tuple[str, str, list[str]]:
    project = mounted_project(root)
    if project is None:
        return "skip", "no project mounted; nothing to verify", []

    router = project / "AGENTS.md"
    if not router.is_file():
        return "fail", f"no project router at {router}", ["run stage 10 first"]

    text = router.read_text(encoding="utf-8", errors="ignore")
    named = {p.rstrip(".,;)") for p in re.findall(r"/project/[A-Za-z0-9_./-]+", text)}
    missing = sorted(path for path in named if not Path(path).exists())

    baseline = [
        root / "AGENTS.md", root / "CONTEXT.md", root / "rules" / "CONTEXT.md",
        root / "factory" / "CONTEXT.md", root / "sequences" / "knowledge" / "CONTEXT.md",
    ]
    missing_baseline = [rel(root, path) for path in baseline if not path.is_file()]

    links = subprocess.run(
        [sys.executable, str(Path(__file__).resolve().parent / "doc_links.py"), "--root", str(root)],
        capture_output=True, text=True,
    )

    details = [f"delegations checked: {len(named)}"]
    failed = False
    if missing:
        failed = True
        details += [f"missing: {path}" for path in missing]
    if missing_baseline:
        failed = True
        details.append("baseline incomplete: " + ", ".join(missing_baseline))
    if links.returncode != 0:
        failed = True
        details.append("doc_links failed; run python3 factory/checks/doc_links.py")

    if failed:
        return "fail", "the project names paths that do not resolve", details
    return "pass", f"{len(named)} delegations resolve and the baseline is consistent", details


GATES: dict[str, Gate] = {
    "knowledge/10_distill": gate_distill,
    "knowledge/20_validate": gate_validate,
    "knowledge/30_index": gate_index,
    "knowledge/40_submit": gate_submit,
    "project-setup/10_scaffold": gate_scaffold,
    "project-setup/20_verify": gate_verify,
}


# --------------------------------------------------------------------------
# runner
# --------------------------------------------------------------------------

def run_gate(root: Path, sequence: str, stage_name: str, report_to: Path | None) -> int:
    stage = root / "sequences" / sequence / stage_name
    if not (stage / "CONTEXT.md").is_file():
        print(f"error: no stage contract at {stage}/CONTEXT.md", file=sys.stderr)
        return 1
    gate = GATES.get(f"{sequence}/{stage_name}")
    if gate is None:
        print(f"error: no gate registered for {sequence}/{stage_name}", file=sys.stderr)
        return 1

    status, reason, details = gate(root, stage)
    target = report_to or stage
    target.mkdir(parents=True, exist_ok=True)
    body = [status, f"# check — {sequence}/{stage_name}", f"- at: {now()}",
            f"- result: {status}: {reason}"]
    body += [f"- {detail}" for detail in details]
    (target / "check.md").write_text("\n".join(body) + "\n", encoding="utf-8")

    print(f"{sequence}/{stage_name}: {status} — {reason}")
    for detail in details:
        print(f"  {detail}")
    print(f"  wrote {rel(root, target / 'check.md')}")
    return EXIT[status]


def print_status(root: Path, sequence: str | None) -> int:
    sequences = [sequence] if sequence else sorted(
        p.name for p in (root / "sequences").glob("*") if p.is_dir()
    )
    for name in sequences:
        base = root / "sequences" / name
        if not base.is_dir():
            print(f"error: no sequence {name}", file=sys.stderr)
            return 1
        print(f"sequence: {name}")
        for stage in sorted(p for p in base.glob("[0-9]*") if p.is_dir()):
            check = stage / "check.md"
            verdict = "pending"
            if check.is_file() and check.read_text(encoding="utf-8").strip():
                verdict = check.read_text(encoding="utf-8").strip().splitlines()[0]
            outputs = [p.name for p in (stage / "output").glob("*") if p.name != ".gitkeep"] \
                if (stage / "output").is_dir() else []
            listed = f" ({', '.join(sorted(outputs))})" if outputs else ""
            print(f"  {stage.name:<12} {verdict.upper():<8}{listed}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sequence", nargs="?")
    parser.add_argument("stage", nargs="?")
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT,
                        help="repo root (default: two levels above this script)")
    parser.add_argument("--report-to", type=Path,
                        help="write check.md here instead of the stage folder")
    parser.add_argument("--status", action="store_true",
                        help="show stage state instead of running a gate")
    args = parser.parse_args()

    root = args.root.resolve()
    if args.status:
        return print_status(root, args.sequence)
    if not args.sequence or not args.stage:
        parser.error("a sequence and a stage are required, or use --status")
    return run_gate(root, args.sequence, args.stage, args.report_to)


if __name__ == "__main__":
    sys.exit(main())
