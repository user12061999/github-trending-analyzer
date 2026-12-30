"""V2.1 trial history, migration, measurements and project boundaries."""
import json
import math
import os
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from unittest.mock import patch

from src import discovery_trials as trials, discovery_workspace as workspace, history_db
from src.discovery_sources import entry
from tests.storage import IsolatedStorageTestCase
from tests.test_discovery_workspace import dashboard, run


def metric(**updates):
    return {**dict(name='Build size', unit='MB', before=7.2, after=4.8, direction='lower'), **updates}


class TrialTests(IsolatedStorageTestCase):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, {'DISCOVERY_EMBED_MODEL': ''}))
        self.sources = [entry('github', 'lab/one', 'https://github.com/lab/one', 'Texture compression'),
                        entry('github', 'lab/two', 'https://github.com/lab/two', 'Texture profiling')]
        self.record = dict(version='v1.0', notes='Measured in the same Unity scene', verified=True,
                           outcome='success', tested_at='2026-12-29', measurements=[metric()],
                           environment=dict(runtime='Unity 2022.3 / Luna 6', platform='WebGL', device='Pixel 6 / Android 14'))

    def create(self, project=0, **updates):
        payload = dict(title='Texture tools', body='Compare [S1] and [S2]', sources=self.sources)
        payload.update(updates)
        return run('save', project_id=project, **payload)['id']

    def save(self, ident, project=0, **updates):
        payload = dict(id=ident, title='Texture tools', body='Compare [S1] and [S2]')
        payload.update(updates)
        return run('save', project_id=project, **payload)

    def history(self, ident, sid='S1', project=0, **updates):
        return run('trial_list', id=ident, sid=sid, project_id=project, **updates)

    def test_save_returns_canonical_item_with_current_attempt_ids_and_no_provider_internals(self):
        with patch.dict(os.environ, {'DISCOVERY_EMBED_MODEL': 'private-model'}), \
                patch.object(workspace, 'vector', return_value=[1.0]):
            saved = run('save', title='Canonical report', body='Compare [S1] and [S2]', sources=self.sources,
                        **self.record, trials={'S1': self.record}, ai_api_key='private-key')
        ident = saved['id']
        self.assertTrue(saved['embedded'])
        self.assertEqual(saved['item'], run('get', id=ident)['item'])
        initial = saved['item']
        for item in (initial, *initial['sources']):
            for key in ('embedding', 'model', 'ai_api_key'):
                self.assertNotIn(key, item)
        self.assertGreater(initial['attempt_id'], 0)
        self.assertGreater(initial['sources'][0]['attempt_id'], 0)
        self.assertEqual(initial['sources'][1]['attempt_id'], 0)
        updated = self.save(ident, notes='General update', base_attempt_id=initial['attempt_id'],
                            trials={'S1': {'notes': 'Source update',
                                           'base_attempt_id': initial['sources'][0]['attempt_id']}})['item']
        self.assertEqual(updated, run('get', id=ident)['item'])
        self.assertGreater(updated['attempt_id'], initial['attempt_id'])
        self.assertGreater(updated['sources'][0]['attempt_id'], initial['sources'][0]['attempt_id'])
        self.assertEqual((updated['attempts'], updated['sources'][0]['attempts']), (2, 2))
        self.assertEqual(updated['sources'][1]['attempts'], 0)

    def test_legacy_migration_preserves_uncertainty_and_does_not_duplicate(self):
        snapshot = dict(id='S1', title='lab/one', url='https://github.com/lab/one', excerpt='Texture',
                        readme='', readme_status='', source='github', group='Tools', next_step='', compatibility='')
        with closing(sqlite3.connect(self.db_path)) as db, db:
            db.execute('''CREATE TABLE research_notes(id INTEGER PRIMARY KEY,title TEXT,body TEXT,url TEXT,
                          version TEXT,notes TEXT,verified INTEGER,updated TEXT,embedding TEXT,model TEXT,
                          project_id INTEGER NOT NULL DEFAULT 0)''')
            db.execute('INSERT INTO research_notes VALUES(7,?,?,?,?,?,?,?,?,?,0)',
                       ('Legacy report', 'Body [S1]', '', 'v0.8', 'Failed on Android', 1, '2026-12-01', '[]', ''))
            db.execute('''CREATE TABLE research_sources(note_id INTEGER NOT NULL,sid TEXT NOT NULL,
                          source_key TEXT NOT NULL,snapshot TEXT NOT NULL,version TEXT NOT NULL,
                          notes TEXT NOT NULL,verified INTEGER NOT NULL,
                          PRIMARY KEY(note_id,sid),UNIQUE(note_id,source_key))''')
            db.execute('INSERT INTO research_sources VALUES(7,?,?,?,?,?,?)',
                       ('S1', 'github:lab/one', json.dumps(snapshot), 'v0.9', 'Worked once', 1))
        with ThreadPoolExecutor(4) as pool:
            counts = list(pool.map(lambda _: self.history(7)['total'], range(8)))
        self.assertEqual(counts, [1] * 8)
        for _ in range(2):
            history_db._INITIALIZED_DB_PATHS.clear()
            note = run('get', id=7)['item']
            for item in (note, note['sources'][0]):
                self.assertEqual(item['outcome'], 'inconclusive')
                self.assertEqual(item['tested_at'], '')
                self.assertEqual(item['measurements'], [])
                self.assertEqual(item['origin'], 'legacy')
                self.assertTrue(item['verified'])
            self.assertEqual((note['version'], note['notes']), ('v0.8', 'Failed on Android'))
            self.assertEqual((note['sources'][0]['version'], note['sources'][0]['notes']), ('v0.9', 'Worked once'))
            self.assertEqual(self.history(7, 'general')['total'], 1)
            self.assertEqual(self.history(7)['total'], 1)

    def test_new_attempts_are_immutable_and_report_edits_do_not_create_duplicates(self):
        ident = self.create(trials={'S1': self.record})
        original = self.history(ident)['items'][0]
        failure = {**self.record, 'version': 'v2', 'outcome': 'failure', 'notes': 'Crashes on iOS',
                   'environment': {**self.record['environment'], 'device': 'iPhone 13 / iOS 18'},
                   'tested_at': '2026-12-30', 'measurements': [metric(after=8.1)]}
        self.save(ident, trials={'S1': failure})
        self.save(ident, title='Renamed report')
        self.save(ident, title='Renamed report', body='Body changed without another trial')
        history_db._INITIALIZED_DB_PATHS.clear()
        first, second = self.history(ident)['items']
        self.assertEqual(second, original)
        self.assertEqual(first['outcome'], 'failure')
        self.assertEqual(first['environment']['device'], 'iPhone 13 / iOS 18')
        self.assertEqual(first['measurements'][0]['after'], 8.1)
        note = run('get', id=ident)['item']
        self.assertEqual(note['sources'][0]['attempt_id'], first['attempt_id'])
        self.assertEqual(note['sources'][0]['attempts'], 2)
        self.assertEqual(note['sources'][1]['attempts'], 0)
        self.assertEqual(note['attempts'], 0)
        self.assertEqual(run('list', query='Measured')['items'][0]['id'], ident)

    def test_explicit_repeat_keeps_identical_results_and_blank_repeat_is_rejected(self):
        ident = self.create(trials={'S1': self.record})
        current = run('get', id=ident)['item']['sources'][0]
        self.save(ident, trials={'S1': {**self.record, 'new_attempt': True,
                                      'base_attempt_id': current['attempt_id']}})
        newest, previous = self.history(ident)['items']
        self.assertGreater(newest['attempt_id'], previous['attempt_id'])
        self.assertEqual({k: newest[k] for k in trials.FIELDS}, {k: previous[k] for k in trials.FIELDS})
        with self.assertRaises(ValueError):
            self.save(ident, trials={'S2': {'new_attempt': True}})
        self.assertEqual(self.history(ident, 'S2')['total'], 0)
        self.assertEqual(self.history(ident)['total'], 2)

    def test_untried_preparation_survives_report_only_and_unchanged_legacy_edits(self):
        prepared = dict(version='Planned v2', notes='Waiting for a test device', outcome='untried')
        ident = self.create(**prepared, trials={'S1': prepared})
        original = run('get', id=ident)['item']
        self.save(ident, title='Renamed preparation')
        self.save(ident, version=prepared['version'], notes=prepared['notes'],
                  trials={'S1': {key: value for key, value in prepared.items() if key != 'outcome'}})
        saved = run('get', id=ident)['item']
        for before, after, sid in ((original, saved, 'general'),
                                   (original['sources'][0], saved['sources'][0], 'S1')):
            self.assertEqual(after['outcome'], 'untried')
            self.assertEqual({key: after[key] for key in trials.FIELDS},
                             {key: before[key] for key in trials.FIELDS})
            self.assertEqual(self.history(ident, sid)['total'], 1)
        self.save(ident, notes='Ran once without a conclusion',
                  trials={'S1': {'notes': 'Ran once without a conclusion'}})
        changed = run('get', id=ident)['item']
        for trial in (changed, changed['sources'][0]):
            self.assertEqual(trial['outcome'], 'inconclusive')
            self.assertEqual(trial['attempts'], 2)

    def test_text_search_without_fts_keeps_historical_trials_and_general_environment(self):
        database = workspace.database

        @contextmanager
        def without_fts():
            with database() as db:
                db.execute('DROP TABLE IF EXISTS research_index')
                yield db

        with patch.object(workspace, 'database', without_fts):
            ident = self.create(environment=dict(device='GeneralMobile'),
                                trials={'S1': {**self.record, 'notes': 'HistoricObservation'}})
            self.save(ident, trials={'S1': {'notes': 'Current observation'}})
            for query in ('HistoricObservation', 'GeneralMobile'):
                result = run('list', query=query)
                self.assertEqual(result['items'][0]['id'], ident)
                self.assertEqual(result['total'], 1)
                self.assertIn('Văn bản', result['engine'])

    def test_invalid_trial_save_is_atomic_including_fts_and_other_sources(self):
        ident = self.create(trials={'S1': self.record})
        original = run('get', id=ident)['item']
        history = self.history(ident)
        invalid = [dict(outcome=True), dict(outcome='passed'), dict(tested_at='2026-02-29'),
                   dict(tested_at='20261229'), dict(environment=[]), dict(environment={'runtime': 'x' * 121}),
                   dict(measurements='7.2'), dict(measurements=[None]), dict(measurements=[{}]),
                   dict(measurements=[{**metric(), 'unit': ''}]),
                   dict(measurements=[{**metric(), 'name': 'x' * 65}]),
                   dict(measurements=[{**metric(), 'direction': 'fast'}]),
                   dict(measurements=[metric()] * 9), dict(new_attempt='true'), dict(base_attempt_id=True)]
        for value in [True, '7.2', None, -1, float('nan'), float('inf'), -float('inf'), 10**16, 10**400]:
            invalid.append(dict(measurements=[{**metric(), 'before': value}]))
        for update in invalid:
            with self.subTest(update=update), self.assertRaises(ValueError):
                self.save(ident, title='Should not be stored', outcome='success', notes='Invalid general save',
                          trials={'S1': {**self.record, **update}, 'S2': {'notes': 'Also not stored'}})
            self.assertEqual(run('get', id=ident)['item'], original)
            self.assertEqual(self.history(ident), history)
            self.assertEqual(run('list', query='Should not be stored')['total'], 0)
            self.assertEqual(run('list', query='Measured')['items'][0]['id'], ident)

    def test_results_do_not_leak_between_general_and_sources(self):
        ident = self.create(outcome='inconclusive', notes='General unknown', trials={
            'S1': self.record, 'S2': {**self.record, 'outcome': 'failure', 'notes': 'Second crashes'}})
        before = run('get', id=ident)['item']
        self.save(ident, trials={'S2': {'outcome': 'partial', 'notes': 'Second only partly works'}})
        after = run('get', id=ident)['item']
        self.assertEqual({k: after[k] for k in trials.FIELDS}, {k: before[k] for k in trials.FIELDS})
        self.assertEqual(after['sources'][0], before['sources'][0])
        self.assertEqual(after['sources'][1]['outcome'], 'partial')
        self.assertEqual([self.history(ident, sid)['total'] for sid in ('general', 'S1', 'S2')], [1, 1, 2])
        with self.assertRaises(ValueError):
            self.save(ident, trials={'S3': self.record})

    def test_history_moves_with_report_and_project_access_is_enforced(self):
        first, second = [run('project_save', name=name)['item']['id'] for name in ('A', 'B')]
        ident = self.create(first, trials={'S1': self.record})
        original = self.history(ident, project=first)
        with self.assertRaises(ValueError):
            self.history(ident, project=second)
        with self.assertRaises(ValueError):
            self.history(ident)
        run('move', project_id=first, id=ident, target_project_id=second)
        self.assertEqual(self.history(ident, project=second), original)
        with self.assertRaises(ValueError):
            self.history(ident, project=first)
        run('delete', project_id=second, id=ident)
        with workspace.database() as db:
            self.assertEqual(db.execute('SELECT count(*) FROM research_trial_attempts WHERE note_id=?', (ident,)).fetchone()[0], 0)
        with self.assertRaises(ValueError):
            self.history(ident, project=second)

    def test_stale_tabs_cannot_overwrite_newer_attempt_and_failed_save_rolls_back(self):
        ident = self.create(trials={'S1': self.record})
        original = self.history(ident)['items'][0]
        base = original['attempt_id']
        def update(name):
            try:
                self.save(ident, title=name, trials={'S1': {**self.record, 'notes': name, 'base_attempt_id': base}})
                return name, True
            except ValueError:
                return name, False
        with ThreadPoolExecutor(2) as pool:
            outcomes = list(pool.map(update, ['Tab A', 'Tab B']))
        self.assertEqual(sum(ok for _, ok in outcomes), 1)
        winner = next(name for name, ok in outcomes if ok)
        history = self.history(ident)['items']
        self.assertEqual(history[1], original)
        self.assertEqual(history[0]['notes'], winner)
        self.assertEqual(run('get', id=ident)['item']['title'], winner)
        with self.assertRaises(ValueError):
            self.save(ident, title='Discarded', trials={'S1': {**self.record, 'base_attempt_id': base}})
        self.assertEqual(self.history(ident)['total'], 2)
        self.assertEqual(run('list', query='Discarded')['total'], 0)

    def test_history_pagination_is_stable_if_a_new_attempt_arrives(self):
        ident = self.create()
        for number in range(23):
            self.save(ident, trials={'S1': {**self.record, 'notes': 'Attempt ' + str(number)}})
        first = self.history(ident)
        self.assertEqual((len(first['items']), first['total']), (20, 23))
        self.save(ident, trials={'S1': {**self.record, 'notes': 'After first page'}})
        second = self.history(ident, before=first['next_before'])
        self.assertEqual((len(second['items']), second['total'], second['next_before']), (3, 24, None))
        ids = [item['attempt_id'] for item in first['items'] + second['items']]
        self.assertEqual(len(set(ids)), 23)
        self.assertEqual(ids, sorted(ids, reverse=True))
        self.assertEqual(self.history(ident)['items'][0]['notes'], 'After first page')
        for params in [dict(id=True, sid='S1'), dict(id=ident, sid=None), dict(id=ident, sid='S9'),
                       dict(id=ident, sid='S1', before=True), dict(id=ident, sid='S1', before=0),
                       dict(id=ident, sid='S1', before=2**63)]:
            with self.subTest(params=params), self.assertRaises(ValueError):
                run('trial_list', **params)

    def test_measurement_arithmetic_zero_unchanged_and_worsening(self):
        values = trials.measurements([metric(), {**metric(), 'before': 0, 'after': 4.8},
                                     {**metric(), 'before': 4.8, 'after': 4.8},
                                     {**metric(), 'before': 4.8, 'after': 7.2}])
        improved, zero, unchanged, worse = [trials.measurement_summary(row) for row in values]
        self.assertAlmostEqual(improved['delta'], -2.4)
        self.assertAlmostEqual(improved['percent'], -100 / 3)
        self.assertIsNone(zero['percent'])
        self.assertEqual(unchanged['percent'], 0)
        self.assertAlmostEqual(worse['percent'], 50)
        self.assertEqual(worse['unit'], 'MB')
        self.assertNotIn('outcome', improved)

    def test_tiny_nonzero_measurement_baseline_never_emits_infinite_percentage(self):
        row, = trials.measurements([metric(before=5e-324, after=1.0)])
        summary = trials.measurement_summary(row)
        self.assertTrue(summary['percent'] is None or math.isfinite(summary['percent']))
        json.dumps(summary, allow_nan=False)

    def test_http_restart_keeps_measurements_and_history_local(self):
        with patch('src.discovery.call_ai_completion') as ai, patch('src.discovery_sources.read') as fetch:
            with dashboard() as api:
                ident = api(dict(action='save', title='A report', body='[S1]', sources=self.sources,
                                 trials={'S1': self.record}))['id']
            history_db._INITIALIZED_DB_PATHS.clear()
            with dashboard() as api:
                record = api(dict(action='trial_list', id=ident, sid='S1'))['items'][0]
                self.assertEqual(record['measurements'], self.record['measurements'])
                self.assertEqual(record['environment'], self.record['environment'])
                self.assertEqual(record['origin'], 'user')
                self.assertEqual(api(dict(action='get', id=ident))['item']['sources'][0]['attempt_id'], record['attempt_id'])
            ai.assert_not_called()
            fetch.assert_not_called()
