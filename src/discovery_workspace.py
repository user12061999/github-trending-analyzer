"""Local research workspace: credentials never enter reports or the library."""
import json
import math
import os
import re
from contextlib import closing, contextmanager
from datetime import datetime
from urllib.error import HTTPError

from src import discovery, discovery_sources as sources, history_db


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


def report(payload, ai=None):
    query = field(payload, 'query', 1200, True)
    rows = payload.get('rows')
    if not isinstance(rows, list) or not 1 <= len(rows) <= 12:
        raise ValueError('Chọn từ 1 đến 12 nguồn.')
    refs, tools, steps = {}, {}, []
    for row in rows:
        if not isinstance(row, dict) or not sources.valid_link(row.get('url')):
            raise ValueError('Liên kết không hợp lệ.')
        title = field(row, 'title', 200, True)
        group = field(row, 'group', 120) or 'Khác'
        text = ' '.join(field(row, k, 1000) for k in ('excerpt', 'readme')).strip()
        sid = 'S' + str(len(refs) + 1)
        refs[sid] = dict(title=title, url=field(row, 'url', 2048, True), text=text, group=group)
        if row.get('source') in ('github', 'packages', 'trending'):
            tools.setdefault(group, sid)
        step = field(row, 'next_step', 500)
        if step and step not in steps:
            steps.append(step)
    findings, warning = [], ''
    if ai:
        try:
            result = discovery.ask(ai, 'Phân tích kỹ bằng tiếng Việt. Đối chiếu các nguồn, đề xuất công cụ, '
                'trình tự áp dụng, rủi ro và cách đo. Không khẳng định đã kiểm thử. Mỗi nhận định cần ID nguồn '
                'trong dữ liệu, không chèn link. JSON {"findings":[{"text":"...","refs":["S1"]}],'
                '"checklist":["..."]}', {'goal': query, 'sources': refs})
            for item in result.get('findings', [])[:12]:
                ids = item.get('refs')
                if isinstance(ids, list) and ids and all(i in refs for i in ids):
                    findings.append(field(item, 'text', 1200, True) + ' ' + ' '.join(f'[{i}]' for i in ids))
            if findings and isinstance(result.get('checklist'), list):
                steps = [s[:350] for s in result['checklist'][:8] if isinstance(s, str) and s.strip()] + steps
        except Exception:
            findings.clear()
        if not findings:
            warning = 'AI chưa trả về nhận định có dẫn nguồn hợp lệ. Đã dùng bản tổng hợp cục bộ.'
    engine = ai[2] if findings else 'Tổng hợp cục bộ'
    if not findings:
        findings = [f"{r['title']} [{i}] — {r['text'][:420] or 'Cần đọc nguồn gốc.'}" for i, r in refs.items()]
    if re.search(r'luna|playworks', query, re.I):
        steps.append('Kiểm tra đúng phiên bản SDK, bản HTML5 đã export, dung lượng, CTA và tracking trên thiết bị đích.')
    lines = ['# ' + query, f"{engine} · {datetime.now():%Y-%m-%d} · {len(refs)} nguồn", '## Kết quả', *findings]
    if tools:
        lines.append('## Công cụ đề xuất theo công đoạn')
        lines.extend(f"- {group}: {refs[i]['title']} [{i}]" for group, i in tools.items())
    lines += ['## Checklist kiểm chứng', *['- [ ] ' + s for s in dict.fromkeys(steps)],
              '- [ ] Xác nhận phiên bản và giấy phép; ghi kết quả thử nghiệm thực tế.', '## Nguồn']
    lines.extend(f"[{i}] {r['title']} — {r['url']}" for i, r in refs.items())
    return {'body': '\n\n'.join(lines), 'warning': warning, 'engine': engine}


@contextmanager
def database():
    with closing(history_db.get_connection()) as db, db:
        db.executescript('''
            CREATE TABLE IF NOT EXISTS research_notes(
                id INTEGER PRIMARY KEY, title TEXT, body TEXT, url TEXT, version TEXT, notes TEXT,
                verified INTEGER, updated TEXT, embedding TEXT DEFAULT '', model TEXT DEFAULT '');
            CREATE TABLE IF NOT EXISTS research_state(name TEXT PRIMARY KEY, value TEXT NOT NULL);
        ''')
        if db.execute("SELECT sqlite_compileoption_used('ENABLE_FTS5')").fetchone()[0]:
            db.execute('CREATE VIRTUAL TABLE IF NOT EXISTS research_index USING fts5(content)')
        yield db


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


def library(action, data):
    model = os.getenv('DISCOVERY_EMBED_MODEL', '')
    ident = data.get('id')
    if (ident is not None or action == 'delete') and (type(ident) is not int or not 1 <= ident < 2**63):
        raise ValueError('ID không hợp lệ.')
    with database() as db:
        fts = db.execute("SELECT 1 FROM sqlite_master WHERE name='research_index'").fetchone()
        if action in ('save', 'delete'):
            if ident and not db.execute('SELECT 1 FROM research_notes WHERE id=?', (ident,)).fetchone():
                raise ValueError('Ghi chú không còn tồn tại.')
            if fts and ident:
                db.execute('DELETE FROM research_index WHERE rowid=?', (ident,))
            if action == 'delete':
                db.execute('DELETE FROM research_notes WHERE id=?', (ident,))
                return {'deleted': ident}
            title, body = field(data, 'title', 1200, True), field(data, 'body', 64000, True)
            url, version, notes = field(data, 'url', 2048), field(data, 'version', 120), field(data, 'notes', 6000)
            if url and not sources.valid_link(url):
                raise ValueError('URL nguồn không hợp lệ.')
            content = ' '.join([title, version, notes, body])
            embedding = vector(content, model)
            cur = db.execute('INSERT OR REPLACE INTO research_notes VALUES(?,?,?,?,?,?,?,?,?,?)',
                (ident, title, body, url, version, notes, int(data.get('verified') is True),
                 datetime.now().isoformat(timespec='seconds'), json.dumps(embedding), model))
            if fts:
                db.execute('INSERT INTO research_index(rowid,content) VALUES(?,?)', (cur.lastrowid, discovery.fold(content)))
            return {'id': cur.lastrowid, 'embedded': bool(embedding)}
        query = discovery.fold(field(data, 'query', 300))
        terms = set(discovery.keywords(query)) | set(re.findall(r'\w+', query)) - discovery.STOP
        for group in SYNONYMS:
            if any(s in query for s in group.split('|')):
                terms.update(group.split('|'))
        scores = {}
        if fts and terms:
            match = ' OR '.join('"' + t + '"' for t in sorted(terms))
            hits = db.execute('SELECT rowid FROM research_index WHERE research_index MATCH ? ORDER BY rank LIMIT 100', (match,))
            scores = {r[0]: 1/(1+i/10) for i, r in enumerate(hits)}
        target = vector(query, model) if query else []
        ranked = []
        for row in db.execute('SELECT * FROM research_notes ORDER BY updated DESC,id DESC'):
            item = dict(row)
            raw, stored = item.pop('embedding'), item.pop('model')
            if not fts and any(t in discovery.fold(' '.join(str(v) for v in item.values())) for t in terms):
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
        return {'items': [item for _, item in ranked[:50]], 'total': len(ranked),
                'engine': ('FTS5' if fts else 'Văn bản') + ' + từ đồng nghĩa' + (' + ' + model if target else ''),
                'warning': 'Không kết nối được embedding local.' if query and model and not target else ''}
