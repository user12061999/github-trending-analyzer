"""Offline checks for historical outcome and environment-aware local recall."""
import json
import os
from unittest.mock import patch

from src import discovery_workspace as workspace
from tests.storage import IsolatedStorageTestCase
from tests.test_discovery_workspace import run


def tool(name, text='Python testing'):
    return dict(title='lab/' + name, url='https://github.com/lab/' + name, source='github', excerpt=text)


class TrialRecommendationTests(IsolatedStorageTestCase):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, {'DISCOVERY_EMBED_MODEL': ''}))
        self.project = run('project_save', name='Web tests', profile='Unity Android', goal='Python testing')['item']['id']
        self.note = run('save', project_id=self.project, title='Python and WebGL alternatives', body='Sources',
                        sources=[tool('one'), tool('two')])['id']

    def append(self, sid='S1', note=None, **updates):
        state = dict(version='v1', notes='Observed test result', verified=True, outcome='inconclusive', tested_at='2026-12-29',
                     environment=dict(runtime='', platform='', device=''), measurements=[])
        state.update(updates)
        with workspace.database() as db:
            return db.execute('''INSERT INTO research_trial_attempts(note_id,sid,recorded_at,data,origin)
                VALUES(?,?,?,?,?)''', (note or self.note, sid, '2026-12-29T10:00:00', json.dumps(state), 'user')).lastrowid

    def recall(self, **extra):
        return run('recommend', project_id=self.project, **{'query': 'Python testing', **extra})

    def first_source(self, **extra):
        return next(i for i in self.recall(**extra)['items'] if i['title'] == 'lab/one')

    def test_newer_same_environment_failure_replaces_success_and_preserves_measurement(self):
        environment = dict(runtime='Python 3.12', platform='Android', device='Pixel 6')
        self.append(outcome='success', environment=environment)
        metrics = [dict(name='Loading time', unit='ms', before=1500, after=900, direction='lower')]
        latest = self.append(outcome='failure', environment=environment, version='v2', measurements=metrics,
                             notes='Loading improved but browser crashed')
        item = self.first_source(environment=environment)
        self.assertEqual((item['attempt_id'], item['attempts'], item['outcome']), (latest, 2, 'failure'))
        self.assertEqual(item['measurements'], metrics)
        self.assertEqual((item['environment_match'], item['version']), ('exact', 'v2'))
        self.assertIn('thất bại', item['warning'])
        self.assertEqual(item['tested_at'], '2026-12-29')

    def test_explicit_environment_selects_relevant_history_and_profile_is_not_environment(self):
        android = self.append(outcome='failure', environment=dict(runtime='', platform='Android', device=''))
        ios = self.append(outcome='success', environment=dict(runtime='', platform='iOS', device=''))
        chosen = self.first_source(environment={'platform': '  ANDROID  '})
        self.assertEqual((chosen['attempt_id'], chosen['environment_match']), (android, 'exact'))
        self.assertIn('mới hơn', chosen['warning'])
        unspecified = self.first_source()
        self.assertEqual((unspecified['attempt_id'], unspecified['environment_match']), (ios, 'unknown'))
        self.assertEqual(unspecified['environment']['platform'], 'iOS')

    def test_historical_notes_are_searchable_and_show_newer_record_warning(self):
        old = self.append(notes='Vulkan causes a crash', outcome='failure')
        self.append(notes='Rechecked with another renderer', outcome='inconclusive')
        result = self.recall(query='Vulkan')['items']
        self.assertEqual(len(result), 1)
        self.assertEqual((result[0]['attempt_id'], result[0]['outcome']), (old, 'failure'))
        self.assertIn('mới hơn', result[0]['warning'])

    def test_more_relevant_old_success_explicitly_warns_of_newer_failure_in_same_environment(self):
        environment = dict(runtime='Python 3.12', platform='Android', device='Pixel')
        old = self.append(notes='Python testing Vulkan', outcome='success', environment=environment)
        self.append(notes='Browser crashed', outcome='failure', version='v2', environment=environment)
        item = self.first_source(query='Python testing Vulkan', environment=environment)
        self.assertEqual((item['attempt_id'], item['outcome']), (old, 'success'))
        self.assertIn('1 lần ghi nhận thất bại mới hơn', item['warning'])
        self.assertIn('v2', item['warning'])
        self.assertIn('Android', item['warning'])

    def test_failure_in_conflicting_environment_is_not_attributed_to_selected_attempt(self):
        old = self.append(notes='Python testing Vulkan', outcome='success',
                          environment=dict(runtime='', platform='Android', device=''))
        self.append(notes='Browser crashed', outcome='failure', version='v2',
                    environment=dict(runtime='', platform='iOS', device=''))
        for selected in ({'platform': 'Android'}, {}):
            with self.subTest(environment=selected):
                item = self.first_source(query='Python testing Vulkan', environment=selected)
                self.assertEqual(item['attempt_id'], old)
                self.assertIn('mới hơn', item['warning'])
                self.assertNotIn('thất bại mới hơn', item['warning'])

    def test_general_and_other_source_notes_do_not_become_a_tool_outcome(self):
        self.append(sid='general', notes='WebGL renderer failed', outcome='failure')
        one = self.append(sid='S1', notes='Android browser crash', outcome='failure')
        self.append(sid='S2', notes='iOS rendering worked', outcome='success')
        general, = self.recall(query='WebGL')['items']
        self.assertEqual(general['sid'], 'general')
        specific, = self.recall(query='Android')['items']
        self.assertEqual((specific['sid'], specific['attempt_id']), ('S1', one))
        ios, = self.recall(query='iOS')['items']
        self.assertEqual((ios['sid'], ios['outcome']), ('S2', 'success'))
        self.assertEqual(self.recall(query='Rust', environment={'platform': 'Android'})['total'], 0)

    def test_environment_matching_explains_unknown_partial_and_conflict(self):
        self.append(outcome='success', environment=dict(runtime='Python 3.12', platform='Android', device=''))
        examples = [({'platform': 'Android'}, 'exact'),
                    ({'platform': 'ANDROID', 'device': 'Pixel'}, 'partial'),
                    ({'device': 'Pixel'}, 'unknown'),
                    ({'platform': 'iOS'}, 'conflict')]
        for selected, expected in examples:
            with self.subTest(expected=expected):
                item = self.first_source(environment=selected)
                self.assertEqual(item['environment_match'], expected)
                if expected != 'exact':
                    self.assertTrue(item['warning'])
        self.assertEqual(self.first_source(environment={'runtime': ' python   3.12 '})['environment_match'], 'exact')

    def test_structured_trial_evidence_is_searchable_without_duplicate_notes(self):
        metrics = [dict(name='Dung lượng texture', unit='MB', before=7.2, after=4.8, direction='lower')]
        attempt = self.append(notes='', version='release-canary', outcome='success',
                              environment=dict(runtime='Vulkan', platform='Android', device='Pixel'),
                              measurements=metrics)
        for query in ('Vulkan', 'Android', 'Pixel', 'canary', 'texture', 'dung lượng'):
            with self.subTest(query=query):
                item, = self.recall(query=query)['items']
                self.assertEqual((item['sid'], item['attempt_id']), ('S1', attempt))
                self.assertEqual(item['measurements'], metrics)
                self.assertEqual(item['environment_match'], 'unknown')

    def test_general_structured_evidence_remains_separate_from_source_trials(self):
        metrics = [dict(name='Memory', unit='MB', before=20, after=12, direction='lower')]
        attempt = self.append(sid='general', notes='', outcome='partial', measurements=metrics,
                              environment=dict(runtime='Vulkan', platform='', device='Pixel'))
        for query in ('memory', 'Vulkan', 'Pixel'):
            with self.subTest(query=query):
                item, = self.recall(query=query)['items']
                self.assertEqual((item['sid'], item['attempt_id']), ('general', attempt))
                self.assertEqual(item['outcome'], 'partial')
        source_items = self.recall()['items']
        self.assertTrue(all(item['sid'] != 'general' for item in source_items))
        self.assertTrue(all(item['attempt_id'] == 0 for item in source_items))

    def test_success_priority_follows_question_relevance_and_environment_evidence(self):
        self.append(sid='S1', outcome='failure', environment=dict(runtime='', platform='Android', device=''))
        self.append(sid='S2', outcome='success', environment=dict(runtime='', platform='iOS', device=''))
        environment = {'platform': 'Android'}
        self.assertEqual(self.recall(environment=environment)['items'][0]['title'], 'lab/one')
        self.append(sid='S2', outcome='success', environment=dict(runtime='', platform='Android', device=''))
        self.assertEqual(self.recall(environment=environment)['items'][0]['title'], 'lab/two')
        self.append(sid='S1', outcome='failure', notes='Python testing Playwright',
                    environment=dict(runtime='', platform='Android', device=''))
        item = self.recall(query='Python testing Playwright', environment=environment)['items'][0]
        self.assertEqual((item['title'], item['outcome']), ('lab/one', 'failure'))
        self.assertIn('thất bại', item['warning'])

    def test_deduplication_across_reports_uses_latest_real_observation(self):
        self.append(outcome='success')
        second = run('save', project_id=self.project, title='Another comparison', body='Sources',
                     sources=[tool('ONE')])['id']
        latest = self.append(note=second, outcome='failure', version='v2')
        result = self.recall()['items']
        matching = [i for i in result if i['title'].lower() == 'lab/one']
        self.assertEqual(len(matching), 1)
        self.assertEqual((matching[0]['note_id'], matching[0]['attempt_id'], matching[0]['outcome']),
                         (second, latest, 'failure'))
        self.assertEqual(self.recall()['total'], 2)

    def test_recommendations_follow_report_move_and_do_not_leak_project_history(self):
        attempt = self.append(outcome='failure')
        other = run('project_save', name='Other project')['item']['id']
        self.assertEqual(run('recommend', project_id=other, query='Python testing')['total'], 0)
        run('move', id=self.note, project_id=self.project, target_project_id=other)
        self.assertEqual(self.recall()['total'], 0)
        chosen = run('recommend', project_id=other, query='Python testing')['items']
        self.assertEqual(next(i for i in chosen if i['sid']=='S1')['attempt_id'], attempt)

    def test_legacy_notes_never_infer_success_and_untried_sources_remain_available(self):
        run('save', id=self.note, project_id=self.project, title='Old-style edit', body='Sources',
            trials={'S1': dict(notes='Everything passed successfully', version='v0', verified=True)})
        item = self.first_source(environment={'platform': 'Android'})
        self.assertEqual(item['outcome'], 'inconclusive')
        self.assertNotEqual(item['environment_match'], 'exact')
        blank = next(i for i in self.recall()['items'] if i['sid']=='S2')
        self.assertEqual((blank['outcome'], blank['attempt_id'], blank['attempts']), ('untried', 0, 0))
        self.assertFalse(blank['verified'])

    def test_environment_input_validation_and_recall_never_call_services(self):
        for environment in (None, [], 'Android', {'platform': 3}, {'runtime': True}, {'device': 'x'*121}, {'extra': 'x'}):
            with self.subTest(environment=environment), self.assertRaises(ValueError):
                self.recall(environment=environment)
        with patch('src.discovery_workspace.vector') as embedding, patch('src.discovery.ask') as ai, \
                patch('src.discovery_sources.read') as read:
            self.recall(environment={'platform': 'Android'}, ai_provider='openai', ai_confirmed=True)
            embedding.assert_not_called()
            ai.assert_not_called()
            read.assert_not_called()
