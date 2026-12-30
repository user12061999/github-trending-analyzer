"""Local research workspace: credentials never enter reports or the library."""
import json
import math
import os
import re
import unicodedata
from contextlib import closing, contextmanager
from datetime import datetime
from urllib.error import HTTPError
from urllib.parse import urlsplit

from src import discovery, discovery_sources as sources, discovery_trials as trial_store, history_db


SERVICES = {
    'github': ('GITHUB_TOKEN', 'https://api.github.com/rate_limit'),
    'deepseek': ('DEEPSEEK_API_KEY', 'https://api.deepseek.com/models'),
    'openai': ('OPENAI_API_KEY', 'https://api.openai.com/v1/models'),
    'gemini': ('GEMINI_API_KEY', 'https://generativelanguage.googleapis.com/v1beta/models'),
    'brave': ('BRAVE_SEARCH_API_KEY', 'https://api.search.brave.com/res/v1/web/search?q=unity&count=1'),
    'tavily': ('TAVILY_API_KEY', 'https://api.tavily.com/usage'),
}


def settings():
    return {name: {'env': env, 'configured': bool(os.getenv(env))} for name, (env, _) in SERVICES.items()}


def check(service, key=''):
    if not isinstance(service, str) or service not in SERVICES or not isinstance(key, str) or not re.fullmatch('[!-~]{0,512}', key):
        raise ValueError('Cấu hình dịch vụ không hợp lệ.')
    env, url = SERVICES[service]
    key = key or os.getenv(env)
    if not key and service != 'github':
        return {'status': 'Chưa có khóa'}
    header = {'brave': 'X-Subscription-Token', 'gemini': 'x-goog-api-key'}.get(service, 'Authorization')
    headers = {header: ('Bearer ' if header == 'Authorization' else '') + key} if key else {}
    try:
        data = json.loads(sources.read(url, headers))
        if service == 'github':
            rate = data['resources']['search']
            return {'status': f"{'Có khóa' if key else 'Ẩn danh'} · Search còn {rate['remaining']}/{rate['limit']}"}
        return {'status': 'Kết nối thành công'}
    except HTTPError as exc:
        exc.close()
        return {'status': f'HTTP {exc.code} · kiểm tra khóa và hạn mức'}
    except (OSError, ValueError, KeyError, TypeError):
        return {'status': 'Không xác nhận được kết nối'}


def field(data, name, limit, required=False):
    value = data.get(name, '')
    if not isinstance(value, str) or len(value) > limit or (required and not value.strip()):
        raise ValueError(f'Trường {name} không hợp lệ (tối đa {limit} ký tự).')
    return value.strip()


def source_key(url):
    """Match a GitHub repository across views. Keep distinct web paths and query strings."""
    if not sources.valid_link(url) or len(url) > 2048:
        raise ValueError('URL nguồn không hợp lệ.')
    parts = urlsplit(url)
    host = parts.netloc.lower()
    path = parts.path.rstrip('/')
    if host in ('github.com', 'www.github.com') and re.fullmatch(r'/[\w-]+/[\w.-]+', path):
        return 'github:' + path[1:].removesuffix('.git').lower()
    return parts._replace(netloc=host, path=path, fragment='').geturl()


def _snapshots(rows):
    if not isinstance(rows, list) or not 1 <= len(rows) <= 12:
        raise ValueError('Chọn từ 1 đến 12 nguồn.')
    snapshots, seen = [], set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError('Nguồn không hợp lệ.')
        url = field(row, 'url', 2048, True)
        key = source_key(url)
        if key in seen:
            continue
        seen.add(key)
        # Do not persist a whole browser row or forward private notes to a provider.
        item = dict(id=f'S{len(snapshots)+1}', title=field(row, 'title', 200, True), url=url,
                    group=field(row, 'group', 120) or 'Khác', source=field(row, 'source', 40),
                    excerpt=field(row, 'excerpt', 1000), readme=field(row, 'readme', 1000),
                    readme_status=field(row, 'readme_status', 20), next_step=field(row, 'next_step', 500),
                    compatibility=field(row, 'compatibility', 250))
        snapshots.append(item)
    return snapshots


