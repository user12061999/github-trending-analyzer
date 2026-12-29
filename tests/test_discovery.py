import json
import os
import tempfile
from unittest.mock import patch
from urllib.error import HTTPError

from src import discovery, discovery_sources as sources
from src.html_dashboard import generate_html_dashboard
from src.search_server import discover_projects
from tests.storage import IsolatedStorageTestCase


class DiscoveryTests(IsolatedStorageTestCase):
    @patch.dict(os.environ, {'OPENAI_API_KEY': 'fake-env', 'AI_PROVIDER': 'openai',
                             'OPENAI_BASE_URL': 'https://example.org/v1'})
    @patch('src.discovery.call_ai_completion')
    def test_server_defaults_never_enable_discovery_ai(self, call):
        row = sources.entry('docs', 'Guide', 'https://example.org')
        for opts in [{}, {'ai_provider': 'server'}, {'ai_provider': 'heuristic', 'ai_api_key': 'override'}]:
            data = discover_projects({'action': 'report', 'query': 'Testing', 'rows': [row], **opts},
                                     use_ai=True, provider='openai')
            self.assertIn('cục bộ', data['engine'])
        for opts in [{'ai_use_env': True}, {'ai_confirmed': True}, {'ai_api_key': 'fake'},
                     {'ai_confirmed': True, 'ai_use_env': 'true'}]:
            with self.assertRaises(ValueError):
                discover_projects({'ai_provider': 'openai', 'query': 'Testing', **opts})
        call.assert_not_called()

    @patch.dict(os.environ, {'OPENAI_API_KEY': 'fake-env', 'OPENAI_BASE_URL': 'https://example.org/v1',
                             'DISCOVERY_ALLOWED_BASES': 'https://approved.example/v1'})
    @patch('src.discovery.call_ai_completion', return_value='{}')
    def test_confirmed_provider_is_pinned_and_log_omits_key(self, call):
        row = sources.entry('docs', 'Guide', 'https://example.org')
        payload = dict(action='report', query='Testing', rows=[row], ai_confirmed=True, ai_use_env=True)
        with patch('sys.stderr') as log:
            discover_projects({**payload, 'ai_provider': 'openai'})
        self.assertEqual(call.call_args.args[:2], ('openai', 'fake-env'))
        self.assertEqual(call.call_args.kwargs['base_url'], 'https://api.openai.com/v1')
        self.assertNotIn('fake-env', str(log.mock_calls))
        custom = {**payload, 'ai_provider': 'custom', 'ai_model': 'sample', 'ai_base_url': 'https://approved.example/v1'}
        with self.assertRaises(ValueError):
            discover_projects(custom)
        custom.update(ai_use_env=False, ai_api_key='manual')
        with self.assertRaises(ValueError):
            discover_projects({**custom, 'ai_base_url': 'https://unknown.example/v1'})
        discover_projects(custom)
        self.assertEqual(call.call_args.kwargs['base_url'], custom['ai_base_url'])
        self.assertEqual(call.call_count, 2)

    @patch.dict(os.environ, {'DISCOVERY_EMBED_MODEL': ''})
    def test_report_library_round_trip(self):
        row = sources.entry('github', 'example/tool', 'https://github.com/example/tool', 'Compression')
        report = discover_projects({'action': 'report', 'query': 'Tối ưu texture', 'rows': [row]})
        self.assertIn('[S1]', report['body'])
        self.assertIn(row['url'], report['body'])
        with tempfile.TemporaryDirectory() as tmp, patch('src.history_db.DEFAULT_DB_PATH', os.path.join(tmp, 'test.db')):
            note = {'action': 'save', 'title': 'Ảnh', 'body': report['body'], 'ai_api_key': 'private-value'}
            ident = discover_projects(note)['id']
            for query in ['toi uu', 'nén ảnh']:
                result = discover_projects({'action': 'list', 'query': query})
                self.assertEqual(result['items'][0]['id'], ident)
                self.assertNotIn('private-value', json.dumps(result))
            discover_projects({**note, 'id': ident, 'body': 'Python testing'})
            self.assertEqual(discover_projects({'action': 'list', 'query': 'texture'})['total'], 0)
            discover_projects({'action': 'delete', 'id': ident})
            self.assertEqual(discover_projects({'action': 'list'})['total'], 0)

    @patch('src.discovery.ask', return_value={'findings': [{'refs': ['S3'], 'text': 'Invalid finding'}]})
    def test_report_rejects_unknown_reference(self, ask):
        row = sources.entry('docs', 'Guide', 'https://example.org')
        data = discover_projects({'action': 'report', 'query': 'Testing', 'rows': [row],
                                  'ai_provider': 'deepseek', 'ai_api_key': 'mock-key', 'ai_confirmed': True})
        ask.assert_called_once()
        self.assertTrue(data['warning'])
        self.assertNotIn('Invalid finding', data['body'])
        self.assertIn('[S1]', data['body'])

    @patch.dict(os.environ, {'TAVILY_API_KEY': ''})
    @patch('src.discovery.call_ai_completion')
    def test_invalid_workspace_actions_and_missing_tavily_key(self, call):
        for request in [{'action': 'delete'}, {'action': 'unknown'}, {'action': 'report', 'rows': []},
                        {'sources': ['tavily']}]:
            with self.subTest(request=request), self.assertRaises(ValueError):
                discover_projects({'query': 'Testing', 'ai_provider': 'deepseek', 'ai_api_key': 'mock-key', 'ai_confirmed': True, **request})
        call.assert_not_called()

    def test_sentence_punctuation_does_not_create_extra_task(self):
        queries, luna, terms, _ = discovery.plan('Tôi làm playable ads bằng Unity và Luna Playworks. Tìm kiến thức và công cụ hỗ trợ quá trình tạo playable ads.', '', 3, None, [])
        self.assertTrue(luna)
        self.assertEqual(queries[0], 'unity "playable ads" luna')
        self.assertEqual(set(terms), {'unity', 'playable', 'ads', 'luna', 'playworks'})

    @patch('src.discovery_sources.search')
    def test_github_rate_limit_stops_remaining_queries(self, search):
        search.side_effect = HTTPError('https://api.github.com', 403, 'rate', {}, None)
        warnings = []
        discovery.collect([('github', 'python'), ('github', 'python automation')], 10, warnings)
        search.assert_called_once()
        self.assertTrue(warnings)

    @patch.dict(os.environ, {'BRAVE_SEARCH_API_KEY': ''})
    @patch('src.discovery.call_ai_completion')
    def test_missing_web_key_prevents_unnecessary_ai_call(self, call):
        with self.assertRaisesRegex(ValueError, 'BRAVE_SEARCH_API_KEY'):
            discovery.discover({'query': 'Python automation', 'sources': ['web', 'reddit']},
                               ('deepseek', 'fake', 'deepseek-chat', None))
        call.assert_not_called()

    @patch.dict(os.environ, {'BRAVE_SEARCH_API_KEY': 'test'})
    @patch('src.discovery_sources.read')
    def test_web_scope(self, read):
        self.addCleanup(sources._search.cache_clear)
        read.return_value = json.dumps({'web': {'results': [{'title': 'Unity testing', 'url': 'https://discussions.unity.com/t/1'}]}})
        data = discovery.discover({'query': 'Unity testing', 'sources': ['discussions'], 'mode': 'quick'})
        self.assertIn('site%3Adiscussions.unity.com', read.call_args.args[0])
        self.assertEqual(data['counts'], {'discussions': 1})

    def test_only_live_dashboard_has_discovery(self):
        self.assertNotIn('id="dOpen"', generate_html_dashboard([]))
        self.assertIn('id="dOpen"', generate_html_dashboard([], search_endpoint='/api/search'))

    @patch('src.discovery_sources.search')
    def test_invalid_input_before_requests(self, search):
        for change in [{'query': ' '}, {'query': 'x' * 1201}, {'profile': 1}, {'mode': 'other'},
                       {'sources': []}, {'sources': ['unknown']}, {'sources': 'github'},
                       {'ai_provider': 'deepseek', 'ai_base_url': 'https://example.org'}]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                discover_projects({'query': 'unity', **change})
        search.assert_not_called()

    def test_luna_context_and_task_priority(self):
        queries, luna, terms, planned = discovery.plan('Tối ưu texture', 'Unity và Luna Playworks', 3, None, [])
        self.assertTrue(luna)
        self.assertFalse(planned)
        self.assertIn('texture', queries[0])
        sample = sources.entry('github', 'game/example', 'https://github.com/game/example', 'Unity Luna playable sample')
        texture = sources.entry('docs', 'Tối ưu texture', 'https://docs.lunalabs.io', 'Playworks texture guide')
        focus = ['optimization', 'texture']
        self.assertGreater(discovery.rank(texture, terms, luna, focus), discovery.rank(sample, terms, luna, focus))
        self.assertEqual(sum(texture['points']), texture['score'])
        self.assertEqual(discovery.rank(sources.entry('github', 'x/luna', 'https://example.org', 'moon'), terms, True), 0)

    @patch('src.discovery_sources.enrich')
    @patch('src.discovery_sources.search')
    @patch('src.discovery.call_ai_completion')
    def test_ai_plan_and_grounded_ids(self, call, search, enrich):
        call.side_effect = [json.dumps({'queries': ['python automation', 'bad:scope']}),
                            json.dumps({'notes': {'1': 'Gợi ý', '2': 'Bịa'}, 'gaps': ['Kiểm tra API']})]
        search.return_value = ([sources.entry('github', 'x/automation', 'https://github.com/x/automation', 'Python')], False)
        data = discover_projects({'query': 'Tự động hóa Python', 'sources': ['github'],
                                  'ai_provider': 'deepseek', 'ai_api_key': 'mock-test-value', 'ai_confirmed': True})
        self.assertTrue(data['planned'])
        self.assertEqual(data['queries'][0], 'python automation')
        self.assertNotIn('bad:scope', data['queries'])
        self.assertEqual(len(data['results']), 1)
        self.assertEqual(data['results'][0]['note'], 'Gợi ý')
        self.assertNotIn('mock-test-value', json.dumps(data))
        self.assertEqual(call.call_count, 2)
        enrich.assert_called_once()

    @patch('src.discovery_sources.search')
    @patch('src.discovery.call_ai_completion', return_value='not-json')
    def test_ai_failure_and_partial_sources(self, call, search):
        def response(source, term, limit):
            if source == 'issues':
                raise HTTPError('https://api.github.com', 429, 'rate', {}, None)
            return [sources.entry('stackoverflow', 'Python testing', 'https://stackoverflow.com/questions/1')], False
        search.side_effect = response
        data = discovery.discover({'query': 'Python testing', 'sources': ['issues', 'stackoverflow']},
                                  ('deepseek', 'fake', 'deepseek-chat', None))
        self.assertEqual(len(data['results']), 1)
        self.assertFalse(data['planned'])
        self.assertTrue(any('issues' in w for w in data['warnings']))
        self.assertEqual(call.call_count, 2)

    @patch('src.discovery_sources.document')
    @patch('src.discovery_sources.search')
    @patch('src.discovery.call_ai_completion')
    def test_no_ai_and_respect_source_selection(self, call, search, document):
        document.side_effect = lambda path: sources.entry('docs', sources.DOCS[path], 'https://docs.lunalabs.io/' + path)
        data = discover_projects({'query': 'Unity Luna playable ads', 'mode': 'quick', 'sources': ['docs'],
                                  'ai_provider': 'heuristic'}, use_ai=True)
        self.assertEqual(len(data['results']), 3)
        call.assert_not_called()
        search.assert_not_called()

    @patch('src.discovery_sources.read')
    def test_cache_copies_and_url_filter(self, read):
        sources._search.cache_clear()
        self.addCleanup(sources._search.cache_clear)
        read.return_value = json.dumps({'hits': [{'title': 'ok', 'url': 'https://example.org'},
                                                 {'title': 'bad', 'url': 'javascript:test'}]})
        a, _ = sources.search('articles', 'testing', 10)
        self.assertEqual(len(a), 1)
        a[0]['note'] = 'private'
        b, _ = sources.search('articles', 'testing', 10)
        self.assertNotIn('note', b[0])
        read.assert_called_once()
