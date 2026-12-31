"""Recall project evidence and recorded trials without calling external services."""
import json
from collections import Counter, defaultdict

from src.discovery_releases import repo_slug
from src.discovery_terms import fold, keywords, matched_terms
from src.discovery_workspace import database, field, get_project, project_id


ENVIRONMENT_FIELDS = ('runtime', 'platform', 'device')


def _snippet(text):
    return text if len(text) <= 240 else text[:239].rstrip() + '…'


def _environment(data):
    value = data.get('environment', {})
    if not isinstance(value, dict) or value.keys() - set(ENVIRONMENT_FIELDS):
        raise ValueError('Môi trường đối chiếu không hợp lệ.')
    return {name: field(value, name, 120) for name in ENVIRONMENT_FIELDS}


def _environment_match(stored, selected):
    requested = {name: ' '.join(fold(value).split()) for name, value in selected.items() if value}
    if not requested:
        return 'unknown', 0, 0
    known = {name: ' '.join(fold(stored.get(name, '')).split()) for name in requested}
    same = sum(known[name] == value for name, value in requested.items())
    if any(known[name] and known[name] != value for name, value in requested.items()):
        return 'conflict', 0, same
    if same == len(requested):
        return 'exact', 3, same
    if same:
        return 'partial', 2, same
    return 'unknown', 1, 0


def _history(db, project):
    attempts = {}
    rows = db.execute('''SELECT a.* FROM research_trial_attempts a JOIN research_notes n ON n.id=a.note_id
                         WHERE n.project_id=? ORDER BY a.id DESC''', (project,))
    for row in rows:
        state = json.loads(row['data'])
        key = row['note_id'], row['sid']
        attempts.setdefault(key, []).append(dict(state, attempt_id=row['id'], recorded_at=row['recorded_at'],
                                                 origin=row['origin']))
    return attempts


def _states(history, note, sid):
    states = history.get((note, sid), [])
    if not states:
        states = [dict(version='', notes='', verified=False, outcome='untried', tested_at='',
                       environment={name: '' for name in ENVIRONMENT_FIELDS}, measurements=[],
                       attempt_id=0, recorded_at='', origin='')]
    for state in states:
        yield dict(state, attempts=len(history.get((note, sid), [])))


def _trial_text(state):
    # Structured observations belong to this attempt just like its notes. Do not
    # require users to repeat a runtime or measured property in free text.
    return ' '.join([state['notes'], state['version'], *state['environment'].values(),
                     *[value for row in state['measurements'] for value in (row['name'], row['unit'])]])


def _candidates(db, project, history):
    # A report title may describe all its alternatives. Match each tool on its
    # own passages and trial, never on another tool or the shared report body.
    rows = db.execute('''SELECT n.id, n.title, n.updated, s.source_key, s.sid, s.snapshot
        FROM research_notes n JOIN research_sources s ON s.note_id=n.id
        WHERE n.project_id=? ORDER BY n.updated DESC,n.id DESC,length(s.sid),s.sid''', (project,))
    for row in rows:
        item = json.loads(row['snapshot'])
        for state in _states(history, row['id'], row['sid']):
            content = ' '.join([item['title'], item['excerpt'], item['readme'], _trial_text(state)])
            yield row['source_key'], content, dict(state,
                note_id=row['id'], sid=row['sid'], report_title=row['title'], title=item['title'],
                preview=_snippet(item['excerpt'] or item['readme']), updated=row['updated'])

    # A general trial is evidence for the report, never for an individual source.
    rows = db.execute('''SELECT id,title,updated,
        CASE WHEN NOT EXISTS (SELECT 1 FROM research_sources WHERE note_id=n.id) THEN body ELSE '' END AS content
        FROM research_notes n WHERE project_id=?''', (project,))
    for row in rows:
        body = row['content'] or ''
        for state in _states(history, row['id'], 'general'):
            trial = _trial_text(state).strip()
            if not body and not trial:
                continue
            content = ' '.join([row['title'] if body else '', body, trial])
            yield row['id'], content, dict(state, note_id=row['id'], sid='general',
                report_title=row['title'], title=row['title'], preview=_snippet(body), updated=row['updated'])


