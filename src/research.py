"""Source-backed research context; no third-party dependencies or code execution."""
import json
import posixpath
import re
import urllib.parse
import urllib.request
from datetime import datetime, timezone

from src.fetcher import clean_markdown_for_analysis
from src.scraper import get_ssl_context

TOPICS = {
    'how_it_works': (
        'architecture', 'how it works', 'how to', 'workflow', 'design', 'concept',
        'pipeline', 'engine', 'model', 'kiến trúc', 'internals', 'what it does',
        'principles', 'overview', 'under the hood', 'how plugins work', 'cơ chế', 'nguyên lý'
    ),
    'practical_examples': (
        'usage', 'example', 'tutorial', 'use case', 'demo', 'sử dụng', 'commands',
        'walkthrough', 'guide', 'quickstart', 'sample', 'cookbook', 'ví dụ'
    ),
    'limitations': (
        'limitation', 'warning', 'caveat', 'requirement', 'security', 'known issue',
        'disclaimer', 'constraint', 'performance', 'hardware', 'migration', 'troubleshooting',
        'faq', 'giới hạn', 'lưu ý', 'cân nhắc'
    ),
    'adoption_notes': (
        'install', 'quick start', 'quickstart', 'getting started', 'deployment',
        'configuration', 'license', 'prerequisite', 'macos', 'windows', 'linux',
        'setup', 'cài đặt', 'marketplace', 'making them yours'
    ),
    'comparisons': (
        'comparison', 'alternative', 'versus', 'benchmark', 'why ', 'why plugins',
        'numbers', 'scoreboard', 'difference', 'so sánh'
    ),
}


def sections(content):
    """Split Markdown on headings outside fences, preserving hierarchy and code/examples."""
    title, lines, fenced = 'Introduction', [], False
    result = []
    parent_title = ''
    for line in content.splitlines():
        if re.match(r'^\s*(```|~~~)', line):
            fenced = not fenced
        heading = None if fenced else re.match(r'^(#{1,6})\s+(.+?)\s*#*$', line)
        if heading:
            level = len(heading.group(1))
            h_text = heading.group(2).strip()
            if lines:
                result.append((title, '\n'.join(lines).strip()))
                lines = []
            if level <= 2:
                parent_title = h_text
                title = h_text
            else:
                title = f"{parent_title} > {h_text}" if parent_title else h_text
        else:
            lines.append(line)
    if lines:
        result.append((title, '\n'.join(lines).strip()))
    return [(t, b) for t, b in result if b.strip()]


def request_text(url, timeout=10):
    request = urllib.request.Request(url, headers={'User-Agent': 'gh-trending-research', 'Accept': 'application/vnd.github+json'})
    with urllib.request.urlopen(request, timeout=timeout, context=get_ssl_context()) as response:
        return response.read(300_000).decode('utf-8', errors='replace')


def linked_documents(readme, owner, repo, branch='HEAD'):
    """Only fetch explicit text-document links inside this repository."""
    found = []
    for target in re.findall(r'\[[^\]\n]+\]\(([^\s)]+)', readme):
        parsed = urllib.parse.urlsplit(target)
        path = urllib.parse.unquote(parsed.path)
        if parsed.scheme or parsed.netloc:
            prefix = f'/{owner}/{repo}/blob/{branch}/'
            if parsed.scheme != 'https' or parsed.netloc != 'github.com' or not path.startswith(prefix):
                continue
            path = path[len(prefix):]
        path = posixpath.normpath(path.lstrip('/'))
        if path.startswith('../') or path == '..' or not path.lower().endswith(('.md', '.rst', '.txt')):
            continue
        if 'readme' in path.lower() or any(x in path.lower() for x in ('contributing', 'code_of_conduct', 'changelog', 'agents.md', 'skill.md')):
            continue
        if path not in found:
            found.append(path)
    def priority(path):
        name = path.lower()
        if any(word in name for word in ('architecture', 'feature', 'performance', 'limitation', 'comparison')):
            return 0
        if any(word in name for word in ('usage', 'install', 'guide', 'quick', 'example')):
            return 1
        return 2
    return sorted(found, key=priority)[:3]


