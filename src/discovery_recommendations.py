"""Recall project evidence locally. No provider, embedding or live source calls."""
import json

from src.discovery_terms import keywords, matched_terms
from src.discovery_workspace import database, field, get_project, project_id


def _snippet(text):
    return text if len(text) <= 240 else text[:239].rstrip() + '…'


def _candidates(db, project):
    # A report title may describe all its alternatives. Match each tool on its
    # own passages and trial, never on another tool or the shared report body.
    rows = db.execute('''SELECT n.id, n.title, n.updated, s.source_key, s.sid, s.snapshot,
        s.notes, s.version, s.verified FROM research_notes n JOIN research_sources s ON s.note_id=n.id
        WHERE n.project_id=? ORDER BY n.updated DESC,n.id DESC,length(s.sid),s.sid''', (project,))
    for row in rows:
        item = json.loads(row['snapshot'])
        content = ' '.join([item['title'], item['excerpt'], item['readme'], row['notes']])
        yield row['source_key'], content, dict(
            note_id=row['id'], sid=row['sid'], report_title=row['title'], title=item['title'],
            verified=bool(row['verified']), version=row['version'], notes=_snippet(row['notes']),
            preview=_snippet(item['excerpt'] or item['readme']), updated=row['updated'])

    # A general trial is evidence for the report, never for an individual source.
    rows = db.execute('''SELECT id,title,updated,notes,version,verified,
        CASE WHEN NOT EXISTS (SELECT 1 FROM research_sources WHERE note_id=n.id) THEN body ELSE '' END AS content
        FROM research_notes n WHERE project_id=?''', (project,))
    for row in rows:
        body, notes = row['content'] or '', row['notes'] or ''
        if not body and not notes:
            continue
        content = ' '.join([row['title'] if body else '', body, notes])
        yield row['id'], content, dict(note_id=row['id'], sid='general', report_title=row['title'], title=row['title'],
            verified=bool(row['verified']), version=row['version'] or '', notes=_snippet(notes),
            preview=_snippet(body), updated=row['updated'])


def recommend(data):
    project = project_id(data)
    query = field(data, 'query', 1200)
    use_profile = data.get('use_profile', True)
    if type(use_profile) is not bool:
        raise ValueError('Tùy chọn hồ sơ không hợp lệ.')
    ranked = {}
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
        for key, content, item in _candidates(db, project):
            matches = set(matched_terms(content, terms, playworks))
            # Translate short Vietnamese phrases in the user's own notes too.
            matches.update(keywords(item['notes']))
            if item['sid'] == 'general':
                matches.update(keywords(content))
            hits = [word for word in focus if word in matches]
            if not hits:
                continue
            extra = [word for word in background if word in matches and word not in hits]
            item['reason'] = ('Khớp câu hỏi · ' if query else 'Khớp dự án · ') + ', '.join(hits[:5])
            if extra:
                item['reason'] += ' · Khớp thêm với dự án · ' + ', '.join(extra[:3])
            # Verified means the observation was checked, including failed trials.
            # A match on the current question always outweighs profile-only hints.
            score = (len(hits), item['verified'], bool(item['notes']), len(extra), item['updated'], item['note_id'])
            if key not in ranked or score > ranked[key][0]:
                ranked[key] = score, item
    best = sorted(ranked.values(), key=lambda pair: pair[0], reverse=True)
    return dict(items=[item for _, item in best[:5]], total=len(best))
