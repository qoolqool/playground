# =============================================================
# BUILDER STAGE: compile better-sqlite3 native addon
# The runtime needs better-sqlite3, a native Node addon that must be
# compiled against the exact Node ABI (24.16.0 / v137). This stage
# carries the full C/C++ toolchain, compiles the addon, and produces a
# single .node binary. The final image stays toolchain-free (lighter)
# and just copies that one binary across.
# =============================================================
FROM debian:trixie-slim AS better-sqlite3-builder

USER root

RUN apt update && apt install --no-install-recommends -y \
    ca-certificates curl build-essential python3 && \
    rm -rf /var/lib/apt/lists/*

# Same Node version/arch as the final image so the ABI matches (v137).
RUN set -eux; \
    ARCH="$(uname -m)"; \
    case "$ARCH" in \
      x86_64)  NODE_ARCH="x64" ;; \
      aarch64|arm64) NODE_ARCH="arm64" ;; \
      *) echo "Unsupported arch: $ARCH"; exit 1 ;; \
    esac; \
    NODE_VERSION="24.16.0"; \
    curl -fsSL "https://nodejs.org/dist/v${NODE_VERSION}/node-v${NODE_VERSION}-linux-${NODE_ARCH}.tar.gz" \
      -o /tmp/node.tar.gz; \
    tar -xzf /tmp/node.tar.gz -C /usr/local --strip-components=1; \
    rm -rf /tmp/node.tar.gz; \
    node --version; npm --version

# Fetch better-sqlite3 (pinned to match pi-hermes-memory's better-sqlite3
# requirement; the guard below fails the build if the native addon's API drifts)
# WITHOUT running its install script. npm 12 blocks install scripts by default,
# and --build-from-source is no longer a supported flag, so we compile
# explicitly below with node-gyp (which already works in the container's live fix).
#
# Version note: pi-hermes-memory@0.11.0 requires better-sqlite3 ^13.0.3, whose
# lib/database.js calls addon.initialize(). A 12.x addon exports only
# setErrorConstructor and throws "addon.initialize is not a function" on every
# database open, which silently disables memory, session search and live indexing.
RUN mkdir -p /build && cd /build && \
    npm init -y >/dev/null && \
    npm install --ignore-scripts better-sqlite3@13.2.0 && \
    cd node_modules/better-sqlite3 && \
    npx --yes node-gyp rebuild --release && \
    echo "=== all .node files (diagnostic) ===" && \
    find . -name '*.node' -exec ls -la {} \; && \
    echo "=== resolve loaded binding via require.cache ===" && \
    NODE_BIN="$(node -e " \
      const Database = require(process.cwd()); \
      new Database(':memory:').close(); \
      const nodes = Object.keys(require.cache).filter(p => p.endsWith('.node')); \
      if (nodes.length === 0) { console.error('no .node in require.cache'); process.exit(1); } \
      process.stdout.write(nodes[0]);")" && \
    echo "loaded binding: $NODE_BIN" && \
    test -n "$NODE_BIN" && \
    cp "$NODE_BIN" /build/better_sqlite3.node && \
    echo "copied $(stat -c %s /build/better_sqlite3.node) bytes"

# =============================================================
# FINAL (RUNTIME) STAGE — no C/C++ toolchain, stays lightweight
# =============================================================
FROM debian:trixie-slim

USER root

ENV TZ=Asia/Kuala_Lumpur \
    PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin:/home/tool/.local/bin" \
    SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt \
    NODE_EXTRA_CA_CERTS=/etc/ssl/certs/ca-certificates.crt


# --- CA bootstrap -----------------------------------------------------
RUN apt update && apt install --no-install-recommends -y ca-certificates && \
    update-ca-certificates && \
    mkdir -p /usr/local/sbin /usr/local/bin && \
    rm -rf /var/lib/apt/lists/*

# --- Cloudflare Gateway CA (optional, environment-specific) ---
# Copy if exists in build context, otherwise skip without failing
COPY cloudflare-gateway.cr[t] /tmp/
RUN if [ -f /tmp/cloudflare-gateway.crt ]; then \
      cp /tmp/cloudflare-gateway.crt /usr/local/share/ca-certificates/ && \
      update-ca-certificates --fresh; \
    else \
      echo "⚠ No cloudflare-gateway.crt - using system CAs only"; \
    fi

# --- Core packages ----------------------------------------------------
# Deliberately absent (see doc/image-size.md for the full budget):
#   python3-pip   the venv below carries its own pip; python3-venv depends on
#                 python3-pip-whl, so `python3 -m venv` still works (10 MB)
#   htop, tree,
#   xdg-utils     no tracked script, skill, or entrypoint calls them
# git-man cannot go: `git` depends on the exact git-man version.
RUN apt update && apt install --no-install-recommends -y \
    curl wget jq gnupg bash iputils-ping iproute2 \
    netcat-openbsd procps git sudo \
    python3 python3-venv \
    unzip zstd less \
    libstdc++6 libgcc-s1 && \
    rm -rf /var/lib/apt/lists/*

# --- Docker CLI (standalone binary, no daemon) -------------------------
RUN set -eux; \
    ARCH="$(uname -m)"; \
    case "$ARCH" in \
      x86_64)  DOCKER_ARCH="x86_64" ;; \
      aarch64|arm64) DOCKER_ARCH="aarch64" ;; \
      *) echo "Unsupported arch: $ARCH"; exit 1 ;; \
    esac; \
    DOCKER_VERSION="29.4.3"; \
    curl -fsSL "https://download.docker.com/linux/static/stable/${DOCKER_ARCH}/docker-${DOCKER_VERSION}.tgz" \
      -o /tmp/docker.tgz; \
    tar -xzf /tmp/docker.tgz -C /tmp; \
    mv /tmp/docker/docker /usr/local/bin/docker; \
    chmod +x /usr/local/bin/docker; \
    rm -rf /tmp/docker.tgz /tmp/docker; \
    docker --version

# Install Node.js 24 (required by pi-coding-agent >=22.19.0)
# The tarball cleanup below must stay in THIS RUN: deleting those paths from a
# later layer only records a whiteout, the bytes still ship here.
#   /usr/local/include        63 MB of C headers - only node-gyp reads them and
#                             this image has no compiler (better-sqlite3 is
#                             compiled in the builder stage above)
#   corepack                  0.8 MB - nothing here uses a packageManager field
#   man/doc/CHANGELOG/LICENSE ~0.7 MB - node and npm documentation
RUN set -eux; \
    ARCH="$(uname -m)"; \
    case "$ARCH" in \
      x86_64)  NODE_ARCH="x64" ;; \
      aarch64|arm64) NODE_ARCH="arm64" ;; \
      *) echo "Unsupported arch: $ARCH"; exit 1 ;; \
    esac; \
    NODE_VERSION="24.16.0"; \
    curl -fsSL "https://nodejs.org/dist/v${NODE_VERSION}/node-v${NODE_VERSION}-linux-${NODE_ARCH}.tar.gz" \
      -o /tmp/node.tar.gz; \
    tar -xzf /tmp/node.tar.gz -C /usr/local --strip-components=1; \
    rm -rf /tmp/node.tar.gz \
           /usr/local/include \
           /usr/local/share/man \
           /usr/local/share/doc \
           /usr/local/CHANGELOG.md \
           /usr/local/LICENSE \
           /usr/local/README.md \
           /usr/local/lib/node_modules/corepack \
           /usr/local/bin/corepack \
           /usr/local/bin/corepack.*; \
    node --version; \
    npm --version; \
    npm install -g npm@latest && \
    npm --version


# Global npm tools
# pptxgenjs is gone: PPTX export in the ppt-master skill runs through
# python-pptx (scripts/svg_to_pptx/pptx_builder.py), and nothing in this repo
# references pptxgenjs. Add it back only if a skill starts requiring it.
RUN npm install -g typescript pnpm && npm cache clean --force


# --- NEOVIM + STARSHIP ------------------------------------------------
RUN set -eux; \
    ARCH="$(uname -m)"; \
    case "$ARCH" in \
      x86_64) \
        NVIM_TAR="nvim-linux-x86_64.tar.gz" ;; \
      aarch64|arm64) \
        NVIM_TAR="nvim-linux-arm64.tar.gz" ;; \
      *) \
        echo "Unsupported architecture: $ARCH"; \
        exit 1 ;; \
    esac; \
    curl -LO "https://github.com/neovim/neovim/releases/latest/download/${NVIM_TAR}"; \
    mkdir -p /tmp/nvim; \
    tar -xzf "${NVIM_TAR}" -C /tmp/nvim; \
    cp -r /tmp/nvim/nvim-linux-*/bin /usr/local/; \
    cp -r /tmp/nvim/nvim-linux-*/lib /usr/local/; \
    cp -r /tmp/nvim/nvim-linux-*/share /usr/local/; \
    rm -rf "${NVIM_TAR}" /tmp/nvim; \
    curl -sS https://starship.rs/install.sh -o /tmp/starship-install.sh; \
    sh /tmp/starship-install.sh -y --bin-dir /usr/local/bin; \
    rm -f /tmp/starship-install.sh; \
    nvim --version | head -n 1; \
    starship --version


