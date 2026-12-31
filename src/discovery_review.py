"""A local review queue derived from saved source trials and release snapshots."""
import hashlib
from itertools import chain, groupby
import json
import re

from src import discovery_releases as releases
from src.discovery_workspace import database, get_project, project_id, source_key


PAGE_SIZE = 25
TRIAL_FIELDS = ('version', 'tested_at', 'outcome', 'verified', 'environment')
RELEASE_FIELDS = ('tag', 'name', 'url', 'published_at')
WATCH_FIELDS = ('id', 'paused', 'warning', 'last_checked', 'last_success')


def _watches(db, project):
    watches = {}
    for row in db.execute('SELECT * FROM discovery_watches ORDER BY id DESC'):
        config = json.loads(row['config'])
        if config.get('kind') != 'release' or config.get('project_id', 0) != project:
            continue
        state = json.loads(row['state'])
        if not state.get('release') or not state.get('last_success'):
            continue
        watches.setdefault(config['repo'], dict(id=row['id'], paused=bool(row['paused']),
            warning=row['warning'], last_checked=row['last_checked'],
            last_success=state['last_success'], release=state['release']))
    return watches


def listing(data):
    """Compare the most recent result and identify the current plan separately."""
    project = project_id(data)
    offset = data.get('offset', 0)
    if type(offset) is not int or not 0 <= offset < 2**63:
        raise ValueError('Vị trí danh sách cần kiểm tra lại không hợp lệ.')
    expected_snapshot = data.get('snapshot')
    if 'snapshot' in data and (not isinstance(expected_snapshot, str) or
                               not re.fullmatch('[0-9a-f]{64}', expected_snapshot)):
        raise ValueError('Mốc danh sách cần kiểm tra lại không hợp lệ.')
    items = []
    with database() as db:
        db.execute('BEGIN')
        get_project(db, project)
        watches = _watches(db, project)
        rows = db.execute('''
            SELECT n.id AS note_id,n.title AS report_title,s.sid,s.snapshot,
                   a.id AS attempt_id,a.data AS trial_data
            FROM research_notes n JOIN research_sources s ON s.note_id=n.id
            JOIN research_trial_attempts a ON a.note_id=n.id AND a.sid=s.sid
            WHERE n.project_id=?
            ORDER BY n.updated DESC,n.id DESC,CAST(substr(s.sid,2) AS INTEGER),s.sid,a.id DESC
        ''', (project,))
        for _, attempts in groupby(rows, key=lambda row: (row['note_id'], row['sid'])):
            row = next(attempts)
            snapshot = json.loads(row['snapshot'])
            key = source_key(snapshot['url'])
            if not key.startswith('github:'):
                continue
            try:
                repo = releases.repo_slug(key[7:])
            except ValueError:
                continue
            watch = watches.get(repo)
            if not watch:
                continue
            saved, plan = releases._trial_and_plan(chain((row,), attempts))
            if not saved:
                continue
            trial = {name: saved[name] for name in TRIAL_FIELDS}
            trial['attempt_id'] = saved['attempt_id']
            comparison = releases._comparison(watch, trial)
            if comparison['code'] not in ('unknown_version', 'different_version') and not comparison['published_after_trial']:
                continue
            item = dict(note_id=row['note_id'], sid=row['sid'], report_title=row['report_title'],
                title=snapshot['title'], repo=repo, trial=trial, comparison=comparison,
                release={name: watch['release'][name] for name in RELEASE_FIELDS},
                watch={name: watch[name] for name in WATCH_FIELDS})
            if plan:
                item['plan'] = plan
            items.append(item)
    total = len(items)
    snapshot = hashlib.sha256(json.dumps(items, ensure_ascii=False, sort_keys=True,
        separators=(',', ':'), allow_nan=False).encode('utf-8')).hexdigest()
    if offset and expected_snapshot is not None and expected_snapshot != snapshot:
        offset = 0
    end = offset + PAGE_SIZE
    return dict(items=items[offset:end], total=total, offset=offset,
                next_offset=end if end < total else None, snapshot=snapshot, local_only=True)
