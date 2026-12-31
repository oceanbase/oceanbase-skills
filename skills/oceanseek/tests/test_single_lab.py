"""Offline checks for the single-host publisher. Run on a dedicated pooled VM."""
import gzip
import hashlib
import json
import shlex
import tarfile
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from single_lab import build


class LoginHintsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='test login ')
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.folder = self.home / 'oceanseek-lab'
        self.folder.mkdir()
        self.env = dict(HOME=tmp.name, PATH='/usr/bin:/bin', LC_ALL='C')

    def install(self, mode, passed=True):
        port, setup = {
            'compose': (43061, 'DC=(docker compose -p custom -f "custom config.yaml")'),
            'helm': (43062, 'KN=(kubectl --kubeconfig "$PWD/test config" --context demo -n custom)'),
        }[mode]
        (self.folder / (mode + '.sh')).write_text(f"SQL_PORT={port}\n" + setup + """
db_password() { touch unexpected-read; echo dummy-private-value; }
""")
        (self.folder / 'sql.sh').write_text("echo SQL PASS" if passed else "echo SQL FAILED")
        result = subprocess.run(['bash', str(build.HERE / 'install.sh'), mode],
                                cwd=self.folder, env=self.env, capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode == 0, passed)
        self.assertFalse((self.folder / 'unexpected-read').exists())
        self.assertNotIn('dummy-private-value', result.stdout + result.stderr +
                         (self.folder / 'install.log').read_text())
        lines = result.stdout.splitlines()
        if not passed:
            for marker in ('mysql ', 'Database initial password', 'port-forward', 'PASS unattended'):
                self.assertNotIn(marker, result.stdout)
            return
        self.assertEqual(lines[-1], 'PASS unattended ' + mode)
        self.assertEqual(lines[-3], f'mysql -h127.0.0.1 -P{port} -uroot@sys -p')
        label = 'Database initial password (run privately on the target host): '
        self.assertTrue(lines[-2].startswith(label))
        hint = lines[-2][len(label):]
        for command in (hint, lines[-3]):
            subprocess.run(['bash', '-n', '-c', command], check=True, env=self.env)
        if mode == 'helm':
            self.kn = ['kubectl', '--kubeconfig', str(self.folder.resolve() / 'test config'),
                       '--context', 'demo', '-n', 'custom']
            subprocess.run(['bash', '-n', '-c', lines[-5]], check=True, env=self.env)
            self.assertEqual(shlex.split(lines[-5]), self.kn + [
                'port-forward', '--address', '127.0.0.1', 'svc/oceanseek-sql', '43062:2883'])
        return hint

    def test_no_hints_on_failed_sql(self):
        for mode in ('compose', 'helm'):
            with self.subTest(mode=mode):
                self.install(mode, passed=False)

    def test_compose_login_and_private_command(self):
        hint = self.install('compose')
        stub = r"""
docker() {
    test "$PWD" = "$HOME/oceanseek-lab" || return 1
    printf '%s\n' "$@" > "$HOME/args"
    printf fixture
}
"""
        result = subprocess.run(['bash', '-c', stub + hint], check=True, cwd=self.home,
                                env=self.env, text=True, capture_output=True, timeout=5)
        self.assertEqual(result.stdout, 'fixture\n')
        self.assertEqual((self.home / 'args').read_text().splitlines(), [
            'compose', '-p', 'custom', '-f', 'custom config.yaml',
            'exec', '-T', 'observer', 'cat', '/run/secrets/ob_root_password'])

    def test_helm_login_and_private_command(self):
        hint = self.install('helm')
        stub = r"""
kubectl() {
    printf '%s\n' "$@" > "$HOME/args"
    printf '%s' "$DATA"
    if [ "$STATUS" != 0 ]; then echo "fixture diagnostic" >&2; fi
    return "$STATUS"
}
"""
        for data, status, success in [('Zml4dHVyZQ==', 0, True), ('', 0, False),
                                      ('', 1, False), ('Zml4dHVyZQ==', 1, False),
                                      ('Zml4!!!!', 0, False)]:
            with self.subTest(data=data, status=status):
                result = subprocess.run(['bash', '-c', stub + hint], cwd=self.home,
                                        env=dict(self.env, DATA=data, STATUS=str(status)),
                                        text=True, capture_output=True, timeout=5)
                self.assertEqual(result.returncode == 0, success)
                self.assertNotIn("fixture diagnostic", result.stderr)
                self.assertEqual(result.stdout, 'fixture\n' if success else '')
                self.assertEqual((self.home / 'args').read_text().splitlines(), self.kn[1:] + [
                    'get', 'secret', 'oceanseek-db-root', '--allow-missing-template-keys=false',
                    '-o', 'jsonpath={.data.password}'])

    def test_compose_windows_examples(self):
        guide = (ROOT / 'references/compose.md').read_text()
        command = 'docker exec oceanseek-observer-1 cat /run/secrets/ob_root_password'
        self.assertIn('```powershell\n' + command + '; if ($LASTEXITCODE -eq 0) { Write-Host }', guide)
        git_bash, = [line for line in guide.splitlines() if line.startswith('MSYS2_ARG_CONV_EXCL=')]
        stub = r"""
docker() {
    test "$MSYS2_ARG_CONV_EXCL" = /run/secrets/ || return 1
    test "$*" = "exec oceanseek-observer-1 cat /run/secrets/ob_root_password" || return 1
    printf fixture
}
"""
        result = subprocess.run(['bash', '-c', stub + git_bash], check=True, cwd=self.home,
                                env=self.env, text=True, capture_output=True, timeout=5)
        self.assertEqual(result.stdout, 'fixture\n')


