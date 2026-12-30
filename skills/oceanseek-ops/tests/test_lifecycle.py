"""Lifecycle guards, transport failures and exact task identity."""
from pathlib import Path
from types import SimpleNamespace
import json
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch, Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import ocp
from single_lab import registry


class Power(unittest.TestCase):
    def setUp(self):
        self.cfg = json.loads((ROOT / 'assets/ocp.json').read_text())
        db, ls = self.cfg['oceanseek'], self.cfg['logservice']
        self.db = dict(id=7, type='PRIMARY', clusterMode='DISTRIBUTED_SHARED_STORAGE',
                       minObBuildVersion=db['version'], name=db['name'], status='RUNNING',
                       zones=[dict(servers=[dict(ip=z['ip'])]) for z in self.cfg['zones'] if z['observer']])
        self.ls = dict(id=2, name=ls['name'], version=ls['version'], status='RUNNING',
                       associatedObClusters=[dict(id=7, name=db['name'])])
        self.api = Mock()
        self.api.items.side_effect = lambda path: [self.db if path == ocp.DB else self.ls]
        self.args = SimpleNamespace(action='stop', ls_id=2, cluster_id=7, timeout=15,
                                    confirm=db['name'] + '/7')

    def power(self):
        ocp.power(self.api, self.cfg, self.args)

    def test_no_write_on_wrong_target(self):
        for field, value in [('cluster_id', 8), ('ls_id', 5), ('confirm', 'wrong'), ('timeout', 0)]:
            with patch.object(self.args, field, value), self.assertRaises(SystemExit):
                self.power()
        for key, value in [('clusterMode', 'DISTRIBUTED'), ('zones', []), ('status', 'STARTING')]:
            with patch.dict(self.db, {key: value}), self.assertRaises(SystemExit):
                self.power()
        for key, value in [('status', 'STOPPED'), ('associatedObClusters', [])]:
            with patch.dict(self.ls, {key: value}), self.assertRaises(SystemExit):
                self.power()
        self.api.call.assert_not_called()

    @patch.object(ocp, 'stage')
    @patch.object(ocp, 'task')
    def test_idempotent_cycle(self, task, verify):
        def post(path, method):
            self.assertEqual(method, 'POST')
            self.db['status'] = {'ob/clusters/7/stop': 'STOPPED',
                                 'ob/clusters/7/start': 'RUNNING'}[path]
            return dict(id=9)

        self.api.call.side_effect = post
        for action in ('stop', 'stop', 'start', 'start'):
            self.args.action = action
            self.power()
        self.assertEqual(task.call_count, 2)
        self.assertEqual(verify.call_count, 3)
        self.assertEqual(self.api.call.call_count, 2)

    @patch.object(ocp, 'stage')
    def test_timeout_no_resubmit(self, verify):
        self.api.call.side_effect = TimeoutError()
        with self.assertRaises(TimeoutError):
            self.power()
        self.api.call.assert_called_once_with('ob/clusters/7/stop', method='POST')


class PublicDownload(unittest.TestCase):
    @patch.object(registry.time, 'sleep')
    def test_retry_short_part(self, sleep):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / 'public'
            sizes = iter([1, 3])
            def curl(argv, stdout):
                self.assertEqual(argv[1], '-q')
                self.assertEqual(argv[argv.index('--range') + 1], '5-7')
                Path(argv[argv.index('--output') + 1]).write_bytes(b'x' * next(sizes))
                return subprocess.CompletedProcess(argv, 0, stdout=b'206')
            with patch.object(registry.subprocess, 'run', side_effect=curl):
                self.assertEqual(registry.segment('https://example.org', dest, 5, 8, 8).read_bytes(), b'xxx')
            sleep.assert_called_once()

    def test_reject_remote_path(self):
        with self.assertRaises(ValueError):
            registry.key('sha256:../../tmp')
        with self.assertRaises(ValueError):
            registry.fetch(None, 'example.org/a/tag:v1', 'abc')

    def test_corrupt_manifest(self):
        with patch.object(registry.subprocess, 'run', return_value=subprocess.CompletedProcess(
                [], 0, stdout=b'invalid')), self.assertRaises(RuntimeError):
            registry.manifest('https://example.org', 'sha256:' + '1' * 64, None)


class Retained(unittest.TestCase):
    def setUp(self):
        import runpy
        self.module = runpy.run_path(str(ROOT / 'scripts/helm-retained.py'))

    def inventory(self, resources):
        snapshot = self.module['snapshot']
        with patch.dict(snapshot.__globals__, get=lambda *a: {'items': resources}):
            return snapshot()

    def test_ignore_other_resources(self):
        actual = self.inventory([
            {'kind': 'Secret', 'metadata': {'name': 'other', 'uid': 'other'}},
            {'kind': 'Secret', 'metadata': {'name': 'oceanseek-db-root', 'uid': 'original'},
             'data': {'password': 'never-inventory-credentials'}}])
        self.assertEqual(actual, [])

    def test_refuse_other_storage(self):
        with self.assertRaises(SystemExit):
            self.inventory([dict(kind='PersistentVolumeClaim',
                                 metadata=dict(name='oceanseek-ob-1002-zone1-abc123-data-file', uid='test'),
                                 spec=dict(storageClassName='shared', volumeName='test'))])

    def test_protected_volumes_never_in_plan(self):
        protected = ['oceanseek-minio-data', 'oceanseek-minio-root',
                     'oceanseek-storage', 'oceanseek-ob-other-minio']
        self.assertEqual(self.inventory([dict(metadata=dict(name=name)) for name in protected]), [])
        with patch('subprocess.run') as call:
            for name in protected:
                with self.assertRaises(SystemExit):
                    self.module['discard']({}, [[name, 'uid', 'pv-1']], 'digest')
            call.assert_not_called()

    def test_discard_requires_uid(self):
        discard = self.module['discard']
        rows = [['oceanseek-ob-1002-zone1-abc123-data-file', 'original', 'pv-1']]
        prompt = Mock(side_effect=SystemExit('cancel'))
        with patch.dict(discard.__globals__, check_pv=Mock(), verify_volumes=Mock(),
                        storage=lambda: {}, confirm=prompt,
                        plan=lambda before: (rows, 'digest')), patch('subprocess.run') as run:
            with self.assertRaises(SystemExit):
                discard({'storage': {}}, rows, 'digest')
            run.assert_not_called()
            prompt.side_effect = None
            discard({'storage': {}}, rows, 'digest')
            self.assertEqual(prompt.call_count, 2)
            args, kwargs = run.call_args_list[0]
            self.assertIn('/api/v1/namespaces/oceanseek/persistentvolumeclaims/oceanseek-ob-1002-zone1-abc123-data-file', args[0])
            self.assertEqual(json.loads(kwargs['input'].decode())['preconditions']['uid'], 'original')
            self.assertEqual(kwargs['stdout'], subprocess.DEVNULL)


