"""End-to-end tests executing CLI subcommands and a real HTTP localhost server process."""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

import requests


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


class TestLiveServerAndCli(unittest.TestCase):
    """Exercise CLI config failures, migrations, live HTTP server startup, and shutdown."""

    @staticmethod
    def _repo_root() -> Path:
        return Path(__file__).resolve().parents[2]

    def _base_subprocess_env(self, tmp_dir: Path, **overrides: str) -> dict[str, str]:
        repo_root = self._repo_root()
        mig_dir = tmp_dir / "migrations"
        if not mig_dir.exists():
            shutil.copytree(repo_root / "migrations", mig_dir)

        env = os.environ.copy()
        for key in list(env):
            if key.startswith("SERVIQ_"):
                del env[key]
        env.update(
            {
                "PYTHONPATH": str(repo_root / "src"),
                "PYTHONPYCACHEPREFIX": str(tmp_dir / "pycache"),
                "SERVIQ_ENV": "test",
                "SERVIQ_ORG_ID": "cli-e2e-org",
                "SERVIQ_DB_PATH": str(tmp_dir / "e2e.db"),
                "SERVIQ_RUNTIME_DIR": str(tmp_dir / "runtime"),
                "SERVIQ_MIGRATIONS_DIR": str(mig_dir),
                "SERVIQ_HOST": "127.0.0.1",
                "SERVIQ_PORT": "8000",
                "SERVIQ_LOG_LEVEL": "INFO",
                "SERVIQ_SECURITY_PROFILE": "isolated_nonprod_stub",
            }
        )
        env.update(overrides)
        return env

    def test_cli_check_config_and_migrations(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            env_valid = self._base_subprocess_env(tmp_dir)

            # Fail closed on missing required SERVIQ_ORG_ID
            env_missing = dict(env_valid)
            del env_missing["SERVIQ_ORG_ID"]
            res_missing = subprocess.run(
                [sys.executable, "-B", "-m", "serviq", "check-config"],
                cwd=tmp_dir,
                env=env_missing,
                capture_output=True,
                text=True,
                timeout=15,
            )
            self.assertEqual(res_missing.returncode, 2)
            self.assertIn("CONFIGURATION_ERROR", res_missing.stderr)

            # Fail closed on production environment
            env_prod = self._base_subprocess_env(tmp_dir, SERVIQ_ENV="production")
            res_prod = subprocess.run(
                [sys.executable, "-B", "-m", "serviq", "check-config"],
                cwd=tmp_dir,
                env=env_prod,
                capture_output=True,
                text=True,
                timeout=15,
            )
            self.assertEqual(res_prod.returncode, 2)
            self.assertIn("PHASE_01_0_FORBIDS_PRODUCTION_ENVIRONMENT", res_prod.stderr)

            # Valid config succeeds
            res_ok = subprocess.run(
                [sys.executable, "-B", "-m", "serviq", "check-config"],
                cwd=tmp_dir,
                env=env_valid,
                capture_output=True,
                text=True,
                timeout=15,
            )
            self.assertEqual(res_ok.returncode, 0, msg=res_ok.stderr)
            self.assertEqual(json.loads(res_ok.stdout)["status"], "VALID")

            # Migrate status -> migrate up -> migrate status
            res_status_1 = subprocess.run(
                [sys.executable, "-B", "-m", "serviq", "migrate", "status"],
                cwd=tmp_dir,
                env=env_valid,
                capture_output=True,
                text=True,
                timeout=15,
            )
            self.assertEqual(res_status_1.returncode, 0, msg=res_status_1.stderr)
            self.assertEqual(
                json.loads(res_status_1.stdout)["pending"],
                ["0001_foundation_bootstrap.sql"],
            )

            res_up = subprocess.run(
                [sys.executable, "-B", "-m", "serviq", "migrate", "up"],
                cwd=tmp_dir,
                env=env_valid,
                capture_output=True,
                text=True,
                timeout=15,
            )
            self.assertEqual(res_up.returncode, 0, msg=res_up.stderr)
            self.assertEqual(len(json.loads(res_up.stdout)["newly_applied"]), 1)

            res_status_2 = subprocess.run(
                [sys.executable, "-B", "-m", "serviq", "migrate", "status"],
                cwd=tmp_dir,
                env=env_valid,
                capture_output=True,
                text=True,
                timeout=15,
            )
            self.assertEqual(res_status_2.returncode, 0, msg=res_status_2.stderr)
            self.assertEqual(json.loads(res_status_2.stdout)["pending"], [])

    def test_live_http_server_startup_and_endpoints(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            port = _find_free_port()
            env = self._base_subprocess_env(tmp_dir, SERVIQ_PORT=str(port))
            proc = subprocess.Popen(
                [sys.executable, "-B", "-m", "serviq", "serve", "--auto-migrate"],
                cwd=tmp_dir,
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            base_url = f"http://127.0.0.1:{port}"
            try:
                deadline = time.monotonic() + 8.0
                live_resp = None
                while time.monotonic() < deadline:
                    if proc.poll() is not None:
                        stdout, stderr = proc.communicate(timeout=2)
                        self.fail(f"Server exited prematurely ({proc.returncode}): {stdout}\n{stderr}")
                    try:
                        live_resp = requests.get(f"{base_url}/health/live", timeout=1.0)
                        if live_resp.status_code == 200:
                            break
                    except requests.RequestException:
                        time.sleep(0.15)

                self.assertIsNotNone(live_resp)
                self.assertEqual(live_resp.status_code, 200)
                self.assertEqual(live_resp.json()["status"], "ALIVE")

                ready_resp = requests.get(f"{base_url}/health/ready", timeout=2.0)
                self.assertEqual(ready_resp.status_code, 503)
                ready_json = ready_resp.json()
                self.assertEqual(ready_json["status"], "NOT_READY")
                self.assertEqual(ready_json["reason"], "SECURITY_DEPENDENCIES_UNINITIALIZED")

                info_resp = requests.get(f"{base_url}/api/v1/system/info", timeout=2.0)
                self.assertEqual(info_resp.status_code, 200)
                self.assertEqual(info_resp.json()["data"]["org_id"], "cli-e2e-org")

                spec_resp = requests.get(f"{base_url}/api/v1/openapi.json", timeout=2.0)
                self.assertEqual(spec_resp.status_code, 200)
                self.assertEqual(spec_resp.json()["openapi"], "3.1.0")
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    try:
                        proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait(timeout=5)
                if proc.stdout:
                    proc.stdout.close()
                if proc.stderr:
                    proc.stderr.close()
