"""Bounded public search adapters. Never fetch URLs supplied by a model or search result."""
import gzip
import html
import io
import json
import os
import re
import time
import urllib.parse
import urllib.request
from functools import lru_cache

from src.discovery_terms import matched_terms
from src.fetcher import fetch_repo_readme, readme_cache_entry

WEB_SCOPES = {'web': '', 'reddit': 'site:reddit.com ', 'youtube': 'site:youtube.com ',
              'discussions': 'site:discussions.unity.com ', 'packages': 'site:openupm.com '}


def clean(value, limit=450):
    text = re.sub(r'<[^>]{1,500}>|!\[.*?\]\(.*?\)', ' ', str(value or ''))
    return ' '.join(html.unescape(text).split())[:limit]


def read(url, headers=None, data=None):
    request = urllib.request.Request(url, data=data, headers={'User-Agent': 'GitHubTrendingAnalyzer/1.0', **(headers or {})})
    with urllib.request.urlopen(request, timeout=8) as response:
        data = response.read(2_000_000)
        if data.startswith(b'\x1f\x8b'):
            with gzip.GzipFile(fileobj=io.BytesIO(data)) as stream:
                data = stream.read(2_000_000)
    return data.decode('utf-8', 'replace')


def entry(source, title, url, excerpt='', **extra):
    return dict(source=source, title=clean(title, 160), url=url, excerpt=clean(excerpt), **extra)


def valid_link(url):
    return isinstance(url, str) and bool(re.fullmatch(r'https?://[\w.-]+(?:[/?#][^\s\\]*)?', url))


def _fetch(source, query, limit, key=None):
    headers = {}
    if source == 'topic':
        if not re.fullmatch('[a-z0-9-]{1,50}', query):
            raise ValueError('Chủ đề không hợp lệ')
        page = read('https://github.com/topics/' + query)
        rows = []
        for card in re.findall(r'<article\b.*?</article>', page, re.S):
            name = re.search(r'href="/([\w.-]+/[\w.-]+)"', card.partition('</h3>')[0])
            desc = re.search(r'<p\b[^>]*>(.*?)</p>', card, re.S)
            if name and not name[1].startswith('topics/'):
                rows.append(entry('github', name[1], 'https://github.com/' + name[1],
                                  desc[1] if desc else '', topics=query))
        return rows[:limit], False
    if source in ('github', 'issues'):
        issues = source == 'issues'
        url = 'https://api.github.com/search/' + ('issues' if issues else 'repositories')
        scope = ' is:issue is:public in:title,body' if issues else ' in:name,description,readme is:public fork:false archived:false'
        params = {'q': query + scope, 'per_page': limit}
        token = key or os.getenv('GITHUB_TOKEN')
        if token:
            headers['Authorization'] = 'Bearer ' + token
    elif source == 'stackoverflow':
        url = 'https://api.stackexchange.com/2.3/search/advanced'
        params = {'site': 'stackoverflow', 'q': query.replace('"', ''), 'sort': 'relevance',
                  'pagesize': limit, 'filter': 'withbody'}
    elif source == 'articles':
        url = 'https://hn.algolia.com/api/v1/search'
        params = {'tags': 'story', 'query': query.replace('"', ''), 'hitsPerPage': limit}
    elif source in WEB_SCOPES:
        url = 'https://api.search.brave.com/res/v1/web/search'
        params = {'q': WEB_SCOPES[source] + query, 'count': min(20, limit)}
        headers['X-Subscription-Token'] = key or os.environ['BRAVE_SEARCH_API_KEY']
    elif source == 'tavily':
        headers = {'Authorization': 'Bearer ' + (key or os.environ['TAVILY_API_KEY']), 'Content-Type': 'application/json'}
        body = json.dumps({'query': query, 'max_results': min(limit, 10), 'search_depth': 'basic'}).encode()
        result = json.loads(read('https://api.tavily.com/search', headers, body))
        return [entry(source, r['title'], r['url'], r.get('content')) for r in result['results']
                if valid_link(r.get('url')) and r.get('title')], False
    else:
        raise ValueError('Nguồn không hợp lệ')
    data = json.loads(read(url + '?' + urllib.parse.urlencode(params), headers))
    rows = []
    if source == 'github':
        for r in data['items']:
            name = r['full_name']
            if re.fullmatch(r'[\w.-]+/[\w.-]+', name):
                rows.append(entry(source, name, 'https://github.com/' + name, r.get('description'),
                                  stars=r.get('stargazers_count', 0), updated=(r.get('pushed_at') or '')[:10],
                                  topics=' '.join(r.get('topics') or [])))
    elif source == 'issues':
        rows = [entry(source, r['title'], r['html_url'], r.get('body'), updated=r['updated_at'][:10]) for r in data['items']]
    elif source == 'stackoverflow':
        rows = [entry(source, r['title'], r['link'], r.get('body')) for r in data['items']]
    elif source == 'articles':
        rows = [entry(source, r['title'], r.get('url') or 'https://news.ycombinator.com/item?id=' + r['objectID'],
                      r.get('story_text')) for r in data['hits']]
    elif source in WEB_SCOPES:
        rows = [entry(source, r['title'], r['url'], r.get('description'))
                for r in data.get('web', {}).get('results', [])]
    return [r for r in rows if valid_link(r['url']) and r['title']], bool(data.get('incomplete_results'))


