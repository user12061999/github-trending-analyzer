"""Local dashboard and GitHub repository search. Standard library only."""
import json
import os
import re
import threading
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from src.ai_activity import Activity
from src.analyzer import (AIProviderError, ai_cache_scope, analyze_repository,
                          resolve_ai_provider, restore_cached_analysis)
from src.html_dashboard import generate_html_dashboard
from src.scraper import TrendingRepo, get_ssl_context, get_trending_repos
from src.maturity import parse_star_count
from src.watchlist import load_watchlist, save_watchlist
from src.growth import get_star_growth
from src.hacker_news import get_hn_trending_repos


def validate_search(query, limit, mode, language, sort, scope='name'):
    if scope not in ('name', 'content', 'topic'):
        raise ValueError('Phạm vi tìm kiếm phải là tên project, nội dung README hoặc chủ đề/tag.')
    if not isinstance(query, str) or len(query) > 256:
        raise ValueError('Từ khóa phải là chuỗi tối đa 256 ký tự.')
    if type(limit) is not int or not 1 <= limit <= 30:
        raise ValueError('Số lượng project phải từ 1 đến 30.')
    if mode not in ('any', 'all') or sort not in ('best-match', 'stars', 'updated'):
        raise ValueError('Lựa chọn tìm kiếm không hợp lệ.')
    if not isinstance(language, str) or not re.fullmatch(r'[\w#+. -]{0,40}', language):
        raise ValueError('Ngôn ngữ không hợp lệ.')


def search_github(query, limit=10, mode='all', language='', sort='best-match', scope='name'):
    validate_search(query, limit, mode, language, sort, scope)
    terms = [term.strip() for term in query.split(',') if term.strip()]
    if len(terms) > 6:
        raise ValueError('Dùng tối đa 6 từ khóa, ngăn cách bằng dấu phẩy.')
    if scope == 'topic':
        topic_terms = [f'topic:{term.lower().replace(" ", "-")}' for term in terms]
        q = (' OR ' if mode == 'any' else ' ').join(topic_terms) or 'stars:>0'
        q += ' is:public fork:false archived:false'
    else:
        q = (' OR ' if mode == 'any' else ' ').join(terms) or 'stars:>0'
        q += (' in:name' if scope == 'name' else ' in:readme') + ' is:public fork:false archived:false'
    if language.strip():
        q += ' language:' + json.dumps(language.strip())
    params = {'q': q, 'per_page': limit, 'order': 'desc'}
    if sort != 'best-match':
        params['sort'] = sort
    elif not terms:
        params['sort'] = 'stars'
    headers = {'User-Agent': 'gh-trending-research', 'Accept': 'application/vnd.github+json'}
    # Always restrict results to public repositories, even with an optional token.
    if os.environ.get('GITHUB_TOKEN'):
        headers['Authorization'] = 'Bearer ' + os.environ['GITHUB_TOKEN']
    request = urllib.request.Request('https://api.github.com/search/repositories?' + urllib.parse.urlencode(params), headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=20, context=get_ssl_context()) as response:
            data = json.loads(response.read(4_000_000))
    except urllib.error.HTTPError as exc:
        exc.close()
        if exc.code in (403, 429):
            raise RuntimeError('GitHub giới hạn lượt tìm kiếm hoặc từ chối truy cập. Thử lại sau; có thể cấu hình GITHUB_TOKEN ở server.') from None
        if exc.code == 422:
            raise ValueError('GitHub không chấp nhận truy vấn này. Kiểm tra từ khóa và cú pháp bộ lọc.') from None
        raise RuntimeError(f'GitHub trả lỗi HTTP {exc.code}. Thử lại sau.') from None
    repos = []
    for item in data.get('items', [])[:limit]:
        name = item.get('full_name', '')
        if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', name):
            continue
        owner, repo_name = name.split('/')
        stars = item.get('stargazers_count')
        repo_obj = TrendingRepo(name, owner, repo_name, f'https://github.com/{name}', item.get('description') or '',
                                item.get('language') or 'Unknown', '#8b949e', str(stars) if stars is not None else None,
                                str(item.get('forks_count', 0)), None, 'search')
        repo_obj.topics = item.get('topics', [])
        repos.append(repo_obj)
    return repos, int(data.get('total_count', 0)), bool(data.get('incomplete_results', False))