def _passages(item):
    return [item[k] for k in ('excerpt', 'readme') if item[k]]


def bookmark(payload):
    """Import public Discovery evidence into the shared Trending bookmark collection."""
    from src.analyzer import RepoAnalysis
    row = payload.get('row')
    item, = _snapshots([row])
    slug = sources.repo_slug(dict(item, source='github'))
    name = item['title']
    if not slug or source_key(item['url']) != 'github:' + name.lower():
        raise ValueError('Tên repo và URL GitHub phải khớp.')
    stars = row.get('stars')
    url = 'https://github.com/' + name
    repo = RepoAnalysis(name=name, owner=slug[0], repo=slug[1], url=url, language='',
                        stars_total=stars if type(stars) is int and stars >= 0 else None,
                        stars_since=None, timeframe='search', description=item['excerpt'],
                        category=item['group'], core_purpose=item['excerpt'], engine_used='Discovery',
                        grounding_score=0, times_seen=0, is_new_entry=False, repo_type='', repo_type_badge='')
    data = repo.to_dict()
    data['discovery_source'] = dict(item, url=url, source='github')
    return {'bookmark': history_db.save_bookmark(name, repo_data=data, only_if_new=True)}


def _literal(text):
    # Bracketed numbers copied from a document are not citations in this report.
    return re.sub(r'\[([sS]\d+)\]', r'(\1)', text)


def report(payload, ai=None):
    query = field(payload, 'query', 1200, True)
    snapshots = _snapshots(payload.get('rows'))
    refs = {r['id']: {'title': r['title'], 'passages': _passages(r)} for r in snapshots}
    quotes, warning = {}, ''
    if ai:
        try:
            response = discovery.ask(ai, 'Chọn tối đa một đoạn nguyên văn liên quan nhất cho mỗi nguồn. '
                'Chép chính xác một passage đã cấp, giữ nguyên ngôn ngữ. Bỏ qua nguồn thiếu thông tin. '
                'JSON {"findings":[{"text":"nguyên văn","refs":["S1"]}]}', {'goal': query, 'sources': refs})
            for item in response['findings'][:12]:
                ids = item.get('refs') if isinstance(item, dict) else None
                if not isinstance(ids, list) or len(ids) != 1 or not isinstance(ids[0], str) or ids[0] not in refs:
                    continue
                sid = ids[0]
                if item.get('text') in refs[sid]['passages']:
                    quotes[sid] = item['text']
        except Exception:
            quotes.clear()
        if not quotes:
            warning = 'AI không chọn được trích đoạn hợp lệ. Đã dùng bản tổng hợp cục bộ.'
        elif len(quotes) < len(refs):
            warning = 'Một số nguồn thiếu trích đoạn hợp lệ từ AI. Đã bổ sung bằng dữ liệu cục bộ.'
    engine = f'AI chọn trích đoạn · {ai[2]}' if quotes else 'Tổng hợp cục bộ'
    lines = ['# ' + _literal(query), f"{_literal(engine)} · {datetime.now():%Y-%m-%d} · {len(refs)} nguồn",
             '## Đối chiếu nguồn']
    steps = []
    for row in snapshots:
        sid = row['id']
        passage = quotes.get(sid) or row['readme'] or row['excerpt']
        label = 'Trích đoạn AI chọn' if sid in quotes else 'Trích đoạn cục bộ'
        if row['readme_status'] == 'stale' and passage == row['readme']:
            label += ' · README đã hết hạn'
        lines.append(f"### {_literal(row['title'])} [{sid}]")
        lines.append(f'{label} [{sid}]\n> ' + _literal(passage).replace('\n', '\n> ') if passage
                     else 'Chưa có trích đoạn để đánh giá. Hãy kiểm tra nguồn gốc.')
        if row['next_step'] and row['next_step'] not in steps:
            steps.append(row['next_step'])
    if re.search(r'luna|playworks', query, re.I):
        steps.append('So sánh bản Unity Editor và HTML5 trên cùng thiết bị, đo dung lượng và kiểm tra CTA.')
    lines += ['## Gợi ý thử nghiệm chưa xác minh', *['- [ ] ' + _literal(s) for s in steps],
              '- [ ] Kiểm tra phiên bản, giấy phép và ghi kết quả thực tế.', '## Nguồn']
    lines.extend(f"[{r['id']}] {_literal(r['title'])} — {_literal(r['url'])}" for r in snapshots)
    return dict(body='\n\n'.join(lines), warning=warning, engine=engine, sources=snapshots, verified=False)


