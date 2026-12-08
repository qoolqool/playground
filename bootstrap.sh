#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
SCRIPT_DIR="$(pwd)"

# ---------- host‑only guard ----------
# bootstrap.sh must run from the host, not inside a container.
if [ -z "${PLAYGROUND_ALLOW_INSIDE:-}" ]; then
    if [ -f /.dockerenv ] || grep -qE 'docker|kubepods|containerd|lxc' /proc/1/cgroup 2>/dev/null; then
        echo "Error: bootstrap.sh must be run from the host, not inside a container." >&2
        exit 1
    fi
fi

# ---------- Source dynamic env config (auto-detects Docker vs Podman) ----------
if [ -f ./setenv.sh ]; then
    source ./setenv.sh
fi
DOCKER="${CONTAINER_CMD:-docker}"

# ---------- configuration ----------
CONTAINER_NAME="scraper-tooling"
PROJECTS_FILE="$SCRIPT_DIR/projects.yml"

# ---------- yq / awk YAML reader ----------
resolve_project_path() {
    local name="$1" file="$2" raw=""
    [ ! -f "$file" ] && return 1
    if command -v yq >/dev/null 2>&1; then
        raw=$(yq -r ".projects.\"${name}\" // \"\"" "$file" 2>/dev/null || true)
    else
        raw=$(awk -v key="^[[:space:]]*[\"']?${name}[\"']?[[:space:]]*:" '
            $0 ~ key {
                sub(/^[^:]*:[[:space:]]*/, "")
                sub(/[[:space:]]*#.*$/, "")
                gsub(/^["'\''"]|["'\''"]$/, "")
                print
                exit
            }' "$file")
    fi
    [ -z "$raw" ] || [ "$raw" = "null" ] && return 1
    raw="${raw/#\~/$HOME}"
    [ -d "$raw" ] && echo "$raw" && return 0
    return 1
}

# ---------- flag parsing ----------
FORCE_REBUILD=false
PULL_IMAGE=false
SETUP_CENTRAL_KB=true
CENTRAL_KB_EXPLICIT=false
QUICKSTART=false
STOP_REQUESTED=false
PROJECT_NAME=""

while [[ $# -gt 0 ]]; do
    case "$1" in
        -f|--force) FORCE_REBUILD=true; shift ;;
        -k|--setup-central-kb) SETUP_CENTRAL_KB=true; CENTRAL_KB_EXPLICIT=true; shift ;;
        --no-central-kb) SETUP_CENTRAL_KB=false; shift ;;
        -p|--pull) PULL_IMAGE=true; shift ;;
        -q|--quickstart) QUICKSTART=true; shift ;;
        --stop) STOP_REQUESTED=true; shift ;;
        --project)
            [ -z "${2:-}" ] && { echo "Error: --project requires a name"; exit 1; }
            PROJECT_NAME="$2"; shift 2 ;;
        --project=*) PROJECT_NAME="${1#--project=}"; shift ;;
        *)
            echo "Usage: $0 [ -f | -p | -k | -q ] [ --project <name> ] [ --stop ]"
            echo ""
            echo "  -f, --force              Force rebuild and recreate container"
            echo "  -k, --setup-central-kb   Start central-kb services before playground"
            echo "  -p, --pull               Pull prebuilt image from GHCR instead of building locally"
            echo "  -q, --quickstart         Check prerequisites before building"
            echo "  --project <name>         Mount a project directory (from projects.yml) as /workspace"
            echo "  --stop                   Stop the container and optionally central-kb"
            exit 1
            ;;
    esac
done

# ---------- stop logic (exits after stopping) ----------
if [ "$STOP_REQUESTED" = true ]; then
    echo "Stopping playground container '$CONTAINER_NAME'..."
    if $DOCKER ps --format '{{.Names}}' | grep -q "^${CONTAINER_NAME}$"; then
        $DOCKER stop "$CONTAINER_NAME"
        echo "Container stopped."
    else
        echo "Container is not running."
    fi

    if [ "$SETUP_CENTRAL_KB" = true ]; then
        echo ""
        echo "Stopping central-kb services..."
        CENTRAL_KB_DIR=""
        if [ -f "tooling/central-kb/docker-compose.yml" ]; then
            CENTRAL_KB_DIR="tooling/central-kb"
        elif [ -f "../central-kb/docker-compose.yml" ]; then
            CENTRAL_KB_DIR="../central-kb"
        else
            echo "Warning: central-kb not found. Nothing to stop."
        fi
        if [ -n "$CENTRAL_KB_DIR" ]; then
            (cd "$CENTRAL_KB_DIR" && $DOCKER compose stop embed-server tooling-central)
            echo "central-kb services stopped."
        fi
    fi
    exit 0
