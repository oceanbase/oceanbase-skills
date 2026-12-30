"""Safety checks without network, Docker, a terminal or real object deletion."""
import contextlib
import hashlib
import io
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import compose_destroy as compose
import minio_cleanup as storage
from ocp import DB, LS
from ocp_lab import destroy as ocp


class BucketSafety(unittest.TestCase):
    def test_extra_bucket_unknown_prefix_and_incomplete_upload(self):
        for fault in ('bucket', 'prefix', 'upload'):
            def mc(*args):
                self.assertEqual(args[0], 'ls')
                if args[1] == 'lab/':
                    names = list(ocp.PATHS) + (['other'] if fault == 'bucket' else [])
                    return [dict(key=k + '/') for k in names]
                if '--incomplete' in args:
                    return [{}] if fault == 'upload' else []
                return [dict(key='finaldb20-other/file', size=1)]
            with self.subTest(fault=fault), self.assertRaises(SystemExit):
                storage.preview(mc, ocp.PATHS)

    def test_same_count_and_size_but_new_version(self):
        def mc(*args):
            self.assertEqual(args[0], 'ls')
            if args[1] == 'lab/':
                return [dict(key=k + '/') for k in compose.PATHS]
            if '--incomplete' in args:
                return []
            return [dict(key='item', size=1, versionId=version)]
        version = 1
        before = storage.preview(mc, compose.PATHS)
        version = 2
        with self.assertRaisesRegex(SystemExit, '清单'):
            storage.erase(mc, compose.PATHS, before, Mock())

    def test_delete_refused_or_historical_version_remains(self):
        for denied in (True, False):
            def mc(*args):
                if args[0] == 'rm':
                    self.assertIn('--versions', args)
                    if denied:
                        raise SystemExit('denied')
                    return []
                self.assertEqual(args[0], 'ls')
                if args[1] == 'lab/':
                    return [dict(key=k + '/') for k in compose.PATHS]
                return [] if '--incomplete' in args else [dict(key='item', size=1)]
            before = storage.preview(mc, compose.PATHS)
            with self.assertRaises(SystemExit):
                storage.erase(mc, compose.PATHS, before, Mock())


class DisposableLab(unittest.TestCase):
    def setUp(self):
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        home = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.stack.enter_context(patch.object(Path, 'home', return_value=home))
        self.stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
        self.stack.callback(os.chdir, os.getcwd())
        lab = home / 'oceanseek-lab'
        lab.mkdir()
        os.chdir(str(lab))

    def mock(self, module, name, **kwargs):
        return self.stack.enter_context(patch.object(module, name, **kwargs))


class ComposeDestroy(DisposableLab):
    def setUp(self):
        super().setUp()
        self.gate = self.mock(compose, 'confirm')
        self.docker = self.mock(compose, 'docker', return_value='')
        self.mock(compose, 'resources', return_value=set())
        self.mock(compose, 'preview', return_value={})
        self.mock(compose, 'buckets', return_value=list(compose.PATHS))
        self.erase = self.mock(compose, 'erase')
        self.retired = ({k: 'cid-' + k for k in compose.KEEP}, dict.fromkeys(compose.STORAGE), 'net')
        self.live = (dict(self.retired[0], observer='cid-db'),
                     dict(self.retired[1], business='created'), 'net')
        self.inspect = self.mock(compose, 'inspect_project', return_value=self.retired)

    def test_cancel(self):
        self.gate.side_effect = SystemExit('cancel')
        with self.assertRaises(SystemExit):
            compose.destroy(False, 'original')
        self.docker.assert_not_called()
        self.erase.assert_not_called()

    def test_changed_network(self):
        self.inspect.side_effect = [self.live, self.live[:2] + ('another',)]
        with self.assertRaises(SystemExit):
            compose.destroy(False, 'original')
        self.docker.assert_not_called()
        self.erase.assert_not_called()

    def test_live_then_storage(self):
        self.inspect.side_effect = lambda retired: self.retired if retired else self.live
        compose.destroy(False, 'original')
        self.assertEqual(self.gate.call_count, 1)
        self.assertTrue(self.gate.call_args[1]['destroy_storage'])
        self.assertEqual(self.docker.call_args_list[2][0], ('volume', 'rm', 'business'))
        self.erase.assert_called_once()
        self.assertEqual(self.docker.call_args_list[5][0], ('volume', 'rm', *sorted(compose.STORAGE)))

    def test_retired_mismatch_or_replacement(self):
        for marker in ('other', 'original'):
            Path('.removed').write_text(marker)
            if marker == 'original':
                Path('.compose-replacement').touch()
            with self.assertRaises(SystemExit):
                compose.destroy(True, 'original')
        self.gate.assert_not_called()
        self.docker.assert_not_called()

    def test_retired_bucket_error_keeps_storage(self):
        Path('.removed').write_text('original')
        self.erase.side_effect = SystemExit('locked')
        with self.assertRaises(SystemExit):
            compose.destroy(True, 'original')
        self.docker.assert_not_called()


