import json
import unittest
from unittest.mock import patch

from src.ai_activity import Activity, outbound
from src.analyzer import call_ai_completion
from src.search_server import search_and_analyze
from src.scraper import TrendingRepo


class ActivityTests(unittest.TestCase):
    @patch('sys.stderr')
    @patch('src.analyzer.urllib.request.urlopen')
    def test_request_privacy_errors_and_scope(self, send, log):
        activity = Activity()
        args = ('custom', 'private-key', 'private-model', 'private-system', 'private-question')
        base = 'https://example.org/private-path'
        send.return_value.__enter__.return_value.read.return_value = b'{"choices":[{"message":{"content":"private-response"}}]}'
        with activity.track('Q&A'):
            call_ai_completion(*args, base_url=base)
            send.side_effect = OSError('private-error')
            with self.assertRaises(OSError):
                call_ai_completion(*args, base_url=base)
        with outbound('custom', base):
            pass
        data = activity.snapshot()
        self.assertEqual(data['total'], 2)
        self.assertEqual([e['status'] for e in data['events']], ['error', 'received'])
        self.assertEqual(data['events'][0]['host'], 'example.org')
        self.assertNotIn('private-', json.dumps(data) + str(log.mock_calls))

    @patch('sys.stderr')
    def test_bounded_activity(self, log):
        activity = Activity()
        with activity.track('Discovery'):
            for i in range(101):
                with outbound('custom', f'https://host{i}.example'):
                    pass
        data = activity.snapshot()
        self.assertEqual(data['total'], 101)
        self.assertEqual(len(data['events']), 100)
        self.assertEqual(data['events'][-1]['host'], 'host1.example')

    @patch('sys.stderr')
    @patch('src.search_server.get_trending_repos')
    @patch('src.search_server.analyze_repository')
    def test_batch_workers_share_activity(self, analyze, trending, log):
        activity = Activity()
        trending.return_value = [TrendingRepo(f'a/{i}', 'a', str(i), f'https://github.com/a/{i}',
            'Tool', 'Python', '#fff', '1', '0', '1', 'daily') for i in range(4)]
        def record(*args, **kwargs):
            with outbound('openai', 'https://api.openai.com/v1'):
                return analyze.return_value
        analyze.side_effect = record
        analyze.return_value.to_dict.return_value = {}
        with activity.track('Trending'):
            search_and_analyze({'query': '', 'limit': 4})
        self.assertEqual(activity.snapshot()['total'], 4)
