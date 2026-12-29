from unittest.mock import patch

from src.analyzer import analyze_repo_ai, restore_cached_analysis
from src.grounding import evaluate_grounding, count_citations
from src.repo_chat import ask_repo, heuristic_search_answer
from src.scraper import TrendingRepo
from tests.storage import IsolatedStorageTestCase


class SourceChecks(IsolatedStorageTestCase):
    def test_nonexistent_references_are_not_evidence(self):
        data = dict(how_it_works=['Read [S5]'], limitations=['Chưa kiểm thử [S6]'],
                    practical_examples=['Đo lường'], research_gaps=['Missing'], data_sources=[{'id':'S1'}])
        score, notes = evaluate_grounding(data)
        self.assertLess(score, 90)
        self.assertIn('S5', str(notes))
        self.assertIn('S6', str(notes))
        self.assertEqual(count_citations(['[S1] [S5]', '[S1]', '[S10]', '[S1oops]', '[README]'], ['S1']), 1)
        self.assertEqual(count_citations(['[S1]']), 0)

    @patch('src.analyzer.call_ai_completion_with_usage', return_value=('{"core_purpose":"Claim [S9]"}', {}))
    def test_ignore_outputs_and_cached_claims_with_unknown_source(self, call):
        repo = TrendingRepo('team/one', 'team', 'one', 'https://github.com/team/one', 'CLI', 'Python',
                            '', '10', '1', '1', 'daily')
        self.assertIsNone(analyze_repo_ai(repo, 'Readme', provider='deepseek', deepseek_api_key='test'))
        call.assert_called_once()
        cached = dict(core_purpose='Claim [S9]', engine_used='ai', ai_cached_at='2026-12-22',
                      data_sources=[dict(id='S1')], grounding_score=100)
        self.assertIsNone(restore_cached_analysis(repo, cached, None))

    def test_no_free_or_commercial_use_claim_from_an_alternative(self):
        for question in ('Dùng miễn phí không?', 'Co ton chi phi khong?', 'Can I use it commercially for free?',
                         'Giấy phép cho dùng thương mại không?', 'Pricing?'):
            answer, sources = heuristic_search_answer('team/one', question, {'commercial_alternative':'Paid tool'})
            self.assertIn('Chưa đủ thông tin', answer)
            self.assertNotIn('Paid tool', answer)
            self.assertFalse(sources)
        answer, sources = heuristic_search_answer('team/one', 'License and price?',
            {'community_pulse': {'license_spdx':'MIT'}}, 'Hosted service is paid.')
        self.assertIn('MIT', answer)
        self.assertIn('Hosted service is paid.', answer)
        self.assertEqual([r['id'] for r in sources], ['[A1]', '[S1]'])

    @patch('src.repo_chat.fetch_repo_readme', return_value='Only supports JSON')
    @patch('src.repo_chat.ask_repo_ai')
    def test_chat_exposes_real_engine_and_rejects_unknown_ids(self, ask, readme):
        def chat():
            return ask_repo('team/one', 'Tính năng?', use_ai=True, cached_analysis={'key_features':['JSON [S3]']},
                            provider='deepseek', deepseek_api_key='test')
        for wrong in ('Claim [S1] [S9]', 'Claim without source'):
            ask.return_value = (wrong, [])
            result = chat()
            self.assertEqual(result['engine_used'], 'heuristic')
            self.assertTrue(result['warning'])
            self.assertNotIn('Claim', result['answer'])
            self.assertNotIn('[S3]', result['answer'])
        ask.return_value = ('JSON [S1]', [])
        result = chat()
        self.assertTrue(result['engine_used'].startswith('ai'))
        self.assertEqual(result['sources'][0]['excerpt'], 'Only supports JSON')
        self.assertIn('[S1] README', ask.call_args.kwargs['context_text'])
        self.assertNotIn('[S3]', ask.call_args.kwargs['context_text'])
