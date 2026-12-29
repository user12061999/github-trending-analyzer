import json
import os
import threading
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from src.search_server import search_github, search_and_analyze, find_similar_repositories
from src.analyzer import RepoAnalysis, analyze_repository
from src.scraper import TrendingRepo
from src.html_dashboard import generate_html_dashboard
from tests.storage import IsolatedStorageTestCase


class TestGitHubSearch(IsolatedStorageTestCase):
    @patch.dict(os.environ, {'OPENAI_API_KEY': 'test-only', 'OPENAI_BASE_URL': 'https://unused.example',
                             'TRENDING_ALLOWED_BASES': ''})
    @patch('src.repo_chat.ask_repo', return_value={})
    @patch('src.search_server.analyze_single_repo', return_value={})
    @patch('src.search_server.search_and_analyze', return_value={})
    def test_dashboard_requires_consent_on_all_trending_routes(self, search, analyze, chat):
        from src.search_server import make_handler
        with ThreadingHTTPServer(('127.0.0.1', 0), make_handler(use_ai=True, provider='openai')) as server:
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()

            def post(route, **opts):
                conn = HTTPConnection(*server.server_address, timeout=5)
                try:
                    conn.request('POST', '/api/' + route, json.dumps(dict(full_name='a/b', question='test', **opts)))
                    response = conn.getresponse()
                    self.assertNotIn(b'test-only', response.read())
                    return response.status
                finally:
                    conn.close()

            try:
                for route in ['search', 'analyze-repo', 'chat']:
                    opts = dict(batch_ai=True, ai_provider='openai')
                    self.assertEqual(post(route, **opts, ai_use_env=True), 400)
                    self.assertEqual(post(route, **opts, ai_confirmed=True), 400)
                    self.assertEqual(post(route, **opts, ai_confirmed=True, ai_use_env=True), 200)
                for mock in [search, analyze, chat]:
                    mock.assert_called_once()
                for mock in [search, analyze]:
                    self.assertEqual(mock.call_args.args[0]['ai_base_url'], 'https://api.openai.com/v1')
                self.assertEqual(chat.call_args.kwargs['openai_api_key'], 'test-only')
                self.assertEqual(chat.call_args.kwargs['base_url'], 'https://api.openai.com/v1')
                self.assertEqual(post('chat', ai_provider='server'), 200)
                self.assertFalse(chat.call_args.kwargs['use_ai'])
                self.assertEqual(post('search', ai_provider='openai', ai_use_env=True, ai_confirmed=True), 200)
                self.assertEqual(search.call_args.args[0]['ai_provider'], 'heuristic')
                self.assertEqual(post('chat', ai_provider='custom', ai_api_key='fake', ai_confirmed=True,
                                      ai_model='example', ai_base_url='https://unknown.example'), 400)
            finally:
                server.shutdown()
                worker.join()

    @patch('src.search_server.urllib.request.urlopen')
    def test_search_passes_query_and_count_and_maps_repos(self, request):
        response = {'total_count': 123, 'incomplete_results': True, 'items': [
            {'full_name': 'team/tool', 'description': 'Voice tool', 'language': 'Python', 'stargazers_count': 120, 'forks_count': 3}]}
        request.return_value.__enter__.return_value.read.return_value = json.dumps(response).encode()
        repos, total, incomplete = search_github('voice, clone', 2, 'any', 'Python', 'stars')
        params = parse_qs(urlsplit(request.call_args.args[0].full_url).query)
        self.assertIn('voice OR clone', params['q'][0])
        self.assertIn('is:public', params['q'][0])
        self.assertIn('language:"Python"', params['q'][0])
        self.assertEqual(params['per_page'], ['2'])
        self.assertEqual(params['sort'], ['stars'])
        self.assertEqual(repos[0].timeframe, 'search')
        self.assertEqual(repos[0].url, 'https://github.com/team/tool')
        self.assertEqual(total, 123)
        self.assertTrue(incomplete)

    @patch('src.search_server.urllib.request.urlopen')
    def test_name_and_content_scope_are_distinct(self, request):
        request.return_value.__enter__.return_value.read.return_value = b'{"items":[],"total_count":0}'
        for scope, qualifier, excluded in [('name', 'in:name', 'in:readme'), ('content', 'in:readme', 'in:name'), ('topic', 'topic:voice', 'in:name')]:
            search_github('voice', scope=scope)
            query = parse_qs(urlsplit(request.call_args.args[0].full_url).query)['q'][0]
            self.assertIn(qualifier, query)
            self.assertNotIn(excluded, query)
        with self.assertRaises(ValueError): search_github('voice', scope='invalid')

    def test_invalid_controls_fail_before_network(self):
        for limit in (0, 31, 1.5, True, '10'):
            with self.assertRaises(ValueError): search_github('voice', limit)
        with self.assertRaises(ValueError): search_github('x'*257)
        with self.assertRaises(ValueError): search_github('voice', language='\nBad')
        with self.assertRaises(ValueError): search_and_analyze({'query': 'voice', 'deep': 'yes'})

    @patch('src.analyzer._load_metadata', new=lambda *args, **kwargs: None)
    @patch('src.analyzer.fetch_repo_readme', new=lambda *args, **kwargs: None)
    @patch('src.research.request_text', new=lambda *args, **kwargs: '{}')
    @patch('src.search_server.analyze_repository', wraps=analyze_repository)
    @patch('src.search_server.search_github')
    @patch('src.search_server.get_star_growth')
    def test_search_result_is_not_marked_trending(self, growth, search, analyze):
        growth.return_value = {'daily': 3, 'weekly': 20, 'monthly': 70}
        search.return_value = [TrendingRepo('t/r', 't', 'r', 'https://github.com/t/r',
                                           'tool', 'Rust', '#fff', '1000', '0', '300', 'search')], 1, False
        output = search_and_analyze({'query': 'tool', 'limit': 1, 'deep': True, 'scope': 'content'})
        search.assert_called_once_with('tool', 1, 'all', '', 'best-match', scope='content')
        self.assertEqual(output['scope'], 'content')
        self.assertEqual(output['results'][0]['velocity_badge'], '')
        self.assertIn('GitHub Search', output['results'][0]['why_trending'])
        self.assertIsNone(output['results'][0]['stars_since'])
        from src.history_db import get_repo_trajectory
        self.assertIsNone(get_repo_trajectory('t/r')['snapshots'][0]['stars_since'])
        self.assertTrue(analyze.call_args.kwargs['deep'])
        growth.assert_called_once_with('t', 'r')
        self.assertEqual(output['results'][0]['growth']['weekly'], 20)

    @patch('src.search_server.analyze_repository')
    @patch('src.search_server.search_github')
    @patch('src.search_server.get_trending_repos')
    def test_blank_query_ranks_all_trending_before_limit(self, trending, search, analyze):
        def repo(name, new, total):
            return TrendingRepo('t/'+name, 't', name, 'https://github.com/t/'+name, 'Tool', 'Python', '#fff', total, '0', new, 'weekly')
        trending.return_value = [repo('giant', '20', '500000'), repo('rising', '1,200', '2000'), repo('middle', '100', '500')]
        def result(r, **kwargs):
            return RepoAnalysis(r.name,r.owner,r.repo,r.url,r.language,r.stars_total,r.stars_since,r.timeframe,r.description,'CLI','Tool',velocity_badge='High Velocity')
        analyze.side_effect = result
        data = search_and_analyze({'query':'  ', 'limit':2, 'language':'Python', 'timeframe':'weekly', 'sort':'updated'})
        self.assertEqual([r['name'] for r in data['results']], ['t/rising','t/middle'])
        self.assertEqual(data['total_count'], 3)
        self.assertEqual(data['mode'], 'trending')
        self.assertEqual(data['timeframe'], 'weekly')
        self.assertEqual(data['results'][0]['velocity_badge'], 'High Velocity')
        trending.assert_called_once_with(language='python', since='weekly', limit=None)
        search.assert_not_called()

    @patch('src.search_server.get_trending_repos')
    def test_invalid_empty_query_controls_do_not_fetch(self, trending):
        for payload in ({'query':'', 'limit':0}, {'query':'', 'timeframe':'yearly'}):
            with self.assertRaises(ValueError): search_and_analyze(payload)
        trending.assert_not_called()

    def test_search_analysis_with_watchlist(self):
        repo = TrendingRepo('t/r', 't', 'r', 'https://github.com/t/r', 'Voice tool', 'Python', '#fff', '1', '0', '0', 'search')
        result = analyze_repository(repo, fetch_readme=False, watchlist={'keywords':['voice'], 'languages':['Python'], 'categories':[]})
        self.assertGreater(result.match_score, 0)

    def test_live_dashboard_has_real_search_endpoint(self):
        html = generate_html_dashboard([], search_endpoint='/api/search')
        self.assertIn('const searchEndpoint = "/api/search"', html)
        self.assertIn('await fetch(searchEndpoint', html)
        self.assertIn('id="resultLimit"', html)
        self.assertIn('id="githubLanguage"', html)
        self.assertIn('id="searchScope"', html)
        self.assertIn('id="searchError"', html)
        self.assertIn('id="statusFilter"', html)
        self.assertIn('id="syncWatchlistBtn"', html)
        self.assertIn('feedback-bar', html)
        self.assertIn('/api/feedback', html)
        self.assertIn('/api/sync-watchlist', html)

    def test_dashboard_bilingual_support(self):
        html = generate_html_dashboard([])
        self.assertIn('id="langSelect"', html)
        self.assertIn('setLanguage', html)
        self.assertIn('I18N', html)
        self.assertIn('WHAT IT DOES & CORE PURPOSE', html)
        self.assertIn('KEY FEATURES & HIGHLIGHTS', html)

    def test_dashboard_has_bookmarks_elements(self):
        html = generate_html_dashboard([], search_endpoint='/api/search')
        self.assertIn('presetBookmarks', html)
        self.assertIn('btn-bookmark', html)
        self.assertIn('countBookmarks', html)
        self.assertIn('exportModal', html)
        self.assertIn('/api/bookmarks', html)
        self.assertIn('optScopeTopic', html)
        self.assertIn('topicsBar', html)
        self.assertIn('topicsPills', html)

    def test_dashboard_has_comparison_ide_and_star_history_features(self):
        html = generate_html_dashboard([], search_endpoint='/api/search')
        # Feature 1: Side-by-side comparison
        self.assertIn('compareDock', html)
        self.assertIn('comparisonModal', html)
        self.assertIn('btn-compare', html)
        self.assertIn('toggleCompareRepo', html)
        self.assertIn('openComparisonModal', html)

        # Feature 2: 1-Click IDE launchers
        self.assertIn('cursor://vscode.git/clone', html)
        self.assertIn('vscode://vscode.git/clone', html)
        self.assertIn('https://github.dev/', html)
        self.assertIn('codespaces.new/', html)

        # Feature 4: Star History
        self.assertIn('star-history.com', html)
        self.assertIn('api.star-history.com/svg', html)
        self.assertIn('star_history', html)
        self.assertIn('card-sh-section', html)
        self.assertIn('card-star-history-img', html)
        self.assertIn('btnToggleAllCharts', html)
        self.assertIn('toggleCardStarHistory', html)
        self.assertIn('toggleAllStarCharts', html)

    @patch('src.analyzer._load_metadata', new=lambda *args, **kwargs: None)
    @patch('src.analyzer.fetch_repo_readme', new=lambda *args, **kwargs: None)
    @patch('src.search_server.get_hn_trending_repos')
    def test_search_and_analyze_with_hn_source(self, mock_hn):
        mock_hn.return_value = [TrendingRepo(
            'deepseek-ai/DeepInfer', 'deepseek-ai', 'DeepInfer', 'https://github.com/deepseek-ai/DeepInfer',
            'DeepSeek inference', 'Python', '#fff', None, None, None, 'hn_weekly',
            hn_points=2000, hn_comments=800, hn_url='https://news.ycombinator.com/item?id=123')]

        data = search_and_analyze({'source': 'hn', 'timeframe': 'weekly', 'limit': 1})
        self.assertEqual(data['source'], 'hn')
        self.assertEqual(data['mode'], 'hn')
        self.assertEqual(len(data['results']), 1)
        self.assertEqual(data['results'][0]['velocity_badge'], '📰 Hacker News Trend')
        self.assertIn('Hacker News', data['results'][0]['why_trending'])
        self.assertEqual(data['results'][0]['hn_points'], 2000)
        self.assertIsNone(data['results'][0]['stars_since'])
        self.assertIsNone(data['results'][0]['stars_total'])
        from src.history_db import get_repo_trajectory
        snapshot = get_repo_trajectory('deepseek-ai/DeepInfer')['snapshots'][0]
        self.assertEqual(snapshot['hn_points'], 2000)
        self.assertIsNone(snapshot['stars_total'])

    @patch('src.search_server.search_github')
    def test_find_similar_repositories_by_topics(self, mock_search):
        repo1 = TrendingRepo('org/src-repo', 'org', 'src-repo', 'https://github.com/org/src-repo', 'Source tool', 'Python', '#fff', '100', '10', '10', 'search')
        repo2 = TrendingRepo('peer/alt-tool', 'peer', 'alt-tool', 'https://github.com/peer/alt-tool', 'Alternative tool with agent capability', 'Python', '#fff', '500', '50', '50', 'search')
        mock_search.return_value = ([repo1, repo2], 2, False)

        result = find_similar_repositories({
            'full_name': 'org/src-repo',
            'topics': ['agent', 'llm'],
            'language': 'Python',
            'limit': 3
        })

        self.assertEqual(result['source_repo'], 'org/src-repo')
        self.assertEqual(result['query_used'], 'agent llm')
        self.assertEqual(len(result['similar_repos']), 1)
        self.assertEqual(result['similar_repos'][0]['name'], 'peer/alt-tool')
        self.assertIn('Chủ đề #agent', result['similar_repos'][0]['similarity_reason'])
        self.assertIn('Cùng ngôn ngữ Python', result['similar_repos'][0]['similarity_reason'])

    @patch('src.search_server.search_github')
    def test_find_similar_repositories_fallback_description(self, mock_search):
        repo_sim = TrendingRepo('another/comp', 'another', 'comp', 'https://github.com/another/comp', 'Speech synthesizer', 'Python', '#fff', '300', '30', '30', 'search')
        mock_search.return_value = ([repo_sim], 1, False)

        result = find_similar_repositories({
            'full_name': 'my/voice',
            'topics': ['python'],
            'description': 'Realtime neural voice synthesizer',
            'language': 'Rust',
        })
        self.assertEqual(len(result['similar_repos']), 1)
        self.assertEqual(result['similar_repos'][0]['name'], 'another/comp')

    def test_dashboard_has_similar_repos_elements(self):
        html = generate_html_dashboard([], search_endpoint='/api/search')
        self.assertIn('btn-similar', html)
        self.assertIn('similarModal', html)
        self.assertIn('openSimilarModal', html)
        self.assertIn('addSimilarToCompare', html)
        self.assertIn('/api/similar', html)
        self.assertIn('btnSimilar', html)

    def test_dashboard_has_architecture_mermaid_feature(self):
        html = generate_html_dashboard([], search_endpoint='/api/search')
        self.assertIn('cdn.jsdelivr.net/npm/mermaid', html)
        self.assertIn('mermaid.initialize', html)
        self.assertIn('renderMermaidSafe', html)
        self.assertIn('copyMermaidCode', html)
        self.assertIn('arch-wrapper', html)
        self.assertIn('arch-canvas', html)
        self.assertIn('mermaid.live', html)

    def test_dashboard_has_release_radar_feature(self):
        html = generate_html_dashboard([], search_endpoint='/api/search')
        self.assertIn('tag-release', html)
        self.assertIn('release-radar-wrapper', html)
        self.assertIn('release-hero-card', html)
        self.assertIn('release-highlights-box', html)
        self.assertIn('formatReleaseDate', html)
        self.assertIn('btn-release-github', html)

    def test_dashboard_has_community_pulse_feature(self):
        html = generate_html_dashboard([], search_endpoint='/api/search')
        self.assertIn('tag-pulse', html)
        self.assertIn('tag-license', html)
        self.assertIn('pulse-wrapper', html)
        self.assertIn('pulse-grid', html)
        self.assertIn('contributors-box', html)
        self.assertIn('pulse-verdict-box', html)

    def test_dashboard_has_playground_feature(self):
        html = generate_html_dashboard([], search_endpoint='/api/search')
        self.assertIn('btn-playground', html)
        self.assertIn('playgroundModal', html)
        self.assertIn('openPlaygroundModal', html)
        self.assertIn('closePlaygroundModal', html)
        self.assertIn('buildPlaygroundDOM', html)
        self.assertIn('downloadTextFile', html)
        self.assertIn('generateClientPlayground', html)
        self.assertIn('btnPlayground', html)

    @patch('src.search_server.analyze_repository')
    @patch('src.search_server.get_trending_repos')
    def test_search_and_analyze_passes_deepseek_overrides(self, trending, analyze):
        trending.return_value = [
            TrendingRepo('t/ds', 't', 'ds', 'https://github.com/t/ds', 'Tool', 'Python', '#fff', '100', '0', '10', 'daily')
        ]
        analyze.return_value = RepoAnalysis('t/ds', 't', 'ds', 'https://github.com/t/ds', 'Python', '100', '10', 'daily', 'Tool', 'AI', 'Tool')
        search_and_analyze({
            'query': '',
            'limit': 1,
            'ai_provider': 'deepseek',
            'ai_model': 'deepseek-reasoner',
            'ai_api_key': 'sk-ds-session',
        })
        kw = analyze.call_args.kwargs
        self.assertTrue(kw['use_ai'])
        self.assertEqual(kw['provider'], 'deepseek')
        self.assertEqual(kw['model'], 'deepseek-reasoner')
        self.assertEqual(kw['deepseek_api_key'], 'sk-ds-session')

        with self.assertRaises(ValueError):
            search_and_analyze({'query': '', 'ai_provider': 'invalid-provider'})

    def test_dashboard_has_ai_provider_selector(self):
        html = generate_html_dashboard([], search_endpoint='/api/search')
        self.assertIn('id="aiProvider"', html)
        self.assertIn('deepseek:deepseek-chat', html)
        self.assertIn('deepseek:deepseek-reasoner', html)
        self.assertIn('id="aiApiKey"', html)
        self.assertIn('getSelectedAiOptions', html)

    @patch('src.search_server.analyze_repository')
    def test_analyze_single_repo_with_deepseek(self, analyze):
        import os
        from src.search_server import analyze_single_repo

        with self.assertRaises(ValueError):
            analyze_single_repo({'name': 'invalid name/bad'})

        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(ValueError):
                analyze_single_repo({'name': 'team/tool', 'ai_provider': 'deepseek'})

        analyze.return_value = RepoAnalysis(
            'team/tool', 'team', 'tool', 'https://github.com/team/tool',
            'Python', '500', '10', 'daily', 'Desc', 'AI', 'DeepSeek purpose',
            engine_used='ai (deepseek: deepseek-chat | curated)',
        )
        res = analyze_single_repo({
            'name': 'team/tool',
            'description': 'Desc',
            'language': 'Python',
            'stars_total': '500',
            'stars_since': '10',
            'timeframe': 'daily',
            'ai_provider': 'deepseek',
            'ai_model': 'deepseek-chat',
            'ai_api_key': 'sk-single-ds',
        })
        self.assertEqual(res['status'], 'success')
        self.assertEqual(res['result']['core_purpose'], 'DeepSeek purpose')
        kw = analyze.call_args.kwargs
        self.assertTrue(kw['use_ai'])
        self.assertTrue(kw['deep'])
        self.assertEqual(kw['provider'], 'deepseek')
        self.assertEqual(kw['api_key'], 'sk-single-ds')

        analyze.return_value = RepoAnalysis(
            'team/tool', 'team', 'tool', 'https://github.com/team/tool',
            'Python', '500', '10', 'daily', 'Desc', 'AI', 'Fallback',
            engine_used='heuristic',
        )
        with self.assertRaises(RuntimeError):
            analyze_single_repo({'name': 'team/tool', 'ai_provider': 'deepseek', 'ai_api_key': 'sk-single-ds'})

    @patch('src.search_server.analyze_repository')
    def test_single_repo_respects_server_ai_defaults_and_disabled_modes(self, analyze):
        import os
        from src.search_server import analyze_single_repo

        analyze.return_value = RepoAnalysis(
            'team/tool', 'team', 'tool', 'https://github.com/team/tool',
            'Python', '500', '10', 'daily', 'Desc', 'AI', 'Purpose',
            engine_used='ai (gemini: server-model)',
        )
        with patch.dict(os.environ, {'GEMINI_API_KEY': 'server-key', 'DEEPSEEK_API_KEY': 'other-key'}, clear=True):
            analyze_single_repo({'name': 'team/tool', 'ai_provider': 'server'},
                                default_provider='gemini', default_model='server-model', default_use_ai=True)
            self.assertEqual(analyze.call_args.kwargs['provider'], 'gemini')
            self.assertEqual(analyze.call_args.kwargs['model'], 'server-model')
            self.assertEqual(analyze.call_args.kwargs['api_key'], 'server-key')
            analyze.reset_mock()
            for payload, enabled in [
                ({'name': 'team/tool'}, False),
                ({'name': 'team/tool', 'ai_provider': 'heuristic', 'ai_api_key': 'session-key'}, True),
            ]:
                with self.subTest(payload=payload), self.assertRaises(ValueError):
                    analyze_single_repo(payload, default_provider='gemini', default_use_ai=enabled)
                analyze.assert_not_called()

    @patch('src.search_server.analyze_repository')
    def test_single_repo_explicit_provider_does_not_inherit_other_provider_model(self, analyze):
        import os
        from src.search_server import analyze_single_repo

        analyze.return_value = RepoAnalysis(
            'team/tool', 'team', 'tool', 'https://github.com/team/tool',
            'Python', '500', '10', 'daily', 'Desc', 'AI', 'Purpose',
            engine_used='ai (openai: provider-model)',
        )
        with patch.dict(os.environ, {'OPENAI_MODEL': 'provider-model'}, clear=True):
            analyze_single_repo({'name': 'team/tool', 'ai_provider': 'openai', 'ai_api_key': 'session-key'},
                                default_provider='gemini', default_model='gemini-server-model')
            self.assertEqual(analyze.call_args.kwargs['provider'], 'openai')
            self.assertEqual(analyze.call_args.kwargs['model'], 'provider-model')
            self.assertEqual(analyze.call_args.kwargs['api_key'], 'session-key')

    @patch('src.search_server.analyze_repository')
    def test_single_repo_server_auto_resolves_session_key_for_selected_environment_provider(self, analyze):
        import os
        from src.search_server import analyze_single_repo

        analyze.return_value = RepoAnalysis(
            'team/tool', 'team', 'tool', 'https://github.com/team/tool',
            'Python', '500', '10', 'daily', 'Desc', 'AI', 'Purpose',
            engine_used='ai (openai: gpt-4o-mini)',
        )
        with patch.dict(os.environ, {'AI_PROVIDER': 'openai'}, clear=True):
            analyze_single_repo({'name': 'team/tool', 'ai_api_key': 'session-key'}, default_use_ai=True)
            self.assertEqual(analyze.call_args.kwargs['provider'], 'openai')
            self.assertEqual(analyze.call_args.kwargs['api_key'], 'session-key')

    def test_dashboard_has_per_card_deepseek_button(self):
        html = generate_html_dashboard([], search_endpoint='/api/search')
        self.assertIn('btn-deepseek', html)
        self.assertIn('/api/analyze-repo', html)
        self.assertIn('btnDeepSeek', html)
        self.assertIn('aiBaseUrl', html)
        self.assertIn('sessionStorage', html)
        self.assertIn('exportSingleRepoMarkdown', html)

    def test_ai_analysis_cache_roundtrip_and_restore(self):
        import tempfile
        from src.history_db import save_cached_ai_analysis, get_cached_ai_analysis
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = f"{tmpdir}/hist.db"
            sample = {
                'name': 'cached/repo',
                'core_purpose': 'Cached DeepSeek analysis',
                'engine_used': 'ai (deepseek: deepseek-chat | curated)',
            }
            save_cached_ai_analysis('cached/repo', sample, provider='deepseek', model='deepseek-chat', db_path=db_path)
            loaded = get_cached_ai_analysis('cached/repo', db_path=db_path)
            self.assertIsNotNone(loaded)
            self.assertEqual(loaded['core_purpose'], 'Cached DeepSeek analysis')
            self.assertIsNone(get_cached_ai_analysis('cached/repo', provider='gemini', db_path=db_path))

    @patch('src.search_server.analyze_repository')
    def test_analyze_single_repo_with_custom_provider_and_base_url(self, analyze):
        from src.search_server import analyze_single_repo
        analyze.return_value = RepoAnalysis(
            'team/tool', 'team', 'tool', 'https://github.com/team/tool',
            'Python', '500', '10', 'daily', 'Desc', 'AI', 'OpenRouter purpose',
            engine_used='ai (custom: qwen-72b | curated)',
        )
        res = analyze_single_repo({
            'name': 'team/tool',
            'ai_provider': 'custom',
            'ai_model': 'qwen-72b',
            'ai_base_url': 'https://openrouter.ai/api/v1',
            'ai_api_key': 'sk-or-test',
        })
        self.assertEqual(res['status'], 'success')
        kw = analyze.call_args.kwargs
        self.assertEqual(kw['provider'], 'custom')
        self.assertEqual(kw['base_url'], 'https://openrouter.ai/api/v1')
        self.assertEqual(kw['api_key'], 'sk-or-test')

    @patch('src.search_server.analyze_repository')
    @patch('src.search_server.get_trending_repos')
    def test_search_disables_batch_ai_when_batch_ai_false(self, trending, analyze):
        trending.return_value = [
            TrendingRepo('t/ds', 't', 'ds', 'https://github.com/t/ds', 'Tool', 'Python', '#fff', '100', '0', '10', 'daily')
        ]
        analyze.return_value = RepoAnalysis('t/ds', 't', 'ds', 'https://github.com/t/ds', 'Python', '100', '10', 'daily', 'Tool', 'AI', 'Tool')
        search_and_analyze({
            'query': '',
            'limit': 1,
            'batch_ai': False,
            'ai_provider': 'deepseek',
            'ai_api_key': 'sk-ds-session',
        }, use_ai=True)
        kw = analyze.call_args.kwargs
        self.assertFalse(kw['use_ai'])
        self.assertNotIn('deepseek_api_key', kw)

        html = generate_html_dashboard([], search_endpoint='/api/search')
        self.assertIn('id="batchAiSearch"', html)
        self.assertIn('batch_ai: useBatchAi', html)
        self.assertIn('id="historyModal"', html)
        self.assertIn('id="watchlistModal"', html)
        self.assertIn('openHistoryModal', html)
        self.assertIn('openWatchlistModal', html)
        self.assertIn('chatHistoryByRepo', html)

    def test_recent_history_summary_and_trajectory_snapshots(self):
        import tempfile
        from src.history_db import get_recent_history_summary, get_repo_trajectory, save_snapshot

        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = f"{tmpdir}/hist.db"
            save_snapshot({'name': 'org/alpha', 'stars_total': '1,000', 'stars_since': '50', 'category': 'AI'}, db_path=db_path)
            save_snapshot({'name': 'org/alpha', 'stars_total': '1,250', 'stars_since': '250', 'category': 'AI'}, db_path=db_path)
            traj = get_repo_trajectory('org/alpha', db_path=db_path)
            self.assertEqual(traj['times_seen'], 2)
            self.assertEqual(len(traj['snapshots']), 2)
            summary = get_recent_history_summary(limit=10, db_path=db_path)
            self.assertEqual(len(summary), 1)
            self.assertEqual(summary[0]['full_name'], 'org/alpha')
            self.assertEqual(summary[0]['star_delta'], 250)



if __name__ == '__main__':
    unittest.main()
