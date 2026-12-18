"""Keep pytest state isolated from the developer's normal local workspace."""

import os
import shutil
from pathlib import Path


TEST_RUNTIME = Path(__file__).resolve().parents[1] / ".runtime" / "tests"
shutil.rmtree(TEST_RUNTIME, ignore_errors=True)
TEST_RUNTIME.mkdir(parents=True, exist_ok=True)
os.environ["DOCUMENT_STORAGE_DIR"] = str(TEST_RUNTIME / "documents")
os.environ["DATABASE_URL"] = "sqlite://insuretwin.sqlite3"