@contextmanager
def database():
    with closing(history_db.get_connection()) as db, db:
        db.executescript('''
            CREATE TABLE IF NOT EXISTS research_notes(
                id INTEGER PRIMARY KEY, title TEXT, body TEXT, url TEXT, version TEXT, notes TEXT,
                verified INTEGER, updated TEXT, embedding TEXT DEFAULT '', model TEXT DEFAULT '',
                project_id INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS research_state(name TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS research_sources(
                note_id INTEGER NOT NULL, sid TEXT NOT NULL, source_key TEXT NOT NULL, snapshot TEXT NOT NULL,
                version TEXT NOT NULL, notes TEXT NOT NULL, verified INTEGER NOT NULL,
                PRIMARY KEY(note_id, sid), UNIQUE(note_id, source_key));
            CREATE INDEX IF NOT EXISTS research_source_key ON research_sources(source_key);
        ''')
        # Recheck under a write lock if two tabs open a pre-project database at once.
        if not _has_project_column(db):
            db.execute('BEGIN IMMEDIATE')
            if not _has_project_column(db):
                db.execute('ALTER TABLE research_notes ADD COLUMN project_id INTEGER NOT NULL DEFAULT 0')
            db.commit()
        db.execute('CREATE INDEX IF NOT EXISTS research_by_project ON research_notes(project_id,updated,id)')
        if db.execute("SELECT sqlite_compileoption_used('ENABLE_FTS5')").fetchone()[0]:
            db.execute('CREATE VIRTUAL TABLE IF NOT EXISTS research_index USING fts5(content)')
        trial_store.ensure_schema(db)
        yield db


def _has_project_column(db):
    return any(r['name'] == 'project_id' for r in db.execute('PRAGMA table_info(research_notes)'))


def project_id(data, key='project_id'):
    value = data.get(key, 0)
    if type(value) is not int or not 0 <= value < 2**63:
        raise ValueError('ID dự án không hợp lệ.')
    return value


_PROJECT_FIELDS = 'id, name, profile, goal, constraints_text AS constraints, archived'


def get_project(db, ident):
    if ident == 0:
        return dict(id=0, name='Chung', profile='', goal='', constraints='', archived=False)
    row = db.execute(f'SELECT {_PROJECT_FIELDS} FROM research_projects WHERE id=? AND archived=0', (ident,)).fetchone()
    if not row:
        raise ValueError('Dự án không còn hoạt động. Hãy tải lại danh sách dự án.')
    return dict(row)


