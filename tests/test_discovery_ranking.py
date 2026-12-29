import os
from unittest.mock import patch

from scripts.benchmark_discovery import evaluate
from src import discovery, discovery_sources as sources, fetcher
from src.discovery_terms import keywords, matched_terms
from tests.discovery_cases import PROFILE
from tests.storage import IsolatedStorageTestCase


def repo(name, description=''):
    return sources.entry('github', 'team/' + name, 'https://github.com/team/' + name, description)


class DiscoveryRankingTests(IsolatedStorageTestCase):
    def setUp(self):
        super().setUp()
        env = patch.dict(os.environ, {'GH_TRENDING_README_CACHE_TTL': '86400'})
        env.start()
        self.addCleanup(env.stop)

    def search(self, rows, query='parquet', **options):
        with patch.object(discovery, 'collect', return_value=rows):
            return discovery.discover(dict(query=query, mode='quick', sources=['github'], **options))

    def test_keywords_vietnamese_and_technical_boundaries(self):
        self.assertEqual(keywords('Tự động hóa kiểm thử giao diện với Playwright và Python.'),
                         ['automation', 'testing', 'ui', 'playwright', 'python'])
        self.assertEqual(keywords('Toi uu dung luong textures'), ['optimization', 'size', 'texture'])
        self.assertEqual(keywords('Đọc tệp và nén PNG'), ['read', 'file', 'compression', 'png'])
        self.assertEqual(keywords('doc, compress, chạy nền'), ['doc', 'compression', 'background'])
        terms = keywords('C#, C++, .NET, Node.js, CLI, Go, UI, end card')
        self.assertEqual(matched_terms('C# C++ dotnet NodeJS, command-line, Go UI End-card', terms), terms)
        self.assertFalse(matched_terms('guide google building choices client', terms))
        self.assertEqual(matched_terms('Tối ưu dung lượng', ['optimization', 'size']), ['optimization', 'size'])

    @patch('src.discovery_sources.fetch_repo_readme', return_value=None)
    @patch('src.discovery_sources.document')
    @patch('src.discovery_sources.search')
    def test_profile_does_not_override_dashboard_example(self, search, document, fetch):
        query = 'Tìm công cụ tự động hóa kiểm thử giao diện web với Playwright và Python'
        search.side_effect = lambda *args: ([repo('browser', 'Playwright for Python'),
                                             repo('editor', 'Unity Playworks')], False)
        results = []
        for profile in ('', PROFILE):
            data = discovery.discover(dict(query=query, profile=profile, mode='quick'))
            results.append(data['results'])
            self.assertFalse(data['luna'])
            self.assertIn('playwright python', data['queries'][0])
            self.assertNotIn('unity', ' '.join(data['queries']))
            self.assertNotIn('Luna', ' '.join(data['gaps']))
        self.assertEqual(results[0], results[1])
        self.assertEqual([r['title'] for r in results[0]], ['team/browser'])
        self.assertEqual({call.args[0] for call in search.call_args_list}, {'github'})
        document.assert_not_called()

    @patch('src.discovery_sources.fetch_repo_readme', return_value=None)
    def test_playworks_profile_is_optional_but_request_can_require_context(self, fetch):
        for query in ('Tối ưu texture', 'Unity playable ads'):
            queries, luna, _, _ = discovery.plan(query, PROFILE, 3, None, [])
            self.assertTrue(luna)
            self.assertNotIn('luna', queries[0])
            self.assertNotIn('playworks', queries[0])
        rows = [repo('generic', 'Optimize textures'), repo('engine', 'Unity texture optimization'),
                repo('demo', 'Unity Playworks examples')]
        data = self.search(rows, 'Tối ưu texture', profile=PROFILE)
        self.assertEqual([r['title'] for r in data['results']], ['team/engine', 'team/generic'])
        data = self.search(rows, 'Tối ưu texture với Unity Luna Playworks')
        self.assertEqual([r['title'] for r in data['results']], ['team/engine'])
        self.assertIn('cần kiểm tra', data['results'][0]['compatibility'])

    @patch('src.discovery_sources.fetch_repo_readme', return_value=None)
    @patch('src.discovery.ask')
    def test_ai_drift_never_replaces_request_or_adds_rejected_sources(self, ask, fetch):
        ask.side_effect = [{'queries': ['unity editor', 'luna']}, {'notes': {'1': 'OK'}}]
        rows = [repo('sample', 'Unity editor'), repo('browser', 'Python Playwright')]
        with patch.object(discovery, 'collect', return_value=rows) as collect:
            data = discovery.discover(dict(query='Playwright Python', profile=PROFILE, mode='quick',
                                           sources=['github', 'issues']), ('test', 'private', 'model', None))
        self.assertEqual(data['queries'][0], 'playwright python')
        self.assertIn(('issues', 'playwright python'), collect.call_args.args[0])
        self.assertEqual(ask.call_count, 2)
        self.assertEqual([r['title'] for r in data['results']], ['team/browser'])
        self.assertEqual(ask.call_args.args[2]['sources'], {'1': ['team/browser', 'Python Playwright', '']})
        self.assertNotIn('private', str(data))

    @patch('src.fetcher.urlopen_with_retry')
    def test_zero_metadata_hits_can_be_rescued_by_short_readme(self, request):
        response = request.return_value.__enter__.return_value
        response.status = 200
        response.read.return_value = b'Read Parquet.'
        data = self.search([repo('unknown')])
        request.assert_called_once()
        self.assertEqual(data['readme_stats'], dict(limit=3, attempted=1, cached=0, only=1))
        row, = data['results']
        self.assertEqual(row['readme_matches'], ['parquet'])
        self.assertEqual(row['evidence'], 'README · fresh')
        self.assertTrue(row['readme_only'])
        repeated = self.search([repo('unknown')])
        self.assertEqual(repeated['readme_stats'], dict(limit=3, attempted=0, cached=1, only=1))
        request.assert_called_once()

    @patch('src.discovery_sources.fetch_repo_readme', return_value=None)
    def test_cached_late_match_does_not_consume_budget(self, fetch):
        fetcher.save_cached_readme('team', 'late', 'intro ' * 7000 + 'Parquet support')
        rows = [repo(str(i), 'Nothing relevant') for i in range(20)] + [repo('late')]
        data = self.search(rows)
        self.assertEqual(data['readme_stats'], dict(limit=3, attempted=3, cached=1, only=1))
        self.assertEqual(fetch.call_count, 3)
        self.assertNotIn('late', [call.args[1] for call in fetch.call_args_list])
        row, = data['results']
        self.assertIn('Parquet', row['readme'])
        self.assertLessEqual(len(row['readme']), 450)
        self.assertEqual(row['readme_status'], 'cached')

    def test_passage_bounds_aliases_and_task_priority(self):
        content = 'Unity playable ads Playworks ' + 'intro ' * 300 + 'Tối ưu textures'
        terms = ['unity', 'playable', 'ads', 'playworks', 'optimization', 'texture']
        snippet = sources._excerpt(content, terms, ['optimization', 'texture'], True)
        self.assertIn('Tối ưu textures', snippet)
        self.assertNotIn('parquet', sources._excerpt('intro ' * 9000 + 'parquet', ['parquet'], [], False))
        self.assertIn('command line', sources._excerpt('x ' * 223 + 'command line', ['cli'], [], False))

    @patch('src.discovery_sources.fetch_repo_readme', return_value=dict(content='Removed support', freshness='fresh'))
    def test_stale_hit_prioritizes_refresh_without_leaking_old_evidence(self, fetch):
        for i in range(8):
            fetcher.save_cached_readme('team', str(i), 'Parquet' if i >= 5 else 'Other',
                                       fetched_at='2000-01-01T00:00:00Z')
        data = self.search([repo(str(i)) for i in range(8)])
        self.assertIn('5', [call.args[1] for call in fetch.call_args_list])
        self.assertEqual(data['readme_stats']['cached'], 0)
        self.assertEqual(fetch.call_count, 3)
        self.assertFalse(data['results'])

    @patch('src.fetcher.urlopen_with_retry', side_effect=OSError('offline'))
    def test_failed_refresh_labels_stale_readme(self, request):
        fetcher.save_cached_readme('team', 'old', 'Uses Apache Parquet')
        with patch.dict(os.environ, {'GH_TRENDING_README_CACHE_TTL': '0'}):
            data = self.search([repo('old')])
        self.assertTrue(request.called)
        self.assertEqual(data['results'][0]['readme_status'], 'stale')
        self.assertIn('hết hạn', ' '.join(data['warnings']))
        self.assertEqual(data['readme_stats']['attempted'], 1)

    @patch('src.discovery_sources.fetch_repo_readme', side_effect=OSError('offline'))
    def test_caps_reserve_unmatched_slots_and_keep_metadata_on_failure(self, fetch):
        for mode, cap, depth in [('quick', 30, 3), ('deep', 100, 6), ('full', 300, 12)]:
            with self.subTest(mode=mode):
                fetch.reset_mock()
                rows = [repo(str(i), 'Parquet' if i < cap - 6 else '') for i in range(cap + 10)]
                with patch.object(discovery, 'collect', return_value=rows):
                    data = discovery.discover(dict(query='parquet', mode=mode, sources=['github']))
                self.assertEqual(data['candidates'], cap)
                self.assertEqual(len(data['results']), min(cap - 6, 40))
                self.assertEqual(data['readme_stats']['attempted'], depth)
                self.assertEqual(fetch.call_count, depth)
                self.assertEqual(sum(int(c.args[1]) >= cap - 6 for c in fetch.call_args_list), depth // 3)
                self.assertEqual(len(data['warnings']), 1)

    @patch('src.discovery_sources.readme_cache_entry')
    @patch('src.discovery_sources.fetch_repo_readme')
    def test_only_valid_github_slugs_trigger_readme_lookups(self, fetch, cache):
        rows = [repo('../outside'), repo('..'), sources.entry('issues', 'team/item', 'https://example.org', 'Parquet')]
        self.assertEqual(len(self.search(rows)['results']), 1)
        cache.assert_not_called()
        fetch.assert_not_called()

    def test_offline_top_five_and_read_budget(self):
        for warm in (False, True):
            for profile in ('', PROFILE):
                with self.subTest(warm=warm, profile=bool(profile)):
                    results = evaluate(profile, warm)
                    self.assertEqual(len(results), 20)
                    self.assertLessEqual(max(r['reads'] for r in results), 0 if warm else 3)
                    for group in ('Unity', 'Other'):
                        cases = [r for r in results if r['group'] == group]
                        self.assertEqual(sorted(r['lang'] for r in cases), ['en'] * 5 + ['vi'] * 5)
                        self.assertGreaterEqual(sum(r['top5'] for r in cases), 10 if warm or group == 'Other' else 9)
