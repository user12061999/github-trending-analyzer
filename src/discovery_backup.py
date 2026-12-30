"""Portable, validated single-project backups without provider or global settings."""
import json
import re
import unicodedata
from datetime import date, datetime, timezone

from src import discovery, discovery_tracking as tracking, discovery_trials as trials
from src import discovery_workspace as workspace


MAX_BYTES = 20 * 1024 * 1024
MAX_REPORTS = 5000
MAX_ATTEMPTS = 100000
MAX_SAVED = 5000
MAX_FOLLOW = 1000
FORMAT = 'github-trending-project'
VERSION = 2
EXCLUSIONS = ['Bookmark Trending dùng chung', 'Lịch sử phân tích Trending và dữ liệu dự án khác',
              'Cache, tệp cấu hình server và biến môi trường', 'Khóa API và thiết lập AI']
_PROJECT = {'id', 'name', 'profile', 'goal', 'constraints', 'archived'}
_SNAPSHOT = {'id', 'title', 'url', 'group', 'source', 'excerpt', 'readme', 'readme_status', 'next_step', 'compatibility'}
_TRIAL = set(trials.FIELDS)
_ROW_TEXT = dict(title=200, url=2048, source=40, excerpt=1000, readme=1000, group=120,
                 compatibility=250, next_step=500, note=550, via=1200, topics=1000,
                 evidence=200, updated=10, readme_status=20)
_ROW_BOOL = ('fresh', 'previous_check', 'readme_only')
_CONFIG = {'query', 'mode', 'sources', 'use', 'profile', 'seen'}


def _fail(message='Bản sao lưu dự án không hợp lệ.'):
    raise ValueError(message)


def _object(value, allowed, required=None):
    if not isinstance(value, dict) or value.keys() - set(allowed) or set(required or ()) - value.keys():
        _fail()
    return value


def _list(value, limit):
    if not isinstance(value, list) or len(value) > limit:
        _fail('Bản sao lưu vượt giới hạn số mục hoặc có danh sách không hợp lệ.')
    return value


def _text(value, limit, required=False):
    if not isinstance(value, str) or len(value) > limit or (required and not value.strip()):
        _fail('Bản sao lưu có trường văn bản không hợp lệ.')
    try:
        value.encode('utf-8')
    except UnicodeEncodeError:
        _fail('Bản sao lưu có ký tự Unicode không hợp lệ.')
    return value


def _int(value, minimum=0, maximum=2**63-1):
    if type(value) is not int or not minimum <= value <= maximum:
        _fail('Bản sao lưu có số nguyên không hợp lệ.')
    return value


def _bool(value):
    if type(value) is not bool:
        _fail()
    return value


def _url(value, optional=False):
    value = _text(value, 2048, not optional)
    if value or not optional:
        workspace.source_key(value)
    return value


def _time(value, utc=False):
    value = _text(value, 64, True)
    try:
        parsed = datetime.fromisoformat(value)
        if utc and (parsed.utcoffset() is None or parsed.utcoffset().total_seconds()):
            _fail()
    except (ValueError, OverflowError):
        _fail('Bản sao lưu có thời điểm không hợp lệ.')
    return value


def _dumps(value):
    try:
        return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
    except (ValueError, TypeError, OverflowError, RecursionError):
        _fail('Bản sao lưu phải chứa dữ liệu JSON hữu hạn hợp lệ.')


def _browser_expansion(value):
    if isinstance(value, dict):
        return sum(_browser_expansion(child) for child in value.values())
    if isinstance(value, list):
        return sum(_browser_expansion(child) for child in value)
    # JSON.stringify uses decimal notation here (1e-06 becomes 0.000001),
    # requiring at most three more bytes than Python's JSON representation.
    return 3 if type(value) is float and 1e-6 <= abs(value) < 1e-4 else 0


def _size(value, reserve=0, browser=False):
    try:
        length = len(_dumps(value).encode('utf-8'))
        if browser:
            length += _browser_expansion(value)
        if length + reserve > MAX_BYTES:
            _fail('Bản sao lưu tối đa 20 MiB.')
    except UnicodeEncodeError:
        _fail('Bản sao lưu có ký tự Unicode không hợp lệ.')
    return length


