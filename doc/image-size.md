# Image size budget

Runbook for keeping the tooling image small. The image is built from
`tooling/Dockerfile` and lands around 890 MB after the cuts recorded here. It was
1.16 GB before them.

## The rule that makes trimming work

A `rm -rf` in a later layer reclaims nothing. It writes a whiteout and the
bytes stay in the layer that created them. Before these cuts the image carried
a 1.49 MB "cleanup" layer at the end that deleted npm caches, node headers and
build leftovers which were still shipped inside earlier layers.

So every removal below sits in the same `RUN` that creates the file. When you
add a tool, decide its cleanup at the same time.

## Where the bytes went

`docker history --no-trunc --format '{{.Size}}\t{{.CreatedBy}}' <image>` is the
only honest measure. The build this table came from is linux/arm64; amd64
numbers differ slightly but the ranking holds.

| Layer | Before | After | What changed |
|-------|--------|-------|--------------|
| debian:trixie-slim base | 103 MB | 103 MB | untouched |
| ca-certificates + Cloudflare CA | 4.3 MB | 4.3 MB | untouched |
| apt core packages | 182 MB | ~171 MB | dropped `python3-pip`, `htop`, `tree`, `xdg-utils` |
| docker CLI (static) | 40 MB | 40 MB | needed for DooD |
| Node.js 24 tarball | 232 MB | ~164 MB | dropped `include/node`, man/doc, `corepack` |
| global npm tools | 103 MB | ~95 MB | dropped `pptxgenjs` |
| neovim + starship | 53 MB | 53 MB | kept, see "deliberately kept" |
| `python3 -m venv` | 11 MB | 11 MB | untouched |
| pip packages | 155 MB | ~22 MB | dropped `mcp-atlassian`, `pipx`, `rich`, `click` |
| docker compose plugin | 30 MB | 30 MB | kept, see "deliberately kept" |
| pi release (`pi.dev/install.sh`) | 164 MB | 164 MB | untouched |
| marketplace skills (archify, caveman) | 33.6 MB | ~26.6 MB | npx cache removed in-layer |
| pi-hermes-memory install | 42.9 MB | ~2 MB | better-sqlite3 pruned + npm cache removed in-layer |
| pi-web-search-lite | 0.4 MB | 0.4 MB | untouched |
| compiled addon + config copies | 2.2 MB | 2.2 MB | untouched |
| **total** | **1.16 GB** | **~890 MB** | |

## What was removed, and the evidence

| Removed | Size | Why it is safe |
|---------|------|----------------|
| `/usr/local/include/node` | 63 MB | C headers for node-gyp. The image has no compiler; better-sqlite3 is compiled in the builder stage and its `.node` is copied in. |
| `mcp-atlassian` + its dependency tree | 144 MB | The `atlassian` skill drives `tooling/scripts/atlassian-cli.py`, which imports `atlassian` (python-atlassian-api), not `mcp_atlassian`. No MCP server entry for it exists in `~/.pi`. The tree it pulled included fastmcp, mcp, trio, lxml, cryptography, redis, beartype. |
| `pipx`, `rich`, `click` | 4 MB | No pipx environment exists at build or run time, and nothing in the repo imports rich or click. `~/.local/bin` is already on `PATH`. |
| better-sqlite3 `prebuilds/`, `deps/`, `src/` | 27 MB | The runtime addon is the builder-stage compile copied over `build/Release`. The npm tarball additionally ships prebuilt binaries for four platforms and the 9.2 MB sqlite amalgamation source. Verified: `require()` + `:memory:` open still works with only `lib/`, `package.json` and `build/Release`. |
| npm caches in the pi-install and skills layers | ~48 MB | Deleted inside the `RUN` that fills them. `npm cache clean` at the end of the file only whiteouted them. |
| Node `share/man`, `share/doc`, `CHANGELOG/LICENSE/README`, `corepack` | 1.5 MB | Documentation and the package-manager shim; no checkout here carries a `packageManager` field. |
| `python3-pip` (apt) | 10 MB | The venv has its own pip, and `python3-venv` depends on `python3-pip-whl`, so `python3 -m venv` still works. Confirmed with `apt-get remove --simulate python3-pip`: it removes nothing else. |
| `htop`, `tree`, `xdg-utils` | 1 MB | No tracked script, skill, or entrypoint invokes them. `procps` still provides `top`, `ps`, `free`. |
| `pptxgenjs` (global npm) | 7.6 MB | PPTX export in the ppt-master skill uses python-pptx (`scripts/svg_to_pptx/pptx_builder.py`). Nothing references pptxgenjs. |
| duplicate `zstd` in the apt list | 0 | The package list named zstd twice. |

## Deliberately kept

- `pnpm` (64 MB) and `typescript` (30 MB): projects mounted into this workspace
  are arbitrary stacks, and an agent that cannot install or typecheck a JS
  project is worse than a bigger image. Drop them if the workspace is ever
  pinned to Python-only work.
- neovim (42 MB) + starship (11 MB): the interactive shell experience. This is
  the one cut worth revisiting, and it is a product decision rather than a
  technical one.
- docker CLI (40 MB) + compose plugin (30 MB): required for DooD work.
- pi docs and examples inside the release (4.3 MB): the agent is told to read
  `.../pi-coding-agent/docs` when asked about the harness. Removing them breaks
  that path.
- git (49 MB) and perl (51 MB): `git` depends on the exact `git-man` version and
  on perl, so they leave together or not at all.
- archify skill (26 MB): 9.5 MB of it is a vendored `typescript.cjs` used for
  code analysis. It is upstream content; pruning it would come back on the next
  skills pull.

## Floor

If the product decisions above are taken too, the image lands near 730 MB:
pnpm 64, nvim + starship 53, typescript 30. Past that point you are choosing a
different base image, and the 103 MB debian slim base is already the small end
of what keeps glibc, apt and python intact.

## Changing this

1. Measure first: `docker history` for layer sizes, `du -xsh` inside the
   container for a live tree. `docker images` only prints the total.
2. Remove in the creating `RUN`, and say why in a comment. Several entries above
   look removable but are one grep away from breaking a skill.
3. Keep the size guards at the end of the Dockerfile satisfied. They fail the
   build if node headers, corepack, the better-sqlite3 prebuilds, or
   mcp_atlassian reappear, and they check the compiled addon is still there.
4. Re-check the behavioural guards after any dependency change: the
   better-sqlite3 ABI guard, and `atlassian-cli.py` / `kb` still importing their
   packages (`atlassian`, `httpx`, `yaml`).