def _resolve_request_ai_options(payload, default_use_ai=False, default_provider=None, default_model=None):
    """Validate and resolve per-request AI provider/model/key/base_url overrides."""
    ai_provider = payload.get('ai_provider')
    ai_model = payload.get('ai_model')
    ai_api_key = payload.get('ai_api_key')
    ai_base_url = payload.get('ai_base_url')

    if ai_provider is not None:
        if not isinstance(ai_provider, str) or ai_provider not in ('server', 'heuristic', 'deepseek', 'openai', 'gemini', 'custom'):
            raise ValueError('AI provider không hợp lệ.')
    if ai_model is not None:
        if not isinstance(ai_model, str) or len(ai_model) > 100 or any(ord(c) < 32 for c in ai_model):
            raise ValueError('Tên model AI không hợp lệ.')
        ai_model = ai_model.strip() or None
    if ai_api_key is not None:
        if not isinstance(ai_api_key, str) or len(ai_api_key) > 256 or any(ord(c) < 32 for c in ai_api_key):
            raise ValueError('API key không hợp lệ.')
        ai_api_key = ai_api_key.strip() or None
    if ai_base_url is not None:
        if not isinstance(ai_base_url, str) or len(ai_base_url) > 256 or any(ord(c) < 32 for c in ai_base_url):
            raise ValueError('Base URL không hợp lệ.')
        ai_base_url = ai_base_url.strip() or None
        if ai_base_url and not ai_base_url.startswith(('http://', 'https://')):
            raise ValueError('Base URL phải bắt đầu bằng http:// hoặc https://.')

    if ai_provider == 'heuristic':
        req_use_ai = False
        req_provider = None
    elif ai_provider in ('deepseek', 'openai', 'gemini', 'custom'):
        req_use_ai = True
        req_provider = ai_provider
    else:
        req_use_ai = bool(default_use_ai or ai_api_key or ai_base_url)
        req_provider = default_provider

    explicit_provider = ai_provider in ('deepseek', 'openai', 'gemini', 'custom')
    req_model = ai_model or (default_model if not explicit_provider or ai_provider == default_provider else None)
    return req_use_ai, req_provider, req_model, ai_api_key, ai_base_url


def _build_ai_kwargs(req_provider, req_api_key, req_base_url=None):
    """Build explicit provider/key/base_url kwargs for analyzer & Q&A calls."""
    kwargs = {}
    if req_provider:
        kwargs['provider'] = req_provider
    if req_base_url:
        kwargs['base_url'] = req_base_url
    if req_api_key:
        if req_provider == 'deepseek' or (not req_provider):
            kwargs['deepseek_api_key'] = req_api_key
        elif req_provider == 'gemini':
            kwargs['gemini_api_key'] = req_api_key
        elif req_provider == 'openai':
            kwargs['openai_api_key'] = req_api_key
        else:
            kwargs['api_key'] = req_api_key
    return kwargs


DASHBOARD_PROVIDERS = {
    'deepseek': ('DEEPSEEK_API_KEY', 'https://api.deepseek.com', 'deepseek-chat'),
    'openai': ('OPENAI_API_KEY', 'https://api.openai.com/v1', 'gpt-4o-mini'),
    'gemini': ('GEMINI_API_KEY', 'https://generativelanguage.googleapis.com', 'gemini-3.1-flash-lite'),
}


def _dashboard_ai(payload, *, discovery=False):
    # Web requests never inherit CLI defaults or environment base URLs.
    if not isinstance(payload, dict):
        raise ValueError('Dữ liệu dashboard không hợp lệ.')
    _, provider, model, key, base = _resolve_request_ai_options(payload)
    if not provider:
        return None
    if payload.get('ai_confirmed') is not True:
        raise ValueError('Hãy xác nhận trước khi dùng AI.')
    if provider == 'custom':
        setting = 'DISCOVERY_ALLOWED_BASES' if discovery else 'TRENDING_ALLOWED_BASES'
        allowed = {s.strip().rstrip('/') for s in os.getenv(setting, '').split(',') if s.strip()}
        base = (base or '').rstrip('/')
        if not re.fullmatch(r'https://[a-zA-Z0-9.-]+(?::\d+)?(?:/[\w./-]+)?', base) or base not in allowed:
            raise ValueError(f'URL tùy chỉnh phải dùng HTTPS và có trong {setting}.')
        if not model or payload.get('ai_use_env'):
            raise ValueError('Custom cần model và khóa nhập riêng.')
    else:
        if base:
            raise ValueError('Không thể đổi URL của nhà cung cấp này.')
        env, base, default_model = DASHBOARD_PROVIDERS[provider]
        model = model or default_model
        if payload.get('ai_use_env') is True:
            if key:
                raise ValueError('Chỉ chọn một nguồn khóa AI.')
            key = os.getenv(env, '').strip()
    if not key:
        raise ValueError('Chưa có khóa AI. Nhập khóa hoặc chọn tắt AI.')
    return provider, key, model, base