def _trial(value):
    _object(value, _TRIAL, _TRIAL)
    _object(value['environment'], trials.ENV_FIELDS, trials.ENV_FIELDS)
    for metric in _list(value['measurements'], 8):
        _object(metric, {'name', 'unit', 'before', 'after', 'direction'},
                {'name', 'unit', 'before', 'after', 'direction'})
    # Existing legacy observations can be verified without written evidence.
    trials.normalize(value, value)
    return json.loads(_dumps(value))


def _snapshot(value, sid):
    _object(value, _SNAPSHOT, {'id', 'title', 'url'})
    if value['id'] != sid:
        _fail('Mã nguồn trong bản sao lưu không liên tục.')
    result = dict(id=sid, title=_text(value['title'], 200, True), url=_url(value['url']))
    for key, limit in [('group', 120), ('source', 40), ('excerpt', 1000), ('readme', 1000),
                       ('readme_status', 20), ('next_step', 500), ('compatibility', 250)]:
        result[key] = _text(value.get(key, ''), limit)
    if result['source'] not in ('', 'trending', *discovery.SOURCES):
        _fail('Nguồn trong bản sao lưu không hợp lệ.')
    return result


def _row(value):
    # Only public Discovery evidence is portable; drop unknown row metadata.
    if not isinstance(value, dict):
        _fail()
    result = {}
    for key, limit in _ROW_TEXT.items():
        if key in value:
            result[key] = _text(value[key], limit, key in ('title', 'url', 'source'))
    if not {'title', 'url', 'source'} <= result.keys():
        _fail('Mục Discovery thiếu tiêu đề, URL hoặc nguồn.')
    _url(result['url'])
    if result['source'] not in ('trending', *discovery.SOURCES):
        _fail('Nguồn Discovery không hợp lệ.')
    if result.get('updated'):
        try:
            if date.fromisoformat(result['updated']).isoformat() != result['updated']:
                _fail()
        except ValueError:
            _fail('Ngày cập nhật nguồn không hợp lệ.')
    for key in _ROW_BOOL:
        if key in value:
            result[key] = _bool(value[key])
    for key in ('stars', 'score'):
        if key in value:
            result[key] = None if value[key] is None and key == 'stars' else _int(value[key], maximum=2**53-1)
    for key in ('matched', 'readme_matches'):
        if key in value:
            result[key] = [_text(text, 120, True) for text in _list(value[key], 256)]
    if 'points' in value:
        result['points'] = [_int(point, maximum=100) for point in _list(value['points'], 6)]
        if len(result['points']) != 6:
            _fail()
    result.setdefault('excerpt', '')
    result.setdefault('group', 'Khác')
    result.setdefault('matched', [])
    result.setdefault('compatibility', '')
    return result


def _browser_config(value):
    _object(value, _CONFIG, {'query', 'mode', 'sources'})
    query = _text(value['query'], 1200, True)
    if len(query.strip()) < 3 or not isinstance(value['mode'], str) or value['mode'] not in discovery.MODES:
        _fail('Truy vấn trình duyệt không hợp lệ.')
    sources = _list(value['sources'], len(discovery.SOURCES))
    if not sources or any(not isinstance(source, str) or source not in discovery.SOURCES for source in sources):
        _fail('Nguồn của truy vấn trình duyệt không hợp lệ.')
    if len(set(sources)) != len(sources):
        _fail('Nguồn của truy vấn bị trùng.')
    profile = _text(value.get('profile', ''), 600)
    return dict(query=query, mode=value['mode'], sources=list(sources), profile=profile,
                use=_bool(value.get('use', bool(profile))),
                seen=[_url(url) for url in _list(value.get('seen', []), 300)])