class OcpDestroy(DisposableLab):
    def setUp(self):
        super().setUp()
        self.r = Mock(ids=dict(storage_id=7), meta=1, state={})
        self.r.identity = dict(paths=['skill-ocp-data/finaldb20', 'skill-ocp-log/finalls20'])
        self.r.cfg = dict(zones=[{}, {}, dict(ip='192.0.2.13')], storage=dict(
            endpoint='http://192.0.2.13:9000', name='skillstore20', region='us-east-1'))
        self.store = dict(self.r.cfg['storage'], id=7, objectStorageType='S3', credentialUsages=[])
        self.rows = {ocp.STORES: [self.store], DB: [dict(id=1, name='ocpfinal', status='RUNNING')], LS: []}
        self.r.api.items.side_effect = self.rows.__getitem__
        self.env = Path('minio.env')
        self.env.write_bytes(b'fixture')
        self.env.chmod(0o600)
        self.worker = self.mock(ocp, 'worker', side_effect=lambda ip, op, *a:
                                [42, hashlib.sha256(b'fixture').hexdigest()] if op == 'inspect' else True)
        self.gate = self.mock(ocp, 'confirm')
        self.preview = self.mock(ocp, 'preview', return_value={'data': 1})
        self.erase = self.mock(ocp, 'erase')

    def test_read_only_plan(self):
        ocp.destroy(self.r, 7, plan=True)
        self.gate.assert_not_called()
        self.r.api.call.assert_not_called()
        self.r.save.assert_not_called()
        self.erase.assert_not_called()

    def test_unknown_reference_shared_or_wrong_id(self):
        for usage in (None, [dict(resourceId=11)], []):
            self.store['credentialUsages'] = usage
            with self.assertRaises(SystemExit):
                ocp.destroy(self.r, 8 if usage == [] else 7)
        self.gate.assert_not_called()
        self.r.api.call.assert_not_called()

    def test_gate_cancellation_and_changes(self):
        for error in ('cancel', 'drift', 'shared'):
            self.store['credentialUsages'] = []
            self.gate.side_effect = SystemExit() if error == 'cancel' else None
            if error == 'drift':
                self.preview.side_effect = [{}, {'changed': 2}]
            if error == 'shared':
                self.preview.side_effect = None
                self.gate.side_effect = lambda *a, **kw: self.store.update(credentialUsages=[{}])
            with self.assertRaises(SystemExit):
                ocp.destroy(self.r, 7)
        self.r.api.call.assert_not_called()
        self.erase.assert_not_called()

    def test_missing_jobs_block_storage(self):
        self.r.verify.side_effect = SystemExit('no LS deletion')
        with self.assertRaises(SystemExit):
            ocp.destroy(self.r, 7)
        self.r.api.call.assert_not_called()

    def test_lost_response_not_retried(self):
        self.r.api.call.side_effect = TimeoutError()
        with self.assertRaises(TimeoutError):
            ocp.destroy(self.r, 7)
        with self.assertRaises(SystemExit):
            ocp.destroy(self.r, 7)
        self.r.api.call.assert_called_once()
        self.assertEqual(self.r.state['pending'], 'delete-storage')
        self.assertTrue(self.env.exists())
        self.erase.assert_not_called()

    def test_still_registered(self):
        with self.assertRaises(SystemExit):
            ocp.destroy(self.r, 7)
        self.assertEqual(self.r.state['pending'], 'delete-storage')
        self.assertTrue(self.env.exists())
        self.erase.assert_not_called()

    def test_partial_failure_retains_credentials_and_record(self):
        self.r.api.call.side_effect = lambda *a, **kw: self.rows[ocp.STORES].clear()
        self.erase.side_effect = SystemExit('locked')
        with self.assertRaises(SystemExit):
            ocp.destroy(self.r, 7)
        self.assertEqual(self.r.state['pending'], 'destroy-minio')
        self.assertTrue(self.env.exists())
        self.assertEqual(self.worker.call_args[0][1], 'inspect')

    def test_success(self):
        self.r.api.call.side_effect = lambda *a, **kw: self.rows[ocp.STORES].clear()
        ocp.destroy(self.r, 7)
        self.r.api.call.assert_called_once_with('integration/objectStorage/7', method='DELETE')
        self.gate.assert_called_once()
        self.assertTrue(self.gate.call_args[1]['destroy_storage'])
        self.erase.assert_called_once()
        self.assertEqual(self.worker.call_args[0][1], 'retire')
        self.assertNotIn('pending', self.r.state)
        self.assertTrue(self.r.state['destroyed'])
        self.assertFalse(self.env.exists())
