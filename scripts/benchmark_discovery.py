"""Offline Discovery ranking benchmark. No AI, network, or user cache required."""
import os
import sys
import tempfile
from pathlib import Path
from statistics import median
from time import perf_counter
from unittest.mock import patch

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import discovery, discovery_sources as sources, fetcher
from tests.discovery_cases import CASES, CORPUS, PROFILE


def evaluate(profile='', warm=True):
    """Replay the same candidates. Count simulated remote reads, including failed ones."""
    documents = {name: content for name, _, content in CORPUS}
    cached = set(documents) if warm else set()

    def candidates(*args):
        return [sources.entry('github', 'sample/' + name, 'https://github.com/sample/' + name,
                              excerpt, via='fixed') for name, excerpt, _ in CORPUS]

    def read(owner, repo, **options):
        return dict(content=documents[repo], freshness='cached' if repo in cached else 'fresh')

    results = []
    with (
        tempfile.TemporaryDirectory() as directory,
        patch.object(fetcher, 'CACHE_DIR', directory),
        patch.dict(os.environ, {'GH_TRENDING_README_CACHE_TTL': '86400'}),
        patch.object(discovery, 'collect', candidates),
        patch.object(sources, 'fetch_repo_readme', side_effect=read) as fetch,
    ):
        for name in cached:
            fetcher.save_cached_readme('sample', name, documents[name])
        for group, lang, query, expected, reason in CASES:
            fetch.reset_mock()
            start = perf_counter()
            data = discovery.discover(dict(query=query, profile=profile, mode='quick', sources=['github']))
            ms = (perf_counter() - start) * 1000
            names = [row['title'].split('/')[-1] for row in data['results']]
            position = names.index(expected) + 1 if expected in names else None
            reads = sum(call.args[1] not in cached for call in fetch.call_args_list)
            results.append(dict(group=group, lang=lang, query=query, target=expected, reason=reason,
                                rank=position, top5=position is not None and position <= 5, reads=reads, ms=ms))
    return results


def main():
    for warm in (False, True):
        for profile in ('', PROFILE):
            results = evaluate(profile, warm)
            print('cache=%s profile=%s' % ('warm' if warm else 'empty', 'Unity' if profile else 'off'))
            for group in ('Unity', 'Other'):
                cases = [r for r in results if r['group'] == group]
                misses = [r['target'] for r in cases if not r['top5']]
                print(f"  {group}  top5={len(cases)-len(misses)}/{len(cases)}  "
                      f"reads={sum(r['reads'] for r in cases)}  max={max(r['reads'] for r in cases)}  "
                      f"median={median(r['ms'] for r in cases):.2f} ms  misses={','.join(misses) or '-'}")


if __name__ == '__main__':
    main()