def _browser(value):
    _object(value, {'saved', 'history', 'follow', 'profile'})
    saved = [_row(row) for row in _list(value.get('saved', []), MAX_SAVED)]
    keys = [workspace.source_key(row['url']) for row in saved]
    if len(set(keys)) != len(keys):
        _fail('Danh sách lưu trên trình duyệt có nguồn trùng nhau.')
    return dict(saved=saved, history=[_browser_config(row) for row in _list(value.get('history', []), 20)],
                follow=[_browser_config(row) for row in _list(value.get('follow', []), MAX_FOLLOW)],
                profile=_text(value.get('profile', ''), 600))


def _project(value):
    _object(value, _PROJECT, _PROJECT)
    return dict(id=_int(value['id']), name=_text(value['name'], 80, True),
                profile=_text(value['profile'], 600), goal=_text(value['goal'], 600),
                constraints=_text(value['constraints'], 600), archived=_bool(value['archived']))


def _report(value, attempt_ids):
    fields = {'id', 'title', 'body', 'url', 'updated', 'trial', 'sources', 'attempts'}
    _object(value, fields, fields)
    result = dict(id=_int(value['id'], 1), title=_text(value['title'], 1200, True),
                  body=_text(value['body'], 64000, True), url=_url(value['url'], True),
                  updated=_time(value['updated']), trial=_trial(value['trial']), sources=[], attempts=[])
    source_keys = set()
    for index, source in enumerate(_list(value['sources'], 12), 1):
        _object(source, {'snapshot', 'trial'}, {'snapshot', 'trial'})
        snapshot = _snapshot(source['snapshot'], f'S{index}')
        key = workspace.source_key(snapshot['url'])
        if key in source_keys:
            _fail('Báo cáo có nguồn trùng nhau.')
        source_keys.add(key)
        result['sources'].append(dict(snapshot=snapshot, trial=_trial(source['trial'])))
    sids = {source['snapshot']['id'] for source in result['sources']}
    if sids and set(re.findall(r'\[([sS]\d+)\]', result['body'])) - sids:
        _fail('Báo cáo tham chiếu mã nguồn không tồn tại.')
    latest = {}
    previous_id = 0
    for attempt in _list(value['attempts'], MAX_ATTEMPTS):
        fields = {'id', 'sid', 'recorded_at', 'origin', 'data'}
        _object(attempt, fields, fields)
        ident = _int(attempt['id'], 1)
        sid = attempt['sid']
        if ident in attempt_ids or ident <= previous_id or not isinstance(sid, str) or sid not in sids | {'general'}:
            _fail('Quan hệ hoặc thứ tự lịch sử thử không hợp lệ.')
        attempt_ids.add(ident)
        if len(attempt_ids) > MAX_ATTEMPTS:
            _fail('Bản sao lưu có quá nhiều lần thử.')
        previous_id = ident
        if attempt['origin'] not in ('legacy', 'user'):
            _fail('Nguồn gốc lần thử không hợp lệ.')
        item = dict(id=ident, sid=sid, recorded_at=_time(attempt['recorded_at'], True),
                    origin=attempt['origin'], data=_trial(attempt['data']))
        result['attempts'].append(item)
        latest[sid] = item['data']
    states = {'general': result['trial'], **{source['snapshot']['id']: source['trial'] for source in result['sources']}}
    for sid, state in states.items():
        if state != latest.get(sid, trials.legacy({})):
            _fail('Kết quả hiện tại không khớp lịch sử lần thử.')
    return result


