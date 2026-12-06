"""
config.py - settings in one place, and the API key loader.

Change PASS_MARK here to change the pass mark everywhere.
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).parent

# ---- Settings you may want to change -------------------------------------
PASS_MARK = 50            # a student needs this percentage or more to pass a test
TEST_QUESTIONS = 10       # number of multiple-choice questions in each test
MODEL = "claude-sonnet-5-5"            # used only when you use a Claude key
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-flash-latest")  # used when you use a Google (Gemini) key
IDEAS_TIME_LIMIT = 240      # seconds to wait for project ideas before saying Google is too slow

# ---- Quality and honesty checks ----------------------------------------------
# A second, independent AI pass solves each question; questions where it disagrees with the answer key are dropped.
LIVE_PRICES = os.environ.get("PMAI_LIVE_PRICES", "1").strip().lower() in ("1", "true", "yes")
VERIFY_ANSWER_KEYS = os.environ.get("PMAI_VERIFY_KEYS", "1").strip().lower() in ("1", "true", "yes")
# Before a section test opens, the student must upload evidence of their build and answer questions about it.
REQUIRE_EVIDENCE = os.environ.get("PMAI_REQUIRE_EVIDENCE", "1").strip().lower() in ("1", "true", "yes")
MAX_EVIDENCE_BYTES = 4 * 1024 * 1024

# ---- Exam protection ---------------------------------------------------------
EXAM_MAX_VIOLATIONS = 3          # leaving the exam window this many times submits the exam automatically
EXAM_SECONDS_PER_QUESTION = 90   # time allowed per question
EXAM_REQUIRE_FULLSCREEN = True   # ask the browser for full screen when the exam starts
# Set PMAI_REQUIRE_EXAM_CODE=1 in a lab: the student then needs the invigilator's code to start any test.
REQUIRE_EXAM_CODE = os.environ.get("PMAI_REQUIRE_EXAM_CODE", "").strip().lower() in ("1", "true", "yes")
EXAM_CODE_MINUTES = 15           # an invigilator code works for this long
DB_PATH = os.environ.get("PMAI_DB", str(BASE_DIR / "pmai.db"))


# ---- API keys --------------------------------------------------------------
def _read_key_file(name):
    """First line of a key file that sits in this folder (utf-8-sig drops the hidden mark Notepad can add)."""
    key_file = BASE_DIR / name
    if key_file.exists():
        lines = key_file.read_text(encoding="utf-8-sig").strip().splitlines()
        if lines and lines[0].strip():
            return lines[0].strip().strip('"').strip("'")
    return None


def _load_api_key():
    """Google (Gemini) key: GEMINI_API_KEY, or the first line of gemini_key.txt.
    Claude key: ANTHROPIC_API_KEY, or the first line of api_key.txt.
    If both exist, the Google key is used."""
    if not os.environ.get("GEMINI_API_KEY"):
        key = _read_key_file("gemini_key.txt")
        if key:
            os.environ["GEMINI_API_KEY"] = key
    if not os.environ.get("ANTHROPIC_API_KEY"):
        key = _read_key_file("api_key.txt")
        if key:
            os.environ["ANTHROPIC_API_KEY"] = key
    _load_hosting_secrets()


def _load_hosting_secrets():
    """On Streamlit Community Cloud the keys are typed into the app's Secrets box. Copy them into the environment so the rest
    of the app finds them the same way as on your own computer. Does nothing when there are no secrets."""
    try:
        import streamlit as st
        for name in ("GEMINI_API_KEY", "ANTHROPIC_API_KEY", "PMAI_ADMIN_PASSWORD", "DATABASE_URL", "PMAI_MAX_PROJECTS"):
            if not os.environ.get(name) and name in st.secrets:
                os.environ[name] = str(st.secrets[name]).strip()
    except Exception:
        pass


_load_api_key()


def admin_password():
    """The invigilator password: environment variable PMAI_ADMIN_PASSWORD, or the first line of admin_key.txt."""
    return os.environ.get("PMAI_ADMIN_PASSWORD") or _read_key_file("admin_key.txt")