# Create a virtualenv
RUN python3 -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Install into the venv (no --break-system-packages needed).
# The list is the union of third-party modules actually imported by code that
# runs INSIDE this container:
#   requests              every skill script under agent-skills/skills
#   httpx, pyyaml         ~/.local/bin/kb (Central KB CLI)
#   atlassian-python-api  tooling/scripts/atlassian-cli.py (the atlassian skill)
# Dropped here: mcp-atlassian + pipx (with rich/click, which only mcp-atlassian
# needed). Nothing launches an mcp-atlassian MCP server - the skill drives
# atlassian-cli.py - and no pipx environment exists at build or run time. That
# subtree (fastmcp, mcp, trio, lxml, cryptography, redis, beartype, ...) was
# 144 MB of the image. Re-add `mcp-atlassian` if an MCP atlassian server is
# wanted; ~/.local/bin is already on PATH, so pipx is not needed for the
# launchers this image uses.
RUN pip install --no-cache-dir \
        requests httpx pyyaml atlassian-python-api


# --- USER -------------------------------------------------------------
RUN useradd -u 502 -m -s /bin/bash tool && \
    echo 'tool ALL=(ALL) NOPASSWD:ALL' >> /etc/sudoers && \
    mkdir -p /project && chown tool:tool /project

USER tool
WORKDIR /home/tool

