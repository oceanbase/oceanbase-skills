"""Keep generated passwords out of the retained OBD output."""

import io
import runpy
import secrets
import unittest
from pathlib import Path

redact = runpy.run_path(
    str(Path(__file__).resolve().parents[1] / "scripts/ocp_lab/redact.py")
)["redact"]


class RedactionTest(unittest.TestCase):
    def setUp(self):
        self.root = secrets.token_hex(12)
        # Exercise longest-first replacement and duplicate credentials.
        self.proxy = self.root + secrets.token_hex(4)
        self.admin = secrets.token_hex(12)
        self.config = {
            "oceanbase-ce": {
                "global": {"root_password": self.root, "proxyro_password": self.proxy}
            },
            "obproxy-ce": {"global": {"proxyro_password": self.proxy}},
            "ocp-server-ce": {"global": {"admin_password": self.admin}},
        }

    def test_clean_passwords_keep_task(self):
        line = f"-p'{self.proxy}'\r{self.admin} {self.root}\n/task/42\n"
        source = io.BytesIO(b"\xff" + line.encode())
        dst = io.BytesIO()
        redact(self.config, source, dst)
        self.assertEqual(
            dst.getvalue(), b"\xff-p'[redacted]'\r[redacted] [redacted]\n/task/42\n"
        )

    def test_missing_config_does_not_echo(self):
        self.config["oceanbase-ce"]["global"]["root_password"] = None
        dst = io.BytesIO()
        with self.assertRaises(ValueError):
            redact(self.config, io.BytesIO(b"private"), dst)
        self.assertFalse(dst.getvalue())
