"""Offline safety regressions. No network clients or real deletion operations."""
import contextlib
import io
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch, Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import manual_confirm
from ocp import DB, LS
from ocp_lab.objects import inventory

Removal = runpy.run_path(str(ROOT / 'scripts/ocp-remove.py'))['Removal']


class Prompts(unittest.TestCase):
    def test_refuse_pipe_even_with_answers(self):
        cmd = [sys.executable, str(ROOT / 'scripts/manual_confirm.py'), 'target', 'scope']
        p = subprocess.run(cmd, input=b'y\n', stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn('交互终端', p.stderr.decode())

    def test_single_confirmation(self):
        for answer in ('Y', 'y', '', 'N', 'yes', ' y', 'y ', 'target', EOFError(), KeyboardInterrupt()):
            with self.subTest(answer=answer), patch('sys.stdin'), patch('sys.stdout', new=io.StringIO()) as out, \
                    patch.object(out, 'isatty', return_value=True), \
                    patch('os.tcgetpgrp', return_value=os.getpgrp()), patch('termios.tcflush') as flush, \
                    patch('builtins.input', side_effect=[answer]) as prompt:
                if answer in ('Y', 'y'):
                    manual_confirm.confirm('target', 'test only')
                else:
                    with self.assertRaisesRegex(SystemExit, '已取消'):
                        manual_confirm.confirm('target', 'test only')
                prompt.assert_called_once()
                flush.assert_called_once()
                question = prompt.call_args[0][0]
                self.assertIn('Y 或 y', question)
                self.assertNotIn('target', question)
                self.assertEqual(out.getvalue().count('target'), 1)
                self.assertIn('test only', out.getvalue())
                self.assertIn('对象存储', out.getvalue())

    def test_refuse_background_terminal(self):
        with patch('sys.stdin'), patch('sys.stdout'), patch('os.tcgetpgrp', return_value=-1), \
                patch('builtins.input') as prompt:
            with self.assertRaisesRegex(SystemExit, '前台交互终端'):
                manual_confirm.confirm('target', 'scope')
            prompt.assert_not_called()


class DedicatedRemoval(unittest.TestCase):
    def setUp(self):
        os.umask(0o077)
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        tmp = self.stack.enter_context(tempfile.TemporaryDirectory())
        self.stack.callback(os.chdir, os.getcwd())
        os.chdir(tmp)
        self.stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
        self.cfg = json.loads((ROOT / 'assets/ocp.json').read_text())
        self.ids = dict(cluster_id=9, metadb_id=1, logservice_id=4, storage_id=3,
                        host_ids_by_zone=dict(zone1=2, zone2=3, zone3=4))
        zones = [dict(name=z['name'], servers=[dict(ip=z['ip'], hostId=i)])
                 for i, z in enumerate(self.cfg['zones'], 2)]
        ai, ls = self.cfg['oceanseek'], self.cfg['logservice']
        self.meta = dict(id=1, name='ocpfinal', status='RUNNING')
        self.ai = dict(id=9, name=ai['name'], status='STOPPED', type='PRIMARY',
                       clusterMode='DISTRIBUTED_SHARED_STORAGE', minObBuildVersion=ai['version'],
                       attributes=dict(ObjectStorageRef=dict(path=ai['object_path'])),
                       zones=[z for z, spec in zip(zones, self.cfg['zones']) if spec['observer']])
        self.ls = dict(id=4, name=ls['name'], status='RUNNING', version=ls['version'],
                       zones=zones, associatedObClusters=[dict(id=9, name=ai['name'])])
        store = dict(self.cfg['storage'], id=3, objectStorageType='S3', credentialUsages=[
            dict(resourceId=9, resourceName=ai['name'], resourceType='SHARED_STORAGE_CLUSTER'),
            dict(resourceId=4, resourceName=ls['name'], resourceType='LOG_SERVICE_CLUSTER')])
        self.rows = {LS: [self.ls], DB: [self.meta, self.ai], 'integration/objectStorage': [store]}
        self.api = Mock()
        self.api.items.side_effect = self.rows.__getitem__
        self.api.call.side_effect = self.call
        self.writes = []
        self.prompts = Mock()
        self.objects = Mock(return_value={'manifest': 'original'})
        self.stack.enter_context(patch.dict(Removal.__init__.__globals__,
                                           confirm=self.prompts, inventory=self.objects))

    def call(self, path, body=None, method=None):
        if path == LS + '/4' and not method:
            return json.loads(json.dumps(dict(self.ls, objectStoreUrl='s3://' + self.cfg['logservice']['object_path'])))
        if path.startswith('tasks/instances/') and not method:
            return dict(id=int(path.split('/')[-1]), name='mock', operation='EXECUTE',
                        status='SUCCESSFUL', subtasks=[dict(status='SUCCESSFUL', operation='EXECUTE')])
        self.writes.append((path, method, body))
        if path == DB + '/9' and method == 'DELETE':
            self.rows[DB] = [self.meta]
            self.ls['associatedObClusters'] = []
        elif path == LS + '/4/stop' and method == 'POST':
            self.ls['status'] = 'STOPPED'
        elif path == LS + '/4' and method == 'DELETE':
            self.assertEqual(body, dict(force=False))
            self.rows[LS] = []
        else:
            self.fail('Unexpected operation')
        return dict(id=10 + len(self.writes))

    def session(self):
        return Removal(self.api, self.cfg, self.ids, 5)

    def test_order_two_separate_gates_and_read_only_recheck(self):
        self.session().remove_ai()
        self.session().remove_ai()
        self.session().remove_ls()
        self.session().remove_ls()
        self.session().verify()
        self.assertEqual(self.prompts.call_count, 2)
        self.assertEqual([c[0][0].split('/')[0] for c in self.prompts.call_args_list], ['AI', 'LS'])
        self.assertEqual(self.writes, [(DB + '/9', 'DELETE', None), (LS + '/4/stop', 'POST', None),
                                      (LS + '/4', 'DELETE', dict(force=False))])

    def test_refuse_missing_confirmation_and_wrong_target(self):
        self.prompts.side_effect = SystemExit('cancel')
        with self.assertRaises(SystemExit):
            self.session().remove_ai()
        self.prompts.assert_called_once()
        self.ids['cluster_id'] = 1
        with self.assertRaises(SystemExit):
            self.session()
        self.assertFalse(self.writes)

    def test_ls_refuses_missing_ai_job_or_cancel(self):
        with self.assertRaises(SystemExit):
            self.session().remove_ls()
        self.session().remove_ai()
        self.prompts.side_effect = SystemExit('cancel')
        with self.assertRaises(SystemExit):
            self.session().remove_ls()
        self.assertEqual(len(self.writes), 1)

    def test_recheck_after_confirmation(self):
        self.prompts.side_effect = lambda *a: self.ls['associatedObClusters'].append(dict(id=22))
        with self.assertRaises(SystemExit):
            self.session().remove_ai()
        self.assertFalse(self.writes)

    def test_refuse_missing_or_shared_ls_association(self):
        self.session().remove_ai()
        for value in (None, [dict(id=9)], [dict(id=22)]):
            self.ls['associatedObClusters'] = value
            with self.assertRaises(SystemExit):
                self.session().remove_ls()
        self.assertEqual(len(self.writes), 1)

    def test_only_detail_explicitly_reports_empty_association(self):
        self.session().remove_ai()
        self.ls['status'] = 'RUNNING'
        row = dict(self.ls)
        del row['associatedObClusters']
        self.rows[LS] = [row]
        self.session().inspect(None, 'RUNNING')
        del self.ls['associatedObClusters']
        with self.assertRaises(SystemExit):
            self.session().inspect(None, 'RUNNING')
        self.assertEqual(len(self.writes), 1)

    def test_deprecated_ls_deletes_without_rejected_stop(self):
        self.session().remove_ai()
        self.ls['status'] = 'DEPRECATED'
        for zone in self.ls['zones']:
            for server in zone['servers']:
                server['status'] = 'RUNNING'
        self.session().remove_ls()
        self.assertNotIn((LS + '/4/stop', 'POST', None), self.writes)
        self.assertIn((LS + '/4', 'DELETE', dict(force=False)), self.writes)
        self.ls['zones'][0]['servers'][0]['status'] = 'STOPPED'
        with self.assertRaises(SystemExit):
            self.session().expected_ls_status('RUNNING')

    def test_changed_storage_stops_followup(self):
        self.session().remove_ai()
        self.objects.return_value = dict(manifest='changed')
        with self.assertRaises(SystemExit):
            self.session().remove_ls()
        self.assertEqual(len(self.writes), 1)

    def test_lost_response_never_resubmits(self):
        def interrupted(*args, **kwargs):
            result = self.call(*args, **kwargs)
            if kwargs.get('method') == 'DELETE':
                raise TimeoutError()
            return result
        self.api.call.side_effect = interrupted
        with self.assertRaises(TimeoutError):
            self.session().remove_ai()
        with self.assertRaises(SystemExit):
            self.session().remove_ai()
        self.assertEqual(len(self.writes), 1)

    def test_inventory_uses_only_list_and_read(self):
        self.cfg['storage']['endpoint'] = 'http://' + self.cfg['zones'][2]['ip'] + ':9000'
        row = dict(key='file', size=7, etag='1', status='success', type='file')
        mc = Mock(side_effect=[json.dumps(row).encode(), b'content'])
        with patch.dict(inventory.__globals__, mc=mc):
            self.assertEqual(inventory(self.cfg, 'oceanseek')['count'], 1)
        self.assertEqual([call[0][1] for call in mc.call_args_list], ['list', 'read'])


class ComposeRemoval(unittest.TestCase):
    def invoke(self, action, allow):
        services = ('credentials-init minio minio-init logservice-1 logservice-2 logservice-3 '
                    'logservice-bootstrap observer observer-bootstrap obagent cluster-network '
                    'alertmanager prometheus host-info-init').split()
        volumes = ('credentials minio-data observer-data observer-log prometheus-data '
                   'alertmanager-data connection-info').split()
        volumes += ['logservice-{}-{}'.format(i, k) for i in range(1, 4) for k in ('log', 'store')]
        model = dict(services={s: {} for s in services},
                     volumes={v: {'name': 'oceanseek_' + v} for v in volumes})
        model['services']['minio']['volumes'] = [{'source': v} for v in volumes[:2]]
        body = r'''
set -euo pipefail
source "$1"
here=mock
target=compose@disposable
probe=qa
tmp=$PWD
action=$2
allow=$3
python3(){ echo "$1" >>steps; [[ $allow == yes ]]; }
docker_mock(){
    case "$1 $2" in
        "volume ls") cat current.volumes ;;
        "volume inspect") echo '[{"Driver":"local","Options":null}]' ;;
        "volume rm")
            echo "$*" >>steps
            shift 2
            for vol;do sed -i "/^$vol\$/d" current.volumes;done ;;
        "inspect -f") echo healthy ;;
        *) return 1 ;;
    esac
}
compose_mock(){
    case "$1" in
        config) cat config.json ;;
        ps) if [[ $2 == -q ]];then echo storage-id;fi ;;
        stop|rm) echo "$*" >>steps ;;
        *) return 1 ;;
    esac
}
D=(docker_mock)
DC=(compose_mock)
decommission_compose
'''
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'config.json').write_text(json.dumps(model))
            current = root / 'current.volumes'
            current.write_text(''.join('oceanseek_' + x + '\n' for x in volumes))
            cmd = ['bash', '-c', body, '_', str(ROOT / 'scripts/lab-uninstall.sh'),
                   action, 'yes' if allow else 'no']
            p = subprocess.run(cmd, cwd=tmp, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            self.assertEqual(p.returncode == 0, allow, p.stderr.decode())
            steps = (root / 'steps').read_text().splitlines()
            self.assertEqual(steps[0], 'mock/manual_confirm.py')
            self.assertEqual(len(steps), (4 if action == 'uninstall' else 3) if allow else 1)
            for step in steps[1:]:
                self.assertNotIn('minio', step)
                self.assertNotIn('credentials', step)
            count = 2 if allow and action == 'uninstall' else len(volumes)
            self.assertEqual(len(current.read_text().splitlines()), count)

    def test_both_entrypoints_abort_before_mutation(self):
        for action in ('detach', 'uninstall'):
            self.invoke(action, False)

    def test_no_deletion_of_storage(self):
        for action in ('detach', 'uninstall'):
            self.invoke(action, True)
