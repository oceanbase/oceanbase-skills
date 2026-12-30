"""Offline tests for the Compose budget and single-lab entry point."""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
from single_lab import build, memory


class ComposeMemory(unittest.TestCase):
    def test_totals_and_engine_headroom(self):
        for gib in range(6, 129):
            limits, engines = memory.allocate(gib)
            self.assertEqual(len(limits), 14)
            self.assertEqual(sum(limits.values()), gib * 1024)
            self.assertEqual(len(engines), 4)
            for name, cap in engines.items():
                if name == 'observer' and gib < 8:
                    self.assertEqual(cap, 4096)
                else:
                    self.assertLess(cap, limits[name])
            self.assertEqual(len({limits['logservice-%d' % i] for i in range(1, 4)}), 1)
        self.assertEqual(memory.allocate(12)[0]['minio'], 1024)
        self.assertEqual(memory.allocate(20)[0]['observer'], 10240)
        self.assertEqual(memory.allocate(20)[0]['minio'], 2048)
        self.assertEqual(memory.allocate(20)[0]['logservice-3'], 2432)

    def test_automatic_and_explicit_selection(self):
        for available, expected in [(6, 6), (12, 6), (22, 6), (23, 23), (64, 23)]:
            self.assertEqual(memory.choose_budget(available), expected)
        for requested in (6, 7, 12, 16, 20, 22, 23, 24, 32):
            self.assertEqual(memory.choose_budget(32, requested), requested)
        for available, requested in [(5, None), (22, 23), (12, 16), (32, 5)]:
            with self.assertRaises(ValueError):
                memory.choose_budget(available, requested)

    def test_existing_docker_budget(self):
        with tempfile.TemporaryDirectory() as d:
            dest = Path(d) / memory.OVERLAY
            command = [sys.executable, str(build.HERE / 'memory.py'), '--output', str(dest)]
            for args, expected in [(['--available', '22'], 6), (['--available', '23'], 23),
                                   (['--available', '32', '--memory', '16G'], 16),
                                   (['--available', '12', '--memory', '16G'], None),
                                   (['--available', '5'], None)]:
                result = subprocess.run(command + args, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                self.assertEqual(result.returncode == 0, expected is not None)
                if expected is None:
                    self.assertFalse(dest.exists())
                    continue
                self.assertEqual(memory.verify(dest), expected)
                limits, _ = memory.allocate(expected)
                rows = ''.join('%s %d\n' % (s, m * 1024**2) for s, m in limits.items())
                check = subprocess.run(command + ['--check-limits'], input=rows.encode(),
                                       check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                self.assertEqual(b'short SQL validation only' in check.stderr, expected < 23)
                dest.unlink()

    def test_inputs(self):
        for text in ['20', '20G', '20g', '20GiB']:
            self.assertEqual(memory.parse_budget(text), 20)
        for text in ['5G', '0', '-20', '2T', '20G;true', '12 34', '20GB', '']:
            with self.assertRaises(argparse.ArgumentTypeError):
                memory.parse_budget(text)

    def test_below_recommended_warns_without_blocking(self):
        with tempfile.TemporaryDirectory() as d:
            for gib in range(6, 25):
                dest = Path(d) / ('budget-%d.yaml' % gib)
                command = [sys.executable, str(build.HERE / 'memory.py'), '--memory',
                           str(gib), '--output', str(dest)]
                result = subprocess.run(command, check=True, stderr=subprocess.PIPE)
                self.assertEqual(memory.verify(dest), gib)
                self.assertEqual(b'uses 23 GiB total' in result.stderr, gib < 23)
                self.assertEqual(b'internal minimum' in result.stderr, gib < 8)

    def test_rendered_model(self):
        limits, engines = memory.allocate(20)
        services = {key: {'mem_limit': val * 1024**2} for key, val in limits.items()}
        for key, val in engines.items():
            services[key]['environment'] = ['MEMORY_LIMIT=%dM' % val]
        services['observer']['environment'] = {'MEMORY_LIMIT': '8704M'}
        services['observer']['mem_limit'] = '10240m'
        memory.check_model(20, services)
        services['minio']['mem_limit'] = '1g'
        with self.assertRaises(ValueError):
            memory.check_model(20, services)
        del services['minio']
        with self.assertRaises(ValueError):
            memory.check_model(20, services)

    def test_actual_docker_limits(self):
        limits, _ = memory.allocate(12)
        rows = ['%s %d' % (s, m * 1024**2) for s, m in limits.items()]
        memory.check_limits(12, rows)
        for bad in (rows[:-1], rows + rows[:1], ['observer 0'] + rows[1:]):
            with self.assertRaises(ValueError):
                memory.check_limits(12, bad)

    def test_new_file_only_and_drift(self):
        with tempfile.TemporaryDirectory() as d:
            dest = Path(d) / memory.OVERLAY
            command = [sys.executable, str(build.HERE / 'memory.py'), '--memory', '20G', '--output', str(dest)]
            subprocess.run(command, check=True)
            self.assertEqual(memory.verify(dest), 20)
            self.assertNotEqual(subprocess.run(command, stderr=subprocess.PIPE).returncode, 0)
            dest.write_text(dest.read_text() + '  unexpected: {}\n')
            with self.assertRaises(ValueError):
                memory.verify(dest)

    def test_publish_inputs(self):
        def fake_download(path, *args):
            path.write_text('verified')
        with tempfile.TemporaryDirectory() as d, patch.object(build, 'image'), patch.object(build, 'download', fake_download):
            folder = Path(d)
            build.build('compose', folder, memory_gib=20)
            self.assertEqual(memory.verify(folder / memory.OVERLAY), 20)
            self.assertEqual((folder / 'compose.yaml').read_text(), 'verified')
            sums = (folder / 'SHA256SUMS').read_text()
            self.assertIn(build.sha(folder / memory.OVERLAY) + '  ' + memory.OVERLAY, sums)
            self.assertIn('oceanseek:4.6.3.1-', (folder / 'images.list').read_text())
        with tempfile.TemporaryDirectory() as d, patch.object(build, 'image'), patch.object(build, 'download', fake_download):
            folder = Path(d)
            build.build('helm', folder)
            self.assertFalse((folder / memory.OVERLAY).exists())
            sums = (folder / 'SHA256SUMS').read_text()
            for name in ('LICENSE-ob-operator.txt', 'THIRD-PARTY-NOTICES.md'):
                self.assertEqual((folder / name).read_bytes(), (build.HERE / name).read_bytes())
                self.assertIn(build.sha(folder / name) + '  ' + name, sums)
            self.assertIn('oceanseek:4.6.3.1-', (folder / 'images.list').read_text())
            with self.assertRaises(ValueError):
                build.build('helm', folder, memory_gib=12)

    def test_reject_before_ssh(self):
        for mode, cap in [('helm','20G'), ('compose','5G')]:
            run = subprocess.run([sys.executable, str(SCRIPTS / 'single-lab.py'), mode, '--memory', cap,
                                  '--dedicated-host','invalid.example'], stderr=subprocess.PIPE, timeout=10)
            self.assertEqual(run.returncode, 2, run.stderr)


if __name__ == '__main__':
    unittest.main()