fi

# ---------- quickstart ----------
if [ "$QUICKSTART" = true ]; then
    if [ -f ./setenv.sh ]; then source ./setenv.sh; fi
    CENTRAL_KB_ARG=""
    [ "$SETUP_CENTRAL_KB" = true ] && CENTRAL_KB_ARG="--check-central-kb"
    if quickstart_check $CENTRAL_KB_ARG; then
        echo ""
        echo "Quickstart check passed. Proceeding..."
    else
        echo ""
        echo "Quickstart check failed. Fix issues above and re-run."
        exit 1
    fi
fi

# ---------- central‑kb setup ----------
if [ "$SETUP_CENTRAL_KB" = true ]; then
    echo "=== Central KB Setup ==="
    echo "Checking if central-kb is already running..."

    # Ports bind to the Podman VM IP, not localhost. Use the VM IP for health checks.
    KB_HOST="${PODMAN_VM_IP:-192.168.127.2}"

    CENTRAL_KB_RUNNING=false
    if command -v curl >/dev/null 2>&1; then
        if curl -sf "http://127.0.0.1:9000/health" >/dev/null 2>&1 && \
           curl -sf "http://127.0.0.1:9001/health" >/dev/null 2>&1; then
            CENTRAL_KB_RUNNING=true
        fi
    fi

    if [ "$CENTRAL_KB_RUNNING" = true ]; then
        echo "central-kb is already running (API: :9000, embed: :9001)"
        touch .central-kb-ready
        echo "Created .central-kb-ready marker"
    else
        # No submodule fetch here. A checkout either has central-kb or it does
        # not, and the container works without shared knowledge.
        CENTRAL_KB_DIR=""
        if [ -f "tooling/central-kb/docker-compose.yml" ]; then
            CENTRAL_KB_DIR="tooling/central-kb"
            echo "Found central-kb at $CENTRAL_KB_DIR/"
        elif [ -f "../central-kb/docker-compose.yml" ]; then
            CENTRAL_KB_DIR="../central-kb"
            echo "Found central-kb at $CENTRAL_KB_DIR/ (sibling)"
        else
            if [ "$CENTRAL_KB_EXPLICIT" = true ]; then
                echo "Error: -k was requested but central-kb is not present."
                echo "  Clone it to ../central-kb/: git clone <central-kb-url> ../central-kb"
                echo "  Or run without -k to skip the central KB."
                exit 1
            fi
            echo "central-kb not found; continuing without the shared knowledge base."
            echo "  Local distill, validate and search still work."
            SETUP_CENTRAL_KB=false
        fi
    fi

    if [ "$SETUP_CENTRAL_KB" = true ] && [ -n "$CENTRAL_KB_DIR" ]; then

        echo "Starting central-kb services (embed-server, tooling-central)..."
        (cd "$CENTRAL_KB_DIR" && $DOCKER compose up -d embed-server tooling-central)

        echo "Waiting for embed-server (port 9001)..."
        EMBED_READY=false
        for i in $(seq 1 20); do
            if curl -sf "http://127.0.0.1:9001/health" >/dev/null 2>&1; then
                EMBED_READY=true
                break
            fi
            echo "  (attempt $i/20 — embed-server still starting, model may be downloading...)"
            sleep 3
        done

        if [ "$EMBED_READY" != true ]; then
            echo "Error: embed-server did not become healthy within 60s"
            echo "Check logs: $DOCKER compose -f $CENTRAL_KB_DIR/docker-compose.yml logs embed-server"
            exit 1
        fi
        echo "embed-server is healthy"

        echo "Waiting for central-kb API (port 9000)..."
        KB_READY=false
        for i in $(seq 1 10); do
            if curl -sf "http://127.0.0.1:9000/health" >/dev/null 2>&1; then
                KB_READY=true
                break
            fi
            echo "  (attempt $i/10 — central-kb still starting...)"
            sleep 3
        done

        if [ "$KB_READY" != true ]; then
            echo "Error: central-kb API did not become healthy within 30s"
            echo "Check logs: $DOCKER compose -f $CENTRAL_KB_DIR/docker-compose.yml logs tooling-central"
            exit 1
        fi
        echo "central-kb API is healthy"

        touch .central-kb-ready
        echo "Created .central-kb-ready marker"
    fi
    echo "=== Central KB setup complete, proceeding to playground ==="
