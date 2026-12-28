"""Pinned embedded-PostgreSQL harness for real-PG integration tests.

A REAL PostgreSQL server (not an in-memory fake), started from the binaries
bundled by the hash-locked, version-pinned npm-style Python package
``embedded-postgres==18.6.3`` (PostgreSQL 18.6). Provisioned in .venv by
``tests/ci/requirements.txt`` — never by PATH or an untrusted input.

Properties (per task 2/3 acceptance):
  * tmp data dir — tempfile.mkdtemp, removed on stop
  * loopback-only — listen_addresses=127.0.0.1, no external interface
  * temp port — chosen by binding a free port (127.0.0.1:0)
  * disposable creds — a random per-instance password (never a prod credential)
  * binary verification — the bundled binary must report the pinned version
  * no production Supabase involved — this never reads SUPABASE_DB_URL
  * clean shutdown + cleanup — pg_ctl stop and the tmp dir is removed

The URL it hands out points at the ``postgres`` database with a disposable
user/password over TCP loopback. Tests must never run against a persistent
database from this harness — the harness is the only source of the URL, and
NEXUS_TEST_PG_URL (if set) is used strictly via explicit owner opt-in.
"""
from __future__ import annotations

import os
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

PINNED_PACKAGE_VERSION = "18.6.3"
EXPECTED_PG_VERSION = "18.6"  # prefix reported by `postgres --version`
REQUIRED_EXECUTABLES = ("initdb", "pg_ctl", "postgres", "pg_isready")


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _binary_dir() -> Path:
    """Return the directory containing the pinned PostgreSQL binaries."""
    try:
        import embedded_postgres  # noqa: F401
    except ImportError as exc:
        raise RuntimeError(
            "embedded-postgres is not installed; run: "
            "python -m pip install --require-hashes -r tests/ci/requirements.txt"
        ) from exc
    from importlib.metadata import version

    package_version = version("embedded-postgres")
    if package_version != PINNED_PACKAGE_VERSION:
        raise RuntimeError(
            f"embedded-postgres version mismatch: expected {PINNED_PACKAGE_VERSION}, got {package_version}"
        )
    # Resolve via the import machinery rather than hard-coding site-packages.
    try:
        import embedded_postgres as _pkg
        binary_dir = Path(_pkg.__file__).resolve().parent / "pginstall" / "bin"
    except Exception as exc:
        raise RuntimeError(f"cannot resolve bundled binaries: {exc}") from exc
    for exe in REQUIRED_EXECUTABLES:
        exe_path = binary_dir / exe
        if not exe_path.is_file() or not os.access(exe_path, os.X_OK):
            raise RuntimeError(f"required bundled binary missing or unexecutable: {exe_path}")
    # Binary verification before any instance is created.
    result = subprocess.run(
        [str(binary_dir / "postgres"), "--version"],
        capture_output=True, text=True, timeout=30,
    )
    if result.returncode != 0 or EXPECTED_PG_VERSION not in (result.stdout or ""):
        raise RuntimeError(
            f"verification failed: expected PostgreSQL {EXPECTED_PG_VERSION}.x, got: {result.stdout!r} {result.stderr!r}"
        )
    return binary_dir


