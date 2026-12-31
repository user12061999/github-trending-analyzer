"""Fresh GitHub release observations and cautious comparisons with saved trials."""
import hashlib
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime

from src import discovery_trials as trials
from src.discovery_workspace import database, field, get_project, project_id, source_key
from src.scraper import get_ssl_context, urlopen_with_retry


MAX_BODY = 8000
MAX_RESPONSE = 2_000_000
MAX_EVENTS = 100
SNAPSHOT_FIELDS = {'tag', 'name', 'url', 'published_at', 'body', 'body_sha256', 'body_truncated'}


class ReleaseUnavailable(ValueError):
    """A safe diagnostic that never includes response bodies or credentials."""


def repo_slug(value):
    if not isinstance(value, str) or not re.fullmatch(
            r'[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,37}[a-zA-Z0-9])?/[a-zA-Z0-9_.-]{1,100}', value):
        raise ValueError('Repo phải có dạng owner/repo hợp lệ trên GitHub.')
    if value.split('/')[1] in ('.', '..'):
        raise ValueError('Tên repo GitHub không hợp lệ.')
    return value.lower()


def _object(value, allowed, required=None):
    if not isinstance(value, dict) or value.keys() - allowed or (required or set()) - value.keys():
        raise ValueError('Dữ liệu theo dõi phiên bản không hợp lệ.')
    return value


def _integer(value, minimum=0):
    if type(value) is not int or not minimum <= value < 2**63:
        raise ValueError('Mốc theo dõi phiên bản không hợp lệ.')
    return value


def _text(value, maximum, required=False):
    if not isinstance(value, str) or len(value) > maximum or (required and not value.strip()):
        raise ValueError('Nội dung phiên bản không hợp lệ hoặc vượt giới hạn.')
    try:
        value.encode('utf-8')
    except UnicodeEncodeError:
        raise ValueError('Nội dung phiên bản chứa ký tự không hợp lệ.') from None
    return value


def _published(value):
    _text(value, 40)
    if value:
        try:
            parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
            if parsed.utcoffset() is None:
                raise ValueError()
        except ValueError:
            raise ValueError('Ngày phát hành phải có thời gian và múi giờ hợp lệ.') from None
    return value


def validate_snapshot(value, repo):
    """Validate the portable bounded snapshot; full notes never enter the backup."""
    repo = repo_slug(repo)
    _object(value, SNAPSHOT_FIELDS, SNAPSHOT_FIELDS)
    tag = _text(value['tag'], 256, True)
    if re.search(r'[\x00-\x20\x7f]', tag):
        raise ValueError('Tag phát hành không hợp lệ.')
    name = _text(value['name'], 256, True)
    url = 'https://github.com/' + repo + '/releases/tag/' + urllib.parse.quote(tag, safe='')
    if value['url'] != url:
        raise ValueError('Link phát hành không khớp repo và tag.')
    body = _text(value['body'], MAX_BODY)
    digest = value['body_sha256']
    if not isinstance(digest, str) or not re.fullmatch('[0-9a-f]{64}', digest):
        raise ValueError('Dấu vết ghi chú phát hành không hợp lệ.')
    truncated = value['body_truncated']
    if type(truncated) is not bool or (truncated and len(body) != MAX_BODY):
        raise ValueError('Trạng thái rút gọn ghi chú phát hành không hợp lệ.')
    if not truncated and hashlib.sha256(body.encode('utf-8')).hexdigest() != digest:
        raise ValueError('Dấu vết ghi chú phát hành không khớp nội dung.')
    return dict(tag=tag, name=name, url=url, published_at=_published(value['published_at']),
                body=body, body_sha256=digest, body_truncated=truncated)


