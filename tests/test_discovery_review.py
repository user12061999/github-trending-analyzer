"""The review queue compares saved evidence without changing trial history."""
from contextlib import closing
import hashlib
import json
import os
from unittest.mock import patch

from src import discovery_review as review, discovery_tracking as tracking
from src import discovery_workspace as workspace, history_db
from src.discovery_sources import entry
from tests.storage import IsolatedStorageTestCase


class ReviewFixture:
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, {'DISCOVERY_EMBED_MODEL': ''}))
        self.project = workspace.projects('project_save', dict(name='Review project'))['item']['id']
        self.other = workspace.projects('project_save', dict(name='Other project'))['item']['id']

    def report(self, *, project=None, sources=None, trials=None, title='Tool evaluation'):
        sources = sources or [entry('github', 'lab/tool', 'https://github.com/lab/tool', 'Saved public excerpt')]
        if trials is None:
            trials = {'S1': dict(version='v1', tested_at='2026-12-19', outcome='failure',
                notes='Private measured failure', verified=True,
                environment=dict(runtime='Unity 6', platform='WebGL', device='Test phone'))}
        return workspace.library('save', dict(project_id=self.project if project is None else project,
            title=title, body='Private report body', sources=sources, trials=trials))['id']

    def watch(self, repo='lab/tool', *, project=None, pending=False, paused=False, warning=''):
        project = self.project if project is None else project
        ident = tracking.handle(dict(action='track_add', kind='release', repo=repo,
            interval_hours=24, project_id=project))['item']['id']
        release = dict(tag='v2', name='Stable version', url='https://github.com/' + repo + '/releases/tag/v2',
            published_at='2026-12-20T12:00:00Z', body='Public release notes',
            body_sha256=hashlib.sha256(b'Public release notes').hexdigest(), body_truncated=False)
        state = {} if pending else dict(release=release, last_success=1000, events=[])
        with workspace.database() as db:
            db.execute('UPDATE discovery_watches SET state=?,paused=?,warning=?,last_checked=? WHERE id=?',
                (json.dumps(state), paused, warning, 1100, ident))
        return ident

    def listing(self, **extra):
        return review.listing(dict(project_id=self.project, **extra))

    def snapshot(self):
        with closing(history_db.get_connection()) as db:
            return tuple(db.iterdump())