fi

# ---------- project resolution ----------
if [ -n "$PROJECT_NAME" ]; then
    PROJ_PATH=$(resolve_project_path "$PROJECT_NAME" "$PROJECTS_FILE") || {
        echo "Error: project '$PROJECT_NAME' not found in $PROJECTS_FILE or path is invalid." >&2
        echo "  Add it to $PROJECTS_FILE, e.g.:"
        echo "    projects:"
        echo "      $PROJECT_NAME: ~/path/to/$PROJECT_NAME"
        exit 1
    }
    echo "Project '$PROJECT_NAME' → $PROJ_PATH"
fi

# ---------- build / pull (only when needed) ----------
NEEDS_BUILD=false
if [ "$FORCE_REBUILD" = true ]; then
    NEEDS_BUILD=true
elif ! $DOCKER image inspect scraper-tooling:latest &>/dev/null; then
    NEEDS_BUILD=true
fi

if [ "$NEEDS_BUILD" = true ]; then
    # No submodule initialisation here. The image is built from this checkout
    # only, so a missing or private submodule cannot block a build.

    if [ "$PULL_IMAGE" = true ]; then
        echo "Pulling prebuilt image from GHCR..."
        if $DOCKER pull ghcr.io/qoolqool/playground-tooling:latest; then
            $DOCKER tag ghcr.io/qoolqool/playground-tooling:latest playground-tooling:latest
            echo "Using prebuilt image (skipped local build)."
        else
            echo ""
            echo "Error: Failed to pull prebuilt image from ghcr.io."
            echo "  This could mean:"
            echo "    1. No image has been built yet for this branch"
            echo "    2. Network cannot reach ghcr.io"
            echo "    3. Rate limit exceeded (anonymous pulls: 100/6h per IP)"
            echo ""
            echo "  To build locally instead, run without --pull:  ./bootstrap.sh"
            echo "  To authenticate for higher rate limits: docker login ghcr.io"
            exit 1
        fi
    else
        echo "Building tooling container..."
        $DOCKER compose build --build-arg CACHEBUST=$(date +%s)
    fi
fi

# ---------- container lifecycle ----------
if [ "$FORCE_REBUILD" = true ] || [ -n "$PROJECT_NAME" ]; then
    if $DOCKER ps -a --format '{{.Names}}' | grep -q "^${CONTAINER_NAME}$"; then
        echo "Removing existing container '${CONTAINER_NAME}'..."
        $DOCKER rm -f "$CONTAINER_NAME" 2>/dev/null || true
    fi
fi