def _warning(item, environment_requested):
    warnings = []
    if item['outcome'] == 'failure':
        warnings.append('Đã ghi nhận thất bại trong lần thử này. Hãy đọc ghi chú và môi trường thử.')
    elif item['outcome'] == 'partial':
        warnings.append('Lần thử chỉ thành công một phần. Hãy kiểm tra các giới hạn đã ghi.')
    elif item['origin'] == 'legacy':
        warnings.append('Bản ghi cũ chưa phân loại kết quả.')
    if item['outcome'] in ('success', 'partial', 'failure') and not item['verified']:
        warnings.append('Kết quả này chưa được đánh dấu đã kiểm chứng.')
    if environment_requested:
        warnings.extend({
            'conflict': ['Có trường môi trường khác với lựa chọn của bạn.'],
            'partial': ['Chỉ một phần môi trường đã nhập trùng khớp, các trường khác còn thiếu.'],
            'unknown': ['Chưa có đủ thông tin môi trường để đối chiếu.'],
            'exact': [],
        }[item['environment_match']])
    return ' '.join(warnings)


def _outcome_priority(item):
    # A verified failure stays a failure. Another environment is never certified.
    if 'advice' in item:
        if item['advice']['kind'] == 'recommended':
            return 4
        if item['outcome'] == 'success':
            return 0
    if item['verified']:
        return {'success': 4, 'partial': 3, 'inconclusive': 1, 'failure': 1, 'untried': 0}[item['outcome']]
    return 0


def _advice(key, item, observations, requested, newer_problems):
    if not isinstance(key, str) or not key.startswith('github:'):
        return None
    try:
        repo = repo_slug(key[7:])
    except ValueError:
        return None
    # Count all recorded outcomes, even if their own notes didn't match the query.
    scoped = [r for r in observations if not requested or r['environment_match'] == 'exact']
    counts = Counter(r['outcome'] for r in scoped)
    latest = max((r['attempt_id'] for r in scoped), default=0)
    outcome = item['outcome']
    if not observations:
        kind, reason = 'untested', 'Dự án chưa có kết quả thử cho repo này.'
    elif newer_problems:
        problem = max(newer_problems, key=lambda r: r['attempt_id'])
        label = 'thất bại' if problem['outcome'] == 'failure' else 'chỉ thành công một phần'
        kind, reason = 'caution', f"Bản ghi mới hơn #{problem['attempt_id']} {label}. Hãy kiểm tra lại trước khi dùng."
    elif outcome in ('failure', 'partial'):
        label = 'thất bại' if outcome == 'failure' else 'chỉ thành công một phần'
        kind, reason = 'caution', f"Lần thử #{item['attempt_id']} {label}. Hãy xem lại điều kiện thử."
    elif item['environment_match'] == 'conflict':
        kind, reason = 'caution', 'Môi trường của bản ghi khác với lựa chọn của bạn.'
    elif requested and item['environment_match'] != 'exact':
        kind, reason = 'review', 'Bản ghi thiếu thông tin để xác nhận các trường môi trường bạn chọn.'
    elif outcome == 'untried':
        kind, reason = 'review', 'Mục khớp câu hỏi chưa có kết quả. Hãy xem các lần thử khác của repo.'
    elif item['attempt_id'] != latest:
        kind, reason = 'review', f'Đã có bản ghi mới hơn #{latest}. Hãy đối chiếu với lần thử đang xem.'
    elif outcome == 'inconclusive':
        kind, reason = 'review', 'Lần thử này chưa có kết luận.'
    elif not item['verified']:
        kind, reason = 'review', 'Kết quả thành công này chưa được đánh dấu đã kiểm chứng.'
    else:
        kind = 'recommended'
        scope = 'khớp các trường môi trường đã chọn' if requested else 'của repo trong dự án'
        reason = f"Lần thử gần nhất {scope} (#{latest}) đã thành công và được kiểm chứng."
        if counts['failure']:
            reason += ' Repo từng có lần thử thất bại.'
    return dict(repo=repo, kind=kind, reason=reason, successes=counts['success'], failures=counts['failure'],
                partial=counts['partial'], total=len(scoped))


def _alternative(item, hits, ranked, requested):
    # Only offer a different, verified repo supported by the same question.
    for _, other, terms in ranked:
        if other.get('advice', {}).get('kind') != 'recommended':
            continue
        if not requested and _environment_match(other['environment'], item['environment'])[0] == 'conflict':
            continue
        shared = [word for word in hits if word in terms]
        if shared:
            item['advice']['alternative'] = dict(note_id=other['note_id'], sid=other['sid'],
                attempt_id=other['attempt_id'], repo=other['advice']['repo'],
                reason='Cùng khớp “' + ', '.join(shared[:3]) + '” và có lần thử thành công đã kiểm chứng.')
            return


