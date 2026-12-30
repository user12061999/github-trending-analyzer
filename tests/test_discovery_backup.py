"""Project backup isolation, validation, history order and atomic restoration."""
from copy import deepcopy
import hashlib
import json
import os
from unittest.mock import patch

from src import discovery_backup as backup, discovery_trials as trials, discovery_workspace as workspace
from src.discovery_sources import entry
from tests.storage import IsolatedStorageTestCase
from tests.test_discovery_workspace import run


def request(action, **data):
    return backup.handle(dict(action='backup_' + action, **data))


def create_release_watch(project, *, initial=False, repo='lab/texture'):
    body = 'Texture compression improvements.'
    release = dict(tag='v2.0.0', name='Texture 2.0',
                   url='https://github.com/' + repo + '/releases/tag/v2.0.0',
                   published_at='2026-12-30T00:00:00Z', body=body,
                   body_sha256=hashlib.sha256(body.encode()).hexdigest(), body_truncated=False)
    state = {} if initial else dict(release=release, last_success=1798588800, events=[
        dict(id=7, at=1798588800, kind='release_changed', detail='Release mới', release=release)])
    config = dict(kind='release', repo=repo)
    if project:
        config['project_id'] = project
    with workspace.database() as db:
        return db.execute('''INSERT INTO discovery_watches(config,interval_hours,paused,next_check,
                              last_checked,lease_until,warning,state,last_event,read_through)
                              VALUES(?,24,0,1798675200,?,1799999999,?,?,?,?)''',
                          (json.dumps(config, ensure_ascii=False), None if initial else 1798588800,
                           'Release warning retained', json.dumps(state, ensure_ascii=False),
                           0 if initial else 7, 0 if initial else 5)).lastrowid