def validate_state(value, repo, last_event):
    """Validate release state for backups, including its monotonic event cursor."""
    _integer(last_event)
    _object(value, {'release', 'last_success', 'events'})
    snapshot = value.get('release')
    if snapshot is not None:
        snapshot = validate_snapshot(snapshot, repo)
    last_success = _integer(value.get('last_success', 0))
    if bool(snapshot) != bool(last_success):
        raise ValueError('Mốc kiểm tra thành công không khớp bản phát hành.')
    raw_events = value.get('events', [])
    if not isinstance(raw_events, list) or len(raw_events) > MAX_EVENTS:
        raise ValueError('Lịch sử phát hành vượt giới hạn.')
    events, previous_id = [], 2**63
    for event in raw_events:
        fields = {'id', 'at', 'kind', 'detail', 'release'}
        _object(event, fields, fields)
        ident = _integer(event['id'], 1)
        if ident >= previous_id or ident > last_event or event['kind'] != 'release_changed':
            raise ValueError('Thứ tự sự kiện phát hành không hợp lệ.')
        previous_id = ident
        events.append(dict(id=ident, at=_integer(event['at'], 1), kind='release_changed',
                           detail=_text(event['detail'], 300, True),
                           release=validate_snapshot(event['release'], repo)))
    if bool(last_event) != bool(events) or (events and events[0]['id'] != last_event) or (events and not snapshot):
        raise ValueError('Mốc sự kiện phát hành không khớp lịch sử.')
    return dict(release=snapshot, last_success=last_success, events=events)


def fetch(repo):
    """Fetch /releases/latest fresh. No tags, prereleases, cached fallback or AI."""
    repo = repo_slug(repo)
    headers = {'User-Agent': 'GitHubTrendingAnalyzer/2.3', 'Accept': 'application/vnd.github+json',
               'Cache-Control': 'no-cache'}
    token = os.getenv('GITHUB_TOKEN')
    if token:
        headers['Authorization'] = 'Bearer ' + token
    request = urllib.request.Request('https://api.github.com/repos/' + repo + '/releases/latest', headers=headers)
    try:
        with urlopen_with_retry(request, timeout=8, context=get_ssl_context(), retries=1,
                                backoff_seconds=0.3, opener=urllib.request.urlopen) as response:
            if response.status != 200:
                raise ValueError()
            raw_bytes = response.read(MAX_RESPONSE + 1)
            if len(raw_bytes) > MAX_RESPONSE:
                raise ValueError()
        raw = json.loads(raw_bytes)
        if not isinstance(raw, dict) or raw.get('draft') is not False or raw.get('prerelease') is not False:
            raise ValueError()
        tag = _text(raw.get('tag_name'), 256, True)
        body = raw.get('body')
        if body is None:
            body = ''
        if not isinstance(body, str):
            raise ValueError()
        name, published_at = raw.get('name'), raw.get('published_at')
        if name is not None and not isinstance(name, str):
            raise ValueError()
        if published_at is not None and not isinstance(published_at, str):
            raise ValueError()
        snapshot = dict(tag=tag, name=name or tag,
            url='https://github.com/' + repo + '/releases/tag/' + urllib.parse.quote(tag, safe=''),
            published_at=published_at or '', body=body[:MAX_BODY],
            body_sha256=hashlib.sha256(body.encode('utf-8')).hexdigest(), body_truncated=len(body) > MAX_BODY)
        return validate_snapshot(snapshot, repo)
    except urllib.error.HTTPError as exc:
        exc.close()
        if exc.code == 404:
            message = 'GitHub chưa trả bản phát hành ổn định hoặc repo không truy cập được (HTTP 404). '
        elif exc.code in (403, 429):
            message = 'GitHub đang giới hạn hoặc từ chối truy cập (HTTP %s). ' % exc.code
        else:
            message = 'Không đọc được bản phát hành từ GitHub (HTTP %s). ' % exc.code
        raise ReleaseUnavailable(message + 'Đã giữ bản ghi thành công trước; sẽ thử lại theo lịch.') from None
    except (OSError, ValueError, TypeError, UnicodeError, RecursionError):
        raise ReleaseUnavailable('Không xác nhận được bản phát hành ổn định từ GitHub. '
                                 'Đã giữ bản ghi thành công trước; sẽ thử lại theo lịch.') from None


def merge(state, snapshot, seq, now, max_events=MAX_EVENTS):
    old = state.get('release')
    changes = []
    if old:
        if old['tag'] != snapshot['tag']:
            changes.append('Tag khác với lần kiểm tra trước')
        if old['body_sha256'] != snapshot['body_sha256']:
            changes.append('Ghi chú phát hành đã đổi')
    events = state.get('events', [])
    if changes:
        seq += 1
        events = [dict(id=seq, at=now, kind='release_changed', detail=' · '.join(changes), release=snapshot), *events]
    state.update(release=snapshot, last_success=now, events=events[:max_events])
    return seq


