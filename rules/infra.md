# Infra rules

The machine has limited RAM (about 18G) shared with the Docker daemon. One
uncapped container can take the host down, and the tooling container holds local
orchestration state and a testbed.

## Never touch the tooling container

- NEVER reboot, restart, stop, remove, recreate, or prune `playground-tooling` (the
  `tooling` compose service). A restart wipes local orchestration state and the
  testbed. That rules out `docker restart`, `docker stop`, `docker rm`,
  `docker compose down`, and any prune or cleanup that could reach it. Treat it
  as untouchable and read-only.
- Do not restart the Docker/podman machine itself without explicit permission.
- If a change needs the container recreated, edit the files, then say which
  container has to be recreated and why, and let the user do it.

## Infrastructure commands

- Orchestration and infrastructure CLIs: use read-only subcommands only, such as
  `status`, `inspect`, `logs`, `fs` in read-only mode, `members`, and `version`.
- If a command might mutate state and you are not certain it is read-only, ask
  the user before running it.

## Images and deployment

- Do not build, push, or deploy images. The user owns image build and deploy.
- Put the Dockerfile (and any patch files it applies) where it belongs, then say
  what has to be rebuilt.
- A Dockerfile that needs an upstream source change should clone the upstream
  repo and `git apply` a committed `.patch` kept beside the Dockerfile, rather
  than expecting a pre-modified source tree.

## Container resources

- Every container MUST have an explicit memory limit: `mem_limit` in compose,
  `--memory` and `--memory-swap` for `docker create` or `docker run`.
- Size a limit to the service's real working set, not "give it everything".
- Keep the host lean: prune dangling images and stopped containers
  periodically. A bloated image store slows the daemon and looks like an OOM.
- Restarting a container to apply a limit is fine. The machine is not; see above.

## Container entrypoint hygiene

- Before adding a command to an `ENTRYPOINT` or `entrypoint.sh`, confirm the
  binary is installed in that image (check the Dockerfile's package list). If it
  is not, the container fails at `runc create` with
  `exec: "<bin>": stat <bin>: no such file or directory`.
- Do not add an init or supervisor binary (tini and friends) just to fix
  zombies. Remove the cause instead, such as a health check that spawns
  subprocesses under a PID 1 that does not reap. Orchestrator-side checks run
  outside the container's PID namespace and do not leak processes into it.