def _watch_state(value, config_sources, last_event):
    _object(value, {'seen', 'completed', 'results', 'events'})
    completed = _list(value.get('completed', []), len(tracking.SOURCES))
    if any(not isinstance(source, str) or source not in config_sources for source in completed) or len(set(completed)) != len(completed):
        _fail('Nguồn đã kiểm tra không khớp lịch.')
    raw_seen = value.get('seen', {})
    if not isinstance(raw_seen, dict) or len(raw_seen) > tracking.MAX_SEEN:
        _fail()
    seen = {}
    for key, digest in raw_seen.items():
        if not isinstance(key, str):
            _fail()
        link = 'https://github.com/' + key[7:] if key.startswith('github:') else key
        if workspace.source_key(_url(link)) != key:
            _fail('URL đã theo dõi không hợp lệ.')
        _object(digest, {'title', 'excerpt', 'readme'})
        if any(not isinstance(text, str) or not re.fullmatch('[0-9a-f]{64}', text) for text in digest.values()):
            _fail('Dấu vết thay đổi của lịch không hợp lệ.')
        seen[key] = dict(digest)
    results = [_row(row) for row in _list(value.get('results', []), 40)]
    if any(row['source'] not in config_sources for row in results):
        _fail('Kết quả của lịch tham chiếu nguồn không được chọn.')
    events, previous_id = [], 2**63
    for event in _list(value.get('events', []), tracking.MAX_EVENTS):
        fields = {'id', 'at', 'row', 'kind', 'detail'}
        _object(event, fields, fields)
        ident = _int(event['id'], 1, last_event)
        if ident >= previous_id or event['kind'] not in ('new', 'changed'):
            _fail('Thứ tự sự kiện của lịch không hợp lệ.')
        previous_id = ident
        row = _row(event['row'])
        if row['source'] not in config_sources:
            _fail('Sự kiện của lịch tham chiếu nguồn không được chọn.')
        events.append(dict(id=ident, at=_int(event['at']), row=row, kind=event['kind'],
                           detail=_text(event['detail'], 300)))
    if bool(last_event) != bool(events) or (events and events[0]['id'] != last_event):
        _fail('Mốc sự kiện không khớp lịch sử của lịch.')
    return dict(seen=seen, completed=list(completed), results=results, events=events)


def _watch(value, project, version):
    fields = {'id', 'config', 'interval_hours', 'paused', 'next_check', 'last_checked', 'lease_until',
              'warning', 'state', 'last_event', 'read_through'}
    _object(value, fields, fields)
    config = value['config']
    if isinstance(config, dict) and config.get('kind') == 'release':
        if version < 2:
            _fail('Bản sao lưu phiên bản 1 không hỗ trợ lịch theo dõi release.')
        from src import discovery_releases as releases
        _object(config, {'kind', 'repo', 'project_id'}, {'kind', 'repo'})
        settings = dict(kind='release', repo=releases.repo_slug(config['repo']))
    else:
        _object(config, {'query', 'profile', 'sources', 'mode', 'project_id'},
                {'query', 'profile', 'sources', 'mode'})
        # Query configuration validation is entirely local.
        settings = tracking._config(config)
        if len(settings['sources']) != len(config['sources']):
            _fail('Nguồn của lịch bị trùng.')
    if _int(config.get('project_id', 0)) != project:
        _fail('Lịch theo dõi thuộc dự án khác.')
    _int(value['interval_hours'])
    if value['interval_hours'] not in (6, 24, 168):
        _fail('Chu kỳ lịch không hợp lệ.')
    settings['project_id'] = project
    last_event = _int(value['last_event'])
    state = (releases.validate_state(value['state'], settings['repo'], last_event)
             if settings.get('kind') == 'release' else
             _watch_state(value['state'], set(settings['sources']), last_event))
    return dict(id=_int(value['id'], 1), config=settings, interval_hours=value['interval_hours'],
                paused=_bool(value['paused']), next_check=_int(value['next_check']),
                last_checked=None if value['last_checked'] is None else _int(value['last_checked']),
                lease_until=_int(value['lease_until']), warning=_text(value['warning'], 6000),
                state=state,
                last_event=last_event, read_through=_int(value['read_through'], maximum=last_event))


def _validate(value):
    _size(value)
    fields = {'format', 'version', 'created_at', 'project', 'reports', 'watches', 'browser'}
    _object(value, fields, fields)
    if value['format'] != FORMAT or type(value['version']) is not int or value['version'] not in (1, VERSION):
        _fail('Định dạng hoặc phiên bản bản sao lưu chưa được hỗ trợ.')
    project = _project(value['project'])
    attempts = set()
    reports = [_report(report, attempts) for report in _list(value['reports'], MAX_REPORTS)]
    if len({report['id'] for report in reports}) != len(reports):
        _fail('ID báo cáo trong bản sao lưu bị trùng.')
    watches = [_watch(watch, project['id'], value['version']) for watch in _list(value['watches'], 20)]
    if len({watch['id'] for watch in watches}) != len(watches) or len({_dumps(watch['config']) for watch in watches}) != len(watches):
        _fail('Lịch theo dõi trong bản sao lưu bị trùng.')
    return dict(format=FORMAT, version=value['version'], created_at=_time(value['created_at'], True),
                project=project, reports=reports, watches=watches, browser=_browser(value['browser']))


