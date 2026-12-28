#!/bin/sh
set -e

# Out-of-process CLI commands, dispatched before migrations run: recovery
# must work even when the schema is mid-upgrade. `maintenance` is the
# sidecar profile's command (docker-compose.yml / docker-compose.dev.yml,
# service "maintenance"): it never migrates and never touches the app, just
# blocks forever so a Portainer console (or `docker compose exec`) has
# somewhere to run `admin` from, also while the backend is down.
# `sleep infinity` is coreutils, present on python:3.13-slim (the base
# image, see docker/backend.Dockerfile) without adding a package.
# Allowlisted explicitly, never dispatch an arbitrary module name.
case "$1" in
  admin)
    shift
    # A one-off command is no gunicorn worker, so it keeps its metrics in
    # process memory. Left set, prometheus_client would write them into a
    # multiprocess directory that only the server start below creates, and
    # the command would fail on loading the app.
    unset PROMETHEUS_MULTIPROC_DIR
    exec python -m src.bootstrap.cli.admin "$@"
    ;;
  maintenance)
    exec sleep infinity
    ;;
esac

# Prometheus multiprocess mode: prometheus_client requires the directory to
# exist and does not create it. The Ark commands below load parts of the app
# that import prometheus_client, so it is created before them. No-op when the
# variable is not set (dev's single-process uvicorn never sets it).
if [ -n "$PROMETHEUS_MULTIPROC_DIR" ]; then
  mkdir -p "$PROMETHEUS_MULTIPROC_DIR"
fi

# Ark's duties before the migrations: open the database after a restore,
# ensure the backup role, and take a pre-migration dump when migrations are
# pending. A failure stops the start before anything was migrated, and the
# command says why. GLADOS_SKIP_PRE_MIGRATION_DUMP=true skips only the dump,
# for an operator who has taken a backup by other means. Debug mode (the dev
# stack) may run without Ark.
prepare_flag=""
if [ "${DEBUG:-false}" = "true" ]; then
  prepare_flag="--dev"
fi
if ! python -m src.bootstrap.cli.ark prepare ${prepare_flag:+"$prepare_flag"}; then
  echo "ERROR: no migration was applied and the backend does not start; see above." >&2
  exit 1
fi

# Concurrent starts are safe: alembic/env.py holds an advisory lock while it
# migrates, so a second container waits and then finds nothing to do.
alembic upgrade head

# Tells Ark where the files are. A failure is logged and does not stop the
# start, since the backend sends the list again every hour.
python -m src.bootstrap.cli.ark sources || true

# Wipe right before exec'ing the real command, not before migrations: the
# master starts every gunicorn boot with a clean directory, so *.db files
# left behind by a previous container run (a different set of pids), or by
# whatever ran under this same pid during the steps above, can never be
# summed into this run's gauges/counters.
if [ -n "$PROMETHEUS_MULTIPROC_DIR" ]; then
  rm -rf "$PROMETHEUS_MULTIPROC_DIR"/*
fi

exec "$@"
