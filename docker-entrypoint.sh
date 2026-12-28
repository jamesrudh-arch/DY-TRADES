#!/bin/sh
# docker-entrypoint.sh — Railway / container startup init for DY-TRADES.
#
# Railway mounts volumes ROOT-OWNED at container start. The application must
# run as a NON-ROOT user (nexus) but cannot chown a root-owned volume itself —
# and must not just run as root (RAILWAY_RUN_UID=0) to make it work. This
# entrypoint therefore:
#   1. Starts as root, briefly, ONLY to initialize the mounted data directory
#      (chown -R + chmod so the non-root runtime user can own the SQLite
#      outbox file and its sidecars).
#   2. Fails CLOSED — exits non-zero — if the data directory is missing or
#      cannot be initialized. There is no in-memory fallback; a broken volume
#      must stop the deploy, not silently lose the outbox queue.
#   3. Drops to the non-root runtime user via setpriv (part of util-linux in
#      the base image — no extra packages) and execs the app as that user.
#      All supplementary groups and capabilities are cleared before exec, and
#      no-new-privileges is set — no root-bypass of any kind between the
#      chown and the drop. Signals reach the application directly.
#
# Runtime user is chosen with NEXUS_RUN_USER (default: nexus) — used by the
# Linux volume-permission integration tests, which run this script under
# a sandbox user instead of the image's nexus. The user must NEVER resolve
# to root (uid 0): the script exits non-zero before doing anything.
set -eu

RUN_USER="${NEXUS_RUN_USER:-nexus}"
RUN_GROUP="${NEXUS_RUN_GROUP:-$RUN_USER}"

# --- Fail closed: runtime must never be root. ---
RUN_UID="$(getent passwd "$RUN_USER" | cut -d: -f3)"
if [ -z "$RUN_UID" ] || [ "$RUN_UID" = "0" ]; then
    echo "docker-entrypoint: runtime user '$RUN_USER' is missing or is root; refusing to start" >&2
    exit 1
fi
RUN_GID="$(getent group "$RUN_GROUP" | cut -d: -f3)"
if [ -z "$RUN_GID" ]; then
    echo "docker-entrypoint: runtime group '$RUN_GROUP' is missing; refusing to start" >&2
    exit 1
fi

# --- 1. Initialize the mounted data directory (root-owned mount). ---
if [ -n "${NEXUS_DB:-}" ] && [ "$NEXUS_DB" != ":memory:" ]; then
    DATA_DIR="$(dirname -- "$NEXUS_DB")"
    case "$DATA_DIR" in
        /*) : ;;
        *) echo "docker-entrypoint: NEXUS_DB must be an absolute path; got '$NEXUS_DB'" >&2; exit 1 ;;
    esac
    if [ ! -d "$DATA_DIR" ]; then
        echo "docker-entrypoint: data directory missing: '$DATA_DIR'" >&2
        exit 1
    fi
    if [ -L "$DATA_DIR" ]; then
        echo "docker-entrypoint: refusing to follow symlinked data directory '$DATA_DIR'" >&2
        exit 1
    fi
    chown -R -- "$RUN_USER:$RUN_GROUP" "$DATA_DIR"
    chmod 750 -- "$DATA_DIR"
fi

# --- 2. Drop to the non-root runtime user and exec the app. ---
# setpriv drops uid/gid and clears supplementary groups; exec re-initializes
# the capability sets (a non-root user execs with empty capabilities), and
# no-new-privileges blocks any later privilege gain.
exec setpriv --reuid "$RUN_USER" --regid "$RUN_GROUP" --clear-groups --nnp -- \
    "$@"
