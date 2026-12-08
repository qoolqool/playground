# Containerize AI Assist playground

A containerized development environment for AI-assisted work, and the shared
baseline for every project that runs in it. One agent, folder-based context,
plain markdown: the folder structure tells the agent what to do, so a workflow
needs no orchestration framework.

Knowledge is stored as **Open Knowledge Format (OKF)** markdown with YAML
frontmatter, targeting **OKF v0.3** against the [spec](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md)
(readable guide: [okf.md](https://okf.md/)). The target version lives in one
place, [`factory/okf/version.txt`](factory/okf/version.txt), and the bundle
declares it in `knowledgebase/index.md`. The stage gate fails on a mismatch. The
field contract is [the entry contract](factory/okf/entry-contract.md); it is
short on purpose, because OKF requires only `type` and this pipeline asks for a
few fields more.

## Workspace layout

The repo follows the Interpretable Context Methodology. An agent orients itself
by reading files in order and stops when it has what it needs.

| Layer | File | Answers |
|-------|------|---------|
| 0 | [`AGENTS.md`](AGENTS.md) | where am I |
| 1 | [`CONTEXT.md`](CONTEXT.md) | where do I go |
| 2 | `sequences/<name>/<stage>/CONTEXT.md` | what do I do here |
| 3 | `factory/`, `rules/`, `doc/` | what rules apply |
| 4 | `knowledgebase/`, stage `output/` | what am I working with |

Skills remain the front door: the router picks a skill, and a skill may name a
sequence under `sequences/`. Two sequences exist today:

| Sequence | Stages | Product |
|----------|--------|---------|
| [`knowledge/`](sequences/knowledge/CONTEXT.md) | distill, validate, index, submit | the current context's `knowledgebase/` |
| [`project-setup/`](sequences/project-setup/CONTEXT.md) | scaffold, verify | a mounted project's agent tier |

Every stage has a contract and a gate. A stage that does not pass its gate stops
the sequence. Check the state with:

```bash
python3 factory/checks/stage_check.py --status
```

## Quick Start

> **Note:** `tooling/central-kb` is a submodule, and it is optional. The image
> build never fetches it, and the container runs without it; you only need it for
> the shared Central KB server. `bootstrap.sh` reports its absence instead of
> failing.

```bash
./bootstrap.sh                   # build if needed, set up central-kb, enter
./bootstrap.sh                   # later runs: attach to the existing container
./bootstrap.sh -p                # pull the prebuilt image from GHCR
./bootstrap.sh -f                # force rebuild (after Dockerfile changes)
./bootstrap.sh -q                # check prerequisites first
./bootstrap.sh --no-central-kb   # skip the central-kb services
./bootstrap.sh --project <name>  # mount a project directory as /workspace
./bootstrap.sh --stop            # stop the container
```

The central-kb services start by default; `-k` states that explicitly and
`--no-central-kb` skips them. A skipped or unavailable central KB only disables
shared knowledge: local distill and validate still work.

> **Note:** `./bootstrap.sh -k` must be run from the **host OS**, not inside the
> tooling container. When run inside another container, the port bindings
> (9000/9001) are only reachable within that container's Docker network.
> On the host OS, Podman/Docker forwards the ports to `localhost`.

For **Podman on macOS**, see [Podman Setup](doc/podman.md).

## Projects

One baseline, many projects. Each project is a host directory mounted at
`/workspace`; `/project` stays this repo.

### Register a project

Add it to `projects.yml` (gitignored, so host state):

```yaml
projects:
  my-app: ~/lab/my-app
  another: /absolute/path/to/another
```

### Start and scaffold it

```bash
./bootstrap.sh --project my-app        # mount it, then enter
python3 factory/checks/stage_check.py project-setup 10_scaffold
python3 factory/checks/stage_check.py project-setup 20_verify
```

`10_scaffold` writes the project's `AGENTS.md` from
[`factory/templates/project-agent-router.md`](factory/templates/project-agent-router.md),
creates its `knowledgebase/` and `docs/`, and sets its `.gitignore`. `20_verify`
proves every path the project router names actually resolves. Both report `skip`
when no project is mounted.

The project tier stays thin on purpose: the agent architecture lives in the
baseline, so there is one copy of the rules and one copy of the schemas to
maintain.

### How the mounts work

| Scenario | `/workspace` | `/project` | `CENTRAL_KB_PROJECT` |
|----------|--------------|------------|----------------------|
| `--project <name>` | project dir, `rw` | this repo, `rw` | project name |
| no `--project` | this repo, `ro` | this repo, `rw` | unset |

Without `--project` both mounts point at the same directory, so `/workspace` is
read-only to avoid two writable mounts of one filesystem. With `--project` they
are different paths and both are writable.

### Inside the container

With `--project my-app`:

- `/workspace` is `~/lab/my-app`: code, `docs/`, `knowledgebase/`
- `/project` is this repo: router, rules, factory, sequences, tooling
- `/project/agent-skills` is the private skills clone, when you have cloned it
- `$CENTRAL_KB_PROJECT` is `my-app`

Knowledge and documents for a project stay in that project. This baseline keeps
its own. `python3 /project/tooling/scripts/kb_paths.py` prints which applies.

## Skills (private)

Custom skills are not in this repository. If you have access to the private
skills repo, clone it into the checkout and the container installs it:

```bash
git clone <private-skills-url> agent-skills
./bootstrap.sh              # entrypoint installs them for pi
```

That is the whole setup. `agent-skills/` is gitignored, so the public repo stays
clean, and no mount or config file is involved.

On container start, `entrypoint-wrapper.sh`:

1. symlinks every `agent-skills/skills/<name>/` into `.pi/skills/`, which is
   where pi discovers skills
2. leaves the catalogue in place for the router, which reads
   `agent-skills/skills/` directly
3. installs the `kb` CLI from `agent-skills/skills/install-kb-cli/`

Without the clone, there are no custom skills. The image still builds, the
container still starts, the router returns an empty shortlist for custom skills,
and `kb` is absent. Third-party skills (`archify`, `caveman`) are unaffected;
they come from their own public upstreams at image build.

Details and troubleshooting: [`doc/skills-source.md`](doc/skills-source.md).

## Knowledge
## Knowledge

Four stages, one product per context.

| Stage | Does | Gate passes when |
|-------|------|------------------|
| [10 distill](sequences/knowledge/10_distill/CONTEXT.md) | writes OKF entries, updates the bundle index, records a manifest | every listed entry exists and is linked from `index.md` |
| [20 validate](sequences/knowledge/20_validate/CONTEXT.md) | runs the canonical validator plus the field and folder contract | zero errors |
| [30 index](sequences/knowledge/30_index/CONTEXT.md) | embeds the bundle into the local vector index | receipt counts match the bundle |
| [40 submit](sequences/knowledge/40_submit/CONTEXT.md) | pushes entries to the shared Central KB | no rejects, every entry accounted for |

Stages 30 and 40 are dormant unless `DISTILL_INDEX_ENABLED=1`; their gates report
`skip`, which authorises nothing downstream.

| Context | Bundle | Index |
|---------|--------|-------|
| baseline (`/project`, no project mounted) | `/project/knowledgebase/` | `/project/.agent/agentdb.sqlite3` |
| project (`/workspace`) | `/workspace/knowledgebase/` | `/workspace/.agent/agentdb.sqlite3` |

```bash
python3 tooling/scripts/kb_paths.py              # context, bundle, index, docs, skills
python3 tooling/scripts/load-kb-to-memory.py     # index the current bundle
python3 tooling/scripts/search-kb-memory.py "query" -l 5
```

[Knowledge pipeline details](doc/knowledge-pipeline.md) ·
[Central KB setup](doc/central-kb.md)

## Architecture

```
┌──────────────────────────────────────────────────────────────┐
│ tooling container, one agent, plain markdown                 │
│                                                              │
│   /project    baseline: AGENTS.md, CONTEXT.md, rules/,       │
│               factory/, sequences/, tooling/                 │
│   /workspace  the project: code, docs/, knowledgebase/       │
│   agent-skills  private skills clone, gitignored, optional   │
│                                                              │
│   request -> skill router -> sequence -> stage gate          │
└──────────────────────────────────────────────────────────────┘
```

The container reaches the Central KB over `host.containers.internal`:

```
┌──────────────────────────────────┐
│ central KB (optional)            │
│ submit, search, pull, drift      │
│ API :9000, embeddings :9001      │
└──────────────────────────────────┘
```

## Chat Provider

Pi talks to Ollama Cloud directly. There is no local model runtime in the
container.

| Setting | Value |
|---------|-------|
| Provider | `ollama-cloud` |
| Endpoint | `https://ollama.com/v1` |
| Model | `deepseek-v4.1-flash` |
| Credential | `OLLAMA_API_KEY` |

Config lives in `~/.pi/agent/models.json` and `settings.json`; the committed
sources are under `tooling/config/pi/agent/`. See [doc/models.md](doc/models.md).

## Commands

```bash
# Container lifecycle
./bootstrap.sh                   # build + enter (first run) or attach
./bootstrap.sh -f                # force rebuild
./bootstrap.sh -p                # pull prebuilt image from GHCR
./bootstrap.sh -q                # check prerequisites
./bootstrap.sh -k                # start central-kb explicitly (default)
./bootstrap.sh --no-central-kb   # skip central-kb
./bootstrap.sh --project <name>  # mount a project as /workspace
./bootstrap.sh --stop            # stop the container

# Stage gates
python3 factory/checks/stage_check.py --status              # all sequences
python3 factory/checks/stage_check.py knowledge 20_validate # one gate
python3 factory/checks/doc_links.py                         # router link rot

# Context paths
python3 tooling/scripts/kb_paths.py            # bundle, index, docs, skills
python3 tooling/scripts/kb_paths.py skills     # agent-skills, or "absent"

# Knowledge
kb convert <legacy-dir> <okf-dir>              # legacy YAML to OKF markdown
kb submit --project <name>                     # push the local bundle
kb search "query" --scope <name>               # search the central KB
kb pull --project <name>                       # pull entries
kb drift --project <name>                      # concept drift report

# Skills
./tooling/scripts/export-skills.sh <clone>     # move tracked skills out
```

> `kb validate <dir>` is known to fail with
> `ModuleNotFoundError: No module named 'app'` and to exit 0 on validation
> errors. Use the stage gate instead; see
> [`factory/checks/README.md`](factory/checks/README.md).

## Project Structure

```
.
├── AGENTS.md                  # Layer 0 router
├── CONTEXT.md                 # Layer 1 task routing
├── bootstrap.sh               # Host lifecycle CLI
├── docker-compose.yml         # Image build definition
├── projects.yml               # Project name to host path (gitignored)
├── rules/                     # Working rules, one file per topic
├── factory/                   # OKF contract, vocabularies, templates, gates
├── sequences/                 # Numbered stage pipelines
│   ├── knowledge/             # 10_distill, 20_validate, 30_index, 40_submit
│   └── project-setup/         # 10_scaffold, 20_verify
├── knowledgebase/             # Baseline product (gitignored)
├── doc/                       # Baseline runbooks
├── tooling/                   # Image, entrypoint, router, scripts
│   ├── Dockerfile
│   ├── entrypoint-wrapper.sh  # Seeds skills, config and extensions at start
│   ├── router/                # FTS5 skill router
│   ├── skills/                # Drop-in point, only README tracked
│   ├── scripts/               # kb_paths, load and search wrappers, export-skills
│   ├── central-kb/            # Central KB server and CLI (optional submodule)
│   └── config/                # Dotfiles and pi config
├── samples/okf-bundle/        # Example OKF bundle
└── dev/                       # Scratch workspace (gitignored)
```

## Stopping the Container

```bash
./bootstrap.sh --stop                     # stop the container and central-kb
./bootstrap.sh --stop --no-central-kb     # stop only the container
```

`--stop` also stops the central-kb embed-server and tooling-central services,
because central-kb setup is on by default. Pass `--no-central-kb` to leave them
running.

## Host-Only Guard

`bootstrap.sh` detects if it is running inside a container and refuses to run, so
container lifecycle commands cannot be issued from inside the tooling container.
To override (for testing):

```bash
PLAYGROUND_ALLOW_INSIDE=true ./bootstrap.sh
```

## Included Tools

- **pi**: AI coding agent with memory, session search and skills
- **pi-web-search-lite**: `web_search` and `web_fetch` (MIT). Search needs a provider key; fetch is keyless
- **Neovim**: Lazy.nvim with LSP, Telescope, Treesitter, Mermaid
- **kb**: Central Knowledge Base CLI, installed at start when the private clone is mounted
- **Docker CLI + Compose**: socket-mounted from the host
- **Python 3, Node.js 24, Chromium**: runtime support
- **embed-server**: embedding sidecar (bge-small, 384-dim)
- **OKF**: Open Knowledge Format, markdown plus YAML frontmatter

## Documentation

| Topic | File |
|-------|------|
| Skills: clone, install, absence behaviour | [doc/skills-source.md](doc/skills-source.md) |
| Central KB setup and CLI reference | [doc/central-kb.md](doc/central-kb.md) |
| Knowledge pipeline and search | [doc/knowledge-pipeline.md](doc/knowledge-pipeline.md) |
| OKF migration guide | [doc/okf-migration.md](doc/okf-migration.md) |
| Podman on macOS/Windows | [doc/podman.md](doc/podman.md) |
| Model and embedding configuration | [doc/models.md](doc/models.md) |
| Troubleshooting | [doc/troubleshooting.md](doc/troubleshooting.md) |
| Neovim keybinds | [doc/keybinds.md](doc/keybinds.md) |
| Agent rules | [rules/CONTEXT.md](rules/CONTEXT.md) |
| Change history and measurements | [MIGRATION.md](MIGRATION.md) |

## CI/CD & Prebuilt Images

The tooling image is built and pushed to **GitHub Container Registry** when
changes land on `main` that affect the Dockerfile, config, scripts, or
extensions.

```bash
./bootstrap.sh -p       # pull the latest image instead of building locally
```

The first run then takes seconds instead of 5 to 15 minutes. Images are built for
`linux/amd64` and `linux/arm64`; the right architecture is selected from the
multi-arch manifest.

### Manual build trigger

1. Go to **Actions > Build and Push Tooling Image > Run workflow**
2. Optionally specify a custom tag

### Dependency scanning

- **Dependabot** runs weekly over GitHub Actions workflows and the base image,
  and opens PRs for version updates.
- **Trivy** runs weekly against the built image for HIGH and CRITICAL
  vulnerabilities, including inline pip and npm installs. Results appear in the
  GitHub Security tab.

### Pulling without authentication

The image is public, so `./bootstrap.sh -p` needs no GHCR login. If you hit rate
limits (anonymous: 100 pulls per 6 hours per IP), authenticate with:

```bash
docker login ghcr.io
```