def _trending_request(payload, *, batch=False):
    if not isinstance(payload, dict):
        raise ValueError('Dữ liệu dashboard không hợp lệ.')
    ai = None if batch and payload.get('batch_ai') is not True else _dashboard_ai(payload)
    clean = {k: v for k, v in payload.items() if not k.startswith('ai_')}
    if not ai:
        return dict(clean, ai_provider='heuristic')
    provider, key, model, base = ai
    return dict(clean, ai_provider=provider, ai_api_key=key, ai_model=model, ai_base_url=base)


def discover_projects(payload, use_ai=False, provider=None, model=None):
    from src import discovery, discovery_workspace
    if not isinstance(payload, dict):
        raise ValueError('Dữ liệu Discovery không hợp lệ.')
    action = payload.get('action', 'search')
    if action == 'trial_list':
        from src.discovery_trials import history
        return history(payload)
    if action == 'release_status':
        from src.discovery_releases import status
        return status(payload)
    if action == 'review_list':
        from src.discovery_review import listing
        return listing(payload)
    if action in ('project_list', 'project_save', 'project_archive'):
        return discovery_workspace.projects(action, payload)
    if action == 'recommend':
        from src.discovery_recommendations import recommend
        return recommend(payload)
    if action == 'overview':
        return discovery_workspace.overview(discovery_workspace.project_id(payload))
    if isinstance(action, str) and action.startswith('track_'):
        from src import discovery_tracking
        return discovery_tracking.handle(payload)
    if action == 'bookmark':
        return discovery_workspace.bookmark(payload)
    if action in ('save', 'delete', 'list', 'get', 'move'):
        return discovery_workspace.library(action, payload)
    if action not in ('search', 'report'):
        raise ValueError('Thao tác Discovery không hợp lệ.')
    ai = _dashboard_ai(payload, discovery=True)
    if action == 'report':
        return discovery_workspace.report(payload, ai)
    return discovery.discover(payload, ai)


