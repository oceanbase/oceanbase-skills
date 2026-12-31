"""Offline Intel OrbStack preflight boundaries. No Docker daemon needed."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from single_lab import memory


class OrbStackMemory(unittest.TestCase):
    def setUp(self):
        for mock in (patch.object(memory.sys, 'platform', 'darwin'),
                     patch.object(memory.platform, 'machine', return_value='x86_64'),
                     patch.dict(os.environ, DOCKER_HOST='')):
            mock.start()
            self.addCleanup(mock.stop)
        self.samples = [
            'orbstack', 'unix://' + str(Path.home() / '.orbstack/run/docker.sock'),
            'cpu: 2\nmemory_mib: 6144', 'OrbStack x86_64 2 6274445312',
            'max\nmax 100000\nMemAvailable:    5603100 kB',
        ]

    def test_auto_and_explicit_trial(self):
        for budget in (None, 6):
            with patch.object(memory, '_read', side_effect=self.samples) as probe:
                self.assertEqual(memory.orbstack_budget(budget), 6)
                command = probe.call_args[0]
                self.assertIn('never', command)
                self.assertIn('none', command)
                self.assertTrue(any(arg.startswith('sha256:') for arg in command))
        with patch.object(memory, '_read', side_effect=self.samples), self.assertRaises(ValueError):
            memory.orbstack_budget(7)

    def test_boundary_and_invalid_probes(self):
        self.samples[-1] = 'max\nmax 100000\nMemAvailable: 5242880 kB'
        with patch.object(memory, '_read', side_effect=self.samples):
            self.assertEqual(memory.orbstack_budget(), 6)
        for i, value in [(0, 'desktop-linux'), (1, 'ssh://remote'), (2, 'memory_mib: 5120'),
                         (2, 'memory_mib: 16384'), (3, 'OrbStack x86_64 1 6274445312'),
                         (3, 'OrbStack x86_64 2 5368709120'), (3, 'OrbStack x86_64 2 16823189504'),
                         (3, 'OrbStack aarch64 2 6274445312'), (4, 'MemAvailable: 5603100 kB'),
                         (4, 'max\nmax 100000\nMemAvailable: 5242879 kB'),
                         (4, 'max\nmax 100000\nMemAvailable: 9999999 kB'),
                         (4, '4294967296\nmax 100000\nMemAvailable: 5603100 kB'),
                         (4, 'max\n100000 100000\nMemAvailable: 5603100 kB')]:
            samples = self.samples.copy()
            samples[i] = value
            with self.subTest(value=value), patch.object(memory, '_read', side_effect=samples):
                with self.assertRaises(ValueError):
                    memory.orbstack_budget()

    def test_remote_override_and_other_hosts(self):
        with patch.object(memory, '_read') as probe:
            for override in (patch.dict(os.environ, DOCKER_HOST='ssh://remote'),
                             patch.object(memory.sys, 'platform', 'linux'),
                             patch.object(memory.platform, 'machine', return_value='arm64')):
                with override, self.assertRaises(ValueError):
                    memory.orbstack_budget()
            probe.assert_not_called()

    def test_trial_cli_does_not_overwrite_or_mix_sources(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / memory.OVERLAY
            cmd = ['memory.py', '--orbstack', '--output', str(path)]
            for extra in (['--available', '5'], ['--verify'], ['--memory', '5G']):
                with patch.object(sys, 'argv', cmd + extra), self.assertRaises(SystemExit):
                    memory.main()
            with patch.object(sys, 'argv', cmd), patch.object(memory, '_read', side_effect=self.samples):
                memory.main()
            self.assertEqual(memory.verify(path), 6)
            with patch.object(sys, 'argv', cmd), patch.object(memory, '_read', side_effect=self.samples):
                with self.assertRaises(FileExistsError):
                    memory.main()
