#!/bin/bash
set -e

# --- Git Submodule Initialization ---
# Always run from /project (playground root) regardless of -w flag
cd /project
echo "Initializing git submodules..."
git submodule update --init --recursive || echo "⚠ git submodule update skipped (non-fatal)"

# --- Ownership Fix ---
echo "Fixing /project permissions..."
sudo chown -R tool:tool /project 2>/dev/null || true

# --- Knowledge Pipeline Symlinks ---
# Create symlinks from tooling/scripts/ and tooling/skills/ into the
# skill-marketplace submodule. These are NOT tracked in git to avoid
# dangling symlinks on fresh clones. They're created at container start
# after submodule init ensures targets exist.

# Cleanup: Remove global skill-marketplace plugins that conflict with project submodule
# This prevents "skill collision" warnings when the same plugin exists in both locations
GLOBAL_MARKETPLACE="$HOME/.local/share/skill-marketplace/plugins"
PROJECT_MARKETPLACE="/project/tooling/skill-marketplace/plugins"

if [ -d "$PROJECT_MARKETPLACE" ] && [ -d "$GLOBAL_MARKETPLACE" ]; then
  for plugin_dir in "$PROJECT_MARKETPLACE"/*/; do
    if [ -d "$plugin_dir" ]; then
      plugin_name=$(basename "$plugin_dir")
      global_plugin="$GLOBAL_MARKETPLACE/$plugin_name"
      if [ -d "$global_plugin" ]; then
        rm -rf "$global_plugin"
        echo "Removed conflicting global plugin: $global_plugin"
      fi
    fi
  done
fi

# Cleanup: Remove old symlinks in skill-marketplace (created by pi install)
MARKETPLACE_SKILLS="/project/tooling/skill-marketplace/plugins/distill-rag-bridge/skills"
if [ -d "$MARKETPLACE_SKILLS" ]; then
  for skill_dir in "$MARKETPLACE_SKILLS"/*/; do
    if [ -d "$skill_dir" ]; then
      skill_name=$(basename "$skill_dir")
      # Remove symlinks inside skill directories (circular or pointing elsewhere)
      for link in "$skill_dir$skill_name" "$skill_dir"*.py; do
        if [ -L "$link" ]; then
          rm -f "$link"
          echo "Removed symlink from skill-marketplace: $link"
        fi
      done
    fi
  done
fi

SCRIPT_SYMLINKS=(
  "load-kb-to-memory.py:../skills/distill-and-index/load-kb-to-memory.py"
)
for entry in "${SCRIPT_SYMLINKS[@]}"; do
  name="${entry%%:*}"
  target="${entry#*:}"
  if [ ! -e "/project/tooling/scripts/$name" ]; then
    ln -sf "$target" "/project/tooling/scripts/$name"
    echo "Created symlink: tooling/scripts/$name -> $target"
  fi
done

SKILL_SYMLINKS=(
  "search-kb:../skill-marketplace/plugins/distill-rag-bridge/skills/search-kb"
  "distill-and-index:../skill-marketplace/plugins/distill-rag-bridge/skills/distill-and-index"
)
for entry in "${SKILL_SYMLINKS[@]}"; do
  name="${entry%%:*}"
  target="${entry#*:}"
  if [ ! -e "/project/tooling/skills/$name" ]; then
    ln -sf "$target" "/project/tooling/skills/$name"
    echo "Created symlink: tooling/skills/$name -> $target"
  fi
done

# --- Pi Skills Bootstrap ---
# Symlink tooling/skills/ into .pi/skills/ so agent skills survive fresh clones.
# .pi/ is gitignored, so these symlinks are recreated on every container start.
# New skills can be installed at runtime via:
#   ./tooling/scripts/install-skill.sh <github-url>|<local-path>
SKILLS_SRC="/project/tooling/skills"
SKILLS_DST="/project/.pi/skills"

# Cleanup: Remove ALL symlinks inside skill directories (circular or otherwise)
# These are created by pi install and cause "skill collision" warnings
# Run cleanup TWICE: before and after bootstrap to catch runtime-created symlinks
cleanup_circular_symlinks() {
  local src_dir="$1"
  if [ -d "$src_dir" ]; then
    for skill_dir in "$src_dir"/*/; do
      if [ -d "$skill_dir" ]; then
        skill_name=$(basename "$skill_dir")
        # Remove circular symlink (skill_name -> parent dir)
        circular_link="$skill_dir$skill_name"
        if [ -L "$circular_link" ]; then
          rm -f "$circular_link"
          echo "Removed circular symlink: $circular_link"
        fi
        # Remove any other symlinks in skill directory root (including hidden)
        for link in "$skill_dir"* "$skill_dir".*; do
          if [ -L "$link" ] && [ "$(basename "$link")" != "." ] && [ "$(basename "$link")" != ".." ]; then
            rm -f "$link"
            echo "Removed symlink from skill directory: $link"
          fi
        done
      fi
    done
  fi
}

# Pre-cleanup: remove any existing circular symlinks from previous runs
cleanup_circular_symlinks "$SKILLS_SRC"
rm -rf "$SKILLS_DST"

if [ -d "$SKILLS_SRC" ]; then
  mkdir -p "$SKILLS_DST"
  for skill_dir in "$SKILLS_SRC"/*/; do
    if [ -d "$skill_dir" ]; then
      skill_name=$(basename "$skill_dir")
      ln -sf "$skill_dir" "$SKILLS_DST/$skill_name"
    fi
  done
  synced=$(ls -1d "$SKILLS_DST"/*/ 2>/dev/null | wc -l | tr -d ' ')
  echo "Bootstrapped $synced pi skills from tooling/skills/"
fi

# Post-cleanup: remove any circular symlinks that pi may have created at runtime
cleanup_circular_symlinks "$SKILLS_SRC"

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
if [ -f /project/tooling/skills/install-kb-cli/kb-cli.py ]; then
  cp /project/tooling/skills/install-kb-cli/kb-cli.py /home/tool/.local/bin/kb
  chmod +x /home/tool/.local/bin/kb
  echo "Synced kb CLI from source"
fi

# Execute the main command. With no command, drop into a shell.
if [ $# -gt 0 ]; then
    exec "$@"
else
    exec bash
fi