if ! $DOCKER ps -a --format '{{.Names}}' | grep -q "^${CONTAINER_NAME}$"; then
    # ---------- Determine mount paths and modes ----------
    if [ -n "$PROJ_PATH" ]; then
        # Project mode: mount the project dir as /workspace (rw)
        # and the playground root as /project (rw) — different directories
        MOUNT_TARGET="$PROJ_PATH"
        ENV_CKB="-e CENTRAL_KB_PROJECT=$PROJECT_NAME"
        PROJECT_MODE="rw"
        WORKSPACE_MODE="rw"
    else
        # Default mode: mount the playground root as both /workspace and /project
        # /workspace gets ro to avoid two writable mounts of the same directory
        MOUNT_TARGET="$SCRIPT_DIR"
        ENV_CKB=""
        PROJECT_MODE="rw"
        WORKSPACE_MODE="ro"
    fi

    SOCKET_MOUNT="${DOCKER_SOCKET_PATH:-/var/run/docker.sock}"
    DOCKER_HOST_ENV="${D_HOST:-unix:///var/run/docker.sock}"

    echo "Creating container '$CONTAINER_NAME'..."
    echo "  /project  ← $SCRIPT_DIR  (${PROJECT_MODE})"
    echo "  /workspace ← $MOUNT_TARGET (${WORKSPACE_MODE})"
    [ -n "$PROJECT_NAME" ] && echo "  CENTRAL_KB_PROJECT=$PROJECT_NAME"

    # Build --add-host flags based on container runtime
    # Docker: host-gateway resolves to the host's gateway
    # Podman: host.containers.internal is auto-added; host.docker.internal needs the VM IP
    ADD_HOST_FLAGS=()
    if [ "$CONTAINER_CMD" = "podman" ]; then
        # Podman already adds host.containers.internal automatically.
        # For host.docker.internal, use the Podman VM IP (default: 192.168.127.2).
        PODMAN_IP="${PODMAN_VM_IP:-192.168.127.2}"
        ADD_HOST_FLAGS+=(--add-host "host.docker.internal:$PODMAN_IP")
        # host.containers.internal is auto-added by Podman — skip explicit add
    else
        # Docker: host-gateway resolves correctly
        ADD_HOST_FLAGS+=(--add-host "host.docker.internal:host-gateway")
        ADD_HOST_FLAGS+=(--add-host "host.containers.internal:host-gateway")
    fi

    # Provider keys come from the gitignored .env. Docker's --env-file is
    # skipped when the file is absent so a fresh clone still starts; the
    # explicit -e flags above win over values from the file.
    ENV_FILE_FLAGS=()
    if [ -f "$SCRIPT_DIR/.env" ]; then
        ENV_FILE_FLAGS=(--env-file "$SCRIPT_DIR/.env")
    fi

    # Custom skills are a clone inside the checkout at agent-skills/. Nothing to
    # mount: the entrypoint installs them from there, or reports their absence.
    if [ -d "$SCRIPT_DIR/agent-skills/skills" ]; then
        echo "  skills    ← agent-skills/ ($(ls -1 "$SCRIPT_DIR/agent-skills/skills" | wc -l | tr -d ' ') skills)"
    else
        echo "  skills    ← none (clone the private skills repo into agent-skills/)"
    fi

    $DOCKER run -d --name "$CONTAINER_NAME" \
        --restart unless-stopped \
        -t -i \
        -v "${MOUNT_TARGET}:/workspace:${WORKSPACE_MODE}" \
        $ENV_CKB \
        -v "${SOCKET_MOUNT}:/var/run/docker.sock" \
        -v "$SCRIPT_DIR:/project:${PROJECT_MODE}" \
        -w /workspace \
        -e DOCKER_HOST="$DOCKER_HOST_ENV" \
        -e TZ=Asia/Kuala_Lumpur \
        ${ENV_FILE_FLAGS[@]+"${ENV_FILE_FLAGS[@]}"} \
        "${ADD_HOST_FLAGS[@]}" \
        scraper-tooling:latest \
        bash -c '
            if [ -f /project/setenv.sh ]; then
                source /project/setenv.sh
            fi
            tail -f /dev/null
        '

    # Wait for container to be running
    for i in $(seq 1 10); do
        sleep 1
        STATUS=$($DOCKER inspect -f '{{.State.Status}}' "$CONTAINER_NAME" 2>/dev/null || echo 'missing')
        [ "$STATUS" = "running" ] && break
        if [ "$STATUS" = "exited" ]; then
            echo "Container exited. Logs:"
            $DOCKER logs "$CONTAINER_NAME"
            $DOCKER rm -f "$CONTAINER_NAME" 2>/dev/null
            exit 1
        fi
        echo "  waiting... ($STATUS)"
    done
else
    if ! $DOCKER ps --format '{{.Names}}' | grep -q "^${CONTAINER_NAME}$"; then
        echo "Starting existing container '$CONTAINER_NAME' ..."
        $DOCKER start "$CONTAINER_NAME" >/dev/null
    fi
fi

# Enter the container (with retry to handle race condition on startup)
echo ""
echo "Entering container (type 'exit' to leave)..."
echo ""
EXEC_ATTEMPTS=0
EXEC_MAX=5
while [ $EXEC_ATTEMPTS -lt $EXEC_MAX ]; do
    if $DOCKER exec -it "$CONTAINER_NAME" bash 2>/dev/null; then
        EXEC_ATTEMPTS=$EXEC_MAX
    else
        EXEC_ATTEMPTS=$((EXEC_ATTEMPTS + 1))
        if [ $EXEC_ATTEMPTS -lt $EXEC_MAX ]; then
            STATUS=$($DOCKER inspect -f '{{.State.Status}}' "$CONTAINER_NAME" 2>/dev/null || echo 'missing')
            if [ "$STATUS" = "exited" ]; then
                echo "Container exited. Logs:"
                $DOCKER logs "$CONTAINER_NAME"
                $DOCKER rm -f "$CONTAINER_NAME" 2>/dev/null
                exit 1
            fi
            echo "  waiting for exec... (attempt $EXEC_ATTEMPTS/$EXEC_MAX, status: $STATUS)"
            sleep 1
        fi
    fi
done