def search_and_analyze(payload, use_ai=False, model=None, watchlist=None, refresh_cache=False, provider=None, prefer_ai_cache=False):
    if not isinstance(payload, dict) or type(payload.get('deep', False)) is not bool:
        raise ValueError('Dữ liệu tìm kiếm không hợp lệ.')
    batch_ai = payload.get('batch_ai')
    if batch_ai is not None and type(batch_ai) is not bool:
        raise ValueError('Giá trị batch_ai không hợp lệ.')
    query, limit = payload.get('query', ''), payload.get('limit', 10)
    language, sort = payload.get('language', ''), payload.get('sort', 'best-match')
    scope = payload.get('scope', 'name')
    validate_search(query, limit, payload.get('mode', 'all'), language, sort, scope)
    timeframe = payload.get('timeframe', 'daily')
    if timeframe not in ('daily', 'weekly', 'monthly'):
        raise ValueError('Kỳ Trending phải là daily, weekly hoặc monthly.')
    source = payload.get('source', 'github')
    if source not in ('github', 'hn'):
        source = 'github'

    req_use_ai, req_provider, req_model, req_api_key, req_base_url = _resolve_request_ai_options(
        payload, default_use_ai=use_ai, default_provider=provider, default_model=model
    )
    if batch_ai is False:
        req_use_ai = False
        req_provider = None
        req_api_key = None
        req_base_url = None

    if source == 'hn':
        repos = get_hn_trending_repos(timeframe=timeframe, limit=limit, query=query.strip() or None)
        total, incomplete = len(repos), False
        trending = False
    elif not query.strip():
        trending = True
        repos = get_trending_repos(language=language.strip().lower().replace(' ', '-') or None,
                                   since=timeframe, limit=None)
        total, incomplete = len(repos), False
        repos.sort(key=lambda repo: (-parse_star_count(repo.stars_since), -parse_star_count(repo.stars_total), repo.name.lower()))
        repos = repos[:limit]
    else:
        trending = False
        repos, total, incomplete = search_github(query, limit, payload.get('mode', 'all'), language, sort, scope=scope)

    ai_kwargs = _build_ai_kwargs(req_provider, req_api_key, req_base_url)
    reuse_ai = prefer_ai_cache and req_use_ai and not (refresh_cache or payload.get('deep'))
    if reuse_ai:
        from src.history_db import get_cached_ai_analysis
        cache_provider, _, cache_model = resolve_ai_provider(model=req_model, **ai_kwargs)
        scope_id = ai_cache_scope(cache_provider, req_base_url)
        # Old rows have no URL identifier. Only trust them for a built-in default endpoint.
        legacy_scope = (ai_cache_scope(cache_provider, DASHBOARD_PROVIDERS[cache_provider][1])
                        if cache_provider in DASHBOARD_PROVIDERS else None)

    def analyze(repo):
        result = None
        if reuse_ai:
            cached = get_cached_ai_analysis(repo.name, provider=cache_provider, model=cache_model)
            if cached and cached.get('cache_scope', legacy_scope) == scope_id:
                result = restore_cached_analysis(repo, cached, watchlist)
        if result is None:
            result = analyze_repository(repo, deep=payload.get('deep', False), use_ai=req_use_ai, model=req_model,
                                        watchlist=watchlist, refresh_cache=refresh_cache, **ai_kwargs)
        data = result.to_dict()
        if source == 'github' and not trending:
            data['growth'] = get_star_growth(result.owner, result.repo)
        return data

    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(copy_context().run, analyze, repo) for repo in repos]
        results = [future.result() for future in futures]
    return {'results': results, 'total_count': total, 'incomplete_results': incomplete,
            'mode': 'hn' if source == 'hn' else ('trending' if trending else 'search'),
            'timeframe': timeframe if (trending or source == 'hn') else 'search',
            'scope': scope if (not trending and source != 'hn') else None,
            'source': source}

def analyze_single_repo(payload, default_model=None, watchlist=None, default_provider=None, default_use_ai=False):
    """Run deep AI analysis (DeepSeek/OpenAI/Custom/Gemini) on a single selected repository."""
    if not isinstance(payload, dict):
        raise ValueError('Dữ liệu repository không hợp lệ.')
    full_name = str(payload.get('name') or payload.get('full_name') or '').strip()
    if not re.match(r'^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$', full_name):
        raise ValueError('Tên repository phải có dạng owner/repo.')
    owner, repo_name = full_name.split('/', 1)

    timeframe = payload.get('timeframe', 'daily')
    if timeframe not in ('daily', 'weekly', 'monthly', 'search', 'hn_daily', 'hn_weekly', 'hn_monthly'):
        timeframe = 'daily'
    if payload.get('hn_points') is not None and not timeframe.startswith('hn_'):
        timeframe = 'hn_' + (timeframe if timeframe != 'search' else 'daily')
    is_hn = timeframe.startswith('hn_')

    repo_obj = TrendingRepo(
        name=full_name,
        owner=owner,
        repo=repo_name,
        url=f'https://github.com/{owner}/{repo_name}',
        description=str(payload.get('description') or '')[:1000],
        language=str(payload.get('language') or 'Unknown')[:40],
        language_color='#8b949e',
        stars_total=str(payload['stars_total']) if payload.get('stars_total') is not None else None,
        forks_total=None if is_hn else str(payload.get('forks_total') or '0'),
        stars_since=str(payload['stars_since']) if payload.get('stars_since') is not None else None,
        hn_points=int(payload.get('hn_points') or 0) if is_hn else None,
        hn_comments=int(payload.get('hn_comments') or 0) if is_hn else None,
        hn_url=str(payload.get('hn_url') or '') if is_hn else '',
        timeframe=timeframe,
        topics=[t for t in (payload.get('topics') or []) if isinstance(t, str)][:15],
    )

    req_use_ai, req_provider, req_model, req_api_key, req_base_url = _resolve_request_ai_options(
        payload, default_use_ai=default_use_ai, default_provider=default_provider, default_model=default_model
    )
    if not req_use_ai:
        raise ValueError('AI đang tắt. Chọn provider AI trong Tùy chọn và xác nhận trước khi gửi.')

    resolved_provider, resolved_key, resolved_model = resolve_ai_provider(
        provider=req_provider,
        api_key=req_api_key,
        base_url=req_base_url,
        model=req_model,
    )
    if not resolved_key:
        env_map = {
            'deepseek': 'DEEPSEEK_API_KEY',
            'openai': 'OPENAI_API_KEY',
            'custom': 'AI_API_KEY',
            'gemini': 'GEMINI_API_KEY',
        }
        missing_var = env_map.get(resolved_provider, 'DEEPSEEK_API_KEY')
        raise ValueError(
            f'Thiếu {missing_var}. Hãy nhập API key vào ⚙️ Tùy chọn -> API Key tạm cho phiên hoặc đặt biến môi trường {missing_var}.'
        )

    deep_flag = bool(payload.get('deep', True))
    result = analyze_repository(
        repo_obj,
        use_ai=True,
        deep=deep_flag,
        model=resolved_model,
        watchlist=watchlist,
        refresh_cache=True,
        raise_on_ai_error=True,
        provider=resolved_provider,
        api_key=resolved_key,
        base_url=req_base_url,
    )
    if not getattr(result, 'engine_used', '').startswith('ai'):
        raise RuntimeError(f'{resolved_provider.upper()} AI không phản hồi hoặc dữ liệu trả về không hợp lệ.')

    data = result.to_dict()
    if timeframe == 'search':
        data['growth'] = get_star_growth(owner, repo_name)
    return {'status': 'success', 'result': data}