# --- NEOVIM CONFIG ----------------------------------------------------
COPY --chown=tool:tool config/nvim/ /home/tool/.config/nvim/
# Plugins are installed at container start by entrypoint-wrapper.sh

# --- SHELL / GIT CONFIG -----------------------------------------------
COPY --chown=tool:tool config/bashrc /home/tool/.bashrc
COPY --chown=tool:tool config/starship.toml /home/tool/.config/starship.toml
COPY --chown=tool:tool config/gitconfig /home/tool/.gitconfig
COPY --chown=tool:tool entrypoint-wrapper.sh /entrypoint-wrapper.sh

RUN chmod +x /entrypoint-wrapper.sh

# --- DOCKER COMPOSE ---------------------------------------------------
ARG COMPOSE_VERSION=v5.1.3
RUN ARCH="$(uname -m)" && \
    case ${ARCH} in \
        x86_64)  BINARY_ARCH=x86_64 ;; \
        aarch64|arm64) BINARY_ARCH=aarch64 ;; \
        armv7*)  BINARY_ARCH=armv7 ;; \
        *) echo "Unsupported architecture: ${ARCH}"; exit 1 ;; \
    esac && \
    sudo mkdir -p /usr/local/lib/docker/cli-plugins && \
    sudo curl -fSL "https://github.com/docker/compose/releases/download/${COMPOSE_VERSION}/docker-compose-linux-${BINARY_ARCH}" \
        -o /usr/local/lib/docker/cli-plugins/docker-compose && \
    sudo chmod +x /usr/local/lib/docker/cli-plugins/docker-compose && \
    sudo ln -s /usr/local/lib/docker/cli-plugins/docker-compose /usr/local/bin/docker-compose

# --- AI PLUGINS ------------------------------------------------
# Skills are NOT baked into the image and are not fetched by it. A checkout with
# access clones the private skills repo into agent-skills/, and
# entrypoint-wrapper.sh installs them for pi at container start. Without that
# clone the image builds and runs with no custom skills.

# --- AI TOOLS ---------------------------------------------------------
# 1. Setup variables (must be separate lines to reference each other)
ENV NPM_CONFIG_PREFIX=/home/tool/.npm-global
ENV PATH=$PATH:/home/tool/.npm-global/bin:/home/tool/.local/bin

# 2. Ensure the directory exists and is owned by 'tool'
# Run this as root before switching users
RUN mkdir -p /home/tool/.npm-global && \
    chown -R tool:tool /home/tool/.npm-global

