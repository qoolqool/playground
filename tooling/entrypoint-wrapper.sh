#!/bin/bash
set -e

# --- Working directory ---
# Always run from the baseline checkout regardless of the -w flag. No git
# operation happens here: the container does not require submodule content, and
# a private checkout may not have the credentials to fetch it.
cd /project

# --- Ownership Fix ---
echo "Fixing /project permissions..."
sudo chown -R tool:tool /project 2>/dev/null || true

# --- Skills ---
# Custom skills are a private repo cloned into the checkout at
# <repo>/agent-skills (gitignored here). Both consumers are served from it:
#   1. pi, which discovers skills in .pi/skills   -> symlinked below
#   2. the skill router, which reads <repo>/agent-skills/skills directly
# A missing clone is a supported state: no custom skills, nothing fails.
SKILLS_ROOT="${SKILLS_DIR:-/project/agent-skills}"
SKILLS_DST="/project/.pi/skills"

install_skills() {
  local src="$1"
  local name
  name=$(basename "$src")
  ln -sfn "$src" "$SKILLS_DST/$name"
  installed=$((installed + 1))
}

installed=0
if [ -d "$SKILLS_ROOT/skills" ]; then
  rm -rf "$SKILLS_DST"
  mkdir -p "$SKILLS_DST"
  for d in "$SKILLS_ROOT"/skills/*/; do
    [ -d "$d" ] && install_skills "${d%/}"
  done
  # Older plugin layout, kept working for checkouts that still use it.
  for d in "$SKILLS_ROOT"/plugins/*/skills/*/; do
    [ -d "$d" ] && install_skills "${d%/}"
  done
  echo "Installed $installed skills for pi from $SKILLS_ROOT/skills"
  echo "Router catalogue: $SKILLS_ROOT/skills"
else
  echo "No custom skills: nothing at $SKILLS_ROOT/skills"
  echo "  Clone the private skills repo there to enable them:"
  echo "    git clone <private-skills-url> /project/agent-skills"
fi

# tooling/scripts/load-kb-to-memory.py is a tracked wrapper, not a symlink. It
# resolves the knowledgebase and index for the current context (see
# tooling/scripts/kb_paths.py) and calls the skill implementation with those
# paths. Do not recreate the old symlink here: writing through it would edit the
# submodule instead of this repo.

# Link every skill in the mounted clone into tooling/skills, which is where the
# router and the .pi/skills seeding step look. Marketplace layout, flat layout,
# and a bare directory of skills all work. Absolute targets, because the source
# lives outside the repo. A missing source is not an error.
# Retired: the router reads agent-skills/skills directly and .pi/skills is
# symlinked below, so populating tooling/skills only added tracked-looking
# symlinks to the checkout. tooling/skills now holds README.md and nothing else.

# --- Cross-Project Skills Bridge ---
# When --project is used, /workspace points to a different directory than /project.
# Pi discovers skills from .pi/skills/ in cwd (/workspace), so we bridge them
# so Pi always finds the skills from /project regardless of which project is mounted.
#
# The comparison uses device:inode, not path strings. /workspace and /project can be
# two bind mounts of the SAME directory, in which case readlink -f yields two
# distinct strings ("/workspace" vs "/project") for one and the same tree. The old
# string compare then took the branch below, rm -rf'd the real skills directory and
# replaced it with a self-referential symlink. dev:inode is identical for both
# mounts, so that case is now detected and skipped.
#
# Fails closed: if either path cannot be inspected, the bridge is skipped rather
# than risk deleting a live tree.
paths_are_distinct() {
  local a b
  a=$(stat -Lc '%d:%i' "$1" 2>/dev/null) || return 1
  b=$(stat -Lc '%d:%i' "$2" 2>/dev/null) || return 1
  [ -n "$a" ] && [ -n "$b" ] || return 1
  [ "$a" != "$b" ]
}

if paths_are_distinct /workspace /project; then
  mkdir -p /workspace/.pi 2>/dev/null || {
    echo "Warning: Cannot write to /workspace/.pi (project directory may not exist on host)"
    echo "  Create the directory on your host: mkdir -p /workspace/.pi"
  }
  if [ -w /workspace/.pi ]; then
    # Remove existing dir/symlink at target to avoid conflicts
    if [ -e /workspace/.pi/skills ] && [ ! -L /workspace/.pi/skills ]; then
      rm -rf /workspace/.pi/skills
      echo "Removed existing /workspace/.pi/skills/ directory (replacing with symlink)"
    fi
    ln -sfn /project/.pi/skills /workspace/.pi/skills
    echo "Bridged skills: /workspace/.pi/skills → /project/.pi/skills"
  fi
else
  if [ ! -d /workspace ]; then
    echo "Warning: /workspace is not available; create it on your host so skills resolve"
  else
    echo "Skipped skills bridge: /workspace and /project are the same tree"
  fi
fi

# --- Pi Extensions & Settings Bootstrap ---
# .pi/ is gitignored — seed all config from tooling/ at container start.
# Source files live under /project/tooling/ (volume-mounted, survive rebuild).
PI_CONFIG_SRC="/project/tooling/config/pi"
PI_DST="/project/.pi"
mkdir -p "$PI_DST/extensions"

# Retired extension: resume-handoff was removed from the repo (see MIGRATION.md).
# Its deployed copy lives under the volume-mounted .pi/, so a rebuild alone does
# not delete it, and an orphaned .ts in extensions/ stays loadable. Prune both
# scopes here so the retirement survives a container restart.
for stale in \
  "$PI_DST/extensions/resume-handoff.ts" \
  "$HOME/.pi/agent/extensions/resume-handoff.ts"; do
  if [ -e "$stale" ]; then
    rm -f "$stale"
    echo "Removed retired extension: $stale"
  fi
done

# Deploy extension source
if [ -f "/project/tooling/router/skill-router.ts" ]; then
  cp "/project/tooling/router/skill-router.ts" "$PI_DST/extensions/skill-router.ts"
  echo "Bootstrapped skill-router extension"
fi
if [ -f "/project/tooling/extensions/redact-scope.ts" ]; then
  cp "/project/tooling/extensions/redact-scope.ts" "$PI_DST/extensions/redact-scope.ts"
  echo "Bootstrapped redact-scope extension"
fi

# Redaction scope: seed the tracked example ONLY when no real scope file exists.
# The real file holds company names and internal ranges — replacing it would
# silently disable the control for the identifiers it lists.
REDACT_DIR="/project/.pi/redaction"
mkdir -p "$REDACT_DIR"
if [ ! -f "$REDACT_DIR/scope.txt" ] && [ -f "/project/tooling/redaction/scope.example.txt" ]; then
  cp "/project/tooling/redaction/scope.example.txt" "$REDACT_DIR/scope.txt"
  echo "Seeded placeholder scope: $REDACT_DIR/scope.txt (replace before flipping PI_REDACT_MODE to on)"
fi
# C3: the key must outlive the container. Without a host mount the extension
# generates one on first use and every historical surrogate becomes unmappable.
if [ -z "${PI_REDACT_KEYFILE:-}" ]; then
  echo "Warning: PI_REDACT_KEYFILE is unset; redact-scope will manage $REDACT_DIR/key inside the container."
  echo "  Mount the key read-only from the host so a container recreate cannot orphan past surrogates."
fi

# Deploy pi config files (settings.json, package.json)
if [ -d "$PI_CONFIG_SRC" ]; then
  for f in "$PI_CONFIG_SRC"/*; do
    if [ -f "$f" ]; then
      cp "$f" "$PI_DST/"
      echo "Bootstrapped .pi/$(basename $f)"
    fi
  done
fi

# --- Agent-dir provider config (copy-if-absent) ---
# The agent directory keeps user state (models.json, settings.json, auth.json)
# in the container's writable layer. Seed the cloud provider definition
# only when a file is missing so a user's own model config is never replaced.
# settings.json is additionally guarded by OLLAMA_API_KEY: without the key the
# provider cannot authenticate, and installing it as the default would leave
# the agent unable to start.
PI_AGENT_SRC="/project/tooling/config/pi/agent"
PI_AGENT_DST="$HOME/.pi/agent"
if [ -d "$PI_AGENT_SRC" ]; then
  mkdir -p "$PI_AGENT_DST"
  for f in "$PI_AGENT_SRC"/*; do
    [ -f "$f" ] || continue
    name="$(basename "$f")"
    if [ -e "$PI_AGENT_DST/$name" ]; then
      echo "Kept existing agent config: $PI_AGENT_DST/$name"
    elif [ "$name" = "settings.json" ] && [ -z "${OLLAMA_API_KEY:-}" ]; then
      echo "Skipped agent settings.json: OLLAMA_API_KEY is not set"
    else
      cp "$f" "$PI_AGENT_DST/$name"
      echo "Installed agent config: $PI_AGENT_DST/$name"
    fi
  done
  # Extension config directories (e.g. pi-web-search-lite/config.json).
  # Copied only when absent, same rule as the files above.
  for d in "$PI_AGENT_SRC"/*/; do
    [ -d "$d" ] || continue
    name="$(basename "$d")"
    if [ -e "$PI_AGENT_DST/$name" ]; then
      echo "Kept existing agent config: $PI_AGENT_DST/$name"
    else
      cp -r "$d" "$PI_AGENT_DST/$name"
      echo "Installed agent config: $PI_AGENT_DST/$name"
    fi
  done