class ReleaseTest(unittest.TestCase):
    def test_empty_host_recipes(self):
        for script in build.HERE.glob("*.sh"):
            subprocess.run(["bash", "-n", str(script)], check=True)
        files = (build.HERE / "files.lock").read_text().splitlines()
        for line in files:
            mode, filename, digest, *sources = line.split()
            self.assertIn(mode, ("compose", "helm"))
            self.assertRegex(digest, "^[0-9a-f]{64}$")
            self.assertTrue(sources and all(url.startswith("https://") for url in sources))

    def test_raw_and_gzip_docker_layers(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / 'cfg').write_bytes(b'{}')
            (folder / 'raw').write_bytes(b'raw layer')
            (folder / 'compressed').write_bytes(gzip.compress(b'compressed layer'))
            data = dict(config={'digest': 'sha256:cfg'}, layers=[
                dict(digest='sha256:raw', mediaType='application/vnd.oci.image.layer.v1.tar'),
                dict(digest='sha256:compressed', mediaType='application/vnd.docker.image.rootfs.diff.tar.gzip')])
            with tarfile.open(folder / 'out.tar', 'w') as tar:
                build.docker_archive(tar, 'test:v1', data, folder)
            with tarfile.open(folder / 'out.tar') as tar:
                entry, = json.load(tar.extractfile('manifest.json'))
                self.assertEqual(entry['RepoTags'], ['test:v1'])
                self.assertEqual([tar.extractfile(n).read() for n in entry['Layers']],
                                 [b'raw layer', b'compressed layer'])

    def test_image_pins(self):
        rows = [line.split() for line in (build.HERE / "images.lock").read_text().splitlines()]
        for mode, count in (("compose", 8), ("helm", 15)):
            refs = [ref for target, ref, _, _ in rows if target in (mode, "both")]
            self.assertEqual(len(set(refs)), count)
            self.assertEqual(len(refs), count)
        for target, ref, digest, config in rows:
            self.assertRegex(digest, "^sha256:[0-9a-f]{64}$")
            self.assertRegex(config, "^sha256:[0-9a-f]{64}$")
            if "@" in ref:
                self.assertTrue(ref.endswith("@" + digest))
                self.assertEqual(target, "helm")

    def test_public_origins(self):
        from urllib.parse import urlsplit
        files = (build.HERE / "files.lock").read_text().splitlines()
        rows = [line.split()[3:] for line in files]
        rpms = ROOT / "scripts/ocp_lab/manifest"
        rows += [[line.split()[1]] for line in rpms.read_text().splitlines()]
        for row in rows:
            for raw in row:
                u = urlsplit(raw)
                self.assertEqual(u.scheme, "https")
                self.assertIn(u.hostname, {"github.com", "get.helm.sh", "rancher-mirror.rancher.cn",
                                          "mirrors.aliyun.com", "download.docker.com", "mirrors.oceanbase.com"})
                self.assertIsNone(u.username)
                self.assertFalse(u.query)
        for line in (build.HERE / 'images.lock').read_text().splitlines():
            self.assertTrue(line.split()[1].startswith('quay.io/'))

    @patch.object(build.time, 'sleep', return_value=None)
    def test_public_retry_without_bundle(self, _):
        with tempfile.TemporaryDirectory() as tmp, patch.object(build, 'HERE', Path(tmp) / "empty"):
            dest = Path(tmp) / "oceanseek-1.0.3.tgz"
            digest = hashlib.sha256(b"public").hexdigest()
            def fetch(args):
                self.assertEqual(args[:2], ["curl", "-q"])
                self.assertEqual(args[args.index("--proto-redir") + 1], "=https")
                if args[-1].endswith("/first"):
                    return subprocess.CompletedProcess(args, 28)
                dest.write_bytes(b"public")
                return subprocess.CompletedProcess(args, 0)

            with patch.object(build.subprocess, 'run', side_effect=fetch) as downloader:
                build.download(dest, digest, "https://example.org/first", "https://example.org/second")
                self.assertEqual(downloader.call_count, 2)
                with self.assertRaisesRegex(RuntimeError, "Public download failed"):
                    build.download(dest, digest, "https://example.org/first")

    def test_skopeo_does_not_use_registry_login(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(build.subprocess, 'check_output', side_effect=OSError) as inspect:
                with self.assertRaises(OSError):
                    build.image(Path(tmp)/'image', 'quay.io/test/example@sha256:1', 'sha256:1', 'helm')
                self.assertIn('--no-creds', inspect.call_args[0][0])
            with patch.object(build.subprocess, 'run', side_effect=OSError) as copy:
                with self.assertRaises(OSError):
                    build.image(Path(tmp)/'image', 'quay.io/test/example:1', 'sha256:1', 'compose')
                self.assertIn('--src-no-creds', copy.call_args[0][0])

    @patch.object(build.time, 'sleep', return_value=None)
    def test_chart_network_failure_and_corruption(self, _):
        chart = "oceanseek-1.0.3.tgz"
        digest, = [line.split()[2] for line in (build.HERE / "files.lock").read_text().splitlines()
                   if line.split()[1] == chart]
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / chart
            with patch.object(build.subprocess, "run", return_value=subprocess.CompletedProcess([], 28)):
                build.download(dest, digest, "https://invalid.example/")
                self.assertEqual(hashlib.sha256(dest.read_bytes()).hexdigest(), digest)
                with self.assertRaises(RuntimeError):
                    build.download(Path(tmp) / "other", digest, "https://invalid.example/")
            dest.write_bytes(b"invalid")
            with patch.object(build.subprocess, "run", return_value=subprocess.CompletedProcess([], 0)):
                with self.assertRaisesRegex(RuntimeError, "SHA-256 mismatch"):
                    build.download(dest, digest, "https://invalid.example/")


if __name__ == "__main__":
    unittest.main()
