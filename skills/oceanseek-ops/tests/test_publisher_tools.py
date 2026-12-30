"""Publisher prerequisites should fail before downloads or target changes."""

import runpy
import subprocess
import sys
import unittest
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class PublisherToolsTest(unittest.TestCase):
    def run_publisher(self, mode, failing, budget=None, available=32):
        calls = []

        def execute(argv, **kwargs):
            calls.append(argv[0])
            if argv[0] == "skopeo":
                self.assertIn("--help", argv)
                if failing in argv:
                    raise subprocess.CalledProcessError(1, argv)
            else:
                self.assertEqual(argv[0], "ssh")
                self.assertEqual(Path(kwargs["stdin"].name).name, "prepare.sh")
                self.assertEqual(argv[-1], "bash -se -- " + mode)
                data = ("COMPOSE_AVAILABLE_GIB=%d\n" % available).encode()
                return subprocess.CompletedProcess(argv, 0, stdout=data)

        args = ["single-lab.py", mode, "--transport", "skopeo", "--dedicated-host", "example.org"]
        if budget is not None:
            args.extend(["--memory", str(budget) + "G"])

        def offline(kind, folder, transport, memory_gib=None):
            self.assertEqual(kind, mode)
            if mode == "compose":
                self.assertEqual(memory_gib, budget or (23 if available >= 23 else 6))
            else:
                self.assertIsNone(memory_gib)
            sys.exit("offline")

        with patch.object(sys, "argv", args), patch.object(
            sys, "path", [str(ROOT / "scripts")] + sys.path
        ):
            main = runpy.run_path(str(ROOT / "scripts/single-lab.py"))["main"]
            with patch("shutil.which", return_value="/usr/bin/tool"), patch(
                "shutil.disk_usage"
            ) as disk, patch("subprocess.run", side_effect=execute), patch.dict(
                main.__globals__, build=offline
            ):
                disk.return_value.free = 32 * 1024**3
                err = StringIO()
                with redirect_stderr(err), self.assertRaises(SystemExit) as exc:
                    main()
                if failing:
                    self.assertEqual(exc.exception.code, 2)
                    self.assertIn("Skopeo", err.getvalue())
                    self.assertNotIn("ssh", calls)
                else:
                    self.assertEqual(exc.exception.code, "offline")
                    self.assertEqual(calls.count("ssh"), 1)
                    self.assertNotIn("short SQL validation", err.getvalue())

    def test_unsupported_copy(self):
        self.run_publisher("compose", "copy")

    def test_unsupported_inspect(self):
        self.run_publisher("helm", "inspect")

    def test_download_failure_only_reads(self):
        self.run_publisher("helm", None)

    def test_compose_budget(self):
        self.run_publisher("compose", None)
        self.run_publisher("compose", None, available=22)
        for budget in (6, 12, 20, 22, 23, 24):
            self.run_publisher("compose", None, budget)

    def test_recheck_and_final_notice(self):
        args = ["single-lab.py", "compose", "--dedicated-host", "example.org"]
        with patch.object(sys, "path", [str(ROOT / "scripts")] + sys.path):
            from single_lab import build, memory
            main = runpy.run_path(str(ROOT / "scripts/single-lab.py"))["main"]

        def fake_build(mode, folder, transport, memory_gib):
            nonlocal bundle
            bundle = folder
            (folder / memory.OVERLAY).write_text(memory.render(memory_gib))
            build.write_sums(folder)

        def execute(argv, **kwargs):
            self.assertEqual(argv[0], 'ssh')
            if kwargs.get('stdout') == subprocess.PIPE:
                data = ('COMPOSE_AVAILABLE_GIB=%d\n' % next(probes)).encode()
                return subprocess.CompletedProcess(argv, 0, stdout=data)
            actions.append(argv[-1])
            if 'tar -xf' in argv[-1]:
                overlay = bundle / memory.OVERLAY
                self.assertEqual(memory.verify(overlay), expected)
                self.assertIn(build.sha(overlay), (bundle / 'SHA256SUMS').read_text())
            if 'install.sh' in argv[-1]:
                print('PASS unattended compose', file=sys.stderr)

        for start, end, request, expected in [(32, 22, None, 6), (22, 23, None, 23),
                                               (32, 20, 16, 16), (32, 12, 16, None),
                                               (32, 5, None, None), (5, 5, None, None)]:
            probes = iter([start, end])
            actions, bundle, err = [], None, StringIO()
            cli = args + (['--memory', str(request)] if request else [])
            with patch.object(sys, "argv", cli), patch("shutil.which", return_value="/usr/bin/tool"), \
                    patch("shutil.disk_usage") as disk, patch.dict(main.__globals__, build=fake_build), \
                    patch("subprocess.run", side_effect=execute), patch("subprocess.Popen") as tar, \
                    redirect_stderr(err):
                disk.return_value.free = 32 * 1024**3
                tar.return_value.__enter__.return_value.wait.return_value = 0
                if expected is None:
                    with self.assertRaisesRegex(ValueError, "short by"):
                        main()
                    self.assertFalse(actions)
                    continue
                main()
                _, marker, after = err.getvalue().partition("PASS unattended compose")
                self.assertTrue(marker)
                self.assertEqual("short SQL validation only" in after, expected < 23)
                if expected < 23:
                    self.assertIn("stress testing, performance testing or production", after)
                    self.assertIn("23 GiB total", after)
                    self.assertIn("%d GiB is for" % expected, after)