def projects(action, data):
    with database() as db:
        if action == 'project_list':
            return {'items': [dict(r) for r in db.execute(
                f'SELECT {_PROJECT_FIELDS} FROM research_projects ORDER BY archived, name_key')]}
        ident = project_id(data, 'id')
        db.execute('BEGIN IMMEDIATE')
        if action == 'project_archive':
            archived = data.get('archived')
            if not ident or type(archived) is not bool or not db.execute(
                    'UPDATE research_projects SET archived=? WHERE id=?', (archived, ident)).rowcount:
                raise ValueError('Không thể đổi trạng thái dự án.')
            if archived:
                # Restoring a project must never restart network requests implicitly.
                for row in db.execute('SELECT id,config FROM discovery_watches WHERE paused=0').fetchall():
                    if json.loads(row['config']).get('project_id') == ident:
                        db.execute('UPDATE discovery_watches SET paused=1 WHERE id=?', (row['id'],))
            return dict(id=ident, archived=archived)
        if action != 'project_save':
            raise ValueError('Thao tác dự án không hợp lệ.')
        old = get_project(db, ident)
        name = field(data, 'name', 80, True)
        key = ' '.join(unicodedata.normalize('NFC', name).casefold().split())
        if key == 'chung' or db.execute('SELECT 1 FROM research_projects WHERE name_key=? AND id<>?',
                                       (key, ident)).fetchone():
            raise ValueError('Tên dự án đã được dùng. Hãy kiểm tra cả các dự án đã lưu trữ.')
        fields = {**old, **data}
        values = (name, key, field(fields, 'profile', 600), field(fields, 'goal', 600), field(fields, 'constraints', 600))
        if ident:
            db.execute('''UPDATE research_projects SET name=?,name_key=?,profile=?,goal=?,constraints_text=?
                          WHERE id=?''', (*values, ident))
        else:
            ident = db.execute('''INSERT INTO research_projects(name,name_key,profile,goal,constraints_text)
                                  VALUES(?,?,?,?,?)''', values).lastrowid
        return {'item': get_project(db, ident)}


def state(key, default=None):
    with database() as db:
        row = db.execute('SELECT value FROM research_state WHERE name=?', (key,)).fetchone()
        return json.loads(row[0]) if row else default


def store(key, data):
    with database() as db:
        db.execute('INSERT OR REPLACE INTO research_state VALUES(?,?)', (key, json.dumps(data)))


SYNONYMS = ('nhe hon|giam dung luong|compression|compress|build size|texture|nen anh',
            'tu dong hoa|automation|workflow|mcp', 'kiem thu|testing|debugging|debug|kiem tra',
            'hieu nang|performance|fps|profiling', 'endcard|end card|cta|call to action',
            'playable ads|playworks|luna', 'export|xuat ban|build|compiler')


def vector(text, model):
    if not model:
        return []
    try:
        data = json.dumps({'model': model, 'input': text[:6000]}).encode()
        response = sources.read('http://127.0.0.1:11434/api/embed', {'Content-Type': 'application/json'}, data)
        values = json.loads(response)['embeddings'][0]
        length = math.sqrt(sum(v*v for v in values))
        return [v/length for v in values] if length and math.isfinite(length) else []
    except (KeyError, IndexError, TypeError, OSError, ValueError):
        return []


def _linked_sources(db, ident):
    return [dict(json.loads(r['snapshot']), **trial_store.latest(db, ident, r['sid'], dict(r)))
            for r in db.execute('SELECT * FROM research_sources WHERE note_id=? ORDER BY length(sid),sid', (ident,))]


def _note_item(db, row):
    note = {key: row[key] for key in row.keys() if key not in ('embedding', 'model')}
    ident = note['id']
    return dict(note, **trial_store.latest(db, ident, 'general', dict(row)), sources=_linked_sources(db, ident))


def _trial(data, old):
    return trial_store.normalize(data, old)


