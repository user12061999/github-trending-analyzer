"""Validated local trial snapshots and append-only attempt history."""
import json
import math
from datetime import date, datetime, timezone

FIELDS = ('version', 'notes', 'verified', 'outcome', 'tested_at', 'environment', 'measurements')
ENV_FIELDS = ('runtime', 'platform', 'device')
OUTCOMES = {'untried': 'Chưa thử', 'success': 'Thành công', 'partial': 'Thành công một phần',
            'failure': 'Thất bại', 'inconclusive': 'Chưa kết luận'}


def _text(data, key, limit, required=False):
    value = data.get(key, '')
    if not isinstance(value, str) or len(value) > limit or (required and not value.strip()):
        raise ValueError(f'Trường {key} không hợp lệ (tối đa {limit} ký tự).')
    return value.strip()


def environment(value):
    if not isinstance(value, dict):
        raise ValueError('Môi trường thử không hợp lệ.')
    return {key: _text(value, key, 120) for key in ENV_FIELDS}


def measurements(value):
    if not isinstance(value, list) or len(value) > 8:
        raise ValueError('Mỗi lần thử có tối đa 8 số đo.')
    result = []
    for row in value:
        if not isinstance(row, dict):
            raise ValueError('Số đo không hợp lệ.')
        name, unit = _text(row, 'name', 64, True), _text(row, 'unit', 24, True)
        numbers = [row.get(key) for key in ('before', 'after')]
        if any(type(v) not in (int, float) or not 0 <= v <= 10**15 or not math.isfinite(v) for v in numbers):
            raise ValueError('Số đo trước và sau phải là số hữu hạn từ 0 đến 10^15, dùng cùng đơn vị.')
        direction = row.get('direction', 'neutral')
        if not isinstance(direction, str) or direction not in ('lower', 'higher', 'neutral'):
            raise ValueError('Chiều đánh giá số đo không hợp lệ.')
        result.append(dict(name=name, unit=unit, before=numbers[0], after=numbers[1], direction=direction))
    return result


def legacy(data):
    version, notes = data.get('version') or '', data.get('notes') or ''
    verified = bool(data.get('verified'))
    return dict(version=version, notes=notes, verified=verified,
                outcome='inconclusive' if version or notes or verified else 'untried',
                tested_at='', environment={key: '' for key in ENV_FIELDS}, measurements=[])


def normalize(data, old=None):
    if not isinstance(data, dict) or ('verified' in data and type(data['verified']) is not bool):
        raise ValueError('Kết quả thử không hợp lệ.')
    previous = {**legacy(old or {}), **{k: v for k, v in (old or {}).items() if k in FIELDS}}
    merged = {**previous, **data}
    outcome = merged.get('outcome')
    if not isinstance(outcome, str) or outcome not in OUTCOMES:
        raise ValueError('Kết quả phải là chưa thử, thành công, một phần, thất bại hoặc chưa kết luận.')
    tested_at = _text(merged, 'tested_at', 10)
    if tested_at:
        try:
            if date.fromisoformat(tested_at).isoformat() != tested_at:
                raise ValueError()
        except ValueError:
            raise ValueError('Ngày thử phải có định dạng YYYY-MM-DD và là ngày hợp lệ.') from None
    result = dict(version=_text(merged, 'version', 120), notes=_text(merged, 'notes', 6000),
                  verified=bool(merged.get('verified')), outcome=outcome, tested_at=tested_at,
                  environment=environment(merged.get('environment')), measurements=measurements(merged.get('measurements')))
    # Older clients submit only these three fields. Infer an unknown outcome
    # for a new observation, while preserving an explicit untried snapshot
    # when a report is merely renamed or saved again without trial changes.
    legacy_changed = any(key in data and result[key] != previous[key] and result[key]
                         for key in ('version', 'notes', 'verified'))
    if 'outcome' not in data and result['outcome'] == 'untried' and legacy_changed:
        result['outcome'] = 'inconclusive'
    if result['verified'] and not result['notes'] and not result['measurements'] and (
            not previous['verified'] or previous['notes'] or previous['measurements']):
        raise ValueError('Hãy ghi kết quả thử hoặc số đo trước khi xác nhận đã kiểm chứng.')
    if 'new_attempt' in data and type(data['new_attempt']) is not bool:
        raise ValueError('Trạng thái lần thử mới không hợp lệ.')
    if 'base_attempt_id' in data and (type(data['base_attempt_id']) is not int or not 0 <= data['base_attempt_id'] < 2**63):
        raise ValueError('Mốc lịch sử lần thử không hợp lệ.')
    return result


def meaningful(data):
    return bool(data['version'] or data['notes'] or data['verified'] or data['outcome'] != 'untried'
                or data['tested_at'] or any(data['environment'].values()) or data['measurements'])


