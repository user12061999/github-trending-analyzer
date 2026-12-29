"""Shared fixture for tests that use application storage, including worker threads."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from src import fetcher, history_db, watchlist


class IsolatedStorageTestCase(TestCase):
    """Redirect default paths for one test, including calls made by the analyzer."""

    def setUp(self):
        super().setUp()
        directory = TemporaryDirectory(prefix="gh-trending-test-")
        self.addCleanup(directory.cleanup)
        self.storage_root = Path(directory.name).resolve()
        self.db_path = str(self.storage_root / "history.db")
        for module, attribute, value in (
            (history_db, "DEFAULT_DB_PATH", self.db_path),
            (history_db, "_INITIALIZED_DB_PATHS", set()),
            (fetcher, "CACHE_DIR", str(self.storage_root / ".cache")),
            (watchlist, "DEFAULT_WATCHLIST_FILE", str(self.storage_root / "watchlist.json")),
        ):
            override = patch.object(module, attribute, value)
            override.start()
            self.addCleanup(override.stop)
