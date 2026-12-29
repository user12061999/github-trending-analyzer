"""Cross-check reported observations, persisted snapshots and reused AI findings."""
import json
import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timedelta
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from unittest.mock import patch

from src import fetcher, history_db as db
from src.analyzer import analyze_repository, RepoAnalysis
from src.formatter import format_repo_card, generate_markdown_report
from src.repo_chat import get_repo_context_from_db, heuristic_search_answer
from src.scraper import TrendingRepo, parse_trending_html
from src.search_server import analyze_single_repo, make_handler, search_and_analyze
from tests.storage import IsolatedStorageTestCase


def repo(total='100', since='10', period='daily'):
    return TrendingRepo('org/tool', 'org', 'tool', 'https://github.com/org/tool', 'Current tool',
                        'Rust', '#fff', total, '0', since, period, topics=['rust'])


class ObservationTests(IsolatedStorageTestCase):
    def test_first_sighting_and_signed_net_change(self):
        for n, (stars, delta) in enumerate([('100', 0), ('80', -20), ('110', 10)], 1):
            result = analyze_repository(repo(stars), fetch_readme=False)
            self.assertEqual((result.times_seen, result.is_new_entry), (n, n == 1))
            self.assertIsNotNone(result.first_seen_at)
            row = db.get_recent_history_summary()[0]
            self.assertEqual(row['star_delta'], delta)
            self.assertEqual(row['stars_total'], int(stars))
            self.assertEqual(row['first_seen_at'], result.first_seen_at)
            stored = get_repo_context_from_db(result.name)
            self.assertEqual((stored['times_seen'], stored['is_new_entry']), (n, n == 1))
        self.assertEqual((row['min_stars'], row['max_stars']), (80, 110))

    def test_concurrent_requests_announce_first_sighting_once(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: analyze_repository(repo(), fetch_readme=False), range(6)))
        self.assertEqual(sorted(r.times_seen for r in results), list(range(1, 7)))
        self.assertEqual(sum(r.is_new_entry for r in results), 1)
        self.assertEqual(db.get_repo_trajectory('org/tool')['times_seen'], 6)

    def test_historical_order_uses_time_then_id_and_counts_trending_dates(self):
        with closing(db.get_connection()) as conn, conn:
            for stamp, stars, period in [('2026-10-02', 85, 'search'), ('2026-10-01', 90, 'daily'),
                                         ('2026-10-01', 80, 'daily'), ('2026-10-02', 70, 'monthly'),
                                         ('2026-10-03', 0, 'hn_weekly')]:
                conn.execute('INSERT INTO repo_snapshots(full_name,captured_at,stars_total,stars_since,timeframe) '
                             'VALUES(?,?,?,?,?)', ('org/tool', stamp, stars, 123, period))
        row = db.get_recent_history_summary()[0]
        self.assertEqual((row['times_seen'], row['trending_days']), (5, 2))
        self.assertEqual((row['stars_total'], row['star_delta'], row['min_stars']), (70, -20, 70))
        self.assertIsNone(row['stars_since'])
        self.assertIn('Hacker News', row['velocity_badge'])
        snaps = db.get_repo_trajectory('org/tool')['snapshots']
        self.assertEqual([s['stars_total'] for s in snaps], [90, 80, 85, 70, None])
        self.assertEqual(snaps[-1]['hn_points'], 123)
        self.assertIsNone(snaps[-1]['stars_since'])

    def test_missing_github_measurements_do_not_invent_a_decline(self):
        self.assertFalse(db.get_repo_trajectory('org/tool')['is_new_entry'])
        no_counts = parse_trending_html(
            '<article class="Box-row"><h2 class="h3"><a href="/org/tool">org/tool</a></h2></article>'
        )[0]
        self.assertIsNone(no_counts.stars_total)
        self.assertIsNone(no_counts.stars_since)
        for item in [no_counts, repo('100'), repo('unavailable', None), repo('90'), no_counts]:
            result = analyze_repository(item, fetch_readme=False)
        row = db.get_recent_history_summary()[0]
        self.assertEqual((row['min_stars'], row['stars_total'], row['star_delta']), (90, 90, -10))
        self.assertEqual(row['times_seen'], 5)
        self.assertIsNone(get_repo_context_from_db('org/tool')['stars_total'])
        for text in (result.why_trending, generate_markdown_report([result]),
                     heuristic_search_answer(result.name, 'stars', result.to_dict())[0]):
            self.assertNotIn('None', text)
            self.assertNotIn('+0', text)

    def test_hn_only_and_zero_stars_are_distinct(self):
        r = repo(None, None, 'hn_daily')
        r.hn_points, r.hn_comments = 300, 15
        result = analyze_repository(r, fetch_readme=False)
        row = db.get_recent_history_summary()[0]
        self.assertIsNone(row['star_delta'])
        self.assertIsNone(row['stars_total'])
        self.assertEqual(row['trending_days'], 0)
        answer, _ = heuristic_search_answer(r.name, 'stars', result.to_dict())
        for text in [answer, format_repo_card(result, 1, 1), generate_markdown_report([result])]:
            self.assertIn('▲ 300', text)
            self.assertNotIn('+300', text)
            self.assertNotIn('None', text)
        db.save_snapshot(repo('5').to_dict())
        db.save_snapshot(repo('0').to_dict())
        row = db.get_recent_history_summary()[0]
        self.assertEqual((row['stars_total'], row['star_delta']), (0, -5))

    @patch('src.history_db.record_snapshot', side_effect=sqlite3.OperationalError('busy'))
    @patch('sys.stderr')
    def test_failed_writes_do_not_announce_new_repos(self, stderr, record):
        result = analyze_repository(repo(), fetch_readme=False)
        self.assertFalse(result.is_new_entry)
        self.assertEqual(result.times_seen, 0)
        self.assertTrue(stderr.write.called)


