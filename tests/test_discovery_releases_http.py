"""Release notices remain local, project-scoped and available during searches."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
import os
import threading
from unittest.mock import patch

from src import discovery_workspace as workspace, history_db
from src.discovery_sources import entry
from tests.storage import IsolatedStorageTestCase
from tests.test_discovery_backup_http import backup_dashboard
from tests.test_discovery_workspace import run


class ReleaseHTTPTests(IsolatedStorageTestCase):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, {'DISCOVERY_EMBED_MODEL': ''}))
        self.project = run('project_save', name='Release notices')['item']['id']
        self.other = run('project_save', name='Other project')['item']['id']
        source = entry('github', 'lab/tool', 'https://github.com/lab/tool', 'Texture compression')
        self.note = run('save', project_id=self.project, title='Tool trial', body='Evidence [S1]',
                        sources=[source], trials={'S1': dict(version='v1', tested_at='2026-12-29',
                        outcome='failure', notes='Crash in the test scene', verified=True)})['id']

    def snapshot(self):
        with closing(history_db.get_connection()) as db:
            return tuple(db.iterdump())

    def test_status_reads_saved_trial_without_network_ai_or_database_writes(self):
        before = self.snapshot()
        with backup_dashboard() as request, patch('src.discovery_sources.read') as read, \
                patch('src.discovery.ask') as ai, patch.object(workspace, 'vector') as embedding:
            code, data = request(dict(action='release_status', project_id=self.project, id=self.note, sid='S1'),
                                 path='/api/discover')
        self.assertEqual(code, 200, data)
        self.assertTrue(data['supported'])
        self.assertTrue(data['local_only'])
        self.assertEqual(data['repo'], 'lab/tool')
        self.assertEqual(data['trial']['version'], 'v1')
        self.assertIsNone(data['watch'])
        self.assertEqual(self.snapshot(), before)
        read.assert_not_called()
        ai.assert_not_called()
        embedding.assert_not_called()

    def test_release_controls_are_project_scoped_and_strip_provider_settings(self):
        with backup_dashboard() as request, patch('src.discovery_sources.read') as read, \
                patch('src.discovery.ask') as ai:
            code, added = request(dict(action='track_add', kind='release', repo='lab/tool', interval_hours=24,
                project_id=self.project, ai_provider='openai', ai_api_key='private-test-key',
                profile='Private session profile', source_keys={'github': 'private-test-key'}), path='/api/discover')
            self.assertEqual(code, 200, added)
            watch = added['item']['id']
            for payload in (dict(action='track_get', project_id=self.other, id=watch),
                            dict(action='release_status', project_id=self.other, id=self.note, sid='S1')):
                with self.subTest(payload=payload):
                    status, data = request(payload, path='/api/discover')
                    self.assertEqual(status, 400, data)
                    self.assertNotIn('Crash in the test scene', json.dumps(data))
            status, listed = request(dict(action='track_list', project_id=self.other), path='/api/discover')
            self.assertEqual(status, 200)
            self.assertEqual(listed['items'], [])
        stored = '\n'.join(self.snapshot())
        self.assertNotIn('private-test-key', stored)
        self.assertNotIn('Private session profile', stored)
        read.assert_not_called()
        ai.assert_not_called()

    def test_local_status_bypasses_both_occupied_analysis_slots(self):
        entered = threading.Barrier(3)
        release = threading.Event()

        def slow_search(*args, **kwargs):
            entered.wait(5)
            if not release.wait(5):
                raise AssertionError('Search was not released')
            return dict(results=[])

        with backup_dashboard() as request, ThreadPoolExecutor(2) as pool, \
                patch('src.search_server.search_and_analyze', side_effect=slow_search), \
                patch('src.discovery_sources.read') as read:
            pending = [pool.submit(request, dict(query='Python', limit=1), path='/api/search') for _ in range(2)]
            try:
                entered.wait(5)
                status, data = request(dict(action='release_status', project_id=self.project,
                                           id=self.note, sid='S1'), path='/api/discover')
                self.assertEqual(status, 200, data)
                self.assertTrue(data['local_only'])
            finally:
                release.set()
            self.assertEqual([future.result()[0] for future in pending], [200, 200])
            read.assert_not_called()
