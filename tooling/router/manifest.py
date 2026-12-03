"""Read `routing.yaml` manifests for skill routing.

Deliberately dependency-free. The manifest is a tiny YAML subset:

    tier: read-only        # read-only | write | destructive
    intents:
      - "what a user might say when they need this"
      - "..."
    # optional:
    exclude_from_routing: true

PyYAML is present in the tooling image only as a transitive dependency, so the
builder and the hook parse the file here instead of importing it.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

VALID_TIERS = ("read-only", "write", "destructive")

#: Manifests for skills that cannot carry a file beside SKILL.md, because the
#: skill lives in a submodule (search-kb, distill-and-index) or is installed by
#: the skills CLI at image build (archify, caveman).
OVERRIDE_DIR = Path(__file__).resolve().parent / "routing-overrides"


@dataclass(frozen=True)
class RoutingManifest:
    tier: str
    intents: tuple[str, ...]
    exclude_from_routing: bool = False


def parse_manifest(text: str) -> RoutingManifest:
    tier = "write"
    intents: list[str] = []
    exclude = False
    in_intents = False

    for raw in text.splitlines():
        line = raw.rstrip()
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        if stripped == "intents:":
            in_intents = True
            continue

        if not line.startswith((" ", "\t")) or not in_intents:
            in_intents = False

        if stripped.startswith("tier:"):
            tier = stripped.split(":", 1)[1].strip().strip("\"'")
        elif stripped.startswith("exclude_from_routing:"):
            value = stripped.split(":", 1)[1].strip().lower()
            exclude = value in ("true", "yes", "1")
        elif in_intents and stripped.startswith("- "):
            intent = stripped[2:].strip().strip("\"'")
            if intent:
                intents.append(intent)

    return RoutingManifest(tier=tier, intents=tuple(intents), exclude_from_routing=exclude)


def read_manifest(skill_name: str, skill_md: Path) -> RoutingManifest | None:
    """Return the manifest for a skill, or None when it has none.

    Resolution order: `routing.yaml` next to SKILL.md, then
    `tooling/router/routing-overrides/<skill-name>.yaml`.
    """
    candidates = [skill_md.parent / "routing.yaml", OVERRIDE_DIR / f"{skill_name}.yaml"]
    for path in candidates:
        if path.is_file():
            return parse_manifest(path.read_text(encoding="utf-8"))
    return None


def validate_manifest(manifest: RoutingManifest, *, min_intents: int = 3, max_intents: int = 5) -> list[str]:
    """Return a list of human-readable problems. Empty means valid."""
    problems: list[str] = []
    if manifest.tier not in VALID_TIERS:
        problems.append(f"tier {manifest.tier!r} is not one of {VALID_TIERS}")
    if manifest.exclude_from_routing:
        return problems
    if len(manifest.intents) < min_intents:
        problems.append(f"needs at least {min_intents} intents, has {len(manifest.intents)}")
    if len(manifest.intents) > max_intents:
        problems.append(f"has {len(manifest.intents)} intents, max is {max_intents}")
    for intent in manifest.intents:
        if len(intent.split()) < 2:
            problems.append(f"intent {intent!r} is too short to be a routing phrase")
    return problems
