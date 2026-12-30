"""Offline checks for stable release selection, provenance and existing installations."""
import hashlib
import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest
import yaml

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
SPEC = importlib.util.spec_from_file_location('release', SCRIPTS / 'helm-release.py')
release = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(release)


def entry(version, digest='a' * 64):
    url = f'{release.RELEASES}/oceanseek-{version}/oceanseek-{version}.tgz'
    return dict(name='oceanseek', version=version, urls=[url], digest=digest)


def choose(*entries, request='latest'):
    return release.select({'entries': {'oceanseek': entries}}, request, release.pinned())


class HelmRelease(unittest.TestCase):
    def test_stable_order_and_explicit_selection(self):
        items = [entry('1.0.9'), entry('1.0.10'), entry('2.0.0-rc.1'),
                 dict(entry('3.0.0'), deprecated=True)]
        self.assertEqual(choose(*items)[:2], ('1.0.10', '1.0.10'))
        self.assertEqual(choose(*items, request='1.0.9')[:2], ('1.0.10', '1.0.9'))

    def test_reject_bad_sources_and_ambiguous_results(self):
        for items in [[entry('1.0.0')], [entry('1.0.9'), entry('1.0.9')],
                      [entry('1.0.9', 'x')], [entry(release.pinned()[0])],
                      [dict(entry('1.0.9'), urls=['https://example.org/unknown'])]]:
            with self.assertRaises(ValueError):
                choose(*items)

    def test_chart_and_digest(self):
        version, digest = release.pinned()
        raw = (SCRIPTS / 'single_lab' / f'oceanseek-{version}.tgz').read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), digest)
        release.validate_chart(raw, digest, version, yaml)
        with self.assertRaises(ValueError):
            release.validate_chart(raw, digest, '1.0.99', yaml)
        with self.assertRaises(ValueError):
            release.validate_chart(raw + b'bad', digest, version, yaml)

    def test_original_chart_selection_for_maintenance(self):
        ops = (SCRIPTS / 'lab-ops.sh').read_text()
        code = ops[ops.index('    pkg=$(awk'):ops.index('    K=(kubectl')]
        with tempfile.TemporaryDirectory() as tmp:
            for versions, ok in [(['1.0.0'], True), (['1.0.3'], True), ([], False),
                                 (['1.0.0', '1.0.3'], False), (['1.0.99'], False)]:
                Path(tmp, 'files.lock').write_text(''.join(
                    f'helm oceanseek-{v}.tgz digest url\n' for v in versions))
                result = subprocess.run(['bash', '-ec', 'fail(){ exit 1; }\n'+code+'echo "$pkg"'],
                                        cwd=tmp, stdout=subprocess.PIPE)
                self.assertEqual(result.returncode == 0, ok)
                if ok:
                    self.assertEqual(result.stdout.decode().strip(), f'oceanseek-{versions[0]}.tgz')
