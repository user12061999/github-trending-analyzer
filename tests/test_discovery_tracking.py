"""V1.4 dashboard integration, with an isolated DB and simulated public sources."""
from contextlib import closing
import json
import os
import threading
from unittest.mock import Mock, patch

from src import discovery_tracking as tracking, history_db
from src.discovery_sources import entry
from src.html_dashboard import generate_html_dashboard
from src.search_server import discover_projects, serve_dashboard
from tests.storage import IsolatedStorageTestCase
from tests.test_discovery_workspace import dashboard


def run(action, **kwargs):
    return discover_projects(dict(action='track_' + action, **kwargs), use_ai=True, provider='openai')


def tool(name, text='Python testing', **extra):
    return entry('github', 'lab/' + name, 'https://github.com/lab/' + name, text, **extra)


class TrackingTests(IsolatedStorageTestCase):
    def setUp(self):
        super().setUp()
        self.config = dict(query='Python testing', mode='quick', sources=['github'], interval_hours=24)
        self.search = self.enterContext(patch('src.discovery_sources.search', return_value=([tool('one')], False)))
        self.enterContext(patch('src.discovery_sources.enrich'))
        self.ai = self.enterContext(patch('src.discovery.call_ai_completion'))
        self.enterContext(patch.dict(os.environ, {'DISCOVERY_EMBED_MODEL': '', 'AI_PROVIDER': 'openai',
            'OPENAI_API_KEY': 'test-only', 'BRAVE_SEARCH_API_KEY': 'fake', 'TAVILY_API_KEY': 'fake'}))

    def create(self, **overrides):
        return run('add', **{**self.config, **overrides})['item']['id']

    def test_invalid_inputs_and_paid_sources_rejected_before_polling(self):
        for bad in [dict(query='  '),dict(query='a'*1201),dict(profile='p'*601),dict(mode='other'),
                    dict(sources=[]),dict(sources='github'),dict(sources=['web']),dict(sources=['docs']),
                    dict(sources=['github','tavily']),dict(sources=['discussions']),dict(sources=['bad']),
                    dict(interval_hours=0),dict(interval_hours=True),dict(interval_hours=6.0)]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.create(**bad)
        self.assertEqual(run('list'), dict(items=[],unread=0))
        self.search.assert_not_called()
        self.ai.assert_not_called()

    def test_never_enables_ai_or_saves_provider_settings(self):
        ident = self.create(sources=['github','issues'], ai_provider='openai', ai_api_key='private-key',
                            ai_confirmed=True, source_keys={'github':'private-key'}, profile='Python')
        with self.assertRaises(ValueError):
            self.create(sources=['issues','github','github'],profile='Python')
        self.search.assert_not_called()
        result = run('check', id=ident)['item']
        self.ai.assert_not_called()
        self.assertTrue(self.search.called)
        self.assertFalse(any('key' in c.kwargs for c in self.search.call_args_list))
        self.assertEqual(result['profile'],'Python')
        self.assertNotIn('private-key',json.dumps(result))
        with closing(history_db.get_connection()) as db:
            self.assertNotIn('private-key',str(list(db.iterdump())))

    def test_changes_survive_restart_and_read_marker_does_not_swallow_later_results(self):
        with dashboard() as api:
            ident = api(dict(action='track_add', **self.config))['item']['id']
            check = dict(action='track_check',id=ident)
            self.assertEqual(api(check)['item']['events'],[])
            self.search.return_value = ([tool('one',stars=8,updated='2024-02-01'),tool('two')],False)
            result = api(check)['item']
            self.assertEqual([(e['kind'],e['row']['title']) for e in result['events']], [('new','lab/two')])
            self.assertEqual(result['unread'],1)
        history_db._INITIALIZED_DB_PATHS.clear()
        with dashboard() as api:
            self.search.return_value = ([tool('one','Python testing updated')],False)
            result = api(check)['item']
            self.assertEqual(result['unread'],2)
            self.assertEqual(result['events'][0]['kind'],'changed')
            self.assertIn('Mô tả',result['events'][0]['detail'])
            self.assertEqual(api(dict(action='track_read',id=ident,through=1))['item']['unread'],1)
            self.search.return_value = ([tool('two'),tool('one','Python testing updated')],False)
            self.assertEqual(api(check)['item']['unread'],1)
            listing = api(dict(action='track_list'))
            self.assertEqual(listing['unread'],1)
            self.assertNotIn('events',listing['items'][0])
            self.assertNotIn('results',listing['items'][0])
            api(dict(action='track_delete',id=ident))
            self.assertEqual(api(dict(action='track_list'))['items'],[])

    def test_empty_success_is_baseline_but_unavailable_source_is_not(self):
        ident = self.create(sources=['github','articles'])
        article = entry('articles','Python testing','https://example.org/abc')
        def partial(source, *args):
            if source == 'github':
                raise OSError('unavailable')
            return [], False
        self.search.side_effect = partial
        self.assertTrue(run('check',id=ident)['item']['warning'])
        self.search.side_effect = lambda source,*args: ([tool('one') if source=='github' else article],False)
        item = run('check',id=ident)['item']
        self.assertEqual([e['row']['source'] for e in item['events']],['articles'])
        self.search.side_effect = partial
        item = run('check', id=ident)['item']
        self.assertEqual(len(item['results']), 1)
        self.assertTrue(item['results'][0]['previous_check'])
        self.assertEqual(item['results'][0]['source'], 'github')
        for failure in [OSError('private-key'),RuntimeError('private-key')]:
            self.search.side_effect=failure
            failed=run('check',id=ident)['item']
            self.assertTrue(failed['warning'])
            self.assertNotIn('private-key',failed['warning'])
            self.assertEqual(failed['results'],item['results'])
            self.assertEqual(failed['events'],item['events'])

    def test_partial_response_does_not_establish_first_baseline(self):
        ident = self.create()
        self.search.return_value = ([tool('a')], True)
        partial = run('check', id=ident)['item']
        self.assertTrue(partial['warning'])
        self.assertFalse(partial['results'])
        self.search.return_value = ([tool('a'), tool('b')], False)
        first = run('check', id=ident)['item']
        self.assertEqual(len(first['results']), 2)
        self.assertEqual(first['unread'], 0)

    def test_idle_worker_never_runs_discovery_without_active_schedule(self):
        def tick():
            stop = Mock()
            stop.is_set.side_effect = [False, True]
            tracking.worker(stop)
            stop.wait.assert_called_once()

        tick()
        run('pause', id=self.create(), paused=True)
        tick()
        self.search.assert_not_called()
        self.ai.assert_not_called()

    def test_server_starts_worker_with_persisted_due_watch_and_stops_it(self):
        ident = self.create()
        history_db._INITIALIZED_DB_PATHS.clear()
        finished = threading.Event()
        original = tracking.check

        def observe(*args, **kwargs):
            original(*args, **kwargs)
            finished.set()

        def serve():
            self.assertTrue(finished.wait(5))
            raise KeyboardInterrupt

        with patch.object(tracking, 'check', side_effect=observe), \
                patch('src.search_server.ThreadingHTTPServer') as server, patch('builtins.print'):
            server.return_value.serve_forever.side_effect = serve
            serve_dashboard(port=0, open_browser=False)
            server.return_value.server_close.assert_called_once()
        self.assertEqual(run('get', id=ident)['item']['results'][0]['title'], 'lab/one')
        self.ai.assert_not_called()

    def test_readme_changes_ignore_missing_and_expired_evidence(self):
        ident=self.create()
        for text, freshness, expected in [('First','fresh',0),('','',0),('Changed','stale',0),
                                          ('First','cached',0),('Changed','fresh',1),('Changed','cached',1)]:
            self.search.return_value=([tool('one',readme=text,readme_status=freshness)],False)
            item=run('check',id=ident)['item']
            self.assertEqual(item['unread'],expected)
        self.assertIn('README',item['events'][0]['detail'])

    def test_clock_due_pause_resume_and_worker_shutdown(self):
        with patch('src.discovery_tracking.time.time',return_value=10000) as clock:
            ident=self.create(interval_hours=6)
            run('pause',id=ident,paused=True)
            tracking.check(ident,scheduled=True)
            self.search.assert_not_called()
            run('pause',id=ident,paused=False)
            stop=Mock()
            stop.is_set.side_effect=[False,False,True]
            tracking.worker(stop)
            self.assertTrue(self.search.called)
            self.assertEqual(run('get',id=ident)['item']['next_check'],31600)
            self.search.reset_mock()
            clock.return_value=31599
            tracking.check(ident,scheduled=True)
            self.search.assert_not_called()
            clock.return_value=31600
            tracking.check(ident,scheduled=True)
            self.assertTrue(self.search.called)
            self.ai.assert_not_called()

    def test_no_overlap_or_resurrection_when_deleted_during_check(self):
        ident=self.create()
        def concurrent(config, *, completed):
            self.assertTrue(run('get',id=ident)['item']['running'])
            with self.assertRaises(ValueError):
                run('check',id=ident)
            tracking.check(ident,scheduled=True)
            run('delete',id=ident)
            completed.add('github')
            return dict(warnings=[],results=[tool('one')])
        with patch('src.discovery.discover',side_effect=concurrent) as fetch:
            tracking.check(ident)
            fetch.assert_called_once()
        self.assertEqual(run('list')['items'],[])
        self.assertNotEqual(self.create(),ident)

    def test_bounded_retention_and_id_validation(self):
        ident=self.create()
        for action,params in [('get',dict(id=True)),('read',dict(id=ident,through=-1)),
                              ('pause',dict(id=ident,paused='false')),('delete',dict(id=2**70))]:
            with self.assertRaises(ValueError):
                run(action,**params)
        with patch.object(tracking,'MAX_EVENTS',2),patch.object(tracking,'MAX_SEEN',3):
            for name in ('one','two','three','four'):
                self.search.return_value=([tool(name)],False)
                item=run('check',id=ident)['item']
            self.assertEqual([e['id'] for e in item['events']],[3,2])
            self.assertEqual(item['unread'],2)
            with closing(history_db.get_connection()) as db:
                state=json.loads(db.execute('SELECT state FROM discovery_watches').fetchone()[0])
            self.assertEqual(len(state['seen']),3)

    @patch('src.discovery_workspace.vector')
    def test_workspace_index_only_reports_counts_and_source_keys(self,vector):
        vector.return_value=[]
        note=discover_projects(dict(action='save',title='Local title',body='Private content',
            sources=[tool('One'),tool('two')],trials={'S1':dict(notes='Private trial',verified=True)}))
        vector.reset_mock()
        stats=discover_projects(dict(action='overview'))
        self.assertEqual(stats,dict(reports=1,verified=1,sources={
            'github:lab/one':dict(reports=1,verified=1),'github:lab/two':dict(reports=1,verified=0)}))
        vector.assert_not_called()
        discover_projects(dict(action='delete',id=note['id']))
        self.assertEqual(discover_projects(dict(action='overview'))['sources'],{})

    def test_live_navigation_and_tracking_are_not_in_offline_exports(self):
        live=generate_html_dashboard([],search_endpoint='/api/search')
        snapshot=generate_html_dashboard([])
        for marker in ['id="dWorkspace"','id="dTracking"','id="dSavedFilters"','id="dWatchDialog"',
                       'createDiscoveryTracking','track_add','track_check']:
            self.assertIn(marker,live)
            self.assertNotIn(marker,snapshot)
        self.assertLess(live.index('id="optScopeName"'),live.index('id="optScopeTopic"'))