def _save_note(db, data, old, model, fts, project):
    ident = old.get('id')
    title, body = field(data, 'title', 1200, True), field(data, 'body', 64000, True)
    url = field(data, 'url', 2048) if 'url' in data else old.get('url') or ''
    if url:
        source_key(url)
    previous = trial_store.latest(db, ident, 'general', old) if ident else trial_store.latest(db, 0, 'general')
    general = _trial(data, previous)
    # On edits the original evidence and numbering are immutable, even if the draft changes.
    snapshots = _linked_sources(db, ident) if ident else _snapshots(data['sources']) if data.get('sources') else []
    trials = data.get('trials', {})
    ids = {s['id'] for s in snapshots}
    if not isinstance(trials, dict) or trials.keys() - ids:
        raise ValueError('Kết quả thử tham chiếu đến nguồn không có trong báo cáo.')
    if ids and set(re.findall(r'\[([sS]\d+)\]', body)) - ids:
        raise ValueError('Báo cáo chứa mã trích dẫn không có trong danh sách nguồn.')
    contents = [title, url, general['version'], general['notes'], body]
    updates, attempts = [], [('general', general, previous, data)]
    for item in snapshots:
        sid = item['id']
        result = _trial(trials.get(sid, {}), item)
        public = {k: v for k, v in item.items() if k not in (*trial_store.FIELDS, 'attempt_id', 'attempts', 'recorded_at', 'origin')}
        contents.extend([item['title'], item['url'], *(_passages(item)), result['version'], result['notes']])
        updates.append((sid, source_key(item['url']), json.dumps(public, ensure_ascii=False),
                        result['version'], result['notes'], result['verified']))
        prior = item if 'attempt_id' in item else {**trial_store.legacy({}), 'attempt_id': 0}
        attempts.append((sid, result, prior, trials.get(sid, {})))
    content = ' '.join(contents)
    embedding = vector(content, model)
    # Do not hold the writer lock while waiting on the optional local model.
    db.execute('BEGIN IMMEDIATE')
    get_project(db, project)
    args = (title, body, url, general['version'], general['notes'], general['verified'],
            datetime.now().isoformat(timespec='seconds'), json.dumps(embedding), model)
    if ident:
        if not db.execute('''UPDATE research_notes SET title=?,body=?,url=?,version=?,notes=?,verified=?,
                            updated=?,embedding=?,model=? WHERE id=? AND project_id=?''', (*args, ident, project)).rowcount:
            raise ValueError('Báo cáo không còn tồn tại.')
        if fts:
            db.execute('DELETE FROM research_index WHERE rowid=?', (ident,))
    else:
        ident = db.execute('''INSERT INTO research_notes(title,body,url,version,notes,verified,updated,embedding,model,project_id)
                              VALUES(?,?,?,?,?,?,?,?,?,?)''', (*args, project)).lastrowid
    db.executemany('''INSERT INTO research_sources(note_id,sid,source_key,snapshot,version,notes,verified)
                      VALUES(?,?,?,?,?,?,?) ON CONFLICT(note_id,sid) DO UPDATE SET
                      version=excluded.version, notes=excluded.notes, verified=excluded.verified''',
                   [(ident, *update) for update in updates])
    for sid, value, prior, payload in attempts:
        trial_store.append(db, ident, sid, value, prior, payload)
    content += ' ' + trial_store.search_text(db, ident)
    if fts:
        db.execute('INSERT INTO research_index(rowid,content) VALUES(?,?)', (ident, discovery.fold(content)))
    saved = db.execute('SELECT * FROM research_notes WHERE id=?', (ident,)).fetchone()
    return {'id': ident, 'embedded': bool(embedding), 'item': _note_item(db, saved)}


def overview(project=0):
    """Small local index for the dashboard, without loading notes or running embeddings."""
    with database() as db:
        db.execute('BEGIN')
        get_project(db, project)
        counts = db.execute('''SELECT count(*), coalesce(sum(verified),0) FROM research_notes
                               WHERE project_id=?''', (project,)).fetchone()
        sources = {r[0]: dict(reports=r[1], verified=r[2]) for r in db.execute('''
            SELECT s.source_key, count(*), sum(s.verified) FROM research_sources s
            JOIN research_notes n ON n.id=s.note_id WHERE n.project_id=? GROUP BY s.source_key''', (project,))}
        return dict(reports=counts[0], verified=counts[1] + sum(s['verified'] for s in sources.values()),
                    sources=sources)


