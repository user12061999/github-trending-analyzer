"""Portable project backups use an isolated local route and temporary storage."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
import copy
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import json
import os
import threading
from unittest.mock import patch

from src import discovery_backup as backup, discovery_workspace as workspace, history_db
from src.discovery_sources import entry
from src.search_server import make_handler
from tests.storage import IsolatedStorageTestCase
from tests.test_discovery_backup import create_release_watch
from tests.test_discovery_workspace import run


@contextmanager
def backup_dashboard():
    with ThreadingHTTPServer(('127.0.0.1', 0), make_handler()) as server:
        worker = threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True)
        worker.start()

        def request(payload=None, *, path='/api/project-backup', raw=None, headers=None, method='POST'):
            body = raw if raw is not None else json.dumps(payload, ensure_ascii=False).encode()
            with closing(HTTPConnection(*server.server_address, timeout=10)) as connection:
                connection.request(method, path, body=None if method == 'GET' else body, headers=headers or {})
                response = connection.getresponse()
                return response.status, json.loads(response.read())
        try:
            yield request
        finally:
            server.shutdown()
            worker.join()


class BackupHTTPTests(IsolatedStorageTestCase):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, {'DISCOVERY_EMBED_MODEL': ''}))

    def fixture(self, *, large=False):
        project = run('project_save', name='Portable texture project', profile='Unity', goal='Texture size',
                      constraints='WebGL under 5 MB')['item']['id']
        source = entry('github', 'lab/texture', 'https://github.com/lab/texture', 'Texture compression')
        trial = dict(version='v2', notes='Measured locally', verified=True, outcome='success',
                     tested_at='2026-12-30', environment=dict(runtime='Unity 2022.3', platform='WebGL', device='Pixel'),
                     measurements=[dict(name='Build size', unit='MB', before=7.2, after=4.8, direction='lower')])
        report = run('save', project_id=project, title='Texture comparison',
                     body=('Evidence ' * 7000 if large else 'Evidence [S1]'),
                     sources=[source], trials={'S1': trial})['id']
        if large:
            for _ in range(48):
                run('save', project_id=project, id=report, title='Texture comparison', body='Evidence ' * 7000,
                    trials={'S1': {**trial, 'notes': 'Repeated observation ' * 280, 'new_attempt': True}})
        watch = run('track_add', project_id=project, query='Texture compression', profile='Unity', mode='quick',
                    sources=['github'], interval_hours=24)['item']['id']
        other = run('project_save', name='Separate private project')['item']['id']
        run('save', project_id=other, title='Unrelated report', body='Do not export this project')
        return project, report, watch, other

    def snapshot(self):
        with closing(history_db.get_connection()) as db:
            return tuple(db.iterdump())

    def export(self, request, project, browser=None):
        status, data = request(dict(action='backup_export', project_id=project, browser=browser or {}))
        self.assertEqual(status, 200, data)
        return data['backup']

    def test_large_project_roundtrips_through_dedicated_route_with_paused_watches(self):
        project, report, watch, other = self.fixture(large=True)
        original = run('get', project_id=project, id=report)['item']
        with backup_dashboard() as request:
            exported = self.export(request, project)
            payload = dict(action='backup_import', backup=exported, name='Restored large project')
            self.assertGreater(len(json.dumps(payload).encode()), 320000)
            self.assertEqual(len(exported['reports']), 1)
            self.assertEqual(len(exported['watches']), 1)
            self.assertEqual(exported['project']['id'], project)
            before = self.snapshot()
            status, preview = request(dict(action='backup_preview', backup=exported))
            self.assertEqual(status, 200, preview)
            self.assertEqual(preview['summary']['attempts'], 49)
            self.assertTrue(self.snapshot() == before, 'Preview wrote to SQLite')
            status, restored = request(payload)
            self.assertEqual(status, 200, restored)
        target = restored['item']['id']
        self.assertNotIn(target, (project, other))
        reports = run('list', project_id=target)['items']
        self.assertEqual(len(reports), 1)
        copied = reports[0]
        self.assertEqual((copied['body'], copied['sources'][0]['measurements']),
                         (original['body'], original['sources'][0]['measurements']))
        self.assertEqual(copied['sources'][0]['attempts'], 49)
        self.assertEqual(run('trial_list', id=copied['id'], project_id=target, sid='S1')['total'], 49)
        restored_watch, = run('track_list', project_id=target)['items']
        self.assertTrue(restored_watch['paused'])
        self.assertNotEqual(restored_watch['id'], watch)
        self.assertFalse(run('track_get', project_id=project, id=watch)['item']['paused'])
        self.assertEqual(run('list', project_id=other)['total'], 1)
        self.assertEqual(run('get', project_id=project, id=report)['item'], original)

    def test_preview_of_valid_document_does_not_create_a_fresh_database(self):
        project, _, _, _ = self.fixture()
        with backup_dashboard() as request:
            exported = self.export(request, project)
            fresh = self.storage_root / 'preview-only.db'
            with patch.object(history_db, 'DEFAULT_DB_PATH', str(fresh)):
                status, result = request(dict(action='backup_preview', backup=exported))
            self.assertEqual(status, 200, result)
            self.assertFalse(fresh.exists())

    def test_release_version_two_and_legacy_query_version_one_use_the_same_local_route(self):
        project, _, _, other = self.fixture()
        create_release_watch(project)
        create_release_watch(other, repo='other/private')
        with backup_dashboard() as request, patch('urllib.request.urlopen') as network, \
                patch('src.discovery.ask') as ai, patch.object(workspace, 'vector') as embedding:
            exported = self.export(request, project)
            self.assertEqual(exported['version'], 2)
            self.assertEqual(len(exported['watches']), 2)
            original = next(watch for watch in exported['watches'] if watch['config'].get('kind') == 'release')
            self.assertEqual(original['config']['repo'], 'lab/texture')
            self.assertNotIn('other/private', json.dumps(exported))
            before = self.snapshot()
            for version in (1, backup.VERSION + 1):
                document = copy.deepcopy(exported)
                document['version'] = version
                for action in ('backup_preview', 'backup_import'):
                    status, result = request(dict(action=action, backup=document, name='Invalid version'))
                    self.assertEqual(status, 400, result)
                    self.assertEqual(self.snapshot(), before)
            status, result = request(dict(action='backup_preview', backup=exported))
            self.assertEqual(status, 200, result)
            self.assertEqual(self.snapshot(), before)
            status, restored = request(dict(action='backup_import', backup=exported, name='Release HTTP restore'))
            self.assertEqual(status, 200, restored)
            copied = self.export(request, restored['item']['id'])
            release = next(watch for watch in copied['watches'] if watch['config'].get('kind') == 'release')
            self.assertEqual(release['state'], original['state'])
            self.assertEqual(release['config']['project_id'], restored['item']['id'])
            self.assertTrue(release['paused'])
            self.assertEqual(release['lease_until'], 0)
            legacy = copy.deepcopy(exported)
            legacy['version'] = 1
            legacy['watches'] = [watch for watch in legacy['watches'] if 'kind' not in watch['config']]
            status, restored = request(dict(action='backup_import', backup=legacy, name='Legacy query HTTP restore'))
            self.assertEqual(status, 200, restored)
            copied = self.export(request, restored['item']['id'])
            self.assertEqual(len(copied['watches']), 1)
            self.assertNotIn('kind', copied['watches'][0]['config'])
            network.assert_not_called()
            ai.assert_not_called()
            embedding.assert_not_called()

    def test_malformed_future_and_late_invalid_documents_leave_no_partial_writes(self):
        project, _, _, _ = self.fixture()
        with backup_dashboard() as request:
            exported = self.export(request, project)
            before = self.snapshot()
            future = copy.deepcopy(exported)
            future['version'] += 1
            late_invalid = copy.deepcopy(exported)
            late_invalid['reports'].append(copy.deepcopy(late_invalid['reports'][0]))
            unknown = copy.deepcopy(exported)
            unknown['ai_api_key'] = 'should-never-be-accepted'
            for document in (future, late_invalid, unknown):
                for action in ('backup_preview', 'backup_import'):
                    with self.subTest(action=action, keys=list(document)):
                        status, result = request(dict(action=action, backup=document, name='Must not be created'))
                        self.assertEqual(status, 400, result)
                        self.assertTrue(self.snapshot() == before, 'Invalid document changed SQLite')
            for raw in (b'{broken', b'[]', b'null', bytes([255]), b'{"action": []}'):
                with self.subTest(raw=raw):
                    status, _ = request(raw=raw)
                    self.assertEqual(status, 400)
                    self.assertTrue(self.snapshot() == before, 'Malformed request changed SQLite')

    def test_oversized_body_is_rejected_before_dispatch(self):
        with backup_dashboard() as request, patch.object(backup, 'handle') as dispatch:
            for value in (str(backup.MAX_BYTES + 1), '0', '-1', 'invalid'):
                with self.subTest(length=value):
                    status, _ = request(raw=b'', headers={'Content-Length': value})
                    self.assertEqual(status, 400)
            dispatch.assert_not_called()

    def test_route_enforces_local_host_and_origin_before_dispatch(self):
        with backup_dashboard() as request, patch.object(backup, 'handle') as dispatch:
            for headers in ({'Host': 'example.com'}, {'Origin': 'https://example.com'},
                            {'Host': '127.0.0.1:1', 'Origin': 'http://127.0.0.1:1'}):
                with self.subTest(headers=headers):
                    status, _ = request(dict(action='backup_export', project_id=0), headers=headers)
                    self.assertEqual(status, 403)
            dispatch.assert_not_called()

    def test_unknown_actions_do_not_dispatch_to_search_or_mutate_project(self):
        project, _, _, _ = self.fixture()
        before = self.snapshot()
        with backup_dashboard() as request, patch('src.search_server.discover_projects') as discover, \
                patch('src.search_server.search_and_analyze') as search:
            for action in ('save', 'project_archive', 'track_check', 'report', 'anything', [], None):
                with self.subTest(action=action):
                    status, _ = request(dict(action=action, project_id=project, archived=True, ai_provider='openai'))
                    self.assertEqual(status, 400)
            discover.assert_not_called()
            search.assert_not_called()
        self.assertTrue(self.snapshot() == before, 'Unknown backup action changed SQLite')

    def test_backup_uses_no_provider_embedding_source_network_or_ai_activity(self):
        project, _, _, _ = self.fixture()
        with backup_dashboard() as request, patch('src.discovery.ask') as ai, \
                patch('src.discovery.call_ai_completion') as completion, \
                patch('src.discovery_sources.read') as network, patch.object(workspace, 'vector') as embedding:
            before = request(path='/api/ai-activity', method='GET')[1]
            exported = self.export(request, project)
            self.assertEqual(request(dict(action='backup_preview', backup=exported))[0], 200)
            self.assertEqual(request(dict(action='backup_import', backup=exported, name='Local only'))[0], 200)
            self.assertEqual(request(path='/api/ai-activity', method='GET')[1], before)
            ai.assert_not_called()
            completion.assert_not_called()
            network.assert_not_called()
            embedding.assert_not_called()

    def test_backup_semaphore_is_independent_and_released_after_an_error(self):
        project, _, _, _ = self.fixture()
        entered = threading.Event()
        release = threading.Event()

        def blocked(_):
            entered.set()
            if not release.wait(5):
                raise AssertionError('Test did not release backup')
            raise ValueError('Simulated invalid backup')

        with backup_dashboard() as request, ThreadPoolExecutor(1) as pool:
            with patch.object(backup, 'handle', side_effect=blocked):
                pending = pool.submit(request, dict(action='backup_export', project_id=project))
                try:
                    self.assertTrue(entered.wait(5))
                    self.assertEqual(request(dict(action='backup_export', project_id=project))[0], 429)
                    status, result = request(dict(action='project_list'), path='/api/discover')
                    self.assertEqual(status, 200, result)
                finally:
                    release.set()
                self.assertEqual(pending.result()[0], 400)
            self.export(request, project)

    def test_backup_remains_available_while_both_search_slots_are_busy(self):
        project, _, _, _ = self.fixture()
        entered = threading.Barrier(3)
        release = threading.Event()

        def blocked_search(*args, **kwargs):
            entered.wait(5)
            if not release.wait(5):
                raise AssertionError('Test did not release search')
            return dict(results=[])

        with backup_dashboard() as request, ThreadPoolExecutor(2) as pool, \
                patch('src.search_server.search_and_analyze', side_effect=blocked_search):
            pending = [pool.submit(request, dict(query='Python', limit=1), path='/api/search') for _ in range(2)]
            try:
                entered.wait(5)
                self.export(request, project)
            finally:
                release.set()
            self.assertEqual([future.result()[0] for future in pending], [200, 200])

    def test_browser_collections_and_full_watch_state_survive_the_http_handoff(self):
        project, _, watch, _ = self.fixture()
        row = entry('github', 'lab/texture', 'https://github.com/lab/texture', 'Texture compression')

        def simulated_search(config, *, completed):
            completed.add('github')
            return dict(results=[row], warnings=['Source warning retained'])

        with patch('src.discovery.discover', side_effect=simulated_search):
            run('track_check', id=watch, project_id=project)
            row['excerpt'] = 'New texture compression result'
            run('track_check', id=watch, project_id=project)
        run('track_read', id=watch, project_id=project, through=1)
        config = dict(query='Texture compression', mode='quick', sources=['github'], profile='Unity', use=True)
        browser = dict(saved=[row], history=[config], follow=[{**config, 'seen': [row['url']]}], profile='')
        history_db.save_bookmark('global/shared', repo_data={'url': 'https://github.com/global/shared'})
        with backup_dashboard() as request:
            exported = self.export(request, project, browser)
            self.assertNotIn('global/shared', json.dumps(exported))
            self.assertEqual(exported['watches'][0]['last_event'], 1)
            self.assertEqual(exported['watches'][0]['read_through'], 1)
            self.assertTrue(exported['watches'][0]['state']['seen'])
            status, restored = request(dict(action='backup_import', backup=exported, name='Complete handoff'))
            self.assertEqual(status, 200, restored)
            self.assertEqual(restored['browser'], exported['browser'])
            copied = self.export(request, restored['item']['id'], restored['browser'])
        original_watch, copied_watch = exported['watches'][0], copied['watches'][0]
        for name in ('state', 'last_event', 'read_through', 'last_checked', 'next_check', 'warning', 'interval_hours'):
            self.assertEqual(copied_watch[name], original_watch[name], name)
        self.assertTrue(copied_watch['paused'])
        self.assertEqual(copied_watch['lease_until'], 0)
        self.assertEqual(copied['browser'], exported['browser'])