PRIORITY_CODE_MANIFESTS = (
    'pyproject.toml', 'package.json', 'cargo.toml', 'go.mod', 'dockerfile',
    'docker-compose.yml', 'requirements.txt', 'setup.py', 'cmakelists.txt',
    'main.py', 'app.py', 'src/main.py', 'src/index.ts', 'src/app.ts', 'main.go', 'src/lib.rs',
)


def collect_code_context_sources(repo, branch='HEAD', start_id=2):
    """Fetch repository file tree and key manifest/entrypoint files for deep AI analysis."""
    sources, gaps = [], []
    fetched_at = datetime.now(timezone.utc).isoformat()
    tree_url = f'https://api.github.com/repos/{repo.owner}/{repo.repo}/git/trees/{urllib.parse.quote(branch, safe="")}?recursive=1'
    try:
        tree_data = json.loads(request_text(tree_url))
        raw_entries = [
            item.get('path', '')
            for item in tree_data.get('tree', [])
            if item.get('type') == 'blob' and item.get('path')
        ]
        ignored_prefixes = ('node_modules/', '.git/', 'dist/', 'build/', 'vendor/', '__pycache__/')
        filtered = [
            p for p in raw_entries
            if not any(p.startswith(pref) or ('/' + pref) in p for pref in ignored_prefixes)
            and not p.lower().endswith(('.png', '.jpg', '.jpeg', '.gif', '.svg', '.ico', '.lock', '.woff', '.woff2'))
        ]
        if filtered:
            tree_summary = '\n'.join(filtered[:80])
            if len(filtered) > 80:
                tree_summary += f'\n... (+{len(filtered) - 80} more files)'
            sources.append({
                'id': f'S{start_id}',
                'title': 'Repository file tree',
                'url': repo.url,
                'content': tree_summary,
                'fetched_at': fetched_at,
                'freshness': 'fresh',
            })

        manifest_candidates = []
        lower_map = {p.lower(): p for p in filtered}
        for name in PRIORITY_CODE_MANIFESTS:
            if name in lower_map and lower_map[name] not in manifest_candidates:
                manifest_candidates.append(lower_map[name])
        for path in manifest_candidates[:2]:
            raw_url = f'https://raw.githubusercontent.com/{repo.owner}/{repo.repo}/{urllib.parse.quote(branch, safe="")}/{urllib.parse.quote(path, safe="/")}'
            try:
                content = request_text(raw_url)
                sources.append({
                    'id': f'S{start_id + len(sources)}',
                    'title': path,
                    'url': raw_url,
                    'content': content[:10000],
                    'fetched_at': fetched_at,
                    'freshness': 'fresh',
                })
            except Exception as exc:
                gaps.append(f'Không đọc được file cấu hình {path} ({type(exc).__name__}).')
    except Exception as exc:
        gaps.append(f'Không tải được cây thư mục repo ({type(exc).__name__}).')
    return sources, gaps