# 3. Now global installs will work without sudo/root
# Install Pi with its official installer rather than `npm install -g`. The
# installer uses the managed, dependency-pinned layout:
#   ~/.pi/agent/install/releases/<version>/  npm-shrinkwrap-locked release
#   ~/.pi/agent/install/current-version      active release pointer
#   ~/.pi/agent/bin/pi                       launcher (reads the pointer)
#   ~/.local/bin/pi                          symlink on PATH
# so transitive deps are pinned by pi's npm-shrinkwrap.json and upgrades go
# through `pi update` instead of npm. The agent dir is unchanged, so
# ~/.pi/agent/{extensions,npm,agents,AGENTS.md} and the extension installs
# below still resolve as before.
# No TTY during the build, so the installer takes its non-interactive default
# (fresh install / reinstall) and needs no piped input. Fetched to a file first
# so a curl failure fails the layer (a plain `curl ... | sh` pipe has no
# pipefail under /bin/sh).
# CACHEBUST must be referenced by the RUN below, otherwise BuildKit does not
# include it in the layer's cache key and `bootstrap -f` won't actually
# reinstall pi / the extensions (the stale-version bug).
ARG CACHEBUST=1
RUN echo "cachebust: $CACHEBUST" && \
    curl -fsSL https://pi.dev/install.sh -o /tmp/pi-install.sh && \
    sh /tmp/pi-install.sh && \
    rm -f /tmp/pi-install.sh && \
    pi --version && \
    echo "managed pi release: $(cat /home/tool/.pi/agent/install/current-version) at $(readlink -f "$(command -v pi)")"

# The distill-rag-bridge plugin is not installed here. It arrives with the
# private clone; entrypoint-wrapper.sh installs its skills into .pi/skills.

# --- SKILLS FROM THE MARKETPLACE (skills.sh) ---------------------------
# Third-party skills are pulled from their upstream repos at build time
# instead of being vendored into git (archify alone is ~18MB of renderer and
# example files). The `skills` CLI knows pi's global skill directory
# (~/.pi/agent/skills), so --agent pi puts them where pi discovers them.
# --copy is required: the default symlink would point into an npm cache that
# the cleanup step below deletes.
# SKILLS_CLI_VERSION pins the installer, not the skills. A layer rebuild takes
# whatever upstream HEAD serves, which is the point of not vendoring; bump
# CACHEBUST to re-pull without waiting for an upstream change.
ARG SKILLS_CLI_VERSION=1.7.0
RUN echo "cachebust: $CACHEBUST" && \
    npx -y "skills@${SKILLS_CLI_VERSION}" add tt-a1i/archify \
        --skill archify --agent pi --global --copy --yes && \
    npx -y "skills@${SKILLS_CLI_VERSION}" add juliusbrussee/caveman \
        --skill caveman --agent pi --global --copy --yes && \
    rm -rf /home/tool/.npm/_npx /home/tool/.npm/_cacache && \
    ls -1 /home/tool/.pi/agent/skills
# The npx cache (~7 MB of skills-pack manifests) is deleted in this RUN on
# purpose: the cleanup at the end of the file only whiteouts it.

# Install pi-hermes-memory (persistent memory + session search + secret scanning)
# Version pinned: extension updates are an explicit rebuild operation (see
# MIGRATION.md), so this package cannot float past the better-sqlite3 native
# addon compiled above and re-introduce the addon.initialize() mismatch.
# Prune better-sqlite3 in the same RUN as the install. Its npm tarball carries
# prebuilt addons for every platform (17 MB) plus the sqlite amalgamation
# source (10 MB); at run time only lib/, package.json and
# build/Release/better_sqlite3.node are used, and the node binary itself is
# replaced by the builder-stage compile further down. Leaving `prebuilds/` in
# would also shadow a broken addon instead of failing loudly.
RUN pi install npm:pi-hermes-memory@0.11.0 || true; \
    BS3=/home/tool/.pi/agent/npm/node_modules/better-sqlite3; \
    if [ -d "$BS3" ]; then \
      rm -rf "$BS3/prebuilds" "$BS3/deps" "$BS3/src"; \
      du -sh "$BS3"; \
    fi; \
    rm -rf /home/tool/.npm/_cacache /home/tool/.npm/_npx

# Install pi-web-search-lite (MIT) for the web_search / web_fetch tools. Kept in
# the Dockerfile so it is pinned at build time and survives `bootstrap -f`.
# Config: ~/.pi/agent/pi-web-search-lite/config.json. The search key comes from
# TAVILY_API_KEY (or another provider's env var); fetch works without one.
RUN pi install npm:pi-web-search-lite || true

