# Skills source

Where custom skills come from, and what happens when they are not there.

The skills repo is **private**. Clone it into the checkout at `agent-skills/`;
the container installs from there at start. `agent-skills/` is gitignored, so the
public repo never carries skill content. No mount and no config file are needed.

## Setup

```bash
cd <this repo>
git clone <private-skills-url> agent-skills
./bootstrap.sh --project my-app      # or just ./bootstrap.sh
```

The clone is used as-is:

```text
agent-skills/
├── skills/<name>/SKILL.md          what the container installs
├── skills/<name>/routing.yaml      optional routing intents
└── _common/kb_common.py            shared embedding shim for the two KB skills
```

If you prefer it elsewhere, set `SKILLS_DIR` before starting the container. The
default is `<repo>/agent-skills`, which is what CI, docs and the router assume.

## What the container does with it

`entrypoint-wrapper.sh`, on every start:

| Step | Effect |
|------|--------|
| symlink `agent-skills/skills/<name>` into `.pi/skills/<name>` | pi discovers the skill |
| leave the directory in place | the skill router reads `agent-skills/skills/` directly; that is the catalogue registration |
| copy `agent-skills/skills/install-kb-cli/kb-cli.py` to `~/.local/bin/kb` | the `kb` CLI works |

Nothing is copied into the image, and nothing is fetched at build time.

## What degrades without the clone

| Missing | Effect |
|---------|--------|
| All skills | No custom skills. The router reports only third-party skills (`archify`, `caveman`) |
| `search-kb`, `distill-and-index` | `tooling/scripts/{load-kb-to-memory,search-kb-memory}.py` exit 1 with the clone command |
| `install-kb-cli` | `kb` is absent; the entrypoint says so at start |
| Build, container start | Unaffected |

## Verify

```bash
python3 tooling/scripts/kb_paths.py skills      # path, or "absent"
ls .pi/skills | head                            # what pi can see
echo "review this diff" | python3 tooling/router/route.py --k 5
```

An empty shortlist with no clone is a normal result, not an error.

## Why this is not a submodule

A submodule pointing at a private repo makes `git clone` succeed and
`git submodule update --init` fail for everyone without access. Onboarding then
breaks on a repository that looks public. The clone is therefore host state: it
lives inside the checkout, is gitignored, and is installed by the entrypoint.

`tooling/central-kb/` is still declared as a submodule. It is optional: the build
never fetches it, and `bootstrap.sh` continues without it. If that repo is private
too, clone it the same way rather than relying on the submodule.

## Troubleshooting

| Symptom | Cause | Fix |
|---------|-------|-----|
| `No custom skills: nothing at /project/agent-skills/skills` | clone missing or in the wrong place | `git clone <url> agent-skills` at the repo root |
| Skills present but not discovered | `.pi/skills` is missing entries | restart the container; the entrypoint rebuilds the links |
| Router never shortlists a skill | no `description` in frontmatter | the router indexes name, description and `routing.yaml` intents only |
| `kb: command not found` | `install-kb-cli` not in the clone | clone the full skills repo, or add that skill |
| `git status` shows skill files | clone placed outside `agent-skills/` | move it to `agent-skills/`, which is ignored |

## Editing skills

Edit them in the clone, then commit in the skills repo. The container reads the
clone at start, so a restart picks up changes; nothing is baked into an image.

## Layout note

The skills scripts resolve their shared shim as
`Path(__file__).parent.parent.parent / "_common"`, so keep `skills/` one level
below the repo root if you reorganise. Where a path is configurable, the skills
honour `KB_DIR`, `KB_DB`, `PI_EMBED_DIR` and `OKF_PARSER_DIR`; the baseline
wrappers normally set the first two for you.
