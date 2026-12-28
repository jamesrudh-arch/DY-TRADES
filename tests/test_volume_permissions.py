"""Linux integration test: simulate the Railway root-owned mounted volume.

Railway mounts volumes ROOT-OWNED at container start (see docs/35_production_
deployment.md §4). The entrypoint initializes the mount (chown + chmod), drops
to the non-root runtime user and execs the app. These tests simulate exactly
that: a tmp directory owned root:root mode 750 (the shape Railway mounts),
then run the REAL entrypoint as root via sudo, then verify the app wrote
the SQLite outbox as the non-root user, replayed/pending/restart all honest.

Requirements: sudo (passwordless for simulation only!), setpriv, /usr/bin/python3,
and a non-root runtime user (the current OS user). Skipped otherwise — the
skip is explicit and never silent. NEVER run these against shared/persistent
directories — they are deliberately scoped to /tmp.
"""
import getpass
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENTRYPOINT = ROOT / "docker-entrypoint.sh"

REPO = str(ROOT)

# Resolve the runtime user once at module import. The current OS user is the
# only unprivileged account guaranteed to exist in the test environment (this
# sandbox: "user"; GitHub-hosted runners: "runner"; dev machines: the owner).
RUNTIME_USER = getpass.getuser()


def _have(cmd):
    return shutil.which(cmd) is not None


def _sudo_available():
    if not _have("sudo"):
        return False
    probe = subprocess.run(["sudo", "-n", "true"], capture_output=True)
    return probe.returncode == 0


def _runtime_user_available():
    """The tests require a non-root account named RUNTIME_USER."""
    if not RUNTIME_USER or RUNTIME_USER == "root":
        return False
    try:
        getent = subprocess.run(["getent", "passwd", RUNTIME_USER],
                                capture_output=True, text=True)
        return getent.returncode == 0 and bool(getent.stdout.split(":")[2].isdigit())
    except OSError:
        return False


HAS_SUDO = _sudo_available()
HAS_RUNTIME_USER = _runtime_user_available()
HAS_SETPRIV = _have("setpriv")
HAS_PYTHON = _have("python3")


def _write_smoke(path: Path):
    path.write_text(f"""#!/usr/bin/env python3
import json
import os
import sys

sys.path.insert(0, {REPO!r})

from nexus_ai.outbox import Outbox

uid = os.getuid()
expected = os.environ.get("EXPECTED_UID")
assert uid != 0, f"must run as non-root, got uid={{uid}}"
if expected:
    assert uid == int(expected), f"must run as the requested user ({{expected}}), got uid={{uid}}"

outbox_path = os.environ["NEXUS_DB"]
outbox = Outbox(outbox_path)

# create + write + commit outbox (enqueue commits)
rid = outbox.enqueue("heartbeat", {{"ts": "2026-12-28T00:00:00+00:00", "worker": "smoke", "status": "alive"}})
assert rid >= 1
pending = outbox.pending_count()
assert pending == 1, f"expected 1 pending, got {{pending}}"

# update replay status (never mark an unknown row replayed)
outbox.mark_replayed(rid)
assert outbox.pending_count() == 0
replayed = outbox.stats()["replayed"]
assert replayed == 1, f"expected 1 replayed, got {{replayed}}"

# restart / recover: a fresh instance over the same file sees the truth
outbox.close()
outbox2 = Outbox(outbox_path)
stats2 = outbox2.stats()
assert stats2["replayed"] == 1, f"after restart expected 1 replayed, got {{stats2}}"
assert stats2["pending"] == 0
outbox2.close()

print(json.dumps({{"uid": uid, "file_exists": os.path.exists(outbox_path),
                  "replayed": stats2["replayed"], "pending": stats2["pending"]}}))
""")


@unittest.skipUnless(HAS_SUDO and HAS_SETPRIV and HAS_PYTHON and HAS_RUNTIME_USER,
                     "needs sudo + setpriv + python3 + a non-root runtime user to simulate the root-owned volume")
