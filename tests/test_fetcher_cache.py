import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

from src import fetcher


class TestReadmeCache(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.cache_patch = patch.object(fetcher, "CACHE_DIR", self.temp_dir.name)
        self.cache_patch.start()

    def tearDown(self):
        self.cache_patch.stop()
        self.temp_dir.cleanup()

    def test_fresh_cache_returns_timestamp_and_skips_network(self):
        fetched_at = datetime.now(timezone.utc).isoformat()
        fetcher.save_cached_readme("team", "tool", "cached README contents are long enough", "https://raw.example/readme", fetched_at)

        with patch("src.fetcher.urllib.request.urlopen") as request:
            result = fetcher.fetch_repo_readme("team", "tool", return_metadata=True, cache_ttl_seconds=3600)

        self.assertEqual(result["content"], "cached README contents are long enough")
        self.assertEqual(result["freshness"], "cached")
        self.assertEqual(result["source_url"], "https://raw.example/readme")
        self.assertLess(result["cache_age_seconds"], 60)
        request.assert_not_called()

    def test_expired_cache_is_used_as_labeled_fallback_on_network_error(self):
        old_time = (datetime.now(timezone.utc) - timedelta(days=3)).isoformat()
        fetcher.save_cached_readme("team", "tool", "stale README contents are long enough", "https://raw.example/readme", old_time)

        with patch("src.fetcher.urllib.request.urlopen", side_effect=OSError("offline")):
            result = fetcher.fetch_repo_readme("team", "tool", return_metadata=True, cache_ttl_seconds=60)

        self.assertEqual(result["content"], "stale README contents are long enough")
        self.assertEqual(result["freshness"], "stale")
        self.assertGreaterEqual(result["cache_age_seconds"], 3 * 24 * 60 * 60)

    def test_expired_cache_refreshes_and_records_new_provenance(self):
        old_time = (datetime.now(timezone.utc) - timedelta(days=3)).isoformat()
        fetcher.save_cached_readme("team", "tool", "old README contents are long enough", "https://raw.example/old", old_time)
        response = MagicMock()
        response.status = 200
        response.read.return_value = b"A freshly downloaded README with enough content."

        with patch("src.fetcher.urllib.request.urlopen", return_value=MagicMock(__enter__=MagicMock(return_value=response))) as request:
            result = fetcher.fetch_repo_readme("team", "tool", return_metadata=True, cache_ttl_seconds=60)

        self.assertEqual(result["content"], "A freshly downloaded README with enough content.")
        self.assertEqual(result["freshness"], "fresh")
        self.assertEqual(result["cache_age_seconds"], 0)
        self.assertEqual(request.call_count, 1)
        with open(os.path.join(self.temp_dir.name, "team_tool_README.md.meta.json"), encoding="utf-8") as meta_file:
            self.assertEqual(json.load(meta_file)["source_url"], "https://raw.githubusercontent.com/team/tool/HEAD/README.md")

    def test_refresh_bypasses_fresh_cache(self):
        fetcher.save_cached_readme("team", "tool", "cached README contents are long enough")
        response = MagicMock()
        response.status = 200
        response.read.return_value = b"A new README fetched after refresh, long enough."

        with patch("src.fetcher.urllib.request.urlopen", return_value=MagicMock(__enter__=MagicMock(return_value=response))) as request:
            result = fetcher.fetch_repo_readme("team", "tool", refresh=True, return_metadata=True)

        self.assertEqual(result["freshness"], "fresh")
        request.assert_called_once()

    def test_zero_ttl_disables_cache_reuse(self):
        fetcher.save_cached_readme("team", "tool", "cached README contents are long enough")
        response = MagicMock()
        response.status = 200
        response.read.return_value = b"A new README fetched with TTL zero, long enough."

        with patch("src.fetcher.urllib.request.urlopen", return_value=MagicMock(__enter__=MagicMock(return_value=response))) as request:
            result = fetcher.fetch_repo_readme("team", "tool", cache_ttl_seconds=0, return_metadata=True)

        self.assertEqual(result["freshness"], "fresh")
        request.assert_called_once()

    def test_cache_ttl_environment_must_be_nonnegative_integer(self):
        with patch.dict(os.environ, {"GH_TRENDING_README_CACHE_TTL": "bad"}):
            with self.assertRaises(ValueError):
                fetcher.fetch_repo_readme("team", "tool")


if __name__ == "__main__":
    unittest.main()