def _summary(backup):
    browser = backup['browser']
    return dict(reports=len(backup['reports']), sources=sum(len(report['sources']) for report in backup['reports']),
                attempts=sum(len(report['attempts']) for report in backup['reports']), watches=len(backup['watches']),
                events=sum(len(watch['state'].get('events', [])) for watch in backup['watches']),
                saved=len(browser['saved']), history=len(browser['history']), follow=len(browser['follow']),
                profile=bool(browser['profile']), exclusions=list(EXCLUSIONS))


def _export(data):
    project = workspace.project_id(data)
    browser = _browser(data.get('browser', {}))
    reports, watches = [], []
    with workspace.database() as db:
        db.execute('BEGIN')
        context = workspace.get_project(db, project)
        context['archived'] = bool(context['archived'])
        if db.execute('SELECT count(*) FROM research_notes WHERE project_id=?', (project,)).fetchone()[0] > MAX_REPORTS:
            _fail('Dự án có quá nhiều báo cáo để sao lưu trong một tệp.')
        count = db.execute('''SELECT count(*) FROM research_trial_attempts a JOIN research_notes n ON n.id=a.note_id
                              WHERE n.project_id=?''', (project,)).fetchone()[0]
        if count > MAX_ATTEMPTS:
            _fail('Dự án có quá nhiều lần thử để sao lưu trong một tệp.')
        created_at = datetime.now(timezone.utc).isoformat()
        used = _size(dict(format=FORMAT, version=VERSION, created_at=created_at,
                          project=context, reports=[], watches=[], browser=browser), reserve=2048, browser=True)

        def charge(value, separator=False):
            nonlocal used
            used += _size(value, browser=True) + int(separator)
            if used + 2048 > MAX_BYTES:
                _fail('Bản sao lưu tối đa 20 MiB.')

        for row in db.execute('SELECT * FROM research_notes WHERE project_id=? ORDER BY id', (project,)):
            ident = row['id']
            state = trials.latest(db, ident, 'general', dict(row))
            report = dict(id=ident, title=row['title'], body=row['body'], url=row['url'] or '', updated=row['updated'],
                          trial={key: state[key] for key in trials.FIELDS}, sources=[], attempts=[])
            charge(report, bool(reports))
            for source in db.execute('SELECT * FROM research_sources WHERE note_id=? ORDER BY length(sid),sid', (ident,)):
                state = trials.latest(db, ident, source['sid'], dict(source))
                item = dict(snapshot=json.loads(source['snapshot']), trial={key: state[key] for key in trials.FIELDS})
                charge(item, bool(report['sources']))
                report['sources'].append(item)
            for attempt in db.execute('SELECT * FROM research_trial_attempts WHERE note_id=? ORDER BY id', (ident,)):
                item = dict(id=attempt['id'], sid=attempt['sid'], recorded_at=attempt['recorded_at'],
                            origin=attempt['origin'], data=json.loads(attempt['data']))
                charge(item, bool(report['attempts']))
                report['attempts'].append(item)
            reports.append(report)
        for row in db.execute('SELECT * FROM discovery_watches ORDER BY id'):
            config = json.loads(row['config'])
            if config.get('project_id', 0) == project:
                item = dict(row, config=config, state=json.loads(row['state']), paused=bool(row['paused']))
                charge(item, bool(watches))
                watches.append(item)
    backup = _validate(dict(format=FORMAT, version=VERSION, created_at=created_at,
                            project=context, reports=reports, watches=watches, browser=browser))
    # Leave space for the import request's action/name wrapper.
    _size(backup, reserve=2048, browser=True)
    return dict(backup=backup, summary=_summary(backup))


