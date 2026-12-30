"""Offline regression cases for the single-host Helm removal commands."""
import contextlib
import io
from pathlib import Path
import runpy
import sys
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import helm_minio as minio

HELM = runpy.run_path(str(ROOT / 'scripts/helm-retained.py'))
DB = 'oceanseek-ob-1002-zone1-abc123-'


class Volumes(unittest.TestCase):
    def setUp(self):
        self.rows = [[DB + k, 'uid-' + k, 'pv-' + k] for k in ('data-file', 'log')]
        self.before = dict(rows=self.rows, storage=dict(volume='pv-minio'), ns='original')
        self.claims = [dict(metadata=dict(name=n, uid=u), spec=dict(volumeName=v),
                            status=dict(phase='Bound')) for n, u, v in self.rows]
        self.pvs = [dict(metadata=dict(name=v), spec=dict(claimRef=dict(name=n, namespace='oceanseek')),
                         status=dict(phase='Bound')) for n, u, v in self.rows]

    def verify(self):
        data = {'pvc': self.claims, 'pv': self.pvs}
        verify = HELM['verify_volumes']
        with patch.dict(verify.__globals__, get=lambda kind: dict(items=data[kind])):
            verify(self.before)

    def test_original_two_bound_claims(self):
        with contextlib.redirect_stderr(io.StringIO()) as err, self.assertRaisesRegex(SystemExit, '卸载未完成'):
            self.verify()
        for name, _, volume in self.rows:
            self.assertIn(name + ' Bound PV ' + volume + ' Bound', err.getvalue())

    def test_pv_outlives_claim(self):
        self.claims.clear()
        self.pvs[0]['status']['phase'] = 'Released'
        with contextlib.redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit):
            self.verify()
        self.assertIn('pv-data-file Released', err.getvalue())

    def test_remaining_minio_is_expected(self):
        self.claims[:] = [dict(metadata=dict(name=minio.CLAIM))]
        self.pvs[:] = [dict(metadata=dict(name='pv-minio'), spec={})]
        self.verify()

    def test_no_replacement_needed_and_stale_plan_rejected(self):
        main = HELM['main']
        discard = Mock()
        record = Mock()
        record.read_text.return_value = '{"ns":"original","storage":{}}'
        with patch.dict(main.__globals__, get=lambda *a: dict(metadata=dict(uid='original')),
                        storage=lambda: {}, RECORD=record, discard=discard,
                        plan=lambda before: (self.rows, 'current')), patch.object(
                Path, 'home', return_value=Path('/tmp')), patch.object(
                Path, 'cwd', return_value=Path('/tmp/oceanseek-lab')), contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(SystemExit):
                main('purge-retained', 'stale')
            discard.assert_not_called()
            main('purge-retained')
            discard.assert_called_once()

    def test_confirm_then_changed_plan_blocks_removal(self):
        discard = HELM['discard']
        delete = Mock()
        with patch.dict(discard.__globals__, confirm=Mock(), remove_business=delete,
                        plan=Mock(side_effect=[(self.rows, 'ok'), ([], 'new')])):
            with self.assertRaises(SystemExit):
                discard(self.before, self.rows, 'ok')
            delete.assert_not_called()