def find_similar_repositories(payload: dict) -> dict:
    full_name = payload.get('full_name', '').strip()
    category = payload.get('category', '')
    topics = payload.get('topics', [])
    language = payload.get('language', '')
    description = payload.get('description', '')
    limit = min(max(int(payload.get('limit', 4)), 1), 8)

    query_parts = []
    meaningful_topics = [t for t in topics if isinstance(t, str) and t.lower() not in {'python', 'javascript', 'typescript', 'go', 'rust', 'cpp', 'csharp', 'c', 'html', 'css', 'awesome', 'github'}]
    if meaningful_topics:
        query_parts.extend(meaningful_topics[:2])
    elif description:
        import re
        words = [w for w in re.findall(r'[A-Za-z0-9\-]{3,}', description) if w.lower() not in {'and', 'the', 'for', 'with', 'from', 'that', 'this', 'tool', 'library', 'project', 'official', 'build', 'your'}]
        query_parts.extend(words[:2])
    elif category:
        query_parts.append(category.split('&')[0].strip())
    else:
        repo_short = full_name.split('/')[-1] if '/' in full_name else full_name
        query_parts.append(repo_short)

    query = ' '.join(query_parts) if query_parts else 'awesome'

    try:
        repos, total, incomplete = search_github(query, limit=limit + 3, sort='stars', language=language or '')
    except Exception:
        repos, total, incomplete = [], 0, False

    similar = [r for r in repos if r.name.lower() != full_name.lower()][:limit]

    if len(similar) < 2 and language:
        try:
            fallback_repos, _, _ = search_github(query, limit=limit + 3, sort='stars')
            for r in fallback_repos:
                if r.name.lower() != full_name.lower() and not any(s.name.lower() == r.name.lower() for s in similar):
                    similar.append(r)
                if len(similar) >= limit:
                    break
        except Exception:
            pass

    analyzed_list = []
    for r in similar:
        analysis = analyze_repository(r, fetch_readme=False)
        data = analysis.to_dict()
        reasons = []
        if meaningful_topics:
            matched_topics = [t for t in meaningful_topics if t.lower() in (r.description or '').lower() or t.lower() in (r.repo or '').lower()]
            if matched_topics:
                reasons.append(f'Chủ đề #{matched_topics[0]}')
        if language and r.language and language.lower() == r.language.lower():
            reasons.append(f'Cùng ngôn ngữ {r.language}')
        if not reasons:
            reasons.append('Cùng lĩnh vực & xếp hạng sao cao')
        data['similarity_reason'] = ' · '.join(reasons)
        analyzed_list.append(data)

    return {
        'source_repo': full_name,
        'query_used': query,
        'similar_repos': analyzed_list,
        'total_count': len(analyzed_list)
    }