def _trial_and_plan(rows):
    """Read one source newest first. Only the current editor record can be resumed."""
    plan = None
    for index, row in enumerate(rows):
        saved = json.loads(row['trial_data'])
        if saved['outcome'] != 'untried':
            return dict(saved, attempt_id=row['attempt_id']), plan
        if index == 0 and trials.meaningful(saved):
            plan = dict(attempt_id=row['attempt_id'], version=saved['version'])
    return None, plan


def _comparison(watch, trial):
    after = False
    if not watch:
        code, message = 'unwatched', 'Chưa bật theo dõi phiên bản cho repo này trong dự án.'
    elif not watch['release']:
        code, message = 'pending', 'Chưa có lần kiểm tra phát hành thành công để đối chiếu.'
    else:
        release = watch['release']
        if not trial['attempt_id']:
            code, message = 'no_result', 'Chưa có kết quả thử để đối chiếu với release đã lưu.'
        elif not trial['version']:
            code, message = 'unknown_version', 'Chưa ghi phiên bản đã thử; chưa thể đối chiếu với tag phát hành.'
        elif trial['version'] == release['tag']:
            code, message = 'same_version', 'Phiên bản đã ghi trùng chính xác tag ở lần kiểm tra thành công gần nhất.'
        else:
            code, message = 'different_version', ('Tag ở lần kiểm tra thành công gần nhất khác phiên bản đã ghi. '
                'Đây là đối chiếu văn bản; chưa kết luận bản nào mới hơn hoặc tương thích.')
        if release['published_at'] and trial['tested_at']:
            # Compare complete calendar days: a date alone cannot establish order within that day.
            after = datetime.fromisoformat(release['published_at'].replace('Z', '+00:00')).date() > date.fromisoformat(trial['tested_at'])
            if after:
                message += ' Ngày phát hành sau ngày thử đã ghi; nên kiểm tra lại kết quả khi đổi phiên bản.'
        if watch['warning']:
            message += ' Lượt kiểm tra gần nhất chưa xác nhận được; thông tin phát hành đang là bản lưu từ lần thành công trước.'
    return dict(code=code, message=message, published_after_trial=after)


def status(data):
    """Read saved evidence and observations only. Opening a report never contacts GitHub."""
    from src import discovery_tracking as tracking

    project = project_id(data)
    ident = data.get('id')
    if type(ident) is not int or not 0 < ident < 2**63:
        raise ValueError('ID báo cáo không hợp lệ.')
    sid = field(data, 'sid', 16, True)
    if sid != 'general' and not re.fullmatch(r'S[1-9][0-9]*', sid):
        raise ValueError('Mã nguồn trong báo cáo không hợp lệ.')
    with database() as db:
        db.execute('BEGIN')
        get_project(db, project)
        note = db.execute('SELECT * FROM research_notes WHERE id=? AND project_id=?', (ident, project)).fetchone()
        if not note:
            raise ValueError('Không tìm thấy báo cáo trong dự án này.')
        source = db.execute('SELECT * FROM research_sources WHERE note_id=? AND sid=?', (ident, sid)).fetchone()
        if sid != 'general' and not source:
            raise ValueError('Không tìm thấy nguồn trong báo cáo này.')
        saved, plan = _trial_and_plan(db.execute('''
            SELECT id AS attempt_id,data AS trial_data FROM research_trial_attempts
            WHERE note_id=? AND sid=? ORDER BY id DESC
        ''', (ident, sid)))
        trial = ({key: saved[key] for key in ('version', 'tested_at', 'attempt_id')} if saved
                 else dict(version='', tested_at='', attempt_id=0))
        repo = ''
        if source:
            key = source_key(json.loads(source['snapshot'])['url'])
            if key.startswith('github:'):
                try:
                    repo = repo_slug(key[7:])
                except ValueError:
                    pass
        watch = None
        if repo:
            for row in db.execute('SELECT * FROM discovery_watches ORDER BY id DESC'):
                config = json.loads(row['config'])
                if config.get('kind') == 'release' and config['repo'] == repo and config.get('project_id', 0) == project:
                    watch = tracking._item(row, summary=True)
                    break
    comparison = _comparison(watch, trial) if repo else dict(code='unsupported',
        message='Chỉ đối chiếu phiên bản cho nguồn trỏ trực tiếp tới một repo GitHub.', published_after_trial=False)
    result = dict(supported=bool(repo), repo=repo, watch=watch, release=watch['release'] if watch else None,
                  trial=trial, comparison=comparison, local_only=True)
    if plan:
        result['plan'] = plan
    return result
