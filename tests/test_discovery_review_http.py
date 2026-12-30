"""Project review listing remains local and available during active searches."""
from concurrent.futures import ThreadPoolExecutor
import json
import threading
from unittest.mock import patch

from src import discovery_workspace as workspace
from tests.storage import IsolatedStorageTestCase
from tests.test_discovery_backup_http import backup_dashboard
from tests.test_discovery_review import ReviewFixture


class ReviewHTTPTests(ReviewFixture, IsolatedStorageTestCase):
    def test_http_queue_is_local_read_only_and_scoped(self):
        note = self.report()
        self.watch()
        before = self.snapshot()
        with backup_dashboard() as request, patch('src.discovery_releases.fetch') as fetch, \
                patch('src.discovery_sources.read') as read, patch('src.discovery.ask') as ai, \
                patch.object(workspace, 'vector') as embedding:
            code, result = request(dict(action='review_list', project_id=self.project,
                ai_provider='openai', ai_api_key='private-key', ai_confirmed=True), path='/api/discover')
            self.assertEqual(code, 200, result)
            self.assertEqual(result['total'], 1)
            self.assertEqual(result['items'][0]['note_id'], note)
            self.assertTrue(result['local_only'])
            self.assertRegex(result['snapshot'], '^[0-9a-f]{64}$')
            self.assertNotIn('Private measured failure', json.dumps(result))
            for project in (0, self.other):
                code, other = request(dict(action='review_list', project_id=project), path='/api/discover')
                self.assertEqual(code, 200, other)
                self.assertEqual(other['items'], [])
            for mocked in (fetch, read, ai, embedding):
                mocked.assert_not_called()
        self.assertEqual(self.snapshot(), before)

    def test_http_input_validation_rejects_invalid_offset_and_inactive_project(self):
        workspace.projects('project_archive', dict(id=self.other, archived=True))
        with backup_dashboard() as request:
            for bad in (dict(offset=True), dict(offset=-1), dict(offset='0'), dict(snapshot=None),
                        dict(snapshot='A' * 64), dict(snapshot='g' * 64),
                        dict(offset=2**63), dict(project_id=self.other), dict(project_id=999)):
                with self.subTest(bad=bad):
                    code, result = request(dict(action='review_list', project_id=self.project, **bad)
                        if 'project_id' not in bad else dict(action='review_list', **bad), path='/api/discover')
                    self.assertEqual(code, 400, result)
            code, result = request(dict(action='review_list', project_id=self.project, offset=50), path='/api/discover')
            self.assertEqual(code, 200, result)
            self.assertEqual((result['items'], result['total'], result['offset'], result['next_offset']),
                             ([], 0, 50, None))

    def test_http_queue_bypasses_both_occupied_analysis_slots(self):
        self.report()
        self.watch()
        entered = threading.Barrier(3)
        release = threading.Event()

        def slow_search(*args, **kwargs):
            entered.wait(5)
            if not release.wait(5):
                raise AssertionError('Search was not released')
            return dict(results=[])

        with backup_dashboard() as request, ThreadPoolExecutor(2) as pool, \
                patch('src.search_server.search_and_analyze', side_effect=slow_search), \
                patch('src.discovery_releases.fetch') as fetch, patch('src.discovery.ask') as ai:
            pending = [pool.submit(request, dict(query='Python', limit=1), path='/api/search') for _ in range(2)]
            try:
                entered.wait(5)
                code, result = request(dict(action='review_list', project_id=self.project), path='/api/discover')
                self.assertEqual(code, 200, result)
                self.assertTrue(result['local_only'])
                self.assertEqual(result['total'], 1)
            finally:
                release.set()
            self.assertEqual([future.result()[0] for future in pending], [200, 200])
            fetch.assert_not_called()
            ai.assert_not_called()