class BackupTests(IsolatedStorageTestCase):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, {'DISCOVERY_EMBED_MODEL': ''}))
        self.project = run('project_save', name='Original', profile='Unity', goal='Texture testing',
                           constraints='Offline only')['item']['id']
        self.other = run('project_save', name='Other')['item']['id']
        self.source = entry('github', 'lab/texture', 'https://github.com/lab/texture', 'Texture testing',
                            readme='Measure texture size', readme_status='cached')
        self.record = dict(version='v1', notes='Measured texture', verified=True, outcome='success',
                           tested_at='2026-12-29', environment=dict(runtime='Unity 2022', platform='WebGL', device='Pixel'),
                           measurements=[dict(name='Build', unit='MB', before=9, after=6, direction='lower')])
        self.note = run('save', project_id=self.project, title='Texture report', body='Use [S1]',
                        sources=[self.source], outcome='untried', notes='Not run as a whole',
                        trials={'S1': self.record})['id']
        run('save', project_id=self.other, title='Other private note', body='Not portable')

    def save(self, ident=None, **updates):
        return run('save', project_id=self.project, id=ident or self.note, title='Texture report',
                   body='Use [S1]', **updates)

    def export(self, **data):
        return request('export', project_id=self.project, **data)

    def dump(self):
        with workspace.database() as db:
            return list(db.iterdump())

    def watch(self, project=None):
        ident = run('track_add', project_id=self.project if project is None else project,
                    query='Texture testing', mode='quick', sources=['github'], interval_hours=24)['item']['id']
        row = dict(self.source, stars=4, matched=['texture'], group='Tools')
        state = dict(seen={'github:lab/texture': {'title': hashlib.sha256(b'title').hexdigest()}},
                     completed=['github'], results=[row], events=[dict(id=7, at=1798588800, row=row,
                                                                      kind='changed', detail='Mô tả')])
        with workspace.database() as db:
            db.execute('''UPDATE discovery_watches SET state=?,last_event=7,read_through=5,
                          paused=0,lease_until=1799999999,last_checked=1798588800,next_check=1798675200 WHERE id=?''',
                       (json.dumps(state), ident))
        return ident

    def test_roundtrip_preserves_all_history_and_watch_state_with_new_ids(self):
        watch_id = self.watch()
        self.save(trials={'S1': {**self.record, 'outcome': 'failure', 'notes': 'Later failure', 'version': 'v2'}})
        self.watch(self.other)
        before = self.dump()
        exported = self.export()
        self.assertEqual(before, self.dump())
        document = exported['backup']
        self.assertEqual(document['format'], 'github-trending-project')
        self.assertEqual((exported['summary']['reports'], exported['summary']['sources'],
                          exported['summary']['attempts'], exported['summary']['watches']), (1, 1, 3, 1))
        result = request('import', backup=document, name='Restored')
        restored_id = result['item']['id']
        self.assertNotIn(restored_id, (self.project, self.other))
        self.assertFalse(result['item']['archived'])
        restored = run('list', project_id=restored_id)['items'][0]
        original = run('get', project_id=self.project, id=self.note)['item']
        self.assertNotEqual(restored['id'], self.note)
        for key in ('title', 'body', 'url', 'updated', *trials.FIELDS):
            self.assertEqual(restored[key], original[key])
        for sid in ('general', 'S1'):
            old = run('trial_list', project_id=self.project, id=self.note, sid=sid)['items']
            new = run('trial_list', project_id=restored_id, id=restored['id'], sid=sid)['items']
            self.assertEqual(len(new), len(old))
            for a, b in zip(old, new):
                self.assertNotEqual(a['attempt_id'], b['attempt_id'])
                self.assertEqual({k: v for k, v in a.items() if k != 'attempt_id'},
                                 {k: v for k, v in b.items() if k != 'attempt_id'})
        watches = run('track_list', project_id=restored_id)['items']
        self.assertEqual(len(watches), 1)
        imported_watch = run('track_get', project_id=restored_id, id=watches[0]['id'])['item']
        self.assertNotEqual(imported_watch['id'], watch_id)
        self.assertTrue(imported_watch['paused'])
        self.assertFalse(imported_watch['running'])
        self.assertEqual((imported_watch['last_event'], imported_watch['read_through']), (7, 5))
        original_watch = run('track_get', project_id=self.project, id=watch_id)['item']
        for key in ('events', 'results', 'next_check', 'last_checked', 'warning'):
            # Public rows receive harmless defaults during validation.
            if key not in ('events', 'results'):
                self.assertEqual(imported_watch[key], original_watch[key])
        self.assertEqual(imported_watch['events'][0]['row']['url'], self.source['url'])
        self.assertEqual(imported_watch['events'][0]['id'], 7)
        self.assertEqual(run('list', project_id=restored_id, query='Later failure')['total'], 1)
        with workspace.database() as db:
            stored = db.execute('SELECT embedding,model FROM research_notes WHERE id=?', (restored['id'],)).fetchone()
            self.assertEqual(tuple(stored), ('', ''))
            state = json.loads(db.execute('SELECT state FROM discovery_watches WHERE id=?', (watches[0]['id'],)).fetchone()[0])
            self.assertEqual(state['seen'], document['watches'][0]['state']['seen'])

    def test_common_browser_profile_becomes_new_project_profile_and_allowlist_drops_row_secrets(self):
        cfg = dict(query='Texture testing', mode='quick', sources=['github'], use=True,
                   profile='Browser config profile', seen=[self.source['url']])
        browser = dict(saved=[dict(self.source, ai_api_key='secret', ai_model='secret-model',
                                   source_keys={'github': 'secret'}, bookmark=True)],
                       history=[cfg], follow=[cfg], profile='Common browser profile')
        exported = request('export', project_id=0, browser=browser)
        text = json.dumps(exported)
        self.assertNotIn('secret', text)
        self.assertNotIn('bookmark', exported['backup']['browser']['saved'][0])
        before = self.dump()
        preview = request('preview', backup=exported['backup'])
        self.assertEqual(before, self.dump())
        self.assertEqual(preview['summary'], exported['summary'])
        result = request('import', backup=exported['backup'], name='Common restored')
        self.assertEqual(result['item']['profile'], browser['profile'])
        self.assertEqual(result['browser'], exported['backup']['browser'])
        self.assertEqual((result['summary']['saved'], result['summary']['history'], result['summary']['follow']), (1, 1, 1))

    def test_restored_watch_still_rejects_an_identical_schedule(self):
        self.watch()
        document = self.export()['backup']
        restored = request('import', backup=document, name='Restored schedule')['item']['id']
        before = self.dump()
        with self.assertRaisesRegex(ValueError, 'Đã có lịch'):
            run('track_add', project_id=restored, query='Texture testing', mode='quick',
                sources=['github'], interval_hours=24)
        self.assertEqual(before, self.dump())
        self.assertEqual(len(run('track_list', project_id=restored)['items']), 1)

    def test_version_one_query_backup_still_previews_and_imports(self):
        self.watch()
        document = self.export()['backup']
        self.assertEqual(document['version'], 2)
        document['version'] = 1
        before = self.dump()
        preview = request('preview', backup=document)
        self.assertEqual(before, self.dump())
        self.assertEqual(preview['summary']['watches'], 1)
        restored = request('import', backup=document, name='Legacy version one')['item']['id']
        copied = request('export', project_id=restored)['backup']
        self.assertEqual(copied['version'], 2)
        self.assertEqual(copied['reports'][0]['body'], document['reports'][0]['body'])
        self.assertEqual(copied['watches'][0]['state'], document['watches'][0]['state'])
        self.assertTrue(copied['watches'][0]['paused'])

    def test_version_two_mixed_watches_roundtrip_locally_and_stay_in_project(self):
        self.watch()
        release_id = create_release_watch(self.project)
        create_release_watch(self.other, repo='other/private')
        create_release_watch(0, repo='common/repository')
        before = self.dump()
        with patch('src.discovery_sources.read') as read, patch('src.discovery.ask') as ai, \
                patch.object(workspace, 'vector') as embed, patch.object(backup.tracking, 'check') as check:
            document = self.export()['backup']
            self.assertEqual(before, self.dump())
            self.assertEqual(document['version'], 2)
            self.assertEqual(len(document['watches']), 2)
            original = next(watch for watch in document['watches'] if watch['config'].get('kind') == 'release')
            self.assertEqual(original['config'], dict(kind='release', repo='lab/texture', project_id=self.project))
            self.assertNotIn('other/private', json.dumps(document))
            self.assertNotIn('common/repository', json.dumps(document))
            self.assertEqual(request('preview', backup=document)['summary']['events'], 2)
            result = request('import', backup=document, name='Release restore')
            copied = request('export', project_id=result['item']['id'])['backup']
        for operation in (read, ai, embed, check):
            operation.assert_not_called()
        restored = next(watch for watch in copied['watches'] if watch['config'].get('kind') == 'release')
        self.assertNotEqual(restored['id'], release_id)
        self.assertEqual(restored['config']['project_id'], result['item']['id'])
        self.assertTrue(restored['paused'])
        self.assertEqual(restored['lease_until'], 0)
        for key in ('state', 'last_event', 'read_through', 'interval_hours', 'last_checked', 'next_check', 'warning'):
            self.assertEqual(restored[key], original[key], key)
        with self.assertRaisesRegex(ValueError, 'Đã có lịch'):
            run('track_add', project_id=result['item']['id'], kind='release', repo='lab/texture', interval_hours=24)

    def test_version_two_initial_release_watch_has_an_empty_portable_baseline(self):
        create_release_watch(self.project, initial=True)
        result = self.export()
        self.assertEqual(result['summary']['events'], 0)
        self.assertEqual(result['backup']['watches'][0]['state'], dict(release=None, last_success=0, events=[]))
        restored = request('import', backup=result['backup'], name='Initial release watch')
        copied = request('export', project_id=restored['item']['id'])['backup']
        self.assertEqual(copied['watches'][0]['state'], result['backup']['watches'][0]['state'])
        self.assertTrue(copied['watches'][0]['paused'])

    def test_release_schema_version_config_and_state_are_rejected_before_writes(self):
        create_release_watch(self.project)
        base = self.export()['backup']
        variants = []

        def changed(edit):
            value = deepcopy(base)
            edit(value)
            variants.append(value)

        changed(lambda value: value.update(version=1))
        changed(lambda value: value.update(version=backup.VERSION + 1))
        changed(lambda value: value['watches'][0]['config'].update(repo='https://github.com/lab/texture'))
        changed(lambda value: value['watches'][0]['config'].update(repo='lab/../texture'))
        changed(lambda value: value['watches'][0]['config'].update(kind='unknown'))
        changed(lambda value: value['watches'][0]['config'].update(project_id=self.other))
        changed(lambda value: value['watches'][0]['config'].update(ai_api_key='secret'))
        changed(lambda value: value['watches'][0]['state'].update(ai_api_key='secret'))
        changed(lambda value: value['watches'][0]['state'].update(last_success=0))
        changed(lambda value: value['watches'][0]['state'].update(last_success=True))
        changed(lambda value: value['watches'][0]['state']['release'].update(url='https://example.com/v2'))
        changed(lambda value: value['watches'][0]['state']['release'].update(body_sha256='0' * 64))
        changed(lambda value: value['watches'][0]['state']['release'].update(body_truncated=True))
        changed(lambda value: value['watches'][0]['state']['release'].update(body='x' * 8001))
        changed(lambda value: value['watches'][0]['state']['release'].update(published_at='2026-12-30T00:00:00'))
        changed(lambda value: value['watches'][0]['state']['events'][0].update(id=8))
        changed(lambda value: value['watches'][0]['state']['events'][0].update(kind='changed'))
        changed(lambda value: value['watches'][0]['state']['events'][0]['release'].update(tag='different'))
        changed(lambda value: value['watches'][0].update(state={}))
        before = self.dump()
        for document in variants:
            for action in ('preview', 'import'):
                with self.subTest(action=action, document=document), self.assertRaises(ValueError):
                    request(action, backup=document, name='Invalid release restore')
                self.assertEqual(before, self.dump())

    def test_export_does_not_use_truncated_library_or_export_other_project_or_global_tables(self):
        for number in range(52):
            run('save', project_id=self.project, title='Note ' + str(number), body='Portable note')
        with workspace.database() as db:
            db.execute("INSERT INTO repo_bookmarks(full_name,bookmarked_at,notes) VALUES('secret/shared','now','Shared private data')")
            db.execute("UPDATE research_notes SET embedding='[0.12345]',model='private-embedding-model' WHERE id=?", (self.note,))
        result = self.export()
        self.assertEqual(result['summary']['reports'], 53)
        text = json.dumps(result['backup'])
        for secret in ('Other private note', 'Shared private data', 'private-embedding-model', '0.12345'):
            self.assertNotIn(secret, text)
        self.assertTrue(result['summary']['exclusions'])

    def test_restore_preserves_cross_report_attempt_order_and_legacy_unknown_data(self):
        run('save', project_id=self.project, title='Second', body='[S1]',
            sources=[self.source], trials={'S1': self.record})
        self.save(trials={'S1': {**self.record, 'notes': 'Newest across reports'}})
        with workspace.database() as db:
            earliest = db.execute('SELECT id FROM research_trial_attempts WHERE note_id=? AND sid=? ORDER BY id LIMIT 1',
                                  (self.note, 'S1')).fetchone()[0]
            legacy = dict(self.record, outcome='inconclusive', tested_at='', environment={k: '' for k in trials.ENV_FIELDS}, measurements=[])
            db.execute('UPDATE research_trial_attempts SET data=?,origin=?,recorded_at=? WHERE id=?',
                       (json.dumps(legacy), 'legacy', '2026-12-01T00:00:00+00:00', earliest))
        document = self.export()['backup']
        result = request('import', backup=document, name='History order')
        copied = request('export', project_id=result['item']['id'])['backup']
        old_order = [(attempt['id'], attempt['data']['notes']) for report in document['reports'] for attempt in report['attempts']]
        new_order = [(attempt['id'], attempt['data']['notes']) for report in copied['reports'] for attempt in report['attempts']]
        self.assertEqual([notes for _, notes in sorted(old_order)], [notes for _, notes in sorted(new_order)])
        legacy_copy = next(a for r in copied['reports'] for a in r['attempts'] if a['origin'] == 'legacy')
        self.assertEqual((legacy_copy['recorded_at'], legacy_copy['data']), ('2026-12-01T00:00:00+00:00', legacy))

    def test_invalid_relations_types_credentials_and_measurements_reject_before_writes(self):
        self.watch()
        base = self.export()['backup']
        variants = []
        def changed(edit):
            value = deepcopy(base)
            edit(value)
            variants.append(value)
        changed(lambda x: x.update(version=True))
        changed(lambda x: x.update(version=backup.VERSION + 1))
        changed(lambda x: x.update(ai_api_key='secret'))
        changed(lambda x: x['project'].update(id=True))
        changed(lambda x: x['reports'].append(deepcopy(x['reports'][0])))
        changed(lambda x: x['reports'][0].update(body='Wrong [S9]'))
        changed(lambda x: x['reports'][0]['sources'][0]['snapshot'].update(url='javascript:alert(1)'))
        changed(lambda x: x['reports'][0]['sources'][0]['snapshot'].update(ai_model='private'))
        changed(lambda x: x['reports'][0]['attempts'][0].update(sid='S99'))
        changed(lambda x: x['reports'][0]['attempts'][0].update(origin='unknown'))
        changed(lambda x: x['reports'][0]['attempts'][0].update(recorded_at='yesterday'))
        changed(lambda x: x['reports'][0]['attempts'][0]['data'].update(outcome='unknown'))
        changed(lambda x: x['reports'][0]['sources'][0]['trial'].update(notes='Mismatched'))
        changed(lambda x: x['reports'][0]['attempts'][-1]['data']['measurements'][0].update(after=float('nan')))
        changed(lambda x: x['watches'][0]['config'].update(project_id=self.other))
        changed(lambda x: x['watches'][0]['state']['events'][0].update(id=8))
        changed(lambda x: x['watches'][0].update(read_through=8))
        changed(lambda x: x['watches'][0]['config'].update(ai_api_key='secret'))
        changed(lambda x: x['browser'].update(ai_provider='custom'))
        changed(lambda x: x['browser'].update(history=[dict(query='Texture', mode='quick', sources=['github'], use='true')]))
        before = self.dump()
        for document in variants:
            with self.subTest(document=document), self.assertRaises(ValueError):
                request('import', backup=document, name='Invalid restored')
            self.assertEqual(before, self.dump())

    def test_existing_name_watch_capacity_and_runtime_failures_leave_no_partial_import(self):
        self.watch()
        document = self.export()['backup']
        before = self.dump()
        for name in (' original ', 'Chung', '', 'x' * 81, None):
            with self.subTest(name=name), self.assertRaises(ValueError):
                request('import', backup=document, name=name)
            self.assertEqual(before, self.dump())
        original_insert = trials._insert
        calls = []
        def fail_second(*args, **kwargs):
            calls.append(1)
            if len(calls) == 2:
                raise RuntimeError('Simulated disk error')
            return original_insert(*args, **kwargs)
        with patch.object(trials, '_insert', side_effect=fail_second), self.assertRaises(RuntimeError):
            request('import', backup=document, name='Partial restore')
        self.assertEqual(before, self.dump())
        for number in range(19):
            run('track_add', project_id=self.other, query='Other query ' + str(number), mode='quick', sources=['github'], interval_hours=24)
        before = self.dump()
        with self.assertRaises(ValueError):
            request('import', backup=document, name='Capacity overflow')
        self.assertEqual(before, self.dump())

    def test_backup_operations_never_call_embeddings_ai_or_search(self):
        document = self.export()['backup']
        with patch('src.discovery_workspace.vector') as embed, patch('src.discovery.ask') as ai, \
                patch('src.discovery_sources.read') as read, patch('src.discovery_tracking.check') as check:
            self.export()
            request('preview', backup=document)
            request('import', backup=document, name='Offline restored')
        for operation in (embed, ai, read, check):
            operation.assert_not_called()

    def test_size_and_counts_are_bounded_and_preview_does_not_touch_database(self):
        document = self.export()['backup']
        with patch.object(workspace, 'database', side_effect=AssertionError('Preview accessed database')):
            request('preview', backup=document)
            with patch.object(backup, 'MAX_BYTES', 100), self.assertRaises(ValueError):
                request('preview', backup=document)
        document['browser']['history'] = [dict(query='Texture testing', mode='quick', sources=['github'])] * 21
        with self.assertRaises(ValueError):
            request('preview', backup=document)
        for value in (None, [], True, 'backup'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                backup.handle(value)

    def test_export_stops_at_byte_budget_before_loading_later_corrupt_rows(self):
        run('save', project_id=self.project, id=self.note, title='Oversized first report', body='x' * 6000)
        late = run('save', project_id=self.project, title='Later report', body='[S1]', sources=[self.source])['id']
        with workspace.database() as db:
            db.execute('UPDATE research_sources SET snapshot=? WHERE note_id=?', ('invalid JSON', late))
        with patch.object(backup, 'MAX_BYTES', 4096), self.assertRaisesRegex(ValueError, '20 MiB'):
            self.export()
        with patch.object(backup, 'MAX_REPORTS', 1), self.assertRaisesRegex(ValueError, 'quá nhiều báo cáo'):
            self.export()
        with patch.object(backup, 'MAX_ATTEMPTS', 1), self.assertRaisesRegex(ValueError, 'quá nhiều lần thử'):
            self.export()

    def test_export_reserves_browser_number_expansion_in_the_byte_budget(self):
        record = deepcopy(self.record)
        record['measurements'] = [dict(name='Metric ' + str(index), unit='seconds', before=0.000001,
                                       after=0.00001, direction='lower') for index in range(8)]
        with workspace.database() as db:
            for _ in range(80):
                trials._insert(db, self.note, 'S1', record, '2026-12-30T00:00:00+00:00')
        document = self.export()['backup']

        def browser_bytes(value):
            text = json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
            # These fixtures use only the two small floats whose browser
            # representation differs from Python's scientific notation.
            return text.replace('1e-06', '0.000001').replace('1e-05', '0.00001').encode('utf-8')

        python_size = len(json.dumps(document, ensure_ascii=False, separators=(',', ':')).encode('utf-8'))
        self.assertGreater(len(browser_bytes(document)), python_size + 2048)
        with patch.object(backup, 'MAX_BYTES', python_size + 2048), self.assertRaisesRegex(ValueError, '20 MiB'):
            self.export()
        with patch.object(backup, 'MAX_BYTES', len(browser_bytes(document)) + 4096):
            exported = self.export()['backup']
            payload = dict(action='backup_import', backup=exported, name='Restored small measurements')
            self.assertLessEqual(len(browser_bytes(payload)), backup.MAX_BYTES)