class EmbeddedPostgres:
    """One ephemeral, loopback-only PostgreSQL instance."""

    def __init__(self):
        self.bin_dir = _binary_dir()
        self.port = _free_port()
        self.user = "dytest"
        self.password = secrets.token_urlsafe(18)
        self.pgdata = Path(tempfile.mkdtemp(prefix="dy-realpg-data-"))
        self.log = self.pgdata / "postgres.log"
        self._started = False

    def url(self) -> str:
        return f"postgresql://{self.user}:{self.password}@127.0.0.1:{self.port}/postgres"

    def start(self) -> str:
        if self._started:
            return self.url()

        initdb = str(self.bin_dir / "initdb")
        pg_ctl = str(self.bin_dir / "pg_ctl")
        pg_isready = str(self.bin_dir / "pg_isready")

        # The password file lives OUTSIDE the data directory: initdb refuses
        # to use a data directory that contains even dot-prefixed files.
        password_file = Path(tempfile.mkdtemp(prefix="dy-realpg-pw-")) / "password"
        password_file.parent.chmod(0o700)
        password_file.write_text(f"{self.password}\n", encoding="utf-8")
        password_file.chmod(0o600)

        try:
            init = subprocess.run(
                [
                    initdb, "-D", str(self.pgdata),
                    "-U", self.user,
                    "-E", "UTF8",
                    "--auth-local=trust",
                    "--auth-host=scram-sha-256",
                    "--pwfile", str(password_file),
                    "--no-instructions",
                ],
                capture_output=True, text=True, timeout=120,
            )
            if init.returncode != 0:
                raise RuntimeError(
                    f"initdb failed: {init.stdout!r} {init.stderr!r}"
                )

            started = subprocess.run(
                [
                    pg_ctl, "-D", str(self.pgdata),
                    "-l", str(self.log),
                    "-w", "-t", "60",
                    "-o", f"-h 127.0.0.1 -p {self.port} -k {self.pgdata} -c listen_addresses=127.0.0.1 -c fsync=off -c synchronous_commit=off -c shared_buffers=16MB -c timezone=UTC -c log_statement=none",
                    "start",
                ],
                capture_output=True, text=True, timeout=120,
            )
            if started.returncode != 0:
                # Include the server log — the usual reason is unreadable shm
                # or a port race. Never mask the failure.
                try:
                    log_tail = self.log.read_text(encoding="utf-8", errors="replace")[-4000:]
                except Exception:
                    log_tail = "(log unavailable)"
                raise RuntimeError(
                    f"pg_ctl start failed: {started.stdout!r} {started.stderr!r}\n--- postgres log ---\n{log_tail}"
                )

            # Wait for the server to answer readiness, fail closed if it does not.
            ready = False
            for _ in range(60):
                probe = subprocess.run(
                    [str(pg_isready), "-h", "127.0.0.1", "-p", str(self.port), "-d", "postgres", "-t", "2"],
                    capture_output=True, text=True, timeout=30,
                )
                if probe.returncode == 0:
                    ready = True
                    break
                time.sleep(0.5)
            if not ready:
                raise RuntimeError("postgres never became ready (pg_isready timed out)")

            self._started = True
            return self.url()
        finally:
            try:
                password_file.unlink(missing_ok=True)
                password_file.parent.rmdir()
            except Exception:
                pass
            # On failure, never leave a half-started server running.
            if not self._started:
                self._stop_best_effort_no_remove()

    def _stop_best_effort_no_remove(self):
        try:
            subprocess.run(
                [str(self.bin_dir / "pg_ctl"), "-D", str(self.pgdata), "-w", "-m", "immediate", "stop"],
                capture_output=True, text=True, timeout=30,
            )
        except Exception:
            pass

    def stop(self):
        if not self._started:
            return
        self._started = False
        try:
            subprocess.run(
                [str(self.bin_dir / "pg_ctl"), "-D", str(self.pgdata), "-w", "-m", "immediate", "stop"],
                capture_output=True, text=True, timeout=60,
            )
        except Exception:
            pass
        # The data dir is exclusively owned by this harness; removing it is safe.
        shutil.rmtree(self.pgdata, ignore_errors=True)

    def __enter__(self):
        return self.start()

    def __exit__(self, *exc):
        self.stop()
        return False


class RealPGContext:
    """An ephemeral real-PG URL plus optional cleanup handle."""

    def __init__(self, url, harness=None, external=None):
        self.url = url
        self.harness = harness
        self.external = external

    def __enter__(self):
        return self.url

    def __exit__(self, *exc):
        self.stop()
        return False

    def stop(self):
        if self.harness is not None:
            self.harness.stop()
            self.harness = None


def start_real_pg():
    """Resolve the real-PG URL for this run.

    Precedence: NEXUS_TEST_PG_URL (explicit owner/CI opt-in, verified loopback)
    wins and is used as-is. Otherwise the harness starts a pinned embedded
    PostgreSQL instance. Raises RuntimeError when no real backend is available.
    """
    external = (os.environ.get("NEXUS_TEST_PG_URL") or "").strip()
    if external:
        from urllib.parse import urlsplit
        try:
            host = urlsplit(external).hostname or ""
        except Exception:
            raise RuntimeError("NEXUS_TEST_PG_URL is unusable")
        if host not in ("localhost", "127.0.0.1", "::1", "[::1]"):
            raise RuntimeError(
                "NEXUS_TEST_PG_URL is not loopback — refusing to run destructive integration tests"
            )
        return RealPGContext(external, external=external)

    harness = EmbeddedPostgres()
    harness.start()
    return RealPGContext(harness.url(), harness=harness)
