"""Create a source release using an explicit file allowlist."""
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
NAME = 'github-trending-analyzer-v2.5'


def main():
    files = [ROOT / name for name in (
        'gh_trending.py', 'trending', 'start_dashboard.bat', 'README.md', '.env.example',
        'src/discovery.html', 'src/discovery_tracking.js', 'src/discovery_projects.js', 'src/discovery_trials.js',
        'src/discovery_backup.js', 'src/discovery_releases.js', 'src/discovery_review.js', 'src/discovery_trial_comparison.js',
        'tests/test_discovery_backup_ui.js', 'tests/test_discovery_releases_ui.js',
        'tests/test_discovery_review_ui.js', 'tests/test_discovery_trial_comparison.js',
        'tests/test_discovery_trial_comparison_ui.js', '.github/workflows/tests.yml',
        'watchlist.json', 'SKILL.md', 'PROJECT_REVIEW.md', 'RESEARCH_SAMPLE_VI.md')]
    for folder, pattern in [('src', '*.py'), ('tests', '*.py'), ('docs', '*.md'), ('scripts', '*.py'), ('.agents/skills/github-trending-analyzer', '*.md')]:
        files.extend(sorted((ROOT / folder).rglob(pattern)))
    files = sorted(set(files))
    manifest = {path.relative_to(ROOT).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest() for path in files}
    output = ROOT / 'dist'
    output.mkdir(exist_ok=True)
    archive = output / (NAME + '.zip')
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as release:
        for path in files:
            release.write(path, 'github-trending-analyzer/' + str(path.relative_to(ROOT)))
        release.writestr('github-trending-analyzer/MANIFEST.json', json.dumps(manifest, indent=2, ensure_ascii=False) + '\n')
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    (output / (NAME + '.sha256')).write_text(f'{digest}  {archive.name}\n', encoding='utf-8')
    print(f'{archive}\n{len(files)} files + MANIFEST.json; {archive.stat().st_size:,} bytes\nSHA-256: {digest}')


if __name__ == '__main__':
    main()
