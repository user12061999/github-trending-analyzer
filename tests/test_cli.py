import io
import json
import os
import tempfile
import unittest
from unittest.mock import patch

import gh_trending
from src.analyzer import RepoAnalysis
from src.scraper import TrendingRepo
from tests.storage import IsolatedStorageTestCase


def _make_repo(name: str) -> TrendingRepo:
    owner, repo = name.split("/", 1)
    return TrendingRepo(
        name=name,
        owner=owner,
        repo=repo,
        url=f"https://github.com/{name}",
        description="CLI developer tool",
        language="Python",
        language_color="#3572A5",
        stars_total="500",
        forks_total="20",
        stars_since="50",
        timeframe="daily",
    )


def _make_analysis(name: str, is_alt: bool = False) -> RepoAnalysis:
    owner, repo = name.split("/", 1)
    return RepoAnalysis(
        name=name,
        owner=owner,
        repo=repo,
        url=f"https://github.com/{name}",
        language="Python",
        stars_total="500",
        stars_since="50",
        timeframe="daily",
        description="CLI tool",
        category="Developer Tool",
        core_purpose="Helps developers.",
        commercial_alternative="PaidSaaS" if is_alt else "",
        is_commercial_alt=is_alt,
    )


class TestCLIFilteringAndJson(IsolatedStorageTestCase):
    def test_limit_is_applied_after_filtering_and_json_still_writes_output(self):
        repos = [_make_repo("org/regular"), _make_repo("org/open-alt")]
        analyses = [_make_analysis("org/regular", is_alt=False), _make_analysis("org/open-alt", is_alt=True)]

        with tempfile.TemporaryDirectory() as tmpdir:
            md_path = os.path.join(tmpdir, "out.md")
            stdout_buf = io.StringIO()
            stderr_buf = io.StringIO()

            with patch.object(
                gh_trending.sys,
                "argv",
                ["gh_trending.py", "--limit", "1", "--alt", "--json", "-o", md_path],
            ), patch("gh_trending.get_trending_repos", return_value=repos) as mock_get, patch(
                "gh_trending.analyze_batch", return_value=analyses
            ), patch("sys.stdout", stdout_buf), patch("sys.stderr", stderr_buf):
                gh_trending.main()

            # Should NOT truncate before filtering when --alt is set
            self.assertIsNone(mock_get.call_args.kwargs.get("limit"))
            parsed = json.loads(stdout_buf.getvalue())
            self.assertEqual(len(parsed), 1)
            self.assertEqual(parsed[0]["name"], "org/open-alt")
            self.assertTrue(os.path.isfile(md_path))
            with open(md_path, encoding="utf-8") as f:
                self.assertIn("org/open-alt", f.read())


if __name__ == "__main__":
    unittest.main()
