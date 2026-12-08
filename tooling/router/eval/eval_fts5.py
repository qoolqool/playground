#!/usr/bin/env python3
"""Lexical (FTS5) recall@5 harness for skill routing.

Arms:
  A   name + description
  B1  name + description + routing.yaml intents

No embeddings, no index file, no network. Prints recall@5, top-1, MRR, the
strict all-expected variant for multi-skill prompts, and a classification of
every miss.

Miss classification (operational definitions):
  safely empty      shortlist empty, or no retrieved skill matches a third of
                    the query's content terms. The hook should pass all skills.
  safely wrong      best retrieved skill matches between a third and a half of
                    the query terms. Wrong, but weakly.
  confidently wrong best retrieved skill matches half or more of the query
                    terms while the labeled skill is absent. This is the case
                    where a shortlist can mislead the model.

Usage:
    python3 eval_fts5.py              # arm A
    python3 eval_fts5.py --intents    # arm B1
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from router.manifest import RoutingManifest, read_manifest, validate_manifest  # noqa: E402
from router.route import skill_dirs as router_skill_dirs  # noqa: E402

# Same directories the live retriever uses. Importing them beats copying them:
# this list drifted once (it pointed only at the old tracked copies under
# tooling/skills) and every arm silently scored against the wrong catalog.
SKILL_DIRS = router_skill_dirs()

STOPWORDS = frozenset(
    """
    a an the of to for and or in on at with is are was were be been being do does
    did i me my we our you your it its this that these those can could should would
    will what which who how when where why not no need want help make made using use
    used from by as if then than there here about into over under
    """.split()
)

TOKEN_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.+-]*")

K = 5
STRONG = 0.5
WEAK = 1 / 3


@dataclass
class Skill:
    name: str
    description: str
    manifest: RoutingManifest | None

    def text(self, with_intents: bool) -> str:
        parts = [self.name.replace("-", " "), self.description]
        if with_intents and self.manifest:
            parts.extend(self.manifest.intents)
        return " ".join(parts)


def parse_frontmatter(text: str) -> tuple[str | None, str]:
    match = re.search(r"^---\n(.*?)\n---", text, re.S)
    if not match:
        return None, ""
    fm = match.group(1)
    name_match = re.search(r"^name:\s*[\"']?([^\"'\n]+)", fm, re.M)
    desc_match = re.search(r"description:\s*(.*?)(?=\n[a-zA-Z-]+:|\Z)", fm, re.S)
    name = name_match.group(1).strip().strip("\"'") if name_match else None
    desc = " ".join(desc_match.group(1).split()) if desc_match else ""
    desc = desc.lstrip(">").strip().strip("\"'")
    return name, desc


def load_skills() -> list[Skill]:
    skills: list[Skill] = []
    seen: set[str] = set()
    for root in SKILL_DIRS:
        if not root.is_dir():
            continue
        for path in sorted(root.glob("*/SKILL.md")):
            name, desc = parse_frontmatter(path.read_text(errors="ignore"))
            if not name or not desc or name in seen:
                continue
            seen.add(name)
            skills.append(Skill(name=name, description=desc, manifest=read_manifest(name, path)))
    return skills


def query_terms(text: str) -> list[str]:
    terms: list[str] = []
    for raw in TOKEN_RE.findall(text.lower()):
        token = raw.strip(".-_+")
        if len(token) < 2 or token in STOPWORDS:
            continue
        if token not in terms:
            terms.append(token)
    return terms[:48]


def de_leaked_intents(skill: Skill, cases: list[dict], threshold: float = 0.6) -> tuple[list[str], int]:
    """Drop intents that closely paraphrase a labeled prompt for the same skill.

    Sensitivity check for the same-operator effect: intents written with the
    prompts in view can memorise them. An intent is dropped when it covers at
    least `threshold` of a prompt's content terms.
    """
    if not skill.manifest:
        return [], 0
    prompts = [c["prompt"] for c in cases if skill.name in c["expected"]]
    kept: list[str] = []
    dropped = 0
    for intent in skill.manifest.intents:
        intent_terms = set(query_terms(intent))
        leaky = False
        for prompt in prompts:
            prompt_terms = set(query_terms(prompt))
            if not prompt_terms:
                continue
            if len(prompt_terms & intent_terms) / len(prompt_terms) >= threshold:
                leaky = True
                break
        if leaky:
            dropped += 1
        else:
            kept.append(intent)
    return kept, dropped


def build_db(skills: list[Skill], with_intents: bool, intents_override: dict[str, list[str]] | None = None) -> sqlite3.Connection:
    db = sqlite3.connect(":memory:")
    db.execute(
        "CREATE VIRTUAL TABLE skills USING fts5("
        "name UNINDEXED, body, tokenize='porter unicode61')"
    )
    for skill in skills:
        text = skill.text(with_intents)
        if with_intents and intents_override is not None:
            text = " ".join([skill.name.replace("-", " "), skill.description] + intents_override.get(skill.name, []))
        db.execute("INSERT INTO skills (name, body) VALUES (?, ?)", (skill.name, text))
    return db


def retrieve(db: sqlite3.Connection, prompt: str, k: int = K) -> list[tuple[str, float]]:
    terms = query_terms(prompt)
    if not terms:
        return []
    query = " OR ".join(f'"{term}"' for term in terms)
    rows = db.execute(
        "SELECT name, bm25(skills) AS score FROM skills "
        "WHERE skills MATCH ? ORDER BY score LIMIT ?",
        (query, k),
    ).fetchall()
    return [(row[0], row[1]) for row in rows]


def coverage(prompt: str, text: str) -> float:
    terms = query_terms(prompt)
    if not terms:
        return 0.0
    haystack = text.lower()
    return sum(1 for term in terms if term in haystack) / len(terms)


def classify(prompt: str, ranked: list[tuple[str, float]], by_name: dict[str, Skill], with_intents: bool) -> tuple[str, float]:
    if not ranked:
        return "safely empty", 0.0
    best = max(coverage(prompt, by_name[name].text(with_intents)) for name, _ in ranked)
    if best >= STRONG - 1e-9:
        return "confidently wrong", best
    if best >= WEAK:
        return "safely wrong", best
    return "safely empty", best


def main() -> int:
    with_intents = "--intents" in sys.argv
    de_leak = "--deleak" in sys.argv
    prompts_path = Path(__file__).with_name("prompts.jsonl")
    skills = load_skills()
    by_name = {skill.name: skill for skill in skills}
    cases = [json.loads(line) for line in prompts_path.read_text().splitlines() if line.strip()]

    intents_override = None
    if de_leak:
        intents_override = {}
        total_dropped = 0
        for skill in skills:
            kept, dropped = de_leaked_intents(skill, cases)
            intents_override[skill.name] = kept
            total_dropped += dropped
        print(f"de-leak: dropped {total_dropped} intents that paraphrased a labeled prompt")
    db = build_db(skills, with_intents, intents_override)

    digest = hashlib.sha256(prompts_path.read_bytes()).hexdigest()

    arm = "A (name + description)" if not with_intents else ("B1-deleaked (near-duplicate intents removed)" if de_leak else "B1 (name + description + intents)")
    print(f"arm: {arm}")
    print(f"prompts: {prompts_path.name} sha256={digest}")
    print(f"catalog: {len(skills)} skills")
    print(f"cases: {len(cases)} ({sum(1 for c in cases if c['kind'] == 'single')} single, "
          f"{sum(1 for c in cases if c['kind'] == 'multi')} multi)")

    if with_intents:
        missing = [s.name for s in skills if s.manifest is None]
        excluded = [s.name for s in skills if s.manifest and s.manifest.exclude_from_routing]
        problems = []
        for skill in skills:
            if skill.manifest:
                for problem in validate_manifest(skill.manifest):
                    problems.append(f"{skill.name}: {problem}")
        print(f"manifests: {len(skills) - len(missing)}/{len(skills)} present"
              f"; excluded={excluded or 'none'}; missing={missing or 'none'}")
        if problems:
            print("manifest problems:")
            for problem in problems:
                print(f"  - {problem}")

    hits = 0
    top1_hits = 0
    strict_hits = 0
    reciprocal_ranks: list[float] = []
    misses: list[dict] = []
    unknown: set[str] = set()

    for case in cases:
        expected = case["expected"]
        unknown.update(name for name in expected if name not in by_name)
        ranked = retrieve(db, case["prompt"], k=K)
        names = [name for name, _ in ranked]

        rank = next((i + 1 for i, name in enumerate(names) if name in expected), None)
        if rank:
            hits += 1
            reciprocal_ranks.append(1.0 / rank)
            if rank == 1:
                top1_hits += 1
        else:
            reciprocal_ranks.append(0.0)
            bucket, score = classify(case["prompt"], ranked, by_name, with_intents)
            expected_cov = {
                name: round(coverage(case["prompt"], by_name[name].text(with_intents)), 2)
                for name in expected
                if name in by_name
            }
            misses.append(
                {
                    "id": case["id"],
                    "kind": case["kind"],
                    "prompt": case["prompt"],
                    "expected": expected,
                    "retrieved": names,
                    "bucket": bucket,
                    "best_overlap": round(score, 2),
                    "expected_overlap": expected_cov,
                }
            )
        if all(name in names for name in expected):
            strict_hits += 1

    total = len(cases)
    if unknown:
        print(f"WARNING: labels not in catalog: {sorted(unknown)}")
    print(f"recall@5 (any expected): {hits}/{total} = {hits / total:.3f}")
    print(f"recall@5 (all expected): {strict_hits}/{total} = {strict_hits / total:.3f}")
    print(f"top-1:                   {top1_hits}/{total} = {top1_hits / total:.3f}")
    print(f"MRR:                    {sum(reciprocal_ranks) / total:.3f}")

    for kind in ("single", "multi"):
        subset = [c for c in cases if c["kind"] == kind]
        if not subset:
            continue
        any_hits = all_hits = 0
        for case in subset:
            names = [name for name, _ in retrieve(db, case["prompt"], k=K)]
            any_hits += any(name in case["expected"] for name in names)
            all_hits += all(name in names for name in case["expected"])
        print(f"  {kind}: any {any_hits}/{len(subset)} = {any_hits / len(subset):.3f}"
              f", all {all_hits}/{len(subset)} = {all_hits / len(subset):.3f}")

    buckets = {"safely empty": 0, "safely wrong": 0, "confidently wrong": 0}
    for miss in misses:
        buckets[miss["bucket"]] += 1
    print(f"\nmisses: {len(misses)}  " + "  ".join(f"{k}={v}" for k, v in buckets.items()))

    for miss in misses:
        print(f"\n[{miss['id']}] {miss['bucket']} (best overlap {miss['best_overlap']})  {miss['prompt']}")
        print(f"  expected:  {miss['expected']}  overlap={miss['expected_overlap']}")
        print(f"  retrieved: {miss['retrieved']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