class VolumePermissionSimulations(unittest.TestCase):
    def _run_entrypoint(self, env_overrides, cmd, cwd=None, timeout=60):
        env = dict(os.environ)
        env.pop("SUDO_USER", None)
        env.update(env_overrides)
        env["PATH"] = f"{REPO}/.venv/bin:/usr/bin:/bin"
        return subprocess.run(
            ["sudo", "-n", "env"] + sum(([f"{k}={v}"] for k, v in env.items()), []) + [str(ENTRYPOINT)] + cmd,
            capture_output=True, text=True, timeout=timeout, cwd=cwd or REPO,
        )

    def test_root_owned_volume_initializes_and_drops_to_nonroot(self):
        with tempfile.TemporaryDirectory(prefix="dy-volume-sim-") as tmp:
            data_dir = Path(tmp) / "data"
            data_dir.mkdir()
            # mimic Railway: root-owned, mode 750 (the mount shape)
            subprocess.check_call(["sudo", "-n", "chown", "-R", "root:root", str(data_dir)])
            subprocess.check_call(["sudo", "-n", "chmod", "750", str(data_dir)])

            smoke = Path(tmp) / "smoke.py"
            _write_smoke(smoke)

            outbox_path = str(data_dir / "nexus_paper.db")
            expected_uid = subprocess.check_output(["id", "-u", RUNTIME_USER], text=True).strip()

            result = self._run_entrypoint(
                {"NEXUS_DB": outbox_path, "NEXUS_RUN_USER": RUNTIME_USER,
                 "EXPECTED_UID": expected_uid},
                ["/usr/bin/python3", str(smoke)],
            )
            self.assertEqual(result.returncode, 0, f"entrypoint failed: {result.stdout}\n{result.stderr}")
            payload = json.loads(result.stdout.strip().splitlines()[-1])
            self.assertEqual(payload["uid"], int(expected_uid))
            self.assertNotEqual(payload["uid"], 0)
            self.assertTrue(payload["file_exists"])
            self.assertEqual(payload["replayed"], 1)
            self.assertEqual(payload["pending"], 0)

            # the SQLite file was created as the non-root user (ownership proof)
            st = os.stat(outbox_path)
            self.assertEqual(st.st_uid, int(expected_uid),
                             "the app (running as non-root) must own the outbox file")

    def test_entrypoint_refuses_root_runtime_user(self):
        with tempfile.TemporaryDirectory(prefix="dy-volume-sim-") as tmp:
            data_dir = Path(tmp) / "data"
            data_dir.mkdir()
            smoke = Path(tmp) / "smoke.py"
            smoke.write_text("import os\nprint('uid:', os.getuid())\nraise SystemExit(0)\n")
            result = self._run_entrypoint(
                {"NEXUS_DB": str(data_dir / "outbox.db"), "NEXUS_RUN_USER": "root"},
                ["/usr/bin/python3", str(smoke)],
            )
            self.assertNotEqual(result.returncode, 0, "entrypoint must refuse a root runtime user")
            self.assertNotIn("uid:", result.stdout, "app must never run when the runtime user is root")

    def test_entrypoint_fails_closed_when_data_dir_missing(self):
        with tempfile.TemporaryDirectory(prefix="dy-volume-sim-") as tmp:
            missing = Path(tmp) / "no-such-dir" / "nexus_paper.db"
            smoke = Path(tmp) / "smoke.py"
            smoke.write_text("print('app must not run')\n")
            result = self._run_entrypoint(
                {"NEXUS_DB": str(missing), "NEXUS_RUN_USER": RUNTIME_USER},
                ["/usr/bin/python3", str(smoke)],
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("data directory missing", result.stderr + result.stdout)

    def test_entrypoint_fails_closed_for_relative_db_path(self):
        with tempfile.TemporaryDirectory(prefix="dy-volume-sim-") as tmp:
            smoke = Path(tmp) / "smoke.py"
            smoke.write_text("print('app must not run')\n")
            result = self._run_entrypoint(
                {"NEXUS_DB": "relative/outbox.db", "NEXUS_RUN_USER": RUNTIME_USER},
                ["/usr/bin/python3", str(smoke)],
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("absolute path", result.stderr + result.stdout)

    def test_entrypoint_skips_dir_init_for_memory_mode(self):
        """:memory: outbox — the entrypoint must not touch the filesystem,
        and the app still drops to the non-root user."""
        with tempfile.TemporaryDirectory(prefix="dy-volume-sim-") as tmp:
            smoke = Path(tmp) / "smoke.py"
            smoke.write_text("import os, json\nprint(json.dumps({'uid': os.getuid()}))\n")
            result = self._run_entrypoint(
                {"NEXUS_DB": ":memory:", "NEXUS_RUN_USER": RUNTIME_USER},
                ["/usr/bin/python3", str(smoke)],
            )
            self.assertEqual(result.returncode, 0, f"failed: {result.stdout}\n{result.stderr}")
            payload = json.loads(result.stdout.strip().splitlines()[-1])
            self.assertEqual(payload["uid"], int(subprocess.check_output(["id", "-u", RUNTIME_USER], text=True).strip()))


if __name__ == "__main__":
    unittest.main()