class BucketChecks(unittest.TestCase):
    def test_extra_bucket_blocks_destroy(self):
        with patch.object(minio, 'buckets', return_value=list(minio.BUCKETS) + ['unrelated']), \
                patch.object(minio, 'mc') as call:
            with self.assertRaises(SystemExit):
                minio.empty_store([], Mock())
            call.assert_not_called()

    def test_object_still_present_stops_before_removing_bucket(self):
        with patch.object(minio, 'buckets', return_value=list(minio.BUCKETS)), \
                patch.object(minio, 'objects', return_value=[{}]), patch.object(minio, 'mc') as call:
            with self.assertRaisesRegex(SystemExit, '仍有对象'):
                minio.empty_store([], Mock())
            call.assert_called_once_with([], 'rm', '--recursive', '--force', '--versions', 'lab/oceanseek-data/')

    def test_bucket_still_present_blocks_followup(self):
        with patch.object(minio, 'buckets', return_value=list(minio.BUCKETS)), \
                patch.object(minio, 'objects', return_value=[]), patch.object(minio, 'mc') as call:
            with self.assertRaisesRegex(SystemExit, '无法确认桶已删除'):
                minio.empty_store([], Mock())
            call.assert_called_once_with([], 'rb', 'lab/oceanseek-data')

    def test_external_endpoint_rejected(self):
        def get(kind, name):
            if kind == 'pod':
                return dict(metadata=dict(ownerReferences=[]), spec=dict(containers=[], volumes=[]))
            return dict(data=dict(endpoint='https://external.example'))
        with self.assertRaisesRegex(SystemExit, '内置 MinIO'):
            minio.check_server(get, {})


class Destroy(unittest.TestCase):
    def setUp(self):
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        self.destroy = HELM['destroy']
        self.data = dict(ns='uid', rows=[], storage={'volume': 'pv-minio'})
        self.calls = Mock()
        record = Mock()
        record.exists.return_value = False
        stack.enter_context(patch.dict(
            self.destroy.__globals__, RECORD=record, inventory=Mock(return_value=self.data),
            get=lambda *args: dict(items=[dict(metadata=dict(name=minio.CLAIM))]),
            releases=lambda: [dict(name='oceanseek', status='deployed', revision='1')],
            minio_identity=Mock(return_value=('pod', 'pv')), confirm=self.calls.confirm, save=self.calls.save,
            retired=lambda: True, plan=lambda before: ([], 'digest'), remaining_volumes=Mock(),
            remove_business=self.calls.remove_business, delete_store=self.calls.delete_store))
        stack.enter_context(patch.object(minio, 'preview', self.calls.preview))
        stack.enter_context(patch.object(minio, 'buckets', return_value=list(minio.BUCKETS)))
        stack.enter_context(patch('subprocess.run', self.calls.run))
        stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
        stack.enter_context(contextlib.redirect_stderr(io.StringIO()))

    def test_cancelled_destroy_never_uninstalls(self):
        self.calls.confirm.side_effect = SystemExit('cancel')
        with self.assertRaises(SystemExit):
            self.destroy('target', True)
        self.assertEqual([item[0] for item in self.calls.mock_calls], ['preview', 'confirm'])
        self.assertTrue(self.calls.confirm.call_args[1]['destroy_storage'])

    def test_new_pod_after_confirmation(self):
        self.destroy.__globals__['minio_identity'].side_effect = [('pod', 'pv'), ('changed', 'pv')]
        with self.assertRaisesRegex(SystemExit, '确认期间'):
            self.destroy('target', True)
        self.calls.run.assert_not_called()
        self.calls.delete_store.assert_not_called()

    def test_residual_volume_blocks_object_deletion(self):
        self.calls.remove_business.side_effect = SystemExit('卸载未完成')
        with self.assertRaisesRegex(SystemExit, '卸载未完成'):
            self.destroy('target', True)
        self.calls.delete_store.assert_not_called()

    def test_one_confirmation_for_whole_operation(self):
        self.destroy('target', True)
        self.assertEqual([item[0] for item in self.calls.mock_calls],
                         ['preview', 'confirm', 'save', 'run', 'remove_business', 'delete_store'])
        self.assertIn('uninstall', self.calls.run.call_args[0][0])

    def test_explicit_storage_flag_required(self):
        with patch.object(Path, 'home', return_value=Path('/tmp')), patch.object(
                Path, 'cwd', return_value=Path('/tmp/oceanseek-lab')):
            with self.assertRaisesRegex(SystemExit, '--delete-object-storage'):
                HELM['main']('destroy', 'live')
        self.calls.confirm.assert_not_called()
