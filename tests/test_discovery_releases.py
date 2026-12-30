"""Release observations use fresh public evidence and leave saved trials immutable."""
from contextlib import closing
import copy
import hashlib
import io
import json
import os
from unittest.mock import MagicMock, Mock, patch
from urllib.error import HTTPError, URLError

from src import discovery_releases as releases, discovery_tracking as tracking
from src import discovery_workspace as workspace, history_db
from src.discovery_sources import entry
from tests.storage import IsolatedStorageTestCase


def payload(tag='v1', body='Release notes', **extra):
    return dict(tag_name=tag, name='Release ' + tag, body=body, draft=False, prerelease=False,
                published_at='2026-12-20T12:00:00Z', **extra)


def response(data):
    result = MagicMock()
    result.status = 200
    result.read.return_value = json.dumps(data).encode()
    result.__enter__.return_value = result
    return result


def run(action, **params):
    return tracking.handle(dict(action='track_' + action, **params))


class ReleaseTests(IsolatedStorageTestCase):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, {'GITHUB_TOKEN': 'test-env-token',
            'OPENAI_API_KEY': 'test-ai-key', 'DISCOVERY_EMBED_MODEL': ''}))
        self.urlopen = self.enterContext(patch('src.discovery_releases.urllib.request.urlopen',
                                               return_value=response(payload())))
        self.ssl_context = self.enterContext(patch('src.discovery_releases.get_ssl_context', return_value=object()))
        self.ai = self.enterContext(patch('src.discovery.call_ai_completion'))
        self.discovery = self.enterContext(patch('src.discovery.discover', side_effect=AssertionError('No query discovery')))
        self.clock = self.enterContext(patch('src.discovery_tracking.time.time', return_value=10_000))
        self.enterContext(patch('src.scraper.time.sleep'))

    def create(self, **extra):
        return run('add', **dict(kind='release', repo='Team/Tool', interval_hours=24, **extra))['item']['id']

    def check(self, ident, data=None, **extra):
        if data is not None:
            self.urlopen.side_effect = None
            self.urlopen.return_value = response(data)
        return run('check', id=ident, **extra)['item']

    def report(self, project=0, *, url='https://github.com/team/tool', trial=None):
        source = entry('github', 'team/tool', url, 'Measured tool')
        return workspace.library('save', dict(project_id=project, title='Tool evaluation', body='Saved evidence',
            sources=[source], trials={'S1': trial or dict(version='v1', tested_at='2026-12-19',
                outcome='failure', notes='Private observed failure', verified=True)}))['id']

    def test_release_config_is_canonical_bounded_and_never_saves_keys(self):
        ident = self.create(ai_provider='openai', ai_api_key='never-save', source_keys={'github':'never-save'})
        item = run('get', id=ident)['item']
        self.assertEqual((item['kind'], item['repo'], item['release'], item['last_success']),
                         ('release', 'team/tool', None, 0))
        with closing(history_db.get_connection()) as db:
            config = json.loads(db.execute('SELECT config FROM discovery_watches WHERE id=?', (ident,)).fetchone()[0])
        self.assertEqual(config, dict(kind='release', repo='team/tool'))
        self.assertNotIn('never-save', json.dumps(item))
        self.urlopen.assert_not_called()
        self.ai.assert_not_called()

    def test_invalid_repo_kind_and_interval_fail_without_network(self):
        bad_repos = [None, True, '', 'team', '/team/tool', 'team/tool/path', 'https://github.com/team/tool',
            'team/..', 'team/.', 'team/tool?x=1', 'team/tool#readme', 'team/tool\\part',
            'tėam/tool', 'a'*40 + '/tool', 'team/' + 'a'*101, '-team/tool', 'team-/tool', 'team/tool\n']
        for repo in bad_repos:
            with self.subTest(repo=repo), self.assertRaises(ValueError):
                run('add', kind='release', repo=repo, interval_hours=24)
        for kind in [None, 'query', 'release ', 1, {}, []]:
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                run('add', kind=kind, repo='team/tool', query='testing', profile='', mode='quick',
                    sources=['github'], interval_hours=24)
        for interval in [True, 6.0, 0, 12, '24']:
            with self.assertRaises(ValueError):
                run('add', kind='release', repo='team/tool', interval_hours=interval)
        self.assertEqual(run('list'), dict(items=[], unread=0))
        self.urlopen.assert_not_called()

    def test_case_duplicates_are_per_project_and_legacy_config_is_unchanged(self):
        self.create()
        with self.assertRaises(ValueError):
            run('add', kind='release', repo='TEAM/TOOL', interval_hours=6)
        project = workspace.projects('project_save', dict(name='Other project'))['item']['id']
        self.create(project_id=project)
        legacy = dict(query='Python tool', profile='', sources=['github'], mode='quick')
        ident = run('add', **legacy, interval_hours=6)['item']['id']
        with closing(history_db.get_connection()) as db:
            self.assertEqual(db.execute('SELECT config FROM discovery_watches WHERE id=?', (ident,)).fetchone()[0],
                             json.dumps(legacy, ensure_ascii=False))
        self.assertEqual(len(run('list')['items']), 2)
        self.assertEqual(len(run('list', project_id=project)['items']), 1)

    def test_shared_watch_limit_and_controls_are_local(self):
        for number in range(20):
            run('add', kind='release', repo='team/tool' + str(number), interval_hours=6)
        with self.assertRaisesRegex(ValueError, '20'):
            run('add', query='Python tool', sources=['github'], mode='quick', interval_hours=24)
        ident = run('list')['items'][0]['id']
        run('get', id=ident)
        run('pause', id=ident, paused=True)
        run('read', id=ident, through=0)
        run('delete', id=ident)
        self.urlopen.assert_not_called()
        self.ai.assert_not_called()

    def test_fetch_is_stable_fresh_bounded_and_uses_only_env_github_token(self):
        with patch('src.fetcher.get_cached_release') as cache:
            item = self.check(self.create(), payload(tag='release/1'))
        cache.assert_not_called()
        request = self.urlopen.call_args.args[0]
        self.assertEqual(request.full_url, 'https://api.github.com/repos/team/tool/releases/latest')
        self.assertEqual(request.get_header('Authorization'), 'Bearer test-env-token')
        self.assertEqual(request.get_header('Cache-control'), 'no-cache')
        self.assertIs(self.urlopen.call_args.kwargs['context'], self.ssl_context.return_value)
        self.assertNotIn('test-ai-key', str(request.headers))
        self.assertEqual(item['release']['url'], 'https://github.com/team/tool/releases/tag/release%2F1')
        self.urlopen.return_value.read.assert_called_once_with(releases.MAX_RESPONSE + 1)
        self.ai.assert_not_called()
        self.discovery.assert_not_called()

    def test_first_success_establishes_baseline_and_later_tag_and_body_edits_are_events(self):
        ident = self.create()
        first = self.check(ident)
        self.assertEqual((first['events'], first['unread'], first['last_success']), ([], 0, 10_000))
        self.clock.return_value = 10_100
        same = self.check(ident)
        self.assertEqual((same['events'], same['last_success']), ([], 10_100))
        tag = self.check(ident, payload('v2'))
        self.assertEqual((tag['last_event'], tag['events'][0]['kind']), (1, 'release_changed'))
        self.assertIn('Tag', tag['events'][0]['detail'])
        body = self.check(ident, payload('v2', 'Edited notes'))
        self.assertEqual((body['last_event'], body['unread']), (2, 2))
        self.assertIn('Ghi chú', body['events'][0]['detail'])
        run('read', id=ident, through=1)
        listing = run('list')['items'][0]
        self.assertEqual(listing['unread'], 1)
        self.assertEqual(listing['release']['tag'], 'v2')
        self.assertNotIn('events', listing)
        self.assertNotIn('results', listing)
        history_db._INITIALIZED_DB_PATHS.clear()
        self.assertEqual(run('get', id=ident)['item']['events'], body['events'])

    def test_long_body_hash_detects_edits_beyond_visible_excerpt(self):
        ident = self.create()
        prefix = 'a' * releases.MAX_BODY
        old = self.check(ident, payload(body=prefix + ' old ending'))
        new = self.check(ident, payload(body=prefix + ' new ending'))
        self.assertEqual(old['release']['body'], new['release']['body'])
        self.assertTrue(new['release']['body_truncated'])
        self.assertNotEqual(old['release']['body_sha256'], new['release']['body_sha256'])
        self.assertEqual(len(new['events']), 1)
        self.assertEqual(new['release']['body_sha256'], hashlib.sha256((prefix + ' new ending').encode()).hexdigest())

    def test_name_only_edit_is_not_a_new_release_and_empty_notes_are_valid(self):
        ident = self.create()
        self.check(ident, payload(body=''))
        changed = payload(body=None)
        changed['name'] = 'A clearer title'
        item = self.check(ident, changed)
        self.assertEqual(item['release']['body'], '')
        self.assertEqual(item['release']['name'], 'A clearer title')
        self.assertEqual(item['events'], [])

    def test_http_failures_never_erase_success_or_leak_response_details(self):
        ident = self.create()
        successful = self.check(ident)
        self.clock.return_value = 10_200
        for code in [404, 403, 429, 500]:
            body = io.BytesIO(b'private key secret-provider-message')
            self.urlopen.side_effect = HTTPError('https://api.github.com/fake', code, 'private-key', {}, body)
            failed = self.check(ident)
            self.assertEqual(failed['release'], successful['release'])
            self.assertEqual(failed['last_success'], 10_000)
            self.assertEqual(failed['last_checked'], 10_200)
            self.assertEqual(failed['events'], [])
            self.assertIn('HTTP ' + str(code), failed['warning'])
            self.assertNotIn('private', failed['warning'])
            self.assertTrue(body.closed)
        self.urlopen.side_effect = URLError('private-key')
        self.assertNotIn('private-key', self.check(ident)['warning'])

    def test_initial_404_is_unknown_not_a_successful_empty_baseline(self):
        ident = self.create()
        self.urlopen.side_effect = HTTPError('https://api.github.com/fake', 404, '', {}, io.BytesIO())
        failed = self.check(ident)
        self.assertIsNone(failed['release'])
        self.assertEqual((failed['last_success'], failed['last_event']), (0, 0))
        first = self.check(ident, payload('v2'))
        self.assertEqual(first['events'], [])
        self.assertEqual(first['warning'], '')

    def test_transient_request_failure_retries_without_using_saved_response(self):
        ident = self.create()
        self.urlopen.side_effect = [URLError('temporary'), response(payload('v2'))]
        item = self.check(ident)
        self.assertEqual(self.urlopen.call_count, 2)
        self.assertEqual(item['release']['tag'], 'v2')
        self.assertEqual(item['warning'], '')

    def test_malformed_or_prerelease_response_preserves_previous_success(self):
        ident = self.create()
        baseline = self.check(ident)
        invalid = [[], {}, dict(payload(), prerelease=True), dict(payload(), draft=True),
            dict(payload(), tag_name=''), dict(payload(), tag_name='bad tag'),
            dict(payload(), name=7), dict(payload(), body=[]),
            dict(payload(), name='bad' + chr(0xD800)),
            dict(payload(), published_at='2026-12-20'), dict(payload(), published_at='wrong')]
        invalid.extend(dict(payload(), **{key: value}) for key in ('name', 'published_at')
                       for value in (False, 0, [], {}))
        for value in invalid:
            with self.subTest(value=value):
                item = self.check(ident, value)
                self.assertEqual(item['release'], baseline['release'])
                self.assertTrue(item['warning'])
        self.urlopen.return_value = response(payload())
        self.urlopen.return_value.read.return_value = b'x' * (releases.MAX_RESPONSE + 1)
        self.assertTrue(self.check(ident)['warning'])
        self.urlopen.return_value.read.return_value = b'{invalid json'
        self.assertTrue(self.check(ident)['warning'])

    def test_malformed_fetch_raises_safe_release_diagnostic_directly(self):
        invalid = [None, False, 0, 'private-response-body',
            dict(payload(), draft=0), dict(payload(), prerelease=0),
            dict(payload(), tag_name='bad' + chr(0xD800)),
            dict(payload(), body='private-response-body' + chr(0xD800)),
            dict(payload(), name='private-response-body' + chr(0xD800)),
            dict(payload(), published_at='private-response-body')]
        invalid.extend(dict(payload(), **{key: value}) for key in ('name', 'published_at')
                       for value in (False, 0, [], {}))
        for value in invalid:
            with self.subTest(value=value):
                self.urlopen.return_value = response(value)
                with self.assertRaises(releases.ReleaseUnavailable) as raised:
                    releases.fetch('team/tool')
                self.assertNotIn('private-response-body', str(raised.exception))
                self.assertNotIn('test-env-token', str(raised.exception))
                self.urlopen.return_value.__exit__.assert_called_once()
        for raw_bytes in [b'\xff', b'{invalid json', b'[' * 2000,
                          b'x' * (releases.MAX_RESPONSE + 1)]:
            with self.subTest(raw_bytes=raw_bytes[:30]):
                self.urlopen.return_value = response(payload())
                self.urlopen.return_value.read.return_value = raw_bytes
                with self.assertRaises(releases.ReleaseUnavailable):
                    releases.fetch('team/tool')
                self.urlopen.return_value.__exit__.assert_called_once()

    def test_malformed_fetch_keeps_existing_events_and_recovers_from_last_success(self):
        ident = self.create()
        self.check(ident)
        self.clock.return_value = 10_100
        successful = self.check(ident, payload('v2'))
        self.clock.return_value = 10_200
        failed = self.check(ident, dict(payload('v3'), name=False))
        for key in ('release', 'events', 'last_event', 'last_success', 'read_through', 'unread'):
            self.assertEqual(failed[key], successful[key], key)
        self.assertEqual(failed['last_checked'], 10_200)
        self.assertEqual(failed['next_check'], 10_200 + 24 * 3600)
        self.assertTrue(failed['warning'])
        self.clock.return_value = 10_300
        recovered = self.check(ident, payload('v2'))
        self.assertEqual(recovered['events'], successful['events'])
        self.assertEqual(recovered['last_event'], 1)
        self.assertEqual(recovered['last_success'], 10_300)
        self.assertEqual(recovered['warning'], '')
        self.clock.return_value = 10_400
        changed = self.check(ident, payload('v3'))
        self.assertEqual([event['id'] for event in changed['events']], [2, 1])
        self.assertEqual(changed['release']['tag'], 'v3')

    def test_paused_and_not_due_schedules_do_not_fetch_but_manual_check_is_explicit(self):
        ident = self.create()
        run('pause', id=ident, paused=True)
        tracking.check(ident, scheduled=True)
        self.urlopen.assert_not_called()
        self.check(ident)
        run('pause', id=ident, paused=False)
        self.urlopen.reset_mock()
        self.clock.return_value = 10_001
        tracking.check(ident, scheduled=True)
        self.urlopen.assert_not_called()
        self.clock.return_value = 96_400
        tracking.check(ident, scheduled=True)
        self.urlopen.assert_called_once()

    def test_overlap_delete_and_lease_expiry_do_not_resurrect_a_schedule(self):
        ident = self.create()
        def during_request(*args, **kwargs):
            self.assertTrue(run('get', id=ident)['item']['running'])
            with self.assertRaises(ValueError):
                self.check(ident)
            tracking.check(ident, scheduled=True)
            run('delete', id=ident)
            return response(payload())
        self.urlopen.side_effect = during_request
        tracking.check(ident)
        self.assertEqual(run('list')['items'], [])
        self.assertEqual(self.urlopen.call_count, 1)

    def test_expired_lease_can_be_reclaimed_and_late_result_cannot_overwrite_it(self):
        ident = self.create()
        def slow(*args, **kwargs):
            self.clock.return_value = 10_901
            self.urlopen.side_effect = None
            self.urlopen.return_value = response(payload('newer-claim'))
            tracking.check(ident, scheduled=True)
            return response(payload('late-old-claim'))
        self.urlopen.side_effect = slow
        self.check(ident)
        self.assertEqual(run('get', id=ident)['item']['release']['tag'], 'newer-claim')

    def test_event_retention_and_read_cursor_are_bounded(self):
        ident = self.create()
        self.check(ident)
        with patch.object(tracking, 'MAX_EVENTS', 2):
            for tag in ['v2', 'v3', 'v4']:
                item = self.check(ident, payload(tag))
        self.assertEqual([e['id'] for e in item['events']], [3, 2])
        self.assertEqual(item['unread'], 2)
        self.assertEqual(run('read', id=ident, through=999)['item']['read_through'], 3)

    def test_cross_project_controls_and_archived_project_cannot_check(self):
        project = workspace.projects('project_save', dict(name='Private project'))['item']['id']
        ident = self.create(project_id=project)
        for action in ['get', 'check', 'delete']:
            with self.assertRaises(ValueError):
                run(action, id=ident)
        for action, extra in [('pause', {'paused':False}), ('read', {'through':0})]:
            with self.assertRaises(ValueError):
                run(action, id=ident, **extra)
        workspace.projects('project_archive', dict(id=project, archived=True))
        tracking.check(ident, scheduled=True)
        self.urlopen.assert_not_called()

    def test_worker_processes_release_without_calling_query_discovery_or_ai(self):
        ident = self.create()
        stop = Mock()
        stop.is_set.side_effect = [False, False, True]
        tracking.worker(stop)
        self.assertEqual(run('get', id=ident)['item']['release']['tag'], 'v1')
        self.ai.assert_not_called()
        self.discovery.assert_not_called()

    def test_status_is_local_uses_latest_saved_source_trial_and_keeps_attempts_immutable(self):
        note = self.report()
        watch = self.create()
        self.check(watch, payload('v2'))
        self.urlopen.reset_mock()
        with workspace.database() as db:
            original = list(db.execute('SELECT id,data FROM research_trial_attempts'))
        item = releases.status(dict(id=note, sid='S1'))
        self.assertTrue(item['supported'])
        self.assertTrue(item['local_only'])
        self.assertEqual(item['comparison']['code'], 'different_version')
        self.assertTrue(item['comparison']['published_after_trial'])
        self.assertIn('sau ngày thử', item['comparison']['message'])
        self.assertNotIn('events', item['watch'])
        self.assertNotIn('Private observed failure', json.dumps(item))
        workspace.library('save', dict(id=note, title='Updated title', body='Evidence',
            trials={'S1':dict(version='v2', tested_at='2026-12-20')}))
        latest = releases.status(dict(id=note, sid='S1'))
        self.assertEqual(latest['comparison']['code'], 'same_version')
        self.assertFalse(latest['comparison']['published_after_trial'])
        self.assertGreater(latest['trial']['attempt_id'], item['trial']['attempt_id'])
        with workspace.database() as db:
            current = list(db.execute('SELECT id,data FROM research_trial_attempts'))
        self.assertEqual([tuple(r) for r in current[:len(original)]], [tuple(r) for r in original])
        self.assertEqual(json.loads(current[-1]['data'])['outcome'], 'failure')
        self.urlopen.assert_not_called()
        self.ai.assert_not_called()

    def test_status_unwatched_pending_and_unknown_dates_do_not_invent_a_version_order(self):
        note = self.report(trial=dict(notes='No version recorded'))
        self.assertEqual(releases.status(dict(id=note, sid='S1'))['comparison']['code'], 'unwatched')
        ident = self.create()
        self.assertEqual(releases.status(dict(id=note, sid='S1'))['comparison']['code'], 'pending')
        item = payload('v2')
        item['published_at'] = ''
        self.check(ident, item)
        comparison = releases.status(dict(id=note, sid='S1'))['comparison']
        self.assertEqual(comparison['code'], 'unknown_version')
        self.assertFalse(comparison['published_after_trial'])
        workspace.library('save', dict(id=note, title='Tool evaluation', body='Evidence',
            trials={'S1':dict(version='2.0 on Windows',tested_at='2026-12-20')}))
        comparison = releases.status(dict(id=note, sid='S1'))['comparison']
        self.assertEqual(comparison['code'], 'different_version')
        self.assertFalse(comparison['published_after_trial'])
        self.assertIn('chưa kết luận', comparison['message'])

    def test_status_failure_reports_last_success_without_marking_prior_result_invalid(self):
        note = self.report()
        ident = self.create()
        self.check(ident)
        self.urlopen.side_effect = URLError('offline')
        self.check(ident)
        self.urlopen.reset_mock()
        item = releases.status(dict(id=note, sid='S1'))
        self.assertEqual(item['comparison']['code'], 'same_version')
        self.assertIn('bản lưu', item['comparison']['message'])
        self.assertEqual(item['watch']['last_success'], 10_000)
        self.urlopen.assert_not_called()

    def test_status_does_not_borrow_other_project_watch_or_accept_cross_project_report(self):
        project = workspace.projects('project_save', dict(name='Other project'))['item']['id']
        note = self.report(project)
        self.check(self.create())
        self.assertEqual(releases.status(dict(id=note, sid='S1', project_id=project))['comparison']['code'], 'unwatched')
        with self.assertRaises(ValueError):
            releases.status(dict(id=note, sid='S1'))
        with self.assertRaises(ValueError):
            releases.status(dict(id=note, sid='S2', project_id=project))
        for ident in [True, 0, -1, 2**70, '1']:
            with self.assertRaises(ValueError):
                releases.status(dict(id=ident, sid='S1', project_id=project))

    def test_non_repo_sources_and_general_trials_have_no_release_claim(self):
        for url in ['https://github.com/team/tool/issues/1', 'https://example.com/tool']:
            note = self.report(url=url)
            self.assertFalse(releases.status(dict(id=note, sid='S1'))['supported'])
            self.assertEqual(releases.status(dict(id=note, sid='general'))['comparison']['code'], 'unsupported')
        self.urlopen.assert_not_called()

    def test_portable_state_validation_rejects_tampering_and_unsafe_urls(self):
        ident = self.create()
        self.check(ident)
        self.check(ident, payload('v2'))
        with closing(history_db.get_connection()) as db:
            row = db.execute('SELECT state,last_event FROM discovery_watches WHERE id=?', (ident,)).fetchone()
        state = json.loads(row['state'])
        self.assertEqual(releases.validate_state(state, 'team/tool', 1), state)
        self.assertEqual(releases.validate_state({}, 'team/tool', 0), dict(release=None,last_success=0,events=[]))
        invalid = []
        for edit in [dict(last_success=0), dict(last_success=True), dict(events=[]), dict(extra='bad')]:
            invalid.append({**copy.deepcopy(state), **edit})
        bad = copy.deepcopy(state); bad['release']['url'] = 'https://evil.example/'; invalid.append(bad)
        bad = copy.deepcopy(state); bad['release']['body'] += 'tampered'; invalid.append(bad)
        bad = copy.deepcopy(state); bad['events'][0]['id'] = 2; invalid.append(bad)
        bad = copy.deepcopy(state); bad['events'][0]['at'] = True; invalid.append(bad)
        bad = copy.deepcopy(state); bad['events'][0]['kind'] = 'new'; invalid.append(bad)
        for value in invalid:
            with self.subTest(state=value), self.assertRaises(ValueError):
                releases.validate_state(value, 'team/tool', 1)
        with self.assertRaises(ValueError):
            releases.validate_state({}, 'team/tool', 1)