# Inject the toolchain-built better-sqlite3 native addon (compiled in the
# builder stage against Node ABI v137). Runtime has no compiler, so this
# binary is required for session search / persistent memory to work.
COPY --from=better-sqlite3-builder --chown=tool:tool \
    /build/better_sqlite3.node \
    /home/tool/.pi/agent/npm/node_modules/better-sqlite3/build/Release/better_sqlite3.node

# --- Runtime guard: the addon npm RESOLVED must be the one we shipped --------
# The builder-stage guard validates the addon we compiled. It cannot see what
# `pi install` resolved for pi-hermes-memory's ^13.0.3 range, and that gap is
# the same class of assumption as the stale "exact version" comment that let
# the original 12.11.1/13.x drift ship. Assert the hoisted, resolved package at
# the path the COPY above targets, so a re-resolution or a future 13.x cannot
# produce an image whose addon lacks addon.initialize(). Runs after the COPY on
# purpose: before it, the npm-installed addon is what would be tested.
RUN node -e ' \
    try { \
      const p = "/home/tool/.pi/agent/npm/node_modules/better-sqlite3"; \
      const Database = require(p); \
      new Database(":memory:").close(); \
      const { version } = require(p + "/package.json"); \
      console.log("resolved better-sqlite3 " + version + " has addon.initialize"); \
    } catch (e) { \
      console.error("ABI mismatch: " + e.message); \
      console.error(e.stack); \
      process.exit(1); \
    }'


# Install subagent extension and agent definitions
COPY --chown=tool:tool extensions/logging.ts /home/tool/.pi/agent/extensions/logging.ts
COPY --chown=tool:tool extensions/subagent/ /home/tool/.pi/agent/extensions/subagent/
COPY --chown=tool:tool extensions/agents/ /home/tool/.pi/agent/agents/

# --- AGENTS.md (global agent instructions) ----------------------------
RUN mkdir -p /home/tool/.pi/agent
COPY --chown=tool:tool config/agents.md /home/tool/.pi/agent/AGENTS.md

# --- RESUME-HANDOFF EXTENSION (removed) --------------------------------
# Nothing to deploy. The extension was retired; see MIGRATION.md,
# "resume-handoff extension removed". entrypoint-wrapper.sh also prunes a
# leftover copy from the volume-mounted .pi/ trees at boot.

# --- ATLASSIAN CLI SCRIPT ------------------------------------------------
COPY --chown=tool:tool scripts/atlassian-cli.py scripts/atlassian-cli.py

# --- KNOWLEDGEBASE VECTOR SEARCH + CENTRAL KB CLI --------------------------------
# The kb CLI ships with the install-kb-cli skill, which lives in the private
# clone, so the image never carries it. entrypoint-wrapper.sh installs it from
# <repo>/agent-skills at container start when the clone is present.
# Embeddings: Central KB embed-server HTTP sidecar (bge-small, 384-dim, port 9001).
RUN mkdir -p /home/tool/.local/bin

USER root
# Cleanup: remove npm/pnpm caches, tmp artifacts, and build leftovers.
# This layer can only reclaim what THIS final RUN creates (see the guard below);
# anything already written into an earlier layer is whiteouted, not freed.
RUN rm -rf /tmp/* /home/tool/.npm /home/tool/.cache/node /home/tool/.cache/pip 2>/dev/null; \
    npm cache clean --force 2>/dev/null || true; \
    find /usr/local/lib/python3* -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true; \
    apt-get autoremove -y --purge && rm -rf /var/lib/apt/lists/*

# --- Size guards ---------------------------------------------------------
# Fail the build instead of silently shipping the bloat again. Each item here
# was removed on purpose; see doc/image-size.md before deleting a guard.
RUN set -eux; \
    test ! -d /usr/local/include; \
    test ! -d /usr/local/lib/node_modules/corepack; \
    test ! -d /home/tool/.pi/agent/npm/node_modules/better-sqlite3/prebuilds; \
    test ! -d /home/tool/.pi/agent/npm/node_modules/better-sqlite3/deps; \
    if ls -d /opt/venv/lib/*/site-packages/mcp_atlassian >/dev/null 2>&1; then \
      echo "mcp_atlassian is back in the venv: see doc/image-size.md"; exit 1; \
    fi; \
    test -f /home/tool/.pi/agent/npm/node_modules/better-sqlite3/build/Release/better_sqlite3.node; \
    echo "size guards ok"

USER tool

WORKDIR /project

ENTRYPOINT ["/entrypoint-wrapper.sh"]
CMD ["bash"]
