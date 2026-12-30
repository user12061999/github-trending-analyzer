"""Opt-in Discovery polling for the local dashboard. No AI or paid search adapters."""
import hashlib
import json
import logging
import time
from contextlib import closing

from src import discovery, history_db
from src.discovery_workspace import field, get_project, project_id, source_key


SOURCES = ('github', 'issues', 'docs', 'stackoverflow', 'articles')
MAX_EVENTS = 100
MAX_SEEN = 500
def _config(data):
    kind = data.get('kind')
    if kind == 'release':
        from src.discovery_releases import repo_slug
        return dict(kind='release', repo=repo_slug(data.get('repo')))
    if 'kind' in data:
        raise ValueError('Loại lịch theo dõi không hợp lệ.')
    query = field(data, 'query', 1200, True)
    profile = field(data, 'profile', 600)
    mode, sources = data.get('mode'), data.get('sources')
    if not isinstance(mode, str) or mode not in discovery.MODES:
        raise ValueError('Mức nghiên cứu không hợp lệ.')
    if not isinstance(sources, list) or not sources or any(s not in SOURCES for s in sources):
        raise ValueError('Lịch tự động chỉ hỗ trợ GitHub, Issues, Playworks, Stack Overflow và Hacker News.')
    if len(query) < 3:
        raise ValueError('Nhập ít nhất 3 ký tự để theo dõi.')
    _, luna, _, _ = discovery.plan(query, profile, 1, None, [])
    if not luna and set(sources) == {'docs'}:
        raise ValueError('Hãy thêm nguồn khác cho truy vấn ngoài Playworks.')
    return dict(query=query, profile=profile, sources=sorted(set(sources)), mode=mode)


def _item(row, *, summary=False):
    if not row:
        raise ValueError('Không tìm thấy lịch theo dõi.')
    item = dict(row)
    item.update(json.loads(item.pop('config')))
    item['paused'] = bool(item['paused'])
    item['running'] = item.pop('lease_until') > time.time()
    item['unread'] = min(MAX_EVENTS, item['last_event'] - item['read_through'])
    if 'state' in item:
        state = json.loads(item.pop('state'))
        if item.get('kind') == 'release':
            item['release'] = state.get('release')
            item['last_success'] = state.get('last_success', 0)
        elif not summary:
            item['results'] = state.get('results', [])
        if not summary:
            item['events'] = state.get('events', [])
    return item


def _merge(state, data, completed, seq, now):
    """Compare visible evidence only. A source's first successful check is its baseline."""
    seen = state.setdefault('seen', {})
    known = set(state.get('completed', []))
    events, results, returned = [], [], set()
    for row in data['results']:
        source = row['source']
        if source not in completed:
            continue
        try:
            key = source_key(row['url'])
        except ValueError:
            continue
        if key in returned:
            continue
        returned.add(key)
        results.append(row)
        old = seen.pop(key, {})
        current = old.copy()
        changed = []
        for name, label in [('title', 'Tiêu đề'), ('excerpt', 'Mô tả'), ('readme', 'Trích đoạn README')]:
            value = row.get(name)
            if not value or name == 'readme' and row.get('readme_status') == 'stale':
                continue
            digest = hashlib.sha256(' '.join(value.split()).encode()).hexdigest()
            if name in old and old[name] != digest:
                changed.append(label)
            current[name] = digest
        seen[key] = current
        if source in known and (not old or changed):
            seq += 1
            events.append(dict(id=seq, at=now, row=row, kind='changed' if old else 'new',
                               detail=', '.join(changed) if old else 'Nguồn mới'))
    state['completed'] = sorted(known | completed)
    state['seen'] = dict(list(seen.items())[-MAX_SEEN:])
    # Keep the last good rows of unavailable sources, clearly marked as older.
    for previous in state.get('results', []):
        if previous['source'] not in completed and source_key(previous['url']) not in returned:
            results.append(dict(previous, previous_check=True))
    state['results'] = results[:40]
    state['events'] = (events[::-1] + state.get('events', []))[:MAX_EVENTS]
    return seq


def _require_watch(db, ident, project):
    row = db.execute('SELECT config FROM discovery_watches WHERE id=?', (ident,)).fetchone()
    if not row or json.loads(row['config']).get('project_id', 0) != project:
        raise ValueError('Không tìm thấy lịch trong dự án này.')