def library(action, data):
    model = os.getenv('DISCOVERY_EMBED_MODEL', '')
    project = project_id(data)
    ident = data.get('id')
    if (ident is not None or action in ('delete', 'move', 'get')) and (type(ident) is not int or not 1 <= ident < 2**63):
        raise ValueError('ID không hợp lệ.')
    with database() as db:
        if action != 'save':
            db.execute('BEGIN IMMEDIATE' if action in ('move', 'delete') else 'BEGIN')
        get_project(db, project)
        fts = db.execute("SELECT 1 FROM sqlite_master WHERE name='research_index'").fetchone()
        if action in ('save', 'delete', 'get', 'move'):
            old = db.execute('SELECT * FROM research_notes WHERE id=? AND project_id=?',
                             (ident, project)).fetchone() if ident else None
            if ident and not old:
                raise ValueError('Không tìm thấy báo cáo trong dự án này.')
            if action == 'get':
                return {'item': _note_item(db, old)}
            if action == 'move':
                if 'target_project_id' not in data:
                    raise ValueError('Hãy chọn dự án nhận báo cáo.')
                target = project_id(data, 'target_project_id')
                get_project(db, target)
                db.execute('UPDATE research_notes SET project_id=? WHERE id=?', (target, ident))
                return dict(id=ident, project_id=target)
            if action == 'delete':
                if fts:
                    db.execute('DELETE FROM research_index WHERE rowid=?', (ident,))
                db.execute('DELETE FROM research_sources WHERE note_id=?', (ident,))
                db.execute('DELETE FROM research_trial_attempts WHERE note_id=?', (ident,))
                db.execute('DELETE FROM research_notes WHERE id=?', (ident,))
                return {'deleted': ident}
            return _save_note(db, data, dict(old) if old else {}, model, fts, project)
        query = discovery.fold(field(data, 'query', 300))
        url = field(data, 'source_url', 2048)
        if url:
            key = source_key(url)
            linked = {r[0] for r in db.execute('SELECT note_id FROM research_sources WHERE source_key=?', (key,))}
        terms = set(discovery.keywords(query)) | set(re.findall(r'\w+', query)) - discovery.STOP
        for group in SYNONYMS:
            if any(s in query for s in group.split('|')):
                terms.update(group.split('|'))
        scores = {}
        if fts and terms:
            match = ' OR '.join('"' + t + '"' for t in sorted(terms))
            hits = db.execute('''SELECT research_index.rowid FROM research_index JOIN research_notes n
                ON n.id=research_index.rowid WHERE research_index MATCH ? AND n.project_id=?
                ORDER BY rank LIMIT 100''', (match, project))
            scores = {r[0]: 1/(1+i/10) for i, r in enumerate(hits)}
        target = vector(query, model) if query else []
        ranked = []
        for row in db.execute('SELECT * FROM research_notes WHERE project_id=? ORDER BY updated DESC,id DESC', (project,)):
            item = dict(row)
            if url and item['id'] not in linked and not (item['url'] and source_key(item['url']) == key):
                continue
            raw, stored = item.pop('embedding'), item.pop('model')
            item['verified'] = bool(item['verified'])
            if not fts and terms:
                item['sources'] = _linked_sources(db, item['id'])
                searchable = discovery.fold(' '.join(str(v) for v in item.values()) + ' ' +
                                            trial_store.search_text(db, item['id']))
                if any(t in searchable for t in terms):
                    scores[item['id']] = 1
            score = scores.get(item['id'], 0)
            if target and stored == model and raw:
                vec = json.loads(raw)
                if len(vec) == len(target):
                    sim = sum(a*b for a, b in zip(vec, target))
                    if sim > .45:
                        score += sim
            if score or not query:
                ranked.append((score, item))
        ranked.sort(key=lambda pair: -pair[0])
        items = [item for _, item in ranked[:50]]
        for item in items:
            item.update(trial_store.latest(db, item['id'], 'general', item))
            if 'sources' not in item:
                item['sources'] = _linked_sources(db, item['id'])
        return {'items': items, 'total': len(ranked),
                'engine': ('FTS5' if fts else 'Văn bản') + ' + từ đồng nghĩa' + (' + ' + model if target else ''),
                'warning': 'Không kết nối được embedding local.' if query and model and not target else ''}
