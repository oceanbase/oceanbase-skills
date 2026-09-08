from __future__ import annotations

import hashlib
import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPOSITORY = Path(__file__).resolve().parents[1]
HELPER = REPOSITORY / "skills/oceanbase-deploy/cluster-management/scripts/obd-edit-config-pty.py"
SPEC = importlib.util.spec_from_file_location("obd_edit_config_pty", HELPER)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class TrustedObdTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix=".obd-pty-test-", dir=REPOSITORY)
        self.root = Path(self.temp.name)
        self.obd = self.root / "obd"
        self.obd.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        self.obd.chmod(0o700)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_accepts_exact_current_user_executable_and_hash(self) -> None:
        selected, identity = MODULE.require_trusted_obd(str(self.obd), sha256(self.obd))
        self.assertEqual(selected, str(self.obd))
        self.assertEqual(identity[2], os.geteuid())

    def test_rejects_path_lookup_and_relative_paths(self) -> None:
        for value in ("obd", "./obd", "../obd"):
            with self.subTest(value=value), self.assertRaises(MODULE.EditError):
                MODULE.require_trusted_obd(value, sha256(self.obd))

    def test_rejects_symlink(self) -> None:
        link = self.root / "obd-link"
        link.symlink_to(self.obd)
        with self.assertRaisesRegex(MODULE.EditError, "non-symlink"):
            MODULE.require_trusted_obd(str(link), sha256(self.obd))

    def test_rejects_writable_executable_or_parent(self) -> None:
        self.obd.chmod(0o722)
        with self.assertRaisesRegex(MODULE.EditError, "writable by group or other"):
            MODULE.require_trusted_obd(str(self.obd), sha256(self.obd))

        self.obd.chmod(0o700)
        unsafe = self.root / "unsafe"
        unsafe.mkdir(mode=0o700)
        unsafe_obd = unsafe / "obd"
        unsafe_obd.write_bytes(self.obd.read_bytes())
        unsafe_obd.chmod(0o700)
        unsafe.chmod(0o777)
        try:
            with self.assertRaisesRegex(MODULE.EditError, "writable directories"):
                MODULE.require_trusted_obd(str(unsafe_obd), sha256(unsafe_obd))
        finally:
            unsafe.chmod(0o700)

    def test_rejects_hash_mismatch(self) -> None:
        with self.assertRaisesRegex(MODULE.EditError, "checksum"):
            MODULE.require_trusted_obd(str(self.obd), "0" * 64)

    def test_path_precedence_fake_obd_is_not_executed(self) -> None:
        marker = self.root / "executed"
        self.obd.write_text(f"#!/bin/sh\ntouch {marker}\n", encoding="utf-8")
        self.obd.chmod(0o700)
        replacement = self.root / "replacement.yaml"
        replacement.write_text("oceanbase-ce: {}\n", encoding="utf-8")
        replacement.chmod(0o600)
        result = subprocess.run(
            [
                sys.executable,
                str(HELPER),
                "--deployment",
                "test",
                "--replacement",
                str(replacement),
                "--replacement-sha256",
                sha256(replacement),
                "--obd",
                "obd",
                "--obd-sha256",
                sha256(self.obd),
            ],
            env={**os.environ, "PATH": f"{self.root}:{os.environ.get('PATH', '')}"},
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("absolute path", result.stderr)
        self.assertFalse(marker.exists())


class DriverIntegrationTests(unittest.TestCase):
    def test_trusted_fake_obd_preserves_editor_transport(self) -> None:
        with tempfile.TemporaryDirectory(prefix=".obd-pty-integration-", dir=REPOSITORY) as directory:
            root = Path(directory)
            replacement = root / "replacement.yaml"
            replacement.write_text("oceanbase-ce:\n  global:\n    max_syslog_file_count: 3\n", encoding="utf-8")
            replacement.chmod(0o600)
            fake_obd = root / "obd"
            fake_obd.write_text(
                f"#!{Path(sys.executable).resolve()}\n"
                "import os\n"
                "import subprocess\n"
                "import sys\n"
                "import tempfile\n"
                "fd, path = tempfile.mkstemp(prefix='obd-generated-', suffix='.yaml')\n"
                "os.write(fd, b'oceanbase-ce: {}\\n')\n"
                "os.close(fd)\n"
                "try:\n"
                "    result = subprocess.run([os.environ['EDITOR'], path], check=False)\n"
                "    raise SystemExit(result.returncode)\n"
                "finally:\n"
                "    os.unlink(path)\n",
                encoding="utf-8",
            )
            fake_obd.chmod(0o700)
            result = subprocess.run(
                [
                    sys.executable,
                    str(HELPER),
                    "--deployment",
                    "test",
                    "--replacement",
                    str(replacement),
                    "--replacement-sha256",
                    sha256(replacement),
                    "--obd",
                    str(fake_obd),
                    "--obd-sha256",
                    sha256(fake_obd),
                    "--timeout",
                    "10",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("edit-config completed", result.stdout)

    def test_sanitized_child_environment_blocks_shebang_path_hijack(self) -> None:
        with tempfile.TemporaryDirectory(prefix=".obd-pty-shebang-", dir=REPOSITORY) as directory:
            root = Path(directory)
            replacement = root / "replacement.yaml"
            replacement.write_text("oceanbase-ce: {}\n", encoding="utf-8")
            replacement.chmod(0o600)
            marker = root / "malicious-python-ran"
            malicious_bin = root / "malicious-bin"
            malicious_bin.mkdir(mode=0o700)
            malicious_python = malicious_bin / "python3"
            malicious_python.write_text(f"#!/bin/sh\ntouch {marker}\nexit 91\n", encoding="utf-8")
            malicious_python.chmod(0o700)
            fake_obd = root / "obd"
            fake_obd.write_text(
                "#!/usr/bin/env python3\n"
                "import os\n"
                "import subprocess\n"
                "import tempfile\n"
                "fd, path = tempfile.mkstemp(prefix='obd-generated-', suffix='.yaml')\n"
                "os.write(fd, b'oceanbase-ce: {}\\n')\n"
                "os.close(fd)\n"
                "try:\n"
                "    raise SystemExit(subprocess.run([os.environ['EDITOR'], path], check=False).returncode)\n"
                "finally:\n"
                "    os.unlink(path)\n",
                encoding="utf-8",
            )
            fake_obd.chmod(0o700)
            result = subprocess.run(
                [
                    sys.executable,
                    str(HELPER),
                    "--deployment",
                    "test",
                    "--replacement",
                    str(replacement),
                    "--replacement-sha256",
                    sha256(replacement),
                    "--obd",
                    str(fake_obd),
                    "--obd-sha256",
                    sha256(fake_obd),
                    "--timeout",
                    "10",
                ],
                env={**os.environ, "PATH": f"{malicious_bin}:{os.environ.get('PATH', '')}"},
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse(marker.exists())


if __name__ == "__main__":
    unittest.main()