def make_handler(use_ai=False, model=None, deep=False, refresh_cache=False, provider=None):
    page = generate_html_dashboard([], timeframe='search', search_endpoint='/api/search', default_deep=deep).encode()
    slots = threading.BoundedSemaphore(2)
    backup_slot = threading.BoundedSemaphore(1)
    activity = Activity()
    watchlist = load_watchlist()
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, status, data, content_type='application/json; charset=utf-8'):
            content = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(content)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.end_headers()
            try:
                self.wfile.write(content)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass

        def allowed(self):
            expected = f'127.0.0.1:{self.server.server_port}'
            return self.headers.get('Host') == expected and self.headers.get('Origin', f'http://{expected}') == f'http://{expected}'

        def do_GET(self):
            parsed = urllib.parse.urlsplit(self.path)
            route = parsed.path
            if not self.allowed():
                self.send(403, {'error': 'Truy cập local không hợp lệ.'})
            elif route == '/':
                self.send(200, page, 'text/html; charset=utf-8')
            elif route == '/api/ai-activity':
                self.send(200, activity.snapshot())
            elif route == '/api/feedback':
                from src.history_db import get_all_feedback
                self.send(200, get_all_feedback())
            elif route == '/api/adaptive-watchlist':
                from src.history_db import extract_adaptive_preferences
                self.send(200, extract_adaptive_preferences())
            elif route == '/api/knowledge':
                from src.history_db import get_learned_knowledge
                self.send(200, get_learned_knowledge())
            elif route == '/api/bookmarks':
                from src.history_db import get_all_bookmarks
                self.send(200, get_all_bookmarks())
            elif route == '/api/watchlist':
                self.send(200, watchlist or load_watchlist())
            elif route == '/api/history':
                from src.history_db import get_recent_history_summary, get_repo_trajectory
                params = urllib.parse.parse_qs(parsed.query)
                repo_name = (params.get('repo') or [''])[0].strip()
                if repo_name:
                    self.send(200, {'full_name': repo_name, **get_repo_trajectory(repo_name)})
                else:
                    self.send(200, {'items': get_recent_history_summary(limit=30)})
            else:
                self.send(404, {'error': 'Không tìm thấy.'})

        def do_POST(self):
            action = {'/api/chat': 'Q&A', '/api/analyze-repo': 'Trending · repo',
                      '/api/search': 'Trending · danh sách'}.get(self.path)
            if action:
                with activity.track(action):
                    return self.handle_post()
            return self.handle_post()

        def handle_post(self):
            nonlocal watchlist
            if not self.allowed():
                self.send(403, {'error': 'Chỉ nhận tìm kiếm từ dashboard local.'}); return
            if self.path == '/api/project-backup':
                self.handle_project_backup()
                return
            if self.path == '/api/bookmarks':
                try:
                    length = int(self.headers.get('Content-Length', '0'))
                    if not 0 < length <= 65536:
                        raise ValueError('Dữ liệu bookmark không hợp lệ.')
                    payload = json.loads(self.rfile.read(length))
                    action = payload.get('action', 'save')
                    full_name = payload.get('full_name')
                    if not full_name or not isinstance(full_name, str):
                        raise ValueError('Tên repo không hợp lệ.')
                    from src.history_db import save_bookmark, delete_bookmark
                    if action == 'delete':
                        deleted = delete_bookmark(full_name)
                        self.send(200, {'status': 'deleted', 'full_name': full_name, 'success': deleted})
                    else:
                        result = save_bookmark(
                            full_name=full_name,
                            repo_data=payload.get('repo_data'),
                            tags=payload.get('tags'),
                            notes=payload.get('notes'),
                        )
                        self.send(200, {'status': 'saved', 'bookmark': result})
                except Exception as exc:
                    self.send(400, {'error': str(exc)})
                return

            if self.path == '/api/feedback':
                try:
                    length = int(self.headers.get('Content-Length', '0'))
                    if not 0 < length <= 4096:
                        raise ValueError('Dữ liệu feedback không hợp lệ.')
                    payload = json.loads(self.rfile.read(length))
                    full_name = payload.get('full_name')
                    if not full_name or not isinstance(full_name, str):
                        raise ValueError('Tên repo không hợp lệ.')
                    from src.history_db import set_repo_feedback
                    result = set_repo_feedback(
                        full_name=full_name,
                        rating=payload.get('rating'),
                        status=payload.get('status'),
                        notes=payload.get('notes'),
                    )
                    self.send(200, result)
                except Exception as exc:
                    self.send(400, {'error': str(exc)})
                return

            if self.path == '/api/sync-watchlist':
                try:
                    from src.history_db import extract_adaptive_preferences
                    from src.watchlist import merge_watchlists
                    prefs = extract_adaptive_preferences()
                    watchlist = save_watchlist(merge_watchlists(watchlist, prefs))
                    self.send(200, {'status': 'success', 'watchlist': watchlist, 'added': prefs})
                except Exception as exc:
                    self.send(500, {'error': str(exc)})
                return

            if self.path == '/api/watchlist':
                try:
                    length = int(self.headers.get('Content-Length', '0'))
                    if not 0 < length <= 32768:
                        raise ValueError('Dữ liệu watchlist không hợp lệ.')
                    payload = json.loads(self.rfile.read(length))
                    watchlist = save_watchlist(payload)
                    self.send(200, {'status': 'saved', 'watchlist': watchlist})
                except Exception as exc:
                    self.send(400, {'error': str(exc)})
                return

            if self.path == '/api/chat':
                try:
                    length = int(self.headers.get('Content-Length', '0'))
                    if not 0 < length <= 16384:
                        raise ValueError('Dữ liệu câu hỏi không hợp lệ.')
                    payload = json.loads(self.rfile.read(length))
                    full_name = payload.get('full_name')
                    question = payload.get('question')
                    if not full_name or not question:
                        raise ValueError('Thiếu tên repo hoặc câu hỏi.')
                    from src.repo_chat import ask_repo
                    req_use_ai, req_provider, req_model, req_api_key, req_base_url = _resolve_request_ai_options(_trending_request(payload))
                    ai_kwargs = _build_ai_kwargs(req_provider, req_api_key, req_base_url)
                    ans = ask_repo(
                        full_name=full_name,
                        question=question,
                        use_ai=req_use_ai,
                        model=req_model,
                        history=payload.get('history'),
                        **ai_kwargs,
                    )
                    self.send(200, ans)
                except Exception as exc:
                    self.send(400, {'error': str(exc)})
                return

            if self.path == '/api/similar':
                try:
                    length = int(self.headers.get('Content-Length', '0'))
                    if not 0 < length <= 8192:
                        raise ValueError('Dữ liệu yêu cầu không hợp lệ.')
                    payload = json.loads(self.rfile.read(length))
                    self.send(200, find_similar_repositories(payload))
                except Exception as exc:
                    self.send(400, {'error': str(exc)})
                return

            if self.path == '/api/playground':
                try:
                    length = int(self.headers.get('Content-Length', '0'))
                    if not 0 < length <= 8192:
                        raise ValueError('Dữ liệu yêu cầu không hợp lệ.')
                    payload = json.loads(self.rfile.read(length))
                    full_name = payload.get('full_name') or payload.get('name')
                    if not full_name:
                        raise ValueError('Thiếu tên repo.')
                    from src.playground import generate_playground_manifest
                    manifest = generate_playground_manifest(
                        repo_name=full_name,
                        language=payload.get('language', ''),
                        description=payload.get('description', ''),
                        topics=payload.get('topics') or [],
                        quick_run=payload.get('quick_run', ''),
                        repo_type=payload.get('repo_type', 'tool_app'),
                        tech_stack=payload.get('tech_stack') or [],
                    )
                    self.send(200, manifest)
                except Exception as exc:
                    self.send(400, {'error': str(exc)})
                return

            if self.path == '/api/analyze-repo':
                try:
                    length = int(self.headers.get('Content-Length', '0'))
                    if not 0 < length <= 8192:
                        raise ValueError('Dữ liệu yêu cầu không hợp lệ.')
                    payload = json.loads(self.rfile.read(length))
                    self.send(200, analyze_single_repo(_trending_request(payload), watchlist=watchlist))
                except AIProviderError as exc:
                    status = exc.status_code if isinstance(exc.status_code, int) and 400 <= exc.status_code < 600 else 502
                    self.send(status, {'error': str(exc)})
                except (ValueError, TypeError) as exc:
                    self.send(400, {'error': str(exc)})
                except RuntimeError as exc:
                    self.send(502, {'error': str(exc)})
                except Exception:
                    self.send(502, {'error': 'Lỗi khi phân tích bằng AI. Kiểm tra kết nối rồi thử lại.'})
                return

            if self.path not in ('/api/search', '/api/discover'):
                self.send(404, {'error': 'Không tìm thấy.'}); return
            acquired = False
            try:
                length = int(self.headers.get('Content-Length', '0'))
                discovery = self.path == '/api/discover'
                if not 0 < length <= (320000 if discovery else 4096):
                    raise ValueError('Dữ liệu tìm kiếm quá lớn hoặc trống.')
                payload = json.loads(self.rfile.read(length))
                if discovery:
                    if length > 16384 and isinstance(payload, dict) and payload.get('action') not in ('save', 'report'):
                        raise ValueError('Dữ liệu tìm kiếm quá lớn.')
                    # Local navigation and schedule controls must remain available during searches.
                    if isinstance(payload, dict) and payload.get('action') in (
                            'overview', 'get', 'move', 'recommend', 'trial_list', 'release_status', 'review_list', 'project_list', 'project_save', 'project_archive',
                            'track_list', 'track_get', 'track_add', 'track_delete', 'track_pause', 'track_read'):
                        self.send(200, discover_projects(payload))
                        return
                acquired = slots.acquire(blocking=False)
                if not acquired:
                    self.send(429, {'error': 'Server đang phân tích. Hãy đợi lượt hiện tại hoàn thành.'}); return
                if discovery:
                    report = isinstance(payload, dict) and payload.get('action') == 'report'
                    with activity.track('Discovery · báo cáo' if report else 'Discovery · tìm kiếm'):
                        self.send(200, discover_projects(payload))
                    return
                self.send(200, search_and_analyze(_trending_request(payload, batch=True), watchlist=watchlist,
                                                  refresh_cache=refresh_cache, prefer_ai_cache=True))
            except (ValueError, TypeError) as exc:
                self.send(400, {'error': str(exc)})
            except RuntimeError as exc:
                self.send(502, {'error': str(exc)})
            except Exception:
                self.send(502, {'error': 'Không tải hoặc phân tích được dữ liệu GitHub. Kiểm tra kết nối rồi thử lại.'})
            finally:
                if acquired:
                    slots.release()
        def handle_project_backup(self):
            from src import discovery_backup
            acquired = False
            try:
                length = int(self.headers.get('Content-Length', '0'))
                if not 0 < length <= discovery_backup.MAX_BYTES:
                    raise ValueError('Bản sao lưu phải là JSON, tối đa 20 MiB.')
                acquired = backup_slot.acquire(blocking=False)
                if not acquired:
                    self.send(429, {'error': 'Đang xử lý bản sao lưu khác. Hãy đợi hoàn tất.'})
                    return
                payload = json.loads(self.rfile.read(length))
                self.send(200, discovery_backup.handle(payload))
            except (json.JSONDecodeError, UnicodeDecodeError, TypeError, RecursionError):
                self.send(400, {'error': 'Bản sao lưu không hợp lệ hoặc vượt giới hạn. Hãy kiểm tra tệp JSON và phiên bản.'})
            except ValueError as exc:
                self.send(400, {'error': str(exc)})
            except Exception:
                self.send(502, {'error': 'Không xử lý được bản sao lưu. Dữ liệu hiện có vẫn được giữ. Hãy thử lại.'})
            finally:
                if acquired:
                    backup_slot.release()

    return Handler


def serve_dashboard(port=8766, use_ai=False, model=None, deep=False, open_browser=True, refresh_cache=False, provider=None):
    from src import discovery_tracking
    server = ThreadingHTTPServer(('127.0.0.1', port), make_handler(use_ai, model, deep, refresh_cache, provider=provider))
    url = f'http://127.0.0.1:{server.server_port}/'
    print(f'Dashboard tìm kiếm GitHub: {url}\nNhấn Ctrl+C để dừng server.', flush=True)
    if open_browser:
        webbrowser.open(url)
    stop = threading.Event()
    tracker = threading.Thread(target=discovery_tracking.worker, args=(stop,), daemon=True)
    tracker.start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        server.server_close()
        tracker.join(timeout=1)