class Readiness(unittest.TestCase):
    def test_transient_retry_only_for_select(self):
        script = (ROOT / 'scripts/lab-ops.sh').read_text()
        function = script[script.index('select_scalar() {'):script.index('case "$action" in')]
        with tempfile.TemporaryDirectory() as tmp:
            body = r'''
set -eu
tmp="$1"
sleep(){ :; }
fake_mysql(){
  echo x >> "$tmp/calls"
  if [[ $(wc -l < "$tmp/calls") == 1 ]]; then echo 'ERROR 2013 (HY000)' >&2;return 1;fi
  echo 38G
}
SQL=(fake_mysql)
if select_scalar 'ALTER SYSTEM SET x=1';then exit 1;fi
if select_scalar 'SELECT 1; DROP TABLE x';then exit 1;fi
[[ ! -e $tmp/calls ]]
[[ $(select_scalar "SELECT value FROM example") == 38G ]]
[[ $(wc -l < "$tmp/calls") == 2 ]]
'''
            subprocess.run(['bash', '-c', function + body, '_', tmp], check=True)

    def test_private_vault_only(self):
        import runpy
        dest = runpy.run_path(str(ROOT / 'scripts/tenant-drill.py'))['destination']
        with tempfile.TemporaryDirectory() as tmp:
            vault = Path(tmp) / 'vault'
            vault.write_text(json.dumps(dict(endpoint='https://example.org', bucket='demo',
                                             access_id='sample', access_key='example')))
            vault.chmod(0o644)
            with self.assertRaises(SystemExit):
                dest(vault, 'drill')
            vault.chmod(0o600)
            self.assertTrue(dest(vault, 'drill').startswith('s3://demo/drill/'))
            other = Path(tmp) / 'alias'
            other.symlink_to(vault)
            with self.assertRaises(SystemExit):
                dest(other, 'drill')


class HelmRemoval(unittest.TestCase):
    def invoke(self, uid, allow=True, residual=False):
        script = ROOT / 'scripts/lab-uninstall.sh'
        # Simulate CRs disappearing immediately while an LS Pod is terminating.
        body = r'''
set -euo pipefail
source "$1"
namespace=oceanseek
here=mock
target=helm@disposable
probe=qa_1_2
python3(){ echo "$2" >>steps; [[ $allow == yes && ! ( $2 == verify-volumes && $residual == yes ) ]]; }
echo original >.original-resources.json
sleep(){ echo wait >>steps; }
mock_helm(){ echo "$1" >>steps; [[ $1 == uninstall ]] || echo '[]'; }
mock_kubectl(){
    case "$2" in
        namespace) echo "$actual" ;;
        pods) if ! grep -q wait steps; then echo pending; else echo done; fi ;;
    esac
}
jq(){
    if [[ $1 == -er ]]; then cat "$3"; return; fi
    local payload
    read -r payload
    if [[ $1 == -r && $payload == pending ]];then echo old-ls;fi
    if [[ $1 == -e && $payload == pending ]];then return 1;fi
}
actual=$2
allow=$3
residual=$4
fail(){ echo "$*" >&2; exit 1; }
H=(mock_helm)
K=(mock_kubectl)
KN=(mock_kubectl)
remove_helm_release
'''
        with tempfile.TemporaryDirectory() as tmp:
            p = subprocess.run(['bash', '-c', body, '_', str(script), uid, 'yes' if allow else 'no',
                                'yes' if residual else 'no'],
                               cwd=tmp, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            steps = Path(tmp) / 'steps'
            return p.returncode, steps.read_text().splitlines() if steps.exists() else []

    def test_wrong_namespace_refuses_before_uninstall(self):
        code, steps = self.invoke('changed')
        self.assertNotEqual(code, 0)
        self.assertNotIn("uninstall", steps)

    def test_aborted_confirmation_does_not_run_hook(self):
        code, steps = self.invoke('original', False)
        self.assertNotEqual(code, 0)
        self.assertEqual(steps, ['record'])

    def test_waits_for_pods_after_member_disappears(self):
        self.assertEqual(self.invoke('original'), (0, ['record', 'uninstall', 'list', 'wait', 'verify-storage', 'verify-volumes']))


    def test_bound_volumes_never_pass(self):
        code, steps = self.invoke('original', residual=True)
        self.assertNotEqual(code, 0)
        self.assertEqual(steps[-1], 'verify-volumes')