@patch.dict('os.environ', {'DEEPSEEK_BASE_URL': 'https://api.deepseek.com'})
class CachedObservationTests(IsolatedStorageTestCase):
    request = {'ai_provider': 'deepseek', 'ai_model': 'test', 'batch_ai': True, 'limit': 1}

    @patch('sys.stderr')
    @patch('src.analyzer.fetch_repo_readme', new=lambda *args, **kwargs: None)
    @patch('src.analyzer._load_metadata', new=lambda *args, **kwargs: None)
    @patch('src.search_server.get_trending_repos')
    @patch('src.analyzer.urllib.request.urlopen')
    def test_dashboard_http_reports_three_observations_for_one_model_call(self, send, trending, log):
        trending.side_effect = [[repo('100')], [repo('80', '14', 'weekly')], [repo('110')]]
        send.return_value.__enter__.return_value.read.return_value = json.dumps({
            'choices': [{'message': {'content': json.dumps({'core_purpose': 'AI result'})}}],
            'usage': {'total_tokens': 42},
        }).encode()
        options = dict(self.request, ai_confirmed=True, ai_api_key='test-only')
        with ThreadingHTTPServer(('127.0.0.1', 0), make_handler()) as server:
            def request(route, body=None):
                with closing(HTTPConnection(*server.server_address, timeout=5)) as conn:
                    if body is None:
                        conn.request('GET', route)
                    else:
                        conn.request('POST', route, json.dumps(body))
                    response = conn.getresponse()
                    data = json.loads(response.read())
                    self.assertEqual(response.status, 200, data)
                    return data

            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                first = request('/api/search', options)['results'][0]
                second = request('/api/search', dict(options, timeframe='weekly'))['results'][0]
                self.assertEqual(first['ai_usage']['total_tokens'], 42)
                self.assertTrue(second['ai_cached_at'])
                self.assertIsNone(second['ai_usage'])
                self.assertEqual(second['velocity_score'], 2)
                self.assertEqual(request('/api/history')['items'][0]['star_delta'], -20)
                third = request('/api/search', {'batch_ai': False})['results'][0]
                self.assertEqual(third['engine_used'], 'heuristic')
                self.assertNotIn('ai_cached_at', third)
                self.assertEqual(request('/api/history')['items'][0]['star_delta'], 10)
                history = request('/api/history?repo=org%2Ftool')
                self.assertEqual([s['stars_total'] for s in history['snapshots']], [100, 80, 110])
                self.assertEqual(request('/api/ai-activity')['total'], 1)
                send.assert_called_once()
                self.assertNotIn('test-only', str(log.mock_calls))
            finally:
                server.shutdown()
                worker.join()

    def seed_old_card(self):
        old = dict(repo().to_dict(), description='Earlier tool', core_purpose='Tool from AI',
                   engine_used='ai (deepseek: test)',
                   user_rating=-1, user_notes='stale', match_score=99, matched_keywords=['previous'],
                   is_new_entry=True, times_seen=1, velocity_score=300, velocity_badge='Breakout',
                   why_trending='+300 stars daily', language='JavaScript', topics=['old'],
                   growth={'daily': 300}, ai_usage={'total_tokens': 50}, hn_points=123,
                   latest_release={'tag_name': 'old'}, community_pulse={'open_issues_count': 42})
        db.save_snapshot(old)
        db.save_cached_ai_analysis('org/tool', old, 'deepseek', 'test')

    @patch('src.search_server.analyze_repository')
    @patch('src.search_server.get_trending_repos')
    def test_legacy_cached_card_recomputes_current_metrics_and_records_once(self, trending, analyze):
        self.seed_old_card()
        db.set_repo_feedback('org/tool', rating=1, status='tried', notes='works')
        fetcher.save_cached_release('org', 'tool', {'tag_name': 'current'})
        trending.return_value = [repo('125', '14', 'weekly')]
        with patch.dict('os.environ', {'GH_TRENDING_METADATA_CACHE_TTL': '600'}):
            data = search_and_analyze(dict(self.request, timeframe='weekly'), prefer_ai_cache=True,
                                      watchlist={'languages': ['Rust'], 'keywords': ['current']})['results'][0]
        analyze.assert_not_called()
        self.assertEqual(data['core_purpose'], 'Tool from AI')
        self.assertEqual((data['velocity_score'], data['stars_since'], data['timeframe']), (2, '14', 'weekly'))
        self.assertIn('14', data['velocity_badge'])
        self.assertNotIn('300', data['why_trending'])
        self.assertEqual((data['language'], data['topics']), ('Rust', ['rust']))
        self.assertEqual((data['match_score'], data['matched_keywords']), (40, ['current', 'Lang:Rust']))
        self.assertEqual((data['user_rating'], data['user_status'], data['user_notes']), (1, 'tried', 'works'))
        self.assertEqual((data['is_new_entry'], data['times_seen']), (False, 2))
        self.assertEqual(db.get_recent_history_summary()[0]['star_delta'], 25)
        self.assertEqual(data['latest_release']['tag_name'], 'current')
        self.assertIsNone(data['community_pulse'])
        self.assertIsNone(data['ai_usage'])
        self.assertNotIn('growth', data)
        self.assertNotIn('hn_points', data)
        self.assertTrue(data['ai_cached_at'])
        self.assertEqual(db.get_cached_ai_analysis('org/tool')['velocity_score'], 300)

    @patch('src.search_server.analyze_repository')
    @patch('src.search_server.get_star_growth', return_value={'daily': 2})
    @patch('src.search_server.search_github')
    @patch('src.search_server.get_hn_trending_repos')
    def test_changing_sources_never_reuses_previous_growth(self, hn, search, growth, analyze):
        self.seed_old_card()
        story = repo(None, None, 'hn_weekly')
        story.hn_points, story.hn_comments = 40, 2
        hn.return_value = [story]
        search.return_value = [repo('95', '0', 'search')], 1, False
        for options in [{'source': 'hn', 'timeframe': 'weekly'}, {'query': 'rust'}]:
            result = search_and_analyze(dict(self.request, **options), prefer_ai_cache=True)['results'][0]
            self.assertEqual((result['velocity_score'], result['match_score']), (0, 0))
            self.assertEqual((result['user_notes'], result['user_rating']), ('', 0))
            if 'source' in options:
                self.assertEqual(result['hn_points'], 40)
                self.assertNotIn('growth', result)
                self.assertIsNone(result['stars_total'])
            else:
                self.assertNotIn('hn_points', result)
                self.assertEqual(result['growth']['daily'], 2)
                self.assertEqual(result['velocity_badge'], '')
        self.assertEqual(db.get_recent_history_summary()[0]['star_delta'], -5)
        growth.assert_called_once_with('org', 'tool')
        analyze.assert_not_called()

    @patch('src.search_server.get_trending_repos')
    @patch('src.search_server.analyze_repository')
    def test_refresh_deep_disabled_or_mismatched_requests_skip_cached_ai(self, analyze, trending):
        self.seed_old_card()
        trending.return_value = [repo()]
        analyze.return_value = RepoAnalysis('org/tool', 'org', 'tool', 'url', 'Rust', '101', '1',
                                            'daily', 'desc', 'CLI', 'fresh')
        for options in [{'deep': True}, {'ai_model': 'other'}, {'batch_ai': False},
                        {'ai_provider': 'heuristic'}, {'ai_provider': 'gemini'},
                        {'ai_base_url': 'https://other.example'}, {}]:
            data = search_and_analyze(dict(self.request, **options), prefer_ai_cache=True,
                                      refresh_cache=not options)['results'][0]
            self.assertEqual(data['core_purpose'], 'fresh')
        self.assertEqual(analyze.call_count, 7)

    @patch('src.search_server.get_trending_repos')
    @patch('src.search_server.analyze_repository')
    def test_cache_hit_keeps_original_expiry_and_ignores_stale_metadata(self, analyze, trending):
        self.seed_old_card()
        trending.return_value = [repo()]
        fetcher.save_cached_release('org', 'tool', {'tag_name': 'old', 'fetched_at': '2000-01-01T00:00:00Z'})
        fetcher.save_cached_pulse('org', 'tool', {'fetched_at': 7})
        stamp = (datetime.now() - timedelta(hours=23)).strftime('%Y-%m-%d %H:%M:%S')
        with closing(db.get_connection()) as conn, conn:
            conn.execute('UPDATE ai_analysis_cache SET cached_at = ?', (stamp,))
        with patch.dict('os.environ', {'GH_TRENDING_METADATA_CACHE_TTL': '600'}):
            card = search_and_analyze(self.request, prefer_ai_cache=True)['results'][0]
        analyze.assert_not_called()
        self.assertEqual(card['ai_cached_at'], stamp)
        self.assertIsNone(card['latest_release'])
        self.assertIsNone(card['community_pulse'])
        self.assertEqual(db.get_cached_ai_analysis('org/tool')['ai_cached_at'], stamp)
        self.assertIsNone(db.get_cached_ai_analysis('org/tool', max_age_seconds=3600))

    @patch('src.search_server.get_trending_repos')
    @patch('src.search_server.analyze_repository')
    def test_expired_or_malformed_cache_is_ignored_before_recording(self, analyze, trending):
        self.seed_old_card()
        trending.return_value = [repo()]
        analyze.return_value = RepoAnalysis('org/tool', 'org', 'tool', 'url', 'Rust', '101', '1',
                                            'daily', 'desc', 'CLI', 'fresh')
        with closing(db.get_connection()) as conn, conn:
            conn.execute("UPDATE ai_analysis_cache SET cached_at = '2000-01-01 00:00:00'")
        self.assertEqual(search_and_analyze(self.request, prefer_ai_cache=True)['results'][0]['core_purpose'], 'fresh')
        for invalid in [{'core_purpose': ['bad']}, {'key_features': None}, {'data_sources': ['bad']}]:
            old = {'engine_used': 'ai', 'core_purpose': 'old', **invalid}
            db.save_cached_ai_analysis('org/tool', old, 'deepseek', 'test')
            data = search_and_analyze(self.request, prefer_ai_cache=True)['results'][0]
            self.assertEqual(data['core_purpose'], 'fresh')
        self.assertEqual(analyze.call_count, 4)
        self.assertEqual(db.get_repo_trajectory('org/tool')['times_seen'], 1)

    @patch('src.analyzer.fetch_repo_readme', return_value=None)
    @patch('src.analyzer._load_metadata')
    @patch('src.analyzer.analyze_repo_ai')
    @patch('src.search_server.get_trending_repos')
    def test_new_cache_excludes_request_state_and_separates_custom_endpoints(self, trending, ai, metadata, readme):
        def fake_ai(r, *_args, **_kwargs):
            return RepoAnalysis(r.name, r.owner, r.repo, r.url, r.language, r.stars_total, r.stars_since,
                                r.timeframe, r.description, 'CLI', 'Cached project', engine_used='ai (custom: test)')
        ai.side_effect = fake_ai
        trending.return_value = [repo()]
        payload = dict(self.request, ai_provider='custom', ai_api_key='test-only', ai_base_url='https://a.example')
        db.set_repo_feedback('org/tool', rating=1, notes='private')
        for url in ['https://a.example', 'https://a.example', 'https://b.example']:
            data = search_and_analyze(dict(payload, ai_base_url=url), prefer_ai_cache=True)['results'][0]
            self.assertEqual(data['core_purpose'], 'Cached project')
        self.assertEqual(ai.call_count, 2)
        with closing(db.get_connection()) as conn:
            raw = conn.execute('SELECT analysis_json FROM ai_analysis_cache').fetchone()[0]
        for key in ['stars_total', 'times_seen', 'ai_usage', 'match_score', 'user_notes', 'why_trending']:
            self.assertNotIn(key, json.loads(raw))
        self.assertNotIn('https://b.example', raw)
        self.assertNotIn('test-only', raw)
        self.assertEqual(db.get_repo_trajectory('org/tool')['times_seen'], 3)
        payload.update(name='org/tool', timeframe='hn_monthly', hn_points=50, hn_comments=12, deep=False)
        card = analyze_single_repo(payload)['result']
        self.assertEqual((card['timeframe'], card['hn_points']), ('hn_monthly', 50))
        self.assertIsNone(card['stars_total'])
        self.assertEqual(db.get_recent_history_summary()[0]['stars_total'], 100)