def collect_sources(repo, readme, deep=False, readme_metadata=None, include_code_context=False):
    sources, gaps = [], []
    fetched_at = datetime.now(timezone.utc).isoformat()
    if readme:
        metadata = readme_metadata or {}
        source = {
            'id': 'S1',
            'title': 'README',
            'url': metadata.get('source_url') or repo.url + '#readme',
            'content': readme[:80000],
            'fetched_at': metadata.get('fetched_at') or fetched_at,
            'freshness': 'fresh' if deep else metadata.get('freshness', 'cache freshness unknown'),
        }
        if metadata.get('cache_age_seconds') is not None:
            source['cache_age_seconds'] = metadata['cache_age_seconds']
        if metadata.get('timestamp_source'):
            source['timestamp_source'] = metadata['timestamp_source']
        sources.append(source)
    else:
        gaps.append('Không tải được README; chưa đủ dữ liệu để phân tích nội dung.')
    if not deep:
        return sources, gaps
    branch = 'HEAD'
    try:
        metadata = json.loads(request_text(f'https://api.github.com/repos/{repo.owner}/{repo.repo}'))
        branch = metadata.get('default_branch') or branch
        facts = {key: metadata.get(key) for key in ('description', 'archived', 'created_at', 'pushed_at', 'homepage', 'topics')}
        facts['license'] = (metadata.get('license') or {}).get('spdx_id')
        sources.append({'id': f'S{len(sources)+1}', 'title': 'GitHub metadata', 'url': repo.url,
                        'content': json.dumps(facts, ensure_ascii=False), 'fetched_at': fetched_at, 'freshness': 'fresh'})
    except Exception as exc:
        gaps.append(f'Không lấy được metadata GitHub ({type(exc).__name__}); chưa xác minh license và trạng thái bảo trì.')
    for path in linked_documents(readme or '', repo.owner, repo.repo, branch):
        url = f'https://raw.githubusercontent.com/{repo.owner}/{repo.repo}/{urllib.parse.quote(branch, safe="")}/{urllib.parse.quote(path, safe="/")}'
        try:
            content = request_text(url)
            sources.append({'id': f'S{len(sources)+1}', 'title': path, 'url': url, 'content': content[:60000], 'fetched_at': fetched_at, 'freshness': 'fresh'})
        except Exception as exc:
            gaps.append(f'Không đọc được tài liệu {path} ({type(exc).__name__}).')
    if include_code_context:
        code_sources, code_gaps = collect_code_context_sources(repo, branch=branch, start_id=len(sources) + 1)
        sources.extend(code_sources)
        gaps.extend(code_gaps)
    return sources, gaps


def extract_research(sources):
    """Return verbatim section evidence rather than synthetic feature claims."""
    result = {topic: [] for topic in TOPICS}
    result['evidence'] = []
    result['research_gaps'] = []
    for source in sources:
        if source['title'] == 'GitHub metadata':
            result['adoption_notes'].append(f"Metadata GitHub [{source['id']}]: {source['content']}")
            continue
        clean = clean_markdown_for_analysis(source['content'], max_chars=80000)
        for title, body in sections(clean):
            for topic, words in TOPICS.items():
                if any(word in (source['title'] if title == 'Introduction' else title).lower() for word in words) and len(result[topic]) < 3:
                    excerpt = body[:1600]
                    result[topic].append(f"Trích tài liệu — {title} [{source['id']}]:\n{excerpt}")
                    result['evidence'].append({'source_id': source['id'], 'section': title, 'quote': excerpt, 'topic': topic})
    for topic, items in result.items():
        if topic in TOPICS and not items:
            result['research_gaps'].append(f'Chưa tìm thấy bằng chứng cho mục {topic} trong các nguồn đã đọc.')
    return result


def research_context(sources, budget=20000):
    """Allocate context across sources and relevant sections, not only README prefix."""
    if not sources:
        return 'Không có tài liệu nguồn.'
    chunks = []
    allowance = budget // len(sources)
    for source in sources:
        clean = clean_markdown_for_analysis(source['content'], max_chars=80000)
        parts = sections(clean)
        important = [(t, b) for t, b in parts if any(w in t.lower() for words in TOPICS.values() for w in words) or 'feature' in t.lower()]
        others = [(t, b) for t, b in parts if (t, b) not in important]
        selected = others[:1] + important + others[1:]
        per_section = max(300, allowance // max(1, len(selected)))
        text = '\n\n'.join(f'## {t}\n{b[:per_section]}' for t, b in selected)
        chunks.append(f"SOURCE {source['id']} | {source['title']} | {source['url']}\n{text[:allowance]}")
    return '\n\n'.join(chunks)
