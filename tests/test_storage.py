"""Exercise real writes through the same default paths used by the dashboard."""
from pathlib import Path

from src import fetcher, history_db, watchlist
from src.analyzer import analyze_repository
from src.scraper import TrendingRepo
from tests.storage import IsolatedStorageTestCase


class TestDefaultStorage(IsolatedStorageTestCase):
    def test_analyzer_records_history_in_the_temporary_database(self):
        self.assertEqual(Path(history_db.DEFAULT_DB_PATH), self.storage_root / "history.db")
        repo = TrendingRepo("team/tool", "team", "tool", "https://github.com/team/tool",
                            "Sample", "Python", "#fff", "100", "10", "20", "daily")
        result = analyze_repository(repo, fetch_readme=False)
        self.assertEqual(result.times_seen, 1)
        self.assertEqual(history_db.get_repo_trajectory(repo.name, db_path=self.db_path)["times_seen"], 1)

    def test_cache_and_watchlist_are_private_to_this_test(self):
        cache = self.storage_root / ".cache"
        prefs = self.storage_root / "watchlist.json"
        self.assertEqual(Path(fetcher.CACHE_DIR), cache)
        self.assertEqual(Path(watchlist.DEFAULT_WATCHLIST_FILE), prefs)
        fetcher.save_cached_readme("team", "tool", "fixture")
        watchlist.save_watchlist({"keywords": ["fixture"]})
        self.assertEqual((cache / "team_tool_README.md").read_text(encoding="utf-8"), "fixture")
        self.assertEqual(watchlist.load_watchlist(str(prefs))["keywords"], ["fixture"])
