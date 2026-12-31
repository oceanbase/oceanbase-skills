"""Regression checks for the dedicated-site entry and temporary OBD plugin.

Run on an isolated ALinux 3 test node with the pinned ob-deploy RPM installed.
No actual OBD command is issued. Only a temporary home is modified.
"""

import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parent.parent
LAB = ROOT / "scripts/ocp_lab"
CONTROL = "192.0.2.10"
WORKERS = ["192.0.2.11", "192.0.2.12", "192.0.2.13"]


class TopologyTest(unittest.TestCase):
    def test_multinic_wrong_peer_route_refused_before_install(self):
        with tempfile.TemporaryDirectory() as tmp:
            ip = Path(tmp) / "ip"
            ip.write_text("""#!/usr/bin/env bash
if [[ $1 == -o ]]; then
    echo '3: site inet 192.0.2.10/24 scope global site'
else
    echo "$4 dev eth0 src 10.0.2.2"
fi
""")
            ip.chmod(0o700)
            account = Path(tmp) / "id"
            account.write_text("#!/bin/sh\necho oslab\n")
            account.chmod(0o700)
            # Model the supported host so this test reaches the routing check on ARM too.
            uname = Path(tmp) / "uname"
            uname.write_text('#!/bin/sh\ntest "$1" = -m && echo x86_64\n')
            uname.chmod(0o700)
            grep = Path(tmp) / "grep"
            grep.write_text("""#!/bin/sh
if [ "$3" = /etc/os-release ]; then
    echo 'NAME="Alibaba Cloud Linux 3"' | /usr/bin/grep "$1" "$2"
else
    exec /usr/bin/grep "$@"
fi
""")
            grep.chmod(0o700)
            result = subprocess.run(
                ["bash", str(LAB / "preflight.sh"), CONTROL, "oslab", CONTROL] + WORKERS,
                env=dict(os.environ, PATH=tmp + ":/usr/bin:/bin", HOME="/home/oslab"),
                stderr=subprocess.PIPE, timeout=5)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b"Route to 192.0.2.11 uses 10.0.2.2", result.stderr)

    def test_reject_unsafe_arguments(self):
        for args in (
            WORKERS,
            [CONTROL] + WORKERS[:2] + [CONTROL],
            ["127.0.0.1"] + WORKERS,
            ["224.0.0.1"] + WORKERS,
            ["not-a-host"] + WORKERS,
        ):
            with self.subTest(args=args):
                result = subprocess.run(
                    ["bash", str(ROOT / "scripts/ocp-lab.sh"), "--dedicated-site"] + args,
                    stdin=subprocess.DEVNULL,
                    timeout=5,
                    stderr=subprocess.PIPE,
                    env=dict(os.environ, PATH="/usr/bin:/bin"),
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn(b"Preflight", result.stderr)


class LoginHintsTest(unittest.TestCase):
    def test_login_only_after_sql_and_audits(self):
        # Run the actual final checks and output, without any host preparation or SSH.
        script = (ROOT / "scripts/ocp-lab.sh").read_text()
        tail = script[script.index('bash "$base/verify-sql"'):]
        setup = """set -euo pipefail
base=$HOME
py=check_audit
check_audit() { test "${1##*/}" != "$FAIL"; }
"""
        for failure in ("verify-sql", "metadb.py", "audit.py", "requests-audit.py", ""):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory(prefix="ocp home ") as home:
                (Path(home) / "verify-sql").write_text(
                    'test "$FAIL" != verify-sql && test "$1" = "192.0.2.11" && test "$2" = "192.0.2.12"\n')
                password = Path(home) / "ocp-test/instance/db.pw"
                password.parent.mkdir(parents=True)
                password.write_text("fixture")
                env = dict(HOME=home, PATH="/usr/bin:/bin", FAIL=failure)
                result = subprocess.run(["bash", "-c", setup + tail, "_", CONTROL] + WORKERS,
                                        cwd=home, env=env, capture_output=True, text=True, timeout=5)
                self.assertNotIn("fixture", result.stdout + result.stderr)
                if failure:
                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(result.stdout, "")
                    continue
                self.assertEqual(result.returncode, 0)
                hint = 'cat "$HOME/ocp-test/instance/db.pw" && echo'
                self.assertEqual(result.stdout.splitlines(), [
                    "SQL login from the control host:",
                    "mysql -h192.0.2.11 -P2881 -uroot@sys -p",
                    "Database initial password (run privately on the control host): " + hint,
                    "PASS unattended",
                ])
                output = subprocess.check_output(["bash", "-c", hint], cwd=home, env=env, timeout=5)
                self.assertEqual(output, b"fixture\n")


class PluginTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.home = Path(directory.name)
        relative = "plugins/ocp-server/4.2.1/takeover.py"
        self.plugin = self.home / ".obd" / relative
        self.plugin.parent.mkdir(parents=True)
        shutil.copyfile(str(Path("/usr/obd") / relative), str(self.plugin))
        self.original = self.plugin.read_bytes()

    def invoke(self):
        with patch.dict(os.environ, HOME=str(self.home)):
            with patch.object(sys, "argv", ["hook.py", CONTROL]):
                runpy.run_path(str(LAB / "hook.py"))

    @patch("subprocess.run")
    def test_reject_changed_plugin(self, start):
        changed = self.original + b"\n"
        self.plugin.write_bytes(changed)
        with self.assertRaisesRegex(SystemExit, "pinned release"):
            self.invoke()
        start.assert_not_called()
        self.assertEqual(self.plugin.read_bytes(), changed)

    @patch("subprocess.run")
    def test_restore_after_obd_failure(self, start):
        def fail(cmd, env, stdin, check):
            self.assertEqual(cmd, ["obd", "cluster", "start", "ocpfinal"])
            self.assertEqual(env["OCP_LAB_IP"], CONTROL)
            self.assertEqual(env["IO_DEFAULT_CONFIRM"], "1")
            self.assertEqual(stdin, subprocess.DEVNULL)
            self.assertTrue(check)
            self.assertIn(b"OCP_LAB_PREPARE", self.plugin.read_bytes())
            raise subprocess.CalledProcessError(1, cmd)

        start.side_effect = fail
        with self.assertRaises(subprocess.CalledProcessError):
            self.invoke()
        start.assert_called_once()
        self.assertEqual(self.plugin.read_bytes(), self.original)
        self.assertFalse(self.plugin.with_suffix(".pending").exists())

    @patch("subprocess.run")
    def test_preserve_concurrent_change(self, start):
        changed = self.original + b"# concurrent change\n"
        start.side_effect = lambda *a, **kw: self.plugin.write_bytes(changed)
        with self.assertRaisesRegex(SystemExit, "concurrently"):
            self.invoke()
        self.assertEqual(self.plugin.read_bytes(), changed)


if __name__ == "__main__":
    unittest.main()
