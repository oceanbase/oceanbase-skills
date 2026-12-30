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
