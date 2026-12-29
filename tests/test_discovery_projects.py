"""Project boundaries, migration and local knowledge recall, using temporary storage."""
import os
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from unittest.mock import patch

from src import discovery_tracking, history_db
from src.html_dashboard import generate_html_dashboard
from tests.storage import IsolatedStorageTestCase
from tests.test_discovery_workspace import dashboard, run


def source(name, text):
    return dict(title='lab/' + name, url='https://github.com/lab/' + name, source='github', excerpt=text)


class ProjectTests(IsolatedStorageTestCase):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, {'DISCOVERY_EMBED_MODEL': ''}))
        self.config = dict(query='Python automation', mode='quick', sources=['github'], interval_hours=24)

    def project(self, name='Mobile', **extra):
        return run('project_save', name=name, **extra)['item']['id']

    def save(self, project, **extra):
        return run('save', project_id=project, **{'title': 'Tools', 'body': 'Find tools', **extra})['id']

    def test_legacy_database_first_access_from_multiple_tabs(self):
        with closing(sqlite3.connect(self.db_path)) as db, db:
            db.execute('''CREATE TABLE research_notes(id INTEGER PRIMARY KEY, title TEXT, body TEXT, url TEXT,
                          version TEXT, notes TEXT, verified INTEGER, updated TEXT, embedding TEXT, model TEXT)''')
            db.execute('INSERT INTO research_notes VALUES(9,"Original","Body","","v1","Failed",1,"2026","[]","")')
        with ThreadPoolExecutor(4) as pool:
            counts = list(pool.map(lambda _: run('overview')['reports'], range(8)))
        self.assertEqual(counts, [1]*8)
        self.assertEqual(run('get', id=9)['item']['notes'], 'Failed')
        self.assertEqual(run('list', project_id=self.project())['items'], [])
        self.assertEqual(run('get', id=9)['item']['project_id'], 0)

    def test_project_validation_and_update_preserve_private_fields(self):
        project = self.project('  Dự án   A ', goal='Private goal', constraints='Private limits', profile='Python',
                               ai_api_key='ignored-key')
        for name in ('', '  ', 'chung', 'DỰ ÁN a', 'X'*81):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.project(name)
        for value in (False, -1, 2**64, '1', None, 42):
            for action in ('overview', 'list', 'save', 'recommend', 'track_list'):
                with self.subTest(action=action, value=value), self.assertRaises(ValueError):
                    run(action, project_id=value, title='Test', body='trial')
        with self.assertRaises(ValueError):
            self.project('Project B', profile='x'*601)
        with self.assertRaises(ValueError):
            run('project_archive', id=0, archived=True)
        run('project_save', id=project, name='New name')
        item, = run('project_list')['items']
        self.assertEqual((item['name'], item['profile'], item['goal'], item['constraints']),
                         ('New name', 'Python', 'Private goal', 'Private limits'))
        self.assertNotIn('ignored-key', str(item))

    def test_report_boundaries_and_atomic_move_after_restart(self):
        a, b = self.project('Client A'), self.project('Client B')
        tool = source('one', 'Performance profiling')
        trial = dict(version='1.0', notes='Failed on Android', verified=True)
        ident = self.save(a, sources=[tool], trials={'S1': trial})
        for other in (0, b):
            for action in ('get', 'move', 'save', 'delete'):
                with self.subTest(action=action), self.assertRaises(ValueError):
                    run(action, project_id=other, id=ident, title='Overwrite', body='Err', target_project_id=other)
            self.assertEqual(run('list', project_id=other, source_url=tool['url'])['total'], 0)
            self.assertEqual(run('overview', project_id=other)['sources'], {})
        with self.assertRaises(ValueError):
            run('move', project_id=a, id=ident, target_project_id=1234)
        run('move', project_id=a, id=ident, target_project_id=b)
        history_db._INITIALIZED_DB_PATHS.clear()
        self.assertEqual(run('overview', project_id=a)['reports'], 0)
        self.assertEqual(run('list', project_id=a, query='Android')['total'], 0)
        note, = run('list', project_id=b, query='Android', source_url=tool['url'])['items']
        self.assertEqual(note['id'], ident)
        self.assertNotIn('embedding', run('get', project_id=b, id=ident)['item'])
        self.assertEqual({k: note['sources'][0][k] for k in trial}, trial)
        self.assertEqual(run('overview', project_id=b)['verified'], 1)
        run('move', project_id=b, id=ident, target_project_id=0)
        self.assertEqual(run('get', id=ident)['item']['title'], 'Tools')

    def test_scope_before_fts_limit_and_embedding_matching(self):
        a = self.project()
        self.save(a, body='Playwright ' + 'other '*100)
        for _ in range(101):
            self.save(0, body='Playwright')
        self.assertEqual(run('list', project_id=a, query='Playwright')['total'], 1)
        with patch.dict(os.environ, {'DISCOVERY_EMBED_MODEL': 'local'}), \
                patch('src.discovery_workspace.vector', return_value=[0, 1]):
            self.save(0, body='Private')
            self.assertEqual(run('list', project_id=a, query='semantic')['total'], 0)

    def test_local_recall_uses_source_evidence_without_ai_or_embedding(self):
        project = self.project(profile='Unity Luna Playworks', goal='Tối ưu texture', constraints='Python')
        self.save(0, body='Python testing in common')
        self.save(project, title='Unity and Python', sources=[source('unity', 'Unity texture compression'),
            source('py', 'Python testing')], trials={'S2': dict(notes='Test thất bại', version='1.4', verified=True)})
        self.save(project, sources=[source('PY', 'Python testing')])
        self.save(project, title='Python', body='Python API')
        with patch('src.discovery_workspace.vector') as vector, patch('src.discovery.ask') as ai, \
                patch('src.discovery_sources.read') as read:
            data = run('recommend', project_id=project, query='kiểm thử Python', ai_provider='openai')
            self.assertEqual(data['total'], 2)
            first = data['items'][0]
            self.assertEqual((first['sid'], first['title'], first['version']), ('S2', 'lab/py', '1.4'))
            self.assertTrue(first['verified'])
            self.assertIn('thất bại', first['notes'])
            self.assertIn('testing', first['reason'])
            self.assertEqual(run('recommend', project_id=project, query='Rust')['total'], 0)
            self.assertEqual(run('recommend', project_id=project, query='tôi muốn')['total'], 0)
            self.assertEqual([r['title'] for r in run('recommend', project_id=project)['items']], ['lab/unity'])
            vector.assert_not_called()
            ai.assert_not_called()
            read.assert_not_called()

    def test_general_trial_is_not_attributed_to_sources_and_profile_can_be_disabled(self):
        project = self.project(profile='Python')
        self.save(project, sources=[source('py', 'Python utility')], notes='Thử nghiệm Android thất bại', verified=True)
        general, = run('recommend', project_id=project, query='Android')['items']
        self.assertEqual((general['sid'], general['verified']), ('general', True))
        specific, = run('recommend', project_id=project)['items']
        self.assertEqual((specific['sid'], specific['verified']), ('S1', False))
        self.assertEqual(run('recommend', project_id=project, use_profile=False)['total'], 0)
        with self.assertRaises(ValueError):
            run('recommend', project_id=project, use_profile='false')

    def test_recall_cap_manual_notes_and_immutability(self):
        project = self.project(goal='testing')
        for i in range(7):
            self.save(project, title='Browser '+str(i), body='Kiểm thử UI', notes='chưa đo')
        result = run('recommend', project_id=project)
        self.assertEqual((len(result['items']), result['total']), (5, 7))
        self.assertTrue(all(i['sid']=='general' and not i['verified'] for i in result['items']))
        self.assertEqual(run('overview', project_id=project)['verified'], 0)

    def test_schedules_scoped_before_reads_mutations_and_network_calls(self):
        a, b = self.project('A'), self.project('B')
        for pid in (0, a, b):
            run('track_add', project_id=pid, **self.config)
            with self.assertRaises(ValueError):
                run('track_add', project_id=pid, **self.config)
        ident = run('track_list', project_id=a)['items'][0]['id']
        with patch('src.discovery.discover', return_value={'warnings': [], 'results': []}) as search:
            for action in ('track_check', 'track_get', 'track_delete', 'track_pause', 'track_read'):
                with self.subTest(action=action), self.assertRaises(ValueError):
                    run(action, id=ident, project_id=b, paused=True, through=3)
            search.assert_not_called()
            discovery_tracking.check(ident, scheduled=True)
            self.assertNotIn('project_id', search.call_args.args[0])
        for pid in (0, a, b):
            self.assertEqual(len(run('track_list', project_id=pid)['items']), 1)

    def test_archive_and_restore_only_pauses_own_schedules(self):
        a, b = self.project('A'), self.project('B')
        self.save(a)
        for pid in (a, b):
            run('track_add', project_id=pid, **self.config)
        run('project_archive', id=a, archived=True)
        with self.assertRaises(ValueError):
            run('track_list', project_id=a)
        with self.assertRaises(ValueError):
            run('list', project_id=a)
        self.assertFalse(run('track_list', project_id=b)['items'][0]['paused'])
        run('project_archive', id=a, archived=False)
        self.assertTrue(run('track_list', project_id=a)['items'][0]['paused'])
        self.assertEqual(run('overview', project_id=a)['reports'], 1)

    def test_http_project_and_local_note_survive_restart(self):
        with dashboard() as api:
            project = api(dict(action='project_save', name='Local', goal='database'))['item']['id']
            note = api(dict(action='save', title='Database report', body='Content', project_id=project))
        history_db._INITIALIZED_DB_PATHS.clear()
        with dashboard() as api:
            self.assertEqual(api(dict(action='project_list'))['items'][0]['id'], project)
            self.assertEqual(api(dict(action='recommend', project_id=project))['items'][0]['note_id'], note['id'])
            self.assertEqual(api(dict(action='overview'))['reports'], 0)
        self.assertNotIn('createDiscoveryProjects', generate_html_dashboard([]))
        self.assertIn('createDiscoveryProjects', generate_html_dashboard([], search_endpoint='/api/search'))