def recommend(data):
    project = project_id(data)
    query = field(data, 'query', 1200)
    selected = _environment(data)
    use_profile = data.get('use_profile', True)
    if type(use_profile) is not bool:
        raise ValueError('Tùy chọn hồ sơ không hợp lệ.')
    requested = any(selected.values())
    chosen, observations = {}, defaultdict(list)
    with database() as db:
        db.execute('BEGIN')
        context = get_project(db, project)
        profile = context['profile'] if use_profile else ''
        background = list(dict.fromkeys(keywords(context['goal']) + keywords(profile)))
        focus = keywords(query) if query else background
        if not focus:
            return dict(items=[], total=0)
        terms = list(dict.fromkeys(focus + background))
        playworks = 'playworks' in terms or 'luna' in terms and 'unity' in terms
        history = _history(db, project)
        for key, content, item in _candidates(db, project, history):
            match, env_score, env_fields = _environment_match(item['environment'], selected)
            item['environment_match'] = match
            observed = item['outcome'] != 'untried'
            if observed:
                observations[key].append(item)
            matches = set(matched_terms(content, terms, playworks))
            # Translate short Vietnamese phrases in the user's own notes too.
            matches.update(keywords(_trial_text(item)))
            if item['sid'] == 'general':
                matches.update(keywords(content))
            hits = [word for word in focus if word in matches]
            if not hits:
                continue
            extra = [word for word in background if word in matches and word not in hits]
            item['reason'] = ('Khớp câu hỏi · ' if query else 'Khớp dự án · ') + ', '.join(hits[:5])
            if extra:
                item['reason'] += ' · Khớp thêm với dự án · ' + ', '.join(extra[:3])
            item['warning'] = _warning(item, requested)
            if match == 'exact':
                item['reason'] += ' · Các trường môi trường bạn chọn trùng thông tin đã lưu'
            # For the same source, a later failure must remain visible even if
            # an earlier attempt succeeded. Blank duplicates have no attempt.
            selection = (len(hits), env_score, env_fields, observed, item['attempt_id'],
                         item['verified'], bool(item['notes']), len(extra), item['updated'], item['note_id'])
            if key not in chosen or selection > chosen[key][0]:
                item['notes'] = _snippet(item['notes'])
                chosen[key] = selection, item, hits, len(extra)
    ranked = []
    for key, (selection, item, hits, extra_count) in chosen.items():
        records = observations[key]
        newer = [r for r in records if r['attempt_id'] > item['attempt_id']]
        problems = [r for r in newer if r['outcome'] in ('failure', 'partial')
                    and r['environment_match'] != 'conflict'
                    and _environment_match(r['environment'], item['environment'])[0] != 'conflict']
        if item['attempt_id'] and newer:
            newer_failures = [r for r in problems if r['outcome'] == 'failure']
            if newer_failures:
                latest = max(newer_failures, key=lambda attempt: attempt['attempt_id'])
                details = ([('Phiên bản ' + latest['version'])] if latest['version'] else [])
                details.extend(value for value in latest['environment'].values() if value)
                context = ' · '.join(details) or 'Chưa ghi môi trường'
                message = f"Có {len(newer_failures)} lần ghi nhận thất bại mới hơn · {context}. Hãy đối chiếu lịch sử."
            else:
                message = 'Có lần ghi nhận mới hơn trong dự án. Hãy đối chiếu môi trường và lịch sử.'
            item['warning'] = (item['warning'] + ' ' + message).strip()
        advice = _advice(key, item, records, requested, problems)
        if advice:
            item['advice'] = advice
        # Compare outcomes only after relevance and environment have been considered.
        ranking = (*selection[:3], _outcome_priority(item), item['verified'], bool(item['notes']),
                   extra_count, item['attempt_id'], item['updated'], item['note_id'])
        ranked.append((ranking, item, hits))
    ranked.sort(key=lambda value: value[0], reverse=True)
    if query:
        for _, item, hits in ranked[:5]:
            if item.get('advice', {}).get('kind') == 'caution':
                _alternative(item, hits, ranked, requested)
    return dict(items=[item for _, item, _ in ranked[:5]], total=len(ranked))
