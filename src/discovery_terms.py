"""Shared vocabulary for search queries, ranking and README excerpts."""
import re
import unicodedata


STOP = set('''toi muon lam dang bang mot cho va cua the de tim cac cong cu phuc vu trong qua trinh
tao kien thuc ho tro giup voi dung co can nhung gi hay lien quan den nao duoc su phan mem giai
phap project tool tools for and with the how to find using help phat trien thu vien khi tren
tu nhieu nhu sao cach nhat ra do nay rat sang da in an of on from during via a is
that which into please use'''.split())

# Translate phrases before removing stop words. Prefer the longest phrase at each position.
TRANSLATE = {
    'toi uu': 'optimization', 'dung luong': 'size', 'giam dung luong': 'reduce size',
    'hieu nang': 'performance', 'bo nho': 'memory', 'kiem thu': 'testing', 'kiem tra': 'testing',
    'tu dong hoa': 'automation', 'tu dong': 'automation', 'nen anh': 'image compression',
    'nen hinh anh': 'image compression', 'nen am thanh': 'audio compression', 'am thanh': 'audio',
    'xu ly anh': 'image processing', 'giao dien': 'ui', 'quan ly': 'management',
    'co so du lieu': 'database', 'du lieu': 'data', 'go loi tu xa': 'remote debugging',
    'go loi': 'debugging', 'loi': 'errors', 'tai lieu': 'documentation', 'huong dan': 'tutorial',
    'trinh duyet': 'browser', 'dong lenh': 'cli', 'theo doi': 'tracking', 'su kien': 'events',
    'quang cao tuong tac': 'playable ads', 'quang cao': 'ads', 'tuong tac': 'interactive',
    'bien dich': 'compiler', 'xuat': 'export', 'bao cao': 'report', 'tai nguyen': 'assets',
    'chuyen doi': 'convert', 'chuyen': 'convert', 'tep': 'file', 'trung lap': 'duplicate',
    'hang doi': 'queue', 'tac vu': 'task', 'chay nen': 'background',
    'giam': 'reduce', 'ghi': 'write', 'bieu do': 'chart', 'giam sat': 'monitoring',
    'truc quan hoa': 'visualization', 'end card': 'endcard', 'command line': 'cli',
}
_PHRASES = re.compile(r'\b(?:' + '|'.join(sorted(TRANSLATE, key=len, reverse=True)) + r')\b')
_TOKENS = re.compile(r'\.net\b|[a-z0-9][a-z0-9#+]*(?:\.[a-z0-9]+)*')

ALIASES = {
    'size': ('size', 'sizes', 'dung luong'),
    'compression': ('compression', 'compress', 'compressed', 'compressor', 'nen anh', 'nen am thanh'),
    'testing': ('test', 'tests', 'testing', 'kiem thu'),
    'automation': ('automation', 'automate', 'automated', 'automating', 'tu dong hoa'),
    'optimization': ('optimization', 'optimisation', 'optimise', 'optimize', 'optimizing', 'optimising', 'toi uu'),
    'debugging': ('debugging', 'debug', 'diagnostics', 'go loi'),
    'tracking': ('tracking', 'analytics', 'theo doi'), 'events': ('event', 'events', 'su kien'),
    'performance': ('performance', 'fps', 'hieu nang'), 'memory': ('memory', 'ram', 'bo nho'),
    'cli': ('cli', 'command line', 'dong lenh'), 'ui': ('ui', 'user interface', 'giao dien'),
    'monitoring': ('monitor', 'monitoring', 'giam sat'), 'browser': ('browser', 'browsers', 'trinh duyet'),
    'file': ('file', 'files', 'tep'), 'task': ('task', 'tasks', 'jobs', 'tac vu'),
    'queue': ('queue', 'queues', 'hang doi'), 'chart': ('chart', 'charts', 'bieu do'),
    'image': ('image', 'images', 'hinh anh'), 'database': ('database', 'databases', 'co so du lieu'),
    'convert': ('convert', 'converter', 'conversion', 'chuyen doi'),
    'read': ('read', 'reader', 'reading'), 'write': ('write', 'writer', 'writing'),
    'endcard': ('endcard', 'end card'),
    'audio': ('audio', 'am thanh'), 'export': ('export', 'exporting', 'exported', 'xuat'),
    'background': ('background', 'chay nen'), 'duplicate': ('duplicate', 'duplicates', 'trung lap'),
    'documentation': ('documentation', 'docs', 'tai lieu'), 'tutorial': ('tutorial', 'guide', 'huong dan'),
    'errors': ('error', 'errors', 'loi'), 'node.js': ('node.js', 'nodejs'),
    'c#': ('c#', 'csharp'), '.net': ('.net', 'dotnet'),
}

# Apply the Playworks-specific vocabulary only for related requests.
PLAYWORKS_ALIASES = {
    'endcard': ('endcard', 'end card', 'cta'), 'playworks': ('playworks', 'lunalabs', 'luna'),
    'luna': ('playworks', 'lunalabs', 'luna'), 'playable': ('playable', 'playables', 'quang cao tuong tac'),
    'ads': ('ads', 'ad', 'quang cao'), 'automation': ALIASES['automation'] + ('cli', 'command line', 'mcp'),
}
PLAYWORKS_STACK = {'unity', 'luna', 'playworks', 'playable', 'ads', 'ad', 'c#'}
PLAYWORKS_HINTS = {'unity', 'texture', 'textures', 'webgl', 'playable', 'endcard', 'cta', 'dotween'}
PLAYWORKS_QUERIES = ('unity "playable ads" luna', 'unity "playworks"', 'unity "playable ads"',
                     'unity asset size analyzer', 'unity texture optimization', 'unity editor automation',
                     'playable ads testing', 'unity playable ads template', 'unity mcp editor',
                     'unity build report', 'unity asset compression', 'playable ads endcard')

for _noun in ('texture', 'asset', 'request', 'container', 'migration', 'report'):
    ALIASES[_noun] = (_noun, _noun + 's')
ALIASES['texture'] += ('texture2d',)
_CANONICAL = {word: root for root, variants in ALIASES.items() for word in variants
              if ' ' not in word and word not in ALIASES}
# Compression can be evidence for a size query, but keep it distinct when planning.
ALIASES['size'] += ('compression', 'compress')


def fold(text):
    text = text.lower().replace('đ', 'd')
    if text.isascii():
        return text
    return ''.join(c for c in unicodedata.normalize('NFD', text) if not unicodedata.combining(c))


def keywords(text):
    # Distinguish đọc from English doc, and nén from nền or nên, before folding.
    text = re.sub(r'\bđọc\b', 'read', text, flags=re.I)
    text = re.sub(r'\bnén\b(?!\s+(?:ảnh|hình|âm)\b)', 'compression', text, flags=re.I)
    text = _PHRASES.sub(lambda m: TRANSLATE[m[0]], ' '.join(fold(text).split()))
    tokens = (_CANONICAL.get(word, word) for word in _TOKENS.findall(text) if word not in STOP and len(word) > 1)
    return list(dict.fromkeys(tokens))[:18]


def matched_terms(text, terms, playworks=False):
    """Match complete tokens (including C#, .NET and Node.js) and multiword aliases."""
    tokens = _TOKENS.findall(fold(text))
    words = set(tokens)
    phrase = ' ' + ' '.join(tokens) + ' '

    def match(term):
        variants = ALIASES.get(term, (term,))
        if playworks:
            variants = PLAYWORKS_ALIASES.get(term, variants)
        return any(v in words or (' ' in v and ' ' + v + ' ' in phrase) for v in variants)
    return [term for term in terms if match(term)]
