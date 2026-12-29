import json
import os
import sqlite3
import threading
from contextlib import closing, contextmanager
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from unittest.mock import patch

from src import discovery_workspace as workspace, history_db
from src.discovery_sources import entry
from src.search_server import discover_projects, make_handler
from tests.storage import IsolatedStorageTestCase


def run(action, **params):
    return discover_projects(dict(action=action, **params))


@contextmanager
def dashboard():
    with ThreadingHTTPServer(('127.0.0.1', 0), make_handler()) as server:
        worker = threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True)
        worker.start()

        def request(data=None):
            with closing(HTTPConnection(*server.server_address, timeout=5)) as conn:
                if data is not None:
                    conn.request('POST', '/api/discover', json.dumps(data))
                else:
                    conn.request('GET', '/api/bookmarks')
                response = conn.getresponse()
                result = json.loads(response.read())
                if response.status != 200:
                    raise AssertionError(result)
                return result
        try:
            yield request
        finally:
            server.shutdown()
            worker.join()


class WorkspaceTests(IsolatedStorageTestCase):
    def setUp(self):
        super().setUp()
        env = patch.dict(os.environ, {'DISCOVERY_EMBED_MODEL': ''})
        env.start()
        self.addCleanup(env.stop)
        self.a = entry('github', 'team/one', 'https://github.com/team/one', 'Measure throughput',
                       readme='Export results to JSON.', readme_status='cached', stars=123)
        self.b = entry('github', 'team/two', 'https://github.com/team/two', 'Measure latency',
                       readme='CSV reports', readme_status='stale')

    def draft(self):
        draft = run('report', query='Compare tools', rows=[self.a, self.b])
        self.assertFalse(draft['verified'])
        self.assertIn('hết hạn', draft['body'])
        return dict(title='Compare tools', body=draft['body'], sources=draft['sources'])

    @patch('src.discovery.call_ai_completion')
    @patch('src.discovery.collect')
    def test_bookmark_and_trial_survive_dashboard_restart(self, collect, model):
        from src import fetcher
        collect.return_value = [self.a, self.b]
        for name, text in [('one','Throughput in JSON'), ('two','CSV reports')]:
            fetcher.save_cached_readme('team', name, text)
        with patch.dict(os.environ, {'GH_TRENDING_README_CACHE_TTL':'86400'}), dashboard() as request:
            rows = request(dict(query='Measure', sources=['github']))['results']
            self.assertEqual(len(rows), 2)
            request(dict(action='bookmark', row=rows[1]))
            draft = request(dict(action='report', query='Measure', rows=rows))
            request(dict(action='save', title='Measure', body=draft['body'], sources=draft['sources'],
                         trials={'S2':dict(version='v3',notes='Tested on Linux',verified=True)}))
        history_db._INITIALIZED_DB_PATHS.clear()
        with dashboard() as request:
            saved = request()[rows[1]['title']]
            note, = request(dict(action='list', source_url=saved['repo_data']['url']))['items']
            self.assertEqual(note['body'], draft['body'])
            one, two = note['sources']
            self.assertEqual(two['readme'], rows[1]['readme'])
            self.assertEqual((two['version'],two['notes'],two['verified']), ('v3','Tested on Linux',True))
            self.assertFalse(one['verified'])
        model.assert_not_called()

    def test_compare_save_reopen_by_any_source_and_edit(self):
        draft = self.draft()
        tested = dict(version='v2.1', notes='Đo được 32 ms trong Firefox', verified=True)
        ident = run('save', **draft, trials={'S2': tested})['id']
        history_db._INITIALIZED_DB_PATHS.clear()
        for url in ('https://github.com/TEAM/ONE.git#readme', 'https://github.com/team/two/'):
            note, = run('list', source_url=url)['items']
            self.assertEqual(note['id'], ident)
            self.assertFalse(note['verified'])
            one, two = note['sources']
            self.assertFalse(one['verified'])
            self.assertEqual(one['readme'], self.a['readme'])
            self.assertEqual({k:two[k] for k in tested}, tested)
        self.assertEqual(run('list', source_url='https://github.com/team/three')['total'], 0)
        run('save', id=ident, title='Edited', body='Observed [S2]', sources=[self.b, self.a],
            trials={'S1': dict(version='abc', notes='Build failed')})
        note, = run('list', query='Firefox')['items']
        self.assertEqual(note['sources'][0]['title'], 'team/one')
        self.assertEqual(note['sources'][1]['notes'], tested['notes'])
        self.assertTrue(note['sources'][1]['verified'])
        self.assertEqual(note['sources'][0]['version'], 'abc')
        self.assertEqual(run('list', query='latency')['total'], 1)
        run('delete', id=ident)
        self.assertEqual(run('list', query='Firefox')['total'], 0)
        with workspace.database() as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM research_sources').fetchone()[0], 0)

    def test_legacy_sqlite_database_and_omitted_fields(self):
        db = sqlite3.connect(self.db_path)
        try:
            db.execute('''CREATE TABLE research_notes(id INTEGER PRIMARY KEY,title TEXT,body TEXT,url TEXT,
                       version TEXT,notes TEXT,verified INTEGER,updated TEXT,embedding TEXT,model TEXT)''')
            db.execute('INSERT INTO research_notes VALUES(?,?,?,?,?,?,?,?,?,?)',
                       (5, 'Old', 'Text', self.a['url'], '1.0', 'Worked', 1, '2026-12-25', '[]', ''))
            db.commit()
        finally:
            db.close()
        run('save', id=5, title='New title', body='Revised')
        item, = run('list', source_url=self.a['url'])['items']
        self.assertEqual((item['version'], item['notes'], item['verified']), ('1.0', 'Worked', True))
        self.assertEqual(item['sources'], [])
        run('save', id=5, title='Edit', body='Revised', version='', notes='', verified=False)
        self.assertFalse(run('list')['items'][0]['verified'])

    def test_rejected_edits_keep_evidence_and_search_index(self):
        draft = self.draft()
        ident = run('save', **draft)['id']
        for update in [dict(body='[S33]'), dict(trials={'S3': {}}), dict(trials={'S1': {'verified': 'true'}}),
                       dict(trials={'S2': {'notes':'x'*6001}}), dict(trials={'S1': {'verified':True}})]:
            with self.subTest(update=list(update)), self.assertRaises(ValueError):
                run('save', **{**draft, 'id':ident, 'title':'Lost', **update})
        self.assertEqual(run('list', query='latency')['items'][0]['title'], 'Compare tools')

    @patch('src.discovery.ask')
    def test_reports_accept_only_passages_from_the_cited_source(self, ask):
        self.a.update(notes='private-note', ai_api_key='private-key', verified=True, version='secret')
        ai = ('test', 'not-a-real-key', 'model', None)
        payload = dict(query='Benchmark', rows=[self.a, self.b])
        for item in [{'text': 'Hỗ trợ Vulkan', 'refs':['S1']}, {'text': self.a['excerpt'], 'refs':['S2']},
                     {'text': self.b['readme'], 'refs':['S4']}, {'text':'Fake [S99]', 'refs':['S1']}]:
            ask.return_value = {'findings':[item], 'checklist':['Hỗ trợ Vulkan']}
            result = workspace.report(payload, ai)
            self.assertIn('cục bộ', result['engine'])
            self.assertTrue(result['warning'])
            self.assertNotIn('Vulkan', result['body'])
            self.assertNotIn('[S99]', result['body'])
        ask.return_value = {'findings':[{'text':self.a['excerpt'], 'refs':['S1']}]}
        result = workspace.report(payload, ai)
        self.assertIn('model', result['engine'])
        self.assertIn('Measure throughput', result['body'])
        self.assertFalse(result['verified'])
        for value in ['private-note','private-key','secret']:
            self.assertNotIn(value, json.dumps(result))
            self.assertNotIn(value, str(ask.call_args.args[2]))

    def test_bookmark_keeps_existing_data_and_excludes_personal_fields(self):
        old = history_db.save_bookmark('Team/One', {'name':'Team/One', 'category':'CLI'}, ['favorite'], 'personal')
        self.assertEqual(run('bookmark', row=self.a)['bookmark'], old)
        self.assertEqual(len(history_db.get_all_bookmarks()), 1)
        result = run('bookmark', row={**self.b, 'notes':'private', 'ai_api_key':'private', 'verified':True})
        self.assertNotIn('private', str(result))
        data = history_db.get_all_bookmarks()['team/two']['repo_data']
        self.assertEqual(data['discovery_source']['readme'], self.b['readme'])
        self.assertEqual(data['timeframe'], 'search')
        self.assertIsNone(data['stars_since'])
        for url in ('https://example.org/team/one', self.b['url'], 'javascript:test'):
            with self.assertRaises(ValueError):
                run('bookmark', row={**self.a,'url':url})
        self.assertEqual(len(history_db.get_all_bookmarks()), 2)

    def test_deduplicate_source_identity_and_avoid_untrusted_citation_tokens(self):
        other = dict(self.a, url='https://GitHub.com/Team/ONE/?tab=readme')
        draft = run('report', query='test [S99]', rows=[self.a, other, dict(self.b, readme='hello [S42]')])
        self.assertEqual(len(draft['sources']), 2)
        self.assertNotIn('[S99]', draft['body'])
        self.assertNotIn('[S42]', draft['body'])
        self.assertEqual(draft['sources'][1]['readme'], 'hello [S42]')
        run('save', title='OK', body=draft['body'], sources=draft['sources'])
        self.assertNotEqual(workspace.source_key('https://example.org/Page'), workspace.source_key('https://example.org/page'))