class ReviewTests(ReviewFixture, IsolatedStorageTestCase):
    def test_result_contract_is_local_bounded_and_does_not_expose_private_content(self):
        note = self.report()
        watch = self.watch()
        before = self.snapshot()
        with patch('src.discovery_releases.fetch') as fetch, patch('src.discovery_sources.read') as read, \
                patch('src.discovery.ask') as ai, patch.object(workspace, 'vector') as embedding:
            result = self.listing()
        self.assertEqual(result['total'], 1)
        self.assertEqual((result['offset'], result['next_offset'], result['local_only']), (0, None, True))
        item, = result['items']
        self.assertRegex(result['snapshot'], '^[0-9a-f]{64}$')
        self.assertEqual(set(item), {'note_id', 'sid', 'report_title', 'title', 'repo', 'trial',
                                     'release', 'comparison', 'watch'})
        self.assertEqual((item['note_id'], item['sid'], item['report_title'], item['title'], item['repo']),
                         (note, 'S1', 'Tool evaluation', 'lab/tool', 'lab/tool'))
        self.assertEqual(set(item['trial']), {'version', 'tested_at', 'attempt_id', 'outcome',
                                            'verified', 'environment'})
        self.assertGreater(item['trial']['attempt_id'], 0)
        self.assertEqual(item['trial']['outcome'], 'failure')
        self.assertTrue(item['trial']['verified'])
        self.assertEqual(item['trial']['environment'], dict(runtime='Unity 6', platform='WebGL', device='Test phone'))
        self.assertEqual(set(item['release']), {'tag', 'name', 'url', 'published_at'})
        self.assertEqual(item['comparison']['code'], 'different_version')
        self.assertTrue(item['comparison']['published_after_trial'])
        self.assertEqual(item['watch'], dict(id=watch, paused=False, warning='', last_checked=1100, last_success=1000))
        self.assertNotIn('Private', json.dumps(result))
        self.assertNotIn('Public release notes', json.dumps(result))
        self.assertEqual(self.snapshot(), before)
        for mocked in (fetch, read, ai, embedding):
            mocked.assert_not_called()

    def test_only_saved_attempts_requiring_comparison_qualify(self):
        sources = [entry('github', f'lab/tool{i}', f'https://github.com/lab/tool{i}') for i in range(10)]
        sources += [entry('issues', 'Issue', 'https://github.com/lab/tool0/issues/1'),
                    entry('articles', 'Article', 'https://example.com/tool')]
        trials = {
            'S1': dict(version='v1', outcome='failure'),
            'S2': dict(version='', outcome='inconclusive'),
            'S3': dict(version='v2', tested_at='2026-12-19', outcome='success'),
            'S4': dict(version='v2', tested_at='2026-12-20', outcome='success'),
            'S5': dict(version='v2', outcome='success'),
            'S6': dict(version='v1', outcome='untried'),
            'S8': dict(version='v1', outcome='failure'),
            'S9': dict(version='v1', outcome='failure'),
            'S10': dict(version='v1', outcome='failure'),
            'S11': dict(version='v1', outcome='failure'),
            'S12': dict(version='v1', outcome='failure')}
        self.report(sources=sources, trials=trials)
        for number in range(8):
            self.watch('lab/tool' + str(number), pending=number == 7)
        # A watch in another project cannot fill this project's missing observation.
        self.watch('lab/tool9', project=self.other)
        result = self.listing()
        self.assertEqual([item['sid'] for item in result['items']], ['S1', 'S2', 'S3'])
        self.assertEqual([item['comparison']['code'] for item in result['items']],
                         ['different_version', 'unknown_version', 'same_version'])
        self.assertEqual(result['total'], 3)

    def test_latest_classified_attempt_is_used_and_planned_trial_cannot_clear_a_result(self):
        note = self.report()
        self.watch()
        first = self.listing()['items'][0]['trial']['attempt_id']
        workspace.library('save', dict(project_id=self.project, id=note, title='Tool evaluation',
            body='Evidence', trials={'S1': dict(version='v2', tested_at='', outcome='untried')}))
        retained, = self.listing()['items']
        self.assertEqual(retained['trial']['attempt_id'], first)
        self.assertEqual(retained['trial']['version'], 'v1')
        self.assertEqual(retained['trial']['outcome'], 'failure')
        workspace.library('save', dict(project_id=self.project, id=note, title='Tool evaluation',
            body='Evidence', trials={'S1': dict(version='v2', tested_at='2026-12-20', outcome='success')}))
        self.assertEqual(self.listing()['items'], [])
        workspace.library('save', dict(project_id=self.project, id=note, title='Tool evaluation',
            body='Evidence', trials={'S1': dict(version='v3', tested_at='2026-12-21', outcome='inconclusive')}))
        current, = self.listing()['items']
        self.assertGreater(current['trial']['attempt_id'], first)
        self.assertEqual(current['trial']['version'], 'v3')
        workspace.library('save', dict(project_id=self.project, id=note, title='Tool evaluation',
            body='Evidence', trials={'S1': dict(version='', tested_at='', outcome='untried')}))
        retained, = self.listing()['items']
        self.assertEqual(retained['trial'], current['trial'])

    def test_reports_and_sources_remain_separate_and_general_attempts_are_excluded(self):
        first = self.report(title='First report')
        second = self.report(title='Second report')
        self.report(project=self.other, title='Other project report')
        workspace.library('save', dict(project_id=self.project, title='General only', body='Evidence',
            sources=[entry('github', 'lab/tool', 'https://github.com/lab/tool')],
            version='v1', outcome='failure'))
        self.watch()
        with workspace.database() as db:
            db.execute('UPDATE research_notes SET updated=?', ('2026-12-30T12:00:00',))
        result = self.listing()
        self.assertEqual([(item['note_id'], item['sid']) for item in result['items']], [(second, 'S1'), (first, 'S1')])
        self.assertEqual(review.listing(dict(project_id=0))['items'], [])
        self.assertEqual(review.listing(dict(project_id=self.other))['items'], [])
        self.watch(project=self.other)
        self.assertEqual(review.listing(dict(project_id=self.other))['total'], 1)

    def test_read_markers_and_paused_failed_watches_do_not_dismiss_evidence(self):
        self.report()
        watch = self.watch(paused=True, warning='The last check failed')
        with workspace.database() as db:
            db.execute('UPDATE discovery_watches SET last_event=4,read_through=4 WHERE id=?', (watch,))
        before = self.snapshot()
        item, = self.listing()['items']
        self.assertTrue(item['watch']['paused'])
        self.assertEqual(item['watch']['warning'], 'The last check failed')
        self.assertIn('bản lưu', item['comparison']['message'])
        self.assertEqual(self.snapshot(), before)

    def test_pagination_follows_qualification_and_numeric_source_order(self):
        sources = [entry('github', f'lab/tool{i}', f'https://github.com/lab/tool{i}') for i in range(1, 13)]
        trials = {f'S{i}': dict(version='v1' if i <= 10 else 'v2', outcome='success') for i in range(1, 13)}
        for number in range(1, 13):
            self.watch('lab/tool' + str(number))
        notes = [self.report(sources=sources, trials=trials, title=f'Report {i}') for i in range(3)]
        with workspace.database() as db:
            db.execute('UPDATE research_notes SET updated=?', ('2026-12-30T12:00:00',))
        expected = [(note, f'S{i}') for note in reversed(notes) for i in range(1, 11)]
        page1 = self.listing()
        page2 = self.listing(offset=page1['next_offset'], snapshot=page1['snapshot'])
        self.assertEqual((page1['total'], len(page1['items']), page1['next_offset']), (30, 25, 25))
        self.assertEqual((page2['total'], len(page2['items']), page2['next_offset']), (30, 5, None))
        self.assertEqual(page2['snapshot'], page1['snapshot'])
        self.assertEqual(page2['offset'], 25)
        self.assertEqual([(item['note_id'], item['sid']) for item in page1['items'] + page2['items']], expected)
        self.assertEqual(self.listing(offset=30)['items'], [])
        self.assertEqual(self.listing(offset=2**63 - 1)['items'], [])
        with workspace.database() as db:
            db.execute('UPDATE research_notes SET updated=? WHERE id=?', ('2027-01-01T12:00:00', notes[0]))
        self.assertEqual(self.listing()['items'][0]['note_id'], notes[0])

    def test_snapshot_resets_pagination_when_queue_changes_in_another_tab(self):
        self.watch()
        notes = [self.report(title=f'Report {i}') for i in range(26)]
        with workspace.database() as db:
            db.execute('UPDATE research_notes SET updated=?', ('2026-12-30T12:00:00',))
        original = self.listing()
        before = self.snapshot()
        unchanged = self.listing(offset=25, snapshot=original['snapshot'])
        self.assertEqual((unchanged['offset'], len(unchanged['items']), unchanged['snapshot']),
                         (25, 1, original['snapshot']))
        self.assertEqual(self.snapshot(), before)
        # A reorder has the same count, so a count alone cannot protect page offsets.
        with workspace.database() as db:
            db.execute('UPDATE research_notes SET updated=? WHERE id=?', ('2027-01-01T12:00:00', notes[0]))
        before = self.snapshot()
        reordered = self.listing(offset=25, snapshot=original['snapshot'])
        self.assertEqual((reordered['offset'], reordered['total'], len(reordered['items'])), (0, 26, 25))
        self.assertEqual(reordered['items'][0]['note_id'], notes[0])
        self.assertNotEqual(reordered['snapshot'], original['snapshot'])
        self.assertEqual(self.snapshot(), before)
        # Replacing one report also preserves the total but invalidates prior pages.
        workspace.library('delete', dict(project_id=self.project, id=notes[1]))
        replacement = self.report(title='Replacement report')
        # Give the replacement an explicit place on page one in every time zone.
        with workspace.database() as db:
            db.execute('UPDATE research_notes SET updated=? WHERE id=?', ('2027-01-02T12:00:00', replacement))
        before = self.snapshot()
        replaced = self.listing(offset=25, snapshot=reordered['snapshot'])
        self.assertEqual((replaced['offset'], replaced['total']), (0, 26))
        self.assertIn(replacement, [item['note_id'] for item in replaced['items']])
        self.assertNotEqual(replaced['snapshot'], reordered['snapshot'])
        self.assertEqual(self.snapshot(), before)
        # Resolving an item shifts every following offset. Return the new first page.
        workspace.library('save', dict(project_id=self.project, id=notes[0], title='Resolved', body='Evidence',
            trials={'S1': dict(version='v2', tested_at='2026-12-20', outcome='success')}))
        before = self.snapshot()
        resolved = self.listing(offset=25, snapshot=replaced['snapshot'])
        self.assertEqual((resolved['offset'], resolved['total'], len(resolved['items']), resolved['next_offset']),
                         (0, 25, 25, None))
        self.assertNotEqual(resolved['snapshot'], replaced['snapshot'])
        self.assertEqual(self.snapshot(), before)

    def test_snapshot_validates_before_reading_and_tracks_changed_comparison_content(self):
        self.report()
        self.watch()
        original = self.listing()
        with patch.object(review, 'database') as database, patch('src.discovery_releases.fetch') as fetch:
            for snapshot in (None, False, 0, [], {}, '', 'a' * 63, 'a' * 65, 'A' * 64, 'g' * 64):
                with self.subTest(snapshot=snapshot), self.assertRaises(ValueError):
                    self.listing(offset=25, snapshot=snapshot)
            database.assert_not_called()
            fetch.assert_not_called()
        with workspace.database() as db:
            db.execute('UPDATE discovery_watches SET warning=?', ('The last check failed',))
        changed = self.listing(offset=25, snapshot=original['snapshot'])
        self.assertEqual((changed['offset'], changed['total']), (0, 1))
        self.assertNotEqual(changed['snapshot'], original['snapshot'])
        self.assertIn('bản lưu', changed['items'][0]['comparison']['message'])

    def test_invalid_offsets_projects_and_archived_projects_are_rejected(self):
        for offset in (None, True, False, -1, 1.0, '0', [], {}, 2**63):
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                self.listing(offset=offset)
        for project in (None, True, -1, 1.0, '0', [], {}, 2**63, 999):
            with self.subTest(project=project), self.assertRaises(ValueError):
                review.listing(dict(project_id=project))
        workspace.projects('project_archive', dict(id=self.project, archived=True))
        with self.assertRaises(ValueError):
            self.listing()