fi

# --- Extension package updates ---
# Extension versions are pinned at image build; updates are an explicit rebuild
# operation. This block used to run `pi update --extensions` on every container
# start, which floated pi-hermes-memory to a newer version than the better-sqlite3
# native addon the Dockerfile compiles and injects. The result was silent
# breakage at runtime (addon.initialize is not a function), disabling memory,
# session search and live indexing mid-life of a container. See MIGRATION.md.
echo "Extension updates are managed via rebuild; see MIGRATION.md"

# Ensure nvim plugins & tools are installed (first run only)
if [ ! -d "${XDG_DATA_HOME:-$HOME/.local/share}/nvim/lazy" ]; then
  echo "Installing nvim plugins (first run)..."
  nvim --headless "+Lazy! sync" +qa || true
  echo "Installing Treesitter parsers..."
  nvim --headless "+TSInstallSync python lua bash sql java xml json yaml markdown markdown_inline" +qa 2>/dev/null || true
  echo "Installing Mason LSP servers..."
  nvim --headless "+MasonInstall pyright lua-language-server" +qa 2>/dev/null || true
fi
echo "╔========================================================╗"
echo "|    Tooling Container                                    |"
echo "|    Chat: cloud API (see ~/.pi/agent/models.json)        |"
echo "╚════════════════════════════════════════════════════════╝"

alias vi=nvim

# --- Propagate kb-cli source edits to the installed copy ---
# The installed `kb` is a build-time copy; re-copy from source so edits take
# effect without a full image rebuild.
KB_CLI=""
for candidate in \
  "$SKILLS_ROOT/skills/install-kb-cli/kb-cli.py"; do
  if [ -f "$candidate" ]; then
    KB_CLI="$candidate"
    break
  fi
done
if [ -n "$KB_CLI" ]; then
  cp "$KB_CLI" /home/tool/.local/bin/kb
  chmod +x /home/tool/.local/bin/kb
  echo "Installed kb CLI from $KB_CLI"
elif [ ! -x /home/tool/.local/bin/kb ]; then
  echo "No kb CLI: the install-kb-cli skill is not cloned and the image has none."
fi

# Execute the main command. With no command, drop into a shell.
if [ $# -gt 0 ]; then
    exec "$@"
else
    exec bash
fi