def check(ident, *, scheduled=False, project=0):
    # Claim before network I/O. A crash leaves a finite lease, and a late response
    # cannot overwrite a newer claim or re-create a deleted watch.
    now = int(time.time())
    lease = now + 900
    with closing(history_db.get_connection()) as db, db:
        if not scheduled:
            db.execute('BEGIN IMMEDIATE')
            get_project(db, project)
            _require_watch(db, ident, project)
        claimed = db.execute('''UPDATE discovery_watches SET lease_until=?
            WHERE id=? AND lease_until<=? AND (?=0 OR (paused=0 AND next_check<=?))''',
            (lease, ident, now, scheduled, now)).rowcount
        if not claimed:
            if scheduled:
                return
            raise ValueError('Lịch không còn tồn tại hoặc đang được kiểm tra.')
        row = db.execute('SELECT * FROM discovery_watches WHERE id=?', (ident,)).fetchone()
    state, seq = json.loads(row['state']), row['last_event']
    completed = set()
    try:
        config = json.loads(row['config'])
        config.pop('project_id', None)
        if config.get('kind') == 'release':
            from src import discovery_releases
            snapshot = discovery_releases.fetch(config['repo'])
            seq = discovery_releases.merge(state, snapshot, seq, int(time.time()), MAX_EVENTS)
            warning = ''
        else:
            data = discovery.discover(config, completed=completed)
            warning = ' '.join(data['warnings'])
            if completed:
                seq = _merge(state, data, completed, seq, int(time.time()))
            else:
                warning = (warning + ' Đã giữ kết quả trước vì chưa đọc được nguồn.').strip()
    except Exception as exc:
        # Do not expose network exception strings or persist partial state.
        from src.discovery_releases import ReleaseUnavailable
        state, seq = json.loads(row['state']), row['last_event']
        warning = str(exc) if isinstance(exc, ReleaseUnavailable) else (
            'Không kiểm tra được phiên bản. Đã giữ bản ghi thành công trước.' if config.get('kind') == 'release' else
            'Không kiểm tra được truy vấn. Đã giữ kết quả trước.')
    now = int(time.time())
    with closing(history_db.get_connection()) as db, db:
        db.execute('''UPDATE discovery_watches SET state=?,last_event=?,warning=?,last_checked=?,
                      next_check=? + interval_hours*3600,lease_until=0 WHERE id=? AND lease_until=?''',
                   (json.dumps(state, ensure_ascii=False), seq, warning, now, now, ident, lease))


def handle(data):
    action, ident = data['action'], data.get('id')
    project = project_id(data)
    if action not in ('track_list', 'track_add') and (type(ident) is not int or not 0 < ident < 2**63):
        raise ValueError('ID lịch theo dõi không hợp lệ.')
    if action == 'track_check':
        check(ident, project=project)
    with closing(history_db.get_connection()) as db, db:
        db.execute('BEGIN' if action in ('track_list', 'track_get', 'track_check') else 'BEGIN IMMEDIATE')
        get_project(db, project)
        if action == 'track_list':
            items = [_item(r, summary=True) for r in db.execute('SELECT * FROM discovery_watches ORDER BY id DESC')]
            items = [item for item in items if item.get('project_id', 0) == project]
            return dict(items=items, unread=sum(i['unread'] for i in items))
        if action != 'track_add':
            _require_watch(db, ident, project)
        if action == 'track_add':
            interval = data.get('interval_hours')
            if type(interval) is not int or interval not in (6, 24, 168):
                raise ValueError('Chọn chu kỳ 6 giờ, 1 ngày hoặc 1 tuần.')
            # Keep the original JSON byte-for-byte for legacy UNIQUE(config) checks.
            settings = _config(data)
            if project:
                settings['project_id'] = project
            config = json.dumps(settings, ensure_ascii=False)
            if db.execute('SELECT count(*) FROM discovery_watches').fetchone()[0] >= 20:
                raise ValueError('Tối đa 20 lịch theo dõi. Hãy xóa lịch không cần thiết.')
            added = db.execute('''INSERT OR IGNORE INTO discovery_watches(config,interval_hours,next_check)
                                  VALUES(?,?,?)''', (config, interval, int(time.time())))
            if not added.rowcount:
                raise ValueError('Đã có lịch cho repo này trong dự án.' if settings.get('kind') == 'release' else
                                 'Đã có lịch cho truy vấn, hồ sơ và nguồn này.')
            ident = added.lastrowid
        elif action == 'track_pause':
            paused = data.get('paused')
            if type(paused) is not bool:
                raise ValueError('Trạng thái tạm dừng không hợp lệ.')
            db.execute('UPDATE discovery_watches SET paused=? WHERE id=?', (paused, ident))
        elif action == 'track_read':
            through = data.get('through')
            if type(through) is not int or not 0 <= through < 2**63:
                raise ValueError('Mốc đã đọc không hợp lệ.')
            db.execute('''UPDATE discovery_watches SET read_through=max(read_through,min(last_event,?))
                          WHERE id=?''', (through, ident))
        elif action == 'track_delete':
            db.execute('DELETE FROM discovery_watches WHERE id=?', (ident,))
            return {'deleted': ident}
        elif action not in ('track_check', 'track_get'):
            raise ValueError('Thao tác theo dõi không hợp lệ.')
        return {'item': _item(db.execute('SELECT * FROM discovery_watches WHERE id=?', (ident,)).fetchone())}


def worker(stop):
    """One scheduled Discovery operation at a time, only while --serve is running."""
    while not stop.is_set():
        try:
            with closing(history_db.get_connection()) as db:
                now = int(time.time())
                due = db.execute('''SELECT id FROM discovery_watches WHERE paused=0 AND next_check<=?
                                    AND lease_until<=? ORDER BY next_check,id''', (now, now)).fetchall()
            for row in due:
                if stop.is_set():
                    return
                check(row['id'], scheduled=True)
        except Exception:
            logging.exception('Không đọc được lịch Discovery trên máy này.')
        stop.wait(30)