def ensure_schema(db):
    db.executescript('''CREATE TABLE IF NOT EXISTS research_trial_attempts(
        id INTEGER PRIMARY KEY AUTOINCREMENT, note_id INTEGER NOT NULL, sid TEXT NOT NULL,
        recorded_at TEXT NOT NULL, data TEXT NOT NULL, origin TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS research_trial_by_source ON research_trial_attempts(note_id,sid,id);''')
    if db.execute("SELECT 1 FROM research_state WHERE name='trial_history_v21'").fetchone():
        return
    db.execute('BEGIN IMMEDIATE')
    if not db.execute("SELECT 1 FROM research_state WHERE name='trial_history_v21'").fetchone():
        now = datetime.now(timezone.utc).isoformat(timespec='microseconds')
        for row in db.execute("SELECT id AS note_id,'general' AS sid,version,notes,verified FROM research_notes"):
            snapshot = legacy(dict(row))
            if meaningful(snapshot):
                _insert(db, row['note_id'], row['sid'], snapshot, now, 'legacy')
        for row in db.execute('''SELECT s.note_id,s.sid,s.version,s.notes,s.verified FROM research_sources s
                                JOIN research_notes n ON n.id=s.note_id'''):
            snapshot = legacy(dict(row))
            if meaningful(snapshot):
                _insert(db, row['note_id'], row['sid'], snapshot, now, 'legacy')
        db.execute("INSERT INTO research_state(name,value) VALUES('trial_history_v21','true')")
    db.commit()


def _insert(db, note_id, sid, snapshot, now, origin='user'):
    return db.execute('''INSERT INTO research_trial_attempts(note_id,sid,recorded_at,data,origin)
                         VALUES(?,?,?,?,?)''',
                      (note_id, sid, now, json.dumps(snapshot, ensure_ascii=False, allow_nan=False), origin)).lastrowid


def latest(db, note_id, sid, fallback=None):
    row = db.execute('''SELECT id,recorded_at,data,origin FROM research_trial_attempts
                        WHERE note_id=? AND sid=? ORDER BY id DESC LIMIT 1''', (note_id, sid)).fetchone()
    count = db.execute('SELECT count(*) FROM research_trial_attempts WHERE note_id=? AND sid=?', (note_id, sid)).fetchone()[0]
    return dict(json.loads(row['data']) if row else legacy(fallback or {}),
                attempt_id=row['id'] if row else 0, attempts=count,
                recorded_at=row['recorded_at'] if row else '', origin=row['origin'] if row else '')


def append(db, note_id, sid, value, previous, payload):
    row = db.execute('''SELECT id FROM research_trial_attempts WHERE note_id=? AND sid=?
                        ORDER BY id DESC LIMIT 1''', (note_id, sid)).fetchone()
    current_id = row['id'] if row else 0
    expected = payload.get('base_attempt_id', previous.get('attempt_id', 0))
    if expected != current_id:
        raise ValueError('Lần thử đã được cập nhật ở tab khác. Hãy mở lại báo cáo trước khi lưu.')
    if value == {k: previous[k] for k in FIELDS} and not payload.get('new_attempt'):
        return current_id
    if payload.get('new_attempt') and not meaningful(value):
        raise ValueError('Hãy nhập kết quả, môi trường hoặc số đo cho lần thử mới.')
    return _insert(db, note_id, sid, value, datetime.now(timezone.utc).isoformat(timespec='microseconds'))


def measurement_summary(row):
    delta = row['after'] - row['before']
    percent = delta / row['before'] * 100 if row['before'] else None
    if percent is not None and not math.isfinite(percent):
        percent = None
    return dict(row, delta=delta, percent=percent)


def search_text(db, note_id):
    # Only validated local fields enter the text index. Never forward trials to a provider.
    return ' '.join(r[0] for r in db.execute('SELECT data FROM research_trial_attempts WHERE note_id=?', (note_id,)))


def history(data):
    from src.discovery_workspace import database, get_project, project_id
    project, ident = project_id(data), data.get('id')
    sid, before = data.get('sid'), data.get('before', 2**63-1)
    if type(ident) is not int or not 0 < ident < 2**63 or not isinstance(sid, str):
        raise ValueError('Báo cáo hoặc nguồn thử không hợp lệ.')
    if type(before) is not int or not 0 < before < 2**63:
        raise ValueError('Mốc lịch sử không hợp lệ.')
    with database() as db:
        db.execute('BEGIN')
        get_project(db, project)
        if not db.execute('SELECT 1 FROM research_notes WHERE id=? AND project_id=?', (ident, project)).fetchone():
            raise ValueError('Không tìm thấy báo cáo trong dự án này.')
        if sid != 'general' and not db.execute('SELECT 1 FROM research_sources WHERE note_id=? AND sid=?', (ident, sid)).fetchone():
            raise ValueError('Nguồn thử không có trong báo cáo.')
        rows = db.execute('''SELECT * FROM research_trial_attempts WHERE note_id=? AND sid=? AND id<?
                             ORDER BY id DESC LIMIT 21''', (ident, sid, before)).fetchall()
        items = [dict(json.loads(r['data']), attempt_id=r['id'], recorded_at=r['recorded_at'], origin=r['origin'])
                 for r in rows[:20]]
        total = db.execute('SELECT count(*) FROM research_trial_attempts WHERE note_id=? AND sid=?', (ident, sid)).fetchone()[0]
        return dict(items=items, total=total, next_before=items[-1]['attempt_id'] if len(rows) > 20 else None)
