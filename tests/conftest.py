import os
import sys
import tempfile
from pathlib import Path

# Run every test against a throw-away database and with NO api key (demo mode).
_tmp = tempfile.mkdtemp()
os.environ["PMAI_DB"] = str(Path(_tmp) / "test.db")
os.environ.pop("ANTHROPIC_API_KEY", None)
os.environ.pop("GEMINI_API_KEY", None)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def fresh_db(tmp_path, monkeypatch):
    import config
    import db
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    db.init_db()
    yield


import pytest


@pytest.fixture(autouse=True)
def _reset_model_cooldowns():
    import llm
    llm._cooldown.clear()
    yield
    llm._cooldown.clear()


@pytest.fixture(autouse=True)
def _switch_off_new_checks_by_default(monkeypatch):
    """Existing tests are about other things; the new checks have their own tests."""
    import config
    monkeypatch.setattr(config, "VERIFY_ANSWER_KEYS", False)
    monkeypatch.setattr(config, "LIVE_PRICES", False)
    monkeypatch.setenv("PMAI_SKIP_INTRO", "1")
    monkeypatch.setattr(config, "REQUIRE_EVIDENCE", False)