def _restore(backup, name):
    name = _text(name, 80, True).strip()
    key = ' '.join(unicodedata.normalize('NFC', name).casefold().split())
    if key == 'chung':
        _fail('Hãy chọn tên mới cho dự án nhận bản sao lưu.')
    with workspace.database() as db:
        db.execute('BEGIN IMMEDIATE')
        if db.execute('SELECT 1 FROM research_projects WHERE name_key=?', (key,)).fetchone():
            _fail('Tên dự án đã được dùng. Hãy chọn tên khác.')
        if db.execute('SELECT count(*) FROM discovery_watches').fetchone()[0] + len(backup['watches']) > 20:
            _fail('Khôi phục sẽ vượt quá 20 lịch theo dõi. Hãy xóa lịch không cần thiết rồi thử lại.')
        project = backup['project']
        profile = project['profile'] or (backup['browser']['profile'] if project['id'] == 0 else '')
        ident = db.execute('''INSERT INTO research_projects(name,name_key,profile,goal,constraints_text,archived)
                              VALUES(?,?,?,?,?,0)''',
                           (name, key, profile, project['goal'], project['constraints'])).lastrowid
        note_ids = {}
        for report in sorted(backup['reports'], key=lambda report: report['id']):
            state = report['trial']
            note_id = db.execute('''INSERT INTO research_notes(title,body,url,version,notes,verified,updated,embedding,model,project_id)
                                   VALUES(?,?,?,?,?,?,?,'','',?)''',
                                (report['title'], report['body'], report['url'], state['version'], state['notes'],
                                 state['verified'], report['updated'], ident)).lastrowid
            note_ids[report['id']] = note_id
            for source in report['sources']:
                snapshot, state = source['snapshot'], source['trial']
                db.execute('''INSERT INTO research_sources(note_id,sid,source_key,snapshot,version,notes,verified)
                              VALUES(?,?,?,?,?,?,?)''',
                           (note_id, snapshot['id'], workspace.source_key(snapshot['url']), _dumps(snapshot),
                            state['version'], state['notes'], state['verified']))
        # Preserve ordering across reports too: recommendations compare IDs.
        attempts = [(report['id'], attempt) for report in backup['reports'] for attempt in report['attempts']]
        for note, attempt in sorted(attempts, key=lambda pair: pair[1]['id']):
            trials._insert(db, note_ids[note], attempt['sid'], attempt['data'], attempt['recorded_at'], attempt['origin'])
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='research_index'").fetchone():
            for report in backup['reports']:
                content = [report['title'], report['body'], report['url']]
                for source in report['sources']:
                    snapshot = source['snapshot']
                    content.extend([snapshot['title'], snapshot['url'], snapshot['excerpt'], snapshot['readme']])
                content.append(trials.search_text(db, note_ids[report['id']]))
                db.execute('INSERT INTO research_index(rowid,content) VALUES(?,?)',
                           (note_ids[report['id']], discovery.fold(' '.join(content))))
        for watch in backup['watches']:
            config = dict(watch['config'], project_id=ident)
            # Match track_add's serialization: UNIQUE(config) compares JSON text.
            stored_config = json.dumps(config, ensure_ascii=False)
            db.execute('''INSERT INTO discovery_watches(config,interval_hours,paused,next_check,last_checked,lease_until,
                          warning,state,last_event,read_through) VALUES(?,?,1,?,?,0,?,?,?,?)''',
                       (stored_config, watch['interval_hours'], watch['next_check'], watch['last_checked'],
                        watch['warning'], _dumps(watch['state']), watch['last_event'], watch['read_through']))
        return dict(item=workspace.get_project(db, ident), summary=_summary(backup), browser=backup['browser'])


def handle(data):
    if not isinstance(data, dict):
        _fail('Yêu cầu sao lưu phải là một đối tượng JSON.')
    action = data.get('action')
    if action == 'backup_export':
        return _export(data)
    if action not in ('backup_preview', 'backup_import'):
        _fail('Thao tác sao lưu không hợp lệ.')
    backup = _validate(data.get('backup'))
    if action == 'backup_preview':
        return dict(summary=_summary(backup), project=backup['project'], browser=backup['browser'])
    return _restore(backup, data.get('name'))