@lru_cache(maxsize=256)
def _search(bucket, source, query, limit):
    return _fetch(source, query, limit)


def search(source, query, limit, key=None):
    if key:
        return _fetch(source, query, limit, key)
    rows, incomplete = _search(int(time.time() // 900), source, query, limit)
    return [dict(row) for row in rows], incomplete


# Paths verified against the Playworks documentation sitemap. Only read this host.
DOCS = {
    'getting-started/step-by-step': 'Bắt đầu tạo playable bằng Unity',
    'getting-started/sample-code': 'Mã mẫu Playworks',
    'getting-started/limitations': 'Giới hạn khi chuyển project Unity',
    'optimise-your-builds/asset-size-breakdown': 'Phân tích dung lượng asset',
    'optimise-your-builds/optimising-assets/optimising-textures': 'Tối ưu texture',
    'code/interactive-end-card-builder': 'Tạo endcard tương tác và CTA',
    'playable-setup/analytics/standard-events': 'Tracking và sự kiện chuẩn',
    'code/project-diagnostics': 'Chẩn đoán lỗi export và build',
    'ad-networks/remote-debugging': 'Kiểm thử và debug trình duyệt',
    'command-line': 'Tự động hóa bằng dòng lệnh CLI',
    'code/plugin-in-browser/performance-indicator': 'Đo hiệu năng FPS',
    'code/plugin-compiler-v2': 'Compiler V2',
    'code/unity-plugins/dotween': 'Animation với DOTween',
    'code/plugin-in-browser/video-audio': 'Video và audio',
    'ad-networks/overview': 'Mạng quảng cáo',
}


@lru_cache(maxsize=64)
def _document(bucket, path):
    url = 'https://docs.lunalabs.io/docs/playable/' + path
    page = read(url)
    article = re.search(r'<article\b[^>]*>(.*?)</article>', page, re.S | re.I)
    if not article:
        raise ValueError('Không đọc được bài viết')
    return entry('docs', DOCS[path], url, article.group(1), evidence='Unity Playworks Docs')


def document(path):
    return dict(_document(int(time.time() // 3600), path))


README_LIMIT = 50_000


def repo_slug(row):
    name = row['title']
    if row['source'] == 'github' and re.fullmatch(r'[a-zA-Z0-9-]+/[a-zA-Z0-9_.-]+', name):
        owner, repo = name.split('/')
        if repo not in ('.', '..'):
            return owner, repo


def _excerpt(content, terms, focus, luna):
    """Keep a short, visible passage. Overlap windows to catch phrases near a cut."""
    content = content[:README_LIMIT]
    best, score = '', (-1, -1)
    requested = set(focus)
    for start in range(0, len(content), 350):
        end = start + 450
        passage = content[start:end]
        if start and not content[start - 1].isspace():
            passage = re.sub(r'^\S+', '', passage)
        if end < len(content) and not content[end].isspace():
            passage = re.sub(r'(?<!\S)\S+$', '', passage)
        passage = clean(passage)
        if not passage:
            continue
        matches = matched_terms(passage, terms, luna)
        value = (len(requested.intersection(matches)), len(matches))
        if value > score:
            best, score = passage, value
            if len(matches) == len(terms):
                break
    return best


def _attach_readme(row, result, terms, focus, luna):
    if result and result.get('content'):
        passage = _excerpt(result['content'], terms, focus, luna)
        if passage:
            row['readme'] = passage
            row['readme_status'] = result.get('freshness', 'GitHub')
            row['evidence'] = 'README · ' + row['readme_status']


def cached_preview(slug, terms, focus, luna):
    """Expired passages can inform refresh priority, but callers must not publish them."""
    result = readme_cache_entry(*slug, max_chars=README_LIMIT)
    if not result:
        return {}, False
    preview = {}
    _attach_readme(preview, result, terms, focus, luna)
    return preview, result['freshness'] == 'cached'


def enrich(row, terms, focus=(), luna=False):
    slug = repo_slug(row)
    if slug:
        result = fetch_repo_readme(*slug, timeout=3, return_metadata=True, min_chars=1)
        _attach_readme(row, result, terms, focus, luna)
