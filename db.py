"""
db.py - saves everything in a small SQLite database file (pmai.db), or in an online Postgres database when
DATABASE_URL is set (see pgcompat.py). SQLite comes with Python, so nothing extra to install on your own computer.
Tables:
  students   - who the student is, and the domain and project idea they chose
  syllabi    - the foundation syllabus for each domain (saved so Claude is called only once)
  lessons    - the lesson for each topic (saved for the same reason)
  attempts   - every test attempt, with the score
  plans         - the project plan for a student's chosen project (Stage 3)
  plan_sections - the detailed build guide for each section of that plan
  build_log     - what the student saw at the end of each section (their output notes)
"""

import json
import os
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta

import auth
import config


def database_url():
    """The online database address (DATABASE_URL), or "" to use the pmai.db file on this computer."""
    return os.environ.get("DATABASE_URL", "").strip()


def storage_kind():
    return "online" if database_url() else "file"


def is_temporary():
    """True when accounts are being kept on a disk that is wiped on restart: a hosted app (Streamlit Community Cloud runs the code
    from /mount/src) with no DATABASE_URL. Set PMAI_FORCE_TEMPORARY=1 to test this."""
    if database_url():
        return False
    if os.environ.get("PMAI_FORCE_TEMPORARY"):
        return True
    return str(config.BASE_DIR).replace("\\", "/").startswith("/mount/src")


def connect():
    if database_url():
        import pgcompat
        return pgcompat.connect(database_url())
    con = sqlite3.connect(config.DB_PATH)
    con.row_factory = sqlite3.Row
    return con


_READY = set()


def init_db():
    """Make the tables. On the online database each statement is a trip across the internet, so after it has been done once
    in this running app it is skipped (this was making every click take many seconds)."""
    url = database_url()
    if url:
        if url in _READY:
            return
        _make_tables()
        _READY.add(url)
        return
    _make_tables()


def _make_tables():
    with closing(connect()) as con, con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            roll_no TEXT NOT NULL UNIQUE,
            branch TEXT, domain TEXT, idea_json TEXT
        );
        CREATE TABLE IF NOT EXISTS syllabi (
            domain TEXT PRIMARY KEY, data_json TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS lessons (
            domain TEXT NOT NULL, topic_id INTEGER NOT NULL, data_json TEXT NOT NULL,
            PRIMARY KEY (domain, topic_id)
        );
        CREATE TABLE IF NOT EXISTS attempts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL, track TEXT NOT NULL, topic_id INTEGER NOT NULL,
            questions_json TEXT, answers_json TEXT,
            score INTEGER NOT NULL, passed INTEGER NOT NULL, created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS plans (
            student_id INTEGER NOT NULL, plan_key TEXT NOT NULL,
            data_json TEXT NOT NULL, chosen_title TEXT,
            PRIMARY KEY (student_id, plan_key)
        );
        CREATE TABLE IF NOT EXISTS plan_sections (
            student_id INTEGER NOT NULL, plan_key TEXT NOT NULL, section_id INTEGER NOT NULL,
            data_json TEXT NOT NULL,
            PRIMARY KEY (student_id, plan_key, section_id)
        );
        CREATE TABLE IF NOT EXISTS documents (
            student_id INTEGER NOT NULL, kind TEXT NOT NULL, doc_key TEXT NOT NULL,
            data_json TEXT NOT NULL, updated_at TEXT,
            PRIMARY KEY (student_id, kind, doc_key)
        );
        CREATE TABLE IF NOT EXISTS question_reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT, student_id INTEGER NOT NULL, attempt_id INTEGER,
            track TEXT, topic_id INTEGER, qhash TEXT NOT NULL, question_json TEXT NOT NULL,
            reason TEXT, detail TEXT, status TEXT NOT NULL DEFAULT 'open', staff_note TEXT, created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS blocked_questions (
            qhash TEXT PRIMARY KEY, reason TEXT, created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS evidence (
            student_id INTEGER NOT NULL, plan_key TEXT NOT NULL, section_id INTEGER NOT NULL,
            filename TEXT, mime TEXT, data BLOB, note TEXT, review_json TEXT, answers_json TEXT,
            complete INTEGER NOT NULL DEFAULT 0, updated_at TEXT,
            PRIMARY KEY (student_id, plan_key, section_id)
        );
        CREATE TABLE IF NOT EXISTS teams (
            id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT NOT NULL UNIQUE, owner_id INTEGER NOT NULL,
            plan_key TEXT, created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS exam_codes (
            code TEXT PRIMARY KEY, expires_at TEXT NOT NULL, created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS login_sessions (
            token_hash TEXT PRIMARY KEY, student_id INTEGER NOT NULL, expires_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT, student_id INTEGER NOT NULL, plan_key TEXT NOT NULL,
            branch TEXT, domain TEXT, idea_json TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT,
            UNIQUE (student_id, plan_key)
        );
        CREATE TABLE IF NOT EXISTS idea_library (
            id INTEGER PRIMARY KEY AUTOINCREMENT, student_id INTEGER NOT NULL, domain TEXT NOT NULL, title TEXT NOT NULL,
            idea_json TEXT NOT NULL, created_at TEXT NOT NULL, UNIQUE (student_id, domain, title)
        );
        CREATE TABLE IF NOT EXISTS feedback (
            id INTEGER PRIMARY KEY AUTOINCREMENT, student_id INTEGER, role TEXT, rating INTEGER,
            ratings_json TEXT, liked TEXT, improve TEXT, suggestion TEXT, page TEXT, created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS build_log (
            student_id INTEGER NOT NULL, plan_key TEXT NOT NULL, section_id INTEGER NOT NULL,
            note TEXT, confirmed INTEGER NOT NULL DEFAULT 0, updated_at TEXT,
            PRIMARY KEY (student_id, plan_key, section_id)
        );
        """)
        # older databases were made before passwords existed: add the new columns if they are missing
        have = {r["name"] for r in con.execute("PRAGMA table_info(students)")}
        for column, kind in (("password_hash", "TEXT"), ("salt", "TEXT"),
                             ("failed_attempts", "INTEGER NOT NULL DEFAULT 0"), ("locked_until", "TEXT"),
                             ("consent_at", "TEXT"), ("consent_version", "TEXT"), ("team_id", "INTEGER")):
            if column not in have:
                con.execute(f"ALTER TABLE students ADD COLUMN {column} {kind}")
        have = {r["name"] for r in con.execute("PRAGMA table_info(attempts)")}
        for column, kind in (("violations", "INTEGER NOT NULL DEFAULT 0"), ("supervised", "INTEGER NOT NULL DEFAULT 0"),
                             ("auto_submitted", "INTEGER NOT NULL DEFAULT 0")):
            if column not in have:
                con.execute(f"ALTER TABLE attempts ADD COLUMN {column} {kind}")


# ---- students -------------------------------------------------------------
def _student(row):
    if row is None:
        return None
    d = dict(row)
    for secret in ("password_hash", "salt", "failed_attempts", "locked_until"):
        d.pop(secret, None)          # the rest of the app never sees password data
    d["idea"] = json.loads(d.pop("idea_json")) if d.get("idea_json") else None
    return d


def get_or_create_student(name, roll_no):
    roll_no = roll_no.strip().upper()
    with closing(connect()) as con, con:
        row = con.execute("SELECT * FROM students WHERE roll_no = ?", (roll_no,)).fetchone()
        if row is None:
            con.execute("INSERT INTO students (name, roll_no) VALUES (?, ?)", (name.strip(), roll_no))
            row = con.execute("SELECT * FROM students WHERE roll_no = ?", (roll_no,)).fetchone()
        return _student(row)


NO_PASSWORD_YET = ("This account was made before passwords existed. Open the 'Create account' tab and "
                   "set a password, using the same name and roll number.")


def create_account(name, roll_no, password):
    """Make a new account, or set a password on an old account that has none.

    Returns (student, error). Exactly one of them is None."""
    roll_no = auth.normalize_roll(roll_no)
    with closing(connect()) as con, con:
        row = con.execute("SELECT * FROM students WHERE roll_no = ?", (roll_no,)).fetchone()
        salt = auth.new_salt()
        hashed = auth.hash_password(password, salt)
        if row is None:
            con.execute("INSERT INTO students (name, roll_no, password_hash, salt) VALUES (?, ?, ?, ?)",
                        (" ".join(name.split()), roll_no, hashed, salt))
        elif row["password_hash"]:
            return None, "This roll number already has an account. Please log in instead."
        elif not auth.same_name(row["name"], name):
            return None, "This roll number already exists under a different name. Use the same name as before."
        else:
            con.execute("UPDATE students SET password_hash = ?, salt = ?, failed_attempts = 0, locked_until = NULL "
                        "WHERE roll_no = ?", (hashed, salt, roll_no))
        return _student(con.execute("SELECT * FROM students WHERE roll_no = ?", (roll_no,)).fetchone()), None


def login(roll_no, password):
    """Check a login. Returns (student, error). Too many wrong passwords lock the account for a few minutes."""
    roll_no = auth.normalize_roll(roll_no)
    wrong = "Wrong roll number or password."
    with closing(connect()) as con, con:
        row = con.execute("SELECT * FROM students WHERE roll_no = ?", (roll_no,)).fetchone()
        if row is None:
            return None, wrong
        if not row["password_hash"]:
            return None, NO_PASSWORD_YET
        if row["locked_until"] and datetime.fromisoformat(row["locked_until"]) > datetime.now():
            minutes = int((datetime.fromisoformat(row["locked_until"]) - datetime.now()).total_seconds() // 60) + 1
            return None, f"Too many wrong attempts. Try again in {minutes} minute(s)."
        if auth.verify(password, row["salt"], row["password_hash"]):
            con.execute("UPDATE students SET failed_attempts = 0, locked_until = NULL WHERE id = ?", (row["id"],))
            return _student(row), None
        fails = row["failed_attempts"] + 1
        if fails >= auth.MAX_FAILS:
            until = (datetime.now() + timedelta(minutes=auth.LOCK_MINUTES)).isoformat(timespec="seconds")
            con.execute("UPDATE students SET failed_attempts = 0, locked_until = ? WHERE id = ?", (until, row["id"]))
            return None, f"Too many wrong attempts. This account is locked for {auth.LOCK_MINUTES} minutes."
        con.execute("UPDATE students SET failed_attempts = ? WHERE id = ?", (fails, row["id"]))
        return None, wrong


def get_student(student_id):
    with closing(connect()) as con:
        return _student(con.execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone())


def save_choice(student_id, branch, domain, idea):
    with closing(connect()) as con, con:
        con.execute("UPDATE students SET branch = ?, domain = ?, idea_json = ? WHERE id = ?",
                    (branch, domain, json.dumps(idea), student_id))


# ---- syllabus and lessons (saved so the model is called only once) ------------
def save_syllabus(domain, data):
    with closing(connect()) as con, con:
        con.execute("INSERT OR REPLACE INTO syllabi (domain, data_json) VALUES (?, ?)", (domain, json.dumps(data)))


def load_syllabus(domain):
    with closing(connect()) as con:
        row = con.execute("SELECT data_json FROM syllabi WHERE domain = ?", (domain,)).fetchone()
    return json.loads(row["data_json"]) if row else None


def save_lesson(domain, topic_id, data):
    with closing(connect()) as con, con:
        con.execute("INSERT OR REPLACE INTO lessons (domain, topic_id, data_json) VALUES (?, ?, ?)",
                    (domain, topic_id, json.dumps(data)))


def load_lesson(domain, topic_id):
    with closing(connect()) as con:
        row = con.execute("SELECT data_json FROM lessons WHERE domain = ? AND topic_id = ?",
                          (domain, topic_id)).fetchone()
    return json.loads(row["data_json"]) if row else None


# ---- test attempts ----------------------------------------------------------
def save_attempt(student_id, track, topic_id, questions, answers, score, passed,
                 violations=0, supervised=False, auto_submitted=False):
    with closing(connect()) as con, con:
        cur = con.execute(
            "INSERT INTO attempts (student_id, track, topic_id, questions_json, answers_json, score, passed, created_at,"
            " violations, supervised, auto_submitted) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (student_id, track, topic_id, json.dumps(questions), json.dumps(answers),
             score, 1 if passed else 0, datetime.now().isoformat(timespec="seconds"),
             int(violations), 1 if supervised else 0, 1 if auto_submitted else 0))
        return cur.lastrowid


# ---- invigilator exam codes -------------------------------------------------
def make_exam_code(minutes):
    """Create a 6-digit code that works for `minutes` minutes. Returns (code, expires_at text)."""
    import secrets
    from datetime import timedelta
    code = f"{secrets.randbelow(900000) + 100000}"
    now = datetime.now()
    expires = (now + timedelta(minutes=minutes)).isoformat(timespec="seconds")
    with closing(connect()) as con, con:
        con.execute("DELETE FROM exam_codes WHERE expires_at < ?", (now.isoformat(timespec="seconds"),))
        con.execute("INSERT INTO exam_codes (code, expires_at, created_at) VALUES (?, ?, ?)",
                    (code, expires, now.isoformat(timespec="seconds")))
    return code, expires


def check_exam_code(code):
    code = (code or "").strip()
    if not code:
        return False
    with closing(connect()) as con:
        row = con.execute("SELECT expires_at FROM exam_codes WHERE code = ?", (code,)).fetchone()
    return bool(row) and row["expires_at"] >= datetime.now().isoformat(timespec="seconds")


def integrity_report(limit=200):
    """Recent attempts with their violations, for the invigilator."""
    with closing(connect()) as con:
        return [dict(r) for r in con.execute(
            "SELECT s.name, s.roll_no AS roll, a.track, a.topic_id, a.score, a.passed, a.violations, a.supervised,"
            " a.auto_submitted, a.created_at FROM attempts a JOIN students s ON s.id = a.student_id"
            " ORDER BY a.id DESC LIMIT ?", (limit,))]


def topic_stats(student_id, track):
    """Return {topic_id: {"best": best score, "attempts": count, "passed": True or False}}."""
    stats = {}
    with closing(connect()) as con:
        rows = con.execute("SELECT topic_id, score, passed FROM attempts WHERE student_id = ? AND track = ?",
                           (student_id, track)).fetchall()
    for r in rows:
        s = stats.setdefault(r["topic_id"], {"best": 0, "attempts": 0, "passed": False})
        s["best"] = max(s["best"], r["score"])
        s["attempts"] += 1
        s["passed"] = s["passed"] or bool(r["passed"])
    return stats


# ---- Stage 3: project plan, section guides and build log ---------------------------
def save_plan(student_id, plan_key, data):
    with closing(connect()) as con, con:
        con.execute("INSERT OR REPLACE INTO plans (student_id, plan_key, data_json, chosen_title) VALUES (?, ?, ?, NULL)",
                    (student_id, plan_key, json.dumps(data)))


def load_plan(student_id, plan_key):
    """Return (plan, chosen_title) or (None, None)."""
    with closing(connect()) as con:
        row = con.execute("SELECT data_json, chosen_title FROM plans WHERE student_id = ? AND plan_key = ?",
                          (student_id, plan_key)).fetchone()
    return (json.loads(row["data_json"]), row["chosen_title"]) if row else (None, None)


def update_plan(student_id, plan_key, data):
    """Replace the plan text but keep the chosen title (used to add diagrams to an older plan)."""
    with closing(connect()) as con, con:
        con.execute("UPDATE plans SET data_json = ? WHERE student_id = ? AND plan_key = ?",
                    (json.dumps(data), student_id, plan_key))


def set_chosen_title(student_id, plan_key, title):
    with closing(connect()) as con, con:
        con.execute("UPDATE plans SET chosen_title = ? WHERE student_id = ? AND plan_key = ?",
                    (title, student_id, plan_key))


def save_section(student_id, plan_key, section_id, data):
    with closing(connect()) as con, con:
        con.execute("INSERT OR REPLACE INTO plan_sections (student_id, plan_key, section_id, data_json) VALUES (?, ?, ?, ?)",
                    (student_id, plan_key, section_id, json.dumps(data)))


def load_section(student_id, plan_key, section_id):
    with closing(connect()) as con:
        row = con.execute("SELECT data_json FROM plan_sections WHERE student_id = ? AND plan_key = ? AND section_id = ?",
                          (student_id, plan_key, section_id)).fetchone()
    return json.loads(row["data_json"]) if row else None


def save_build_log(student_id, plan_key, section_id, note, confirmed):
    with closing(connect()) as con, con:
        con.execute(
            "INSERT OR REPLACE INTO build_log (student_id, plan_key, section_id, note, confirmed, updated_at)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (student_id, plan_key, section_id, note, 1 if confirmed else 0,
             datetime.now().isoformat(timespec="seconds")))


def load_build_log(student_id, plan_key, section_id):
    """Return {"note": str, "confirmed": bool}."""
    with closing(connect()) as con:
        row = con.execute("SELECT note, confirmed FROM build_log WHERE student_id = ? AND plan_key = ? AND section_id = ?",
                          (student_id, plan_key, section_id)).fetchone()
    return {"note": row["note"] or "", "confirmed": bool(row["confirmed"])} if row else {"note": "", "confirmed": False}


# ---- paper, book and book details --------------------------------------------
def save_document(student_id, kind, doc_key, data):
    with closing(connect()) as con, con:
        con.execute("INSERT OR REPLACE INTO documents (student_id, kind, doc_key, data_json, updated_at)"
                    " VALUES (?, ?, ?, ?, ?)",
                    (student_id, kind, doc_key, json.dumps(data), datetime.now().isoformat(timespec="seconds")))


def load_document(student_id, kind, doc_key=""):
    with closing(connect()) as con:
        row = con.execute("SELECT data_json FROM documents WHERE student_id = ? AND kind = ? AND doc_key = ?",
                          (student_id, kind, doc_key)).fetchone()
    return json.loads(row["data_json"]) if row else None


# =============================================================================
# Privacy: consent, data export, account deletion
# =============================================================================
CONSENT_VERSION = "2026-11"


def set_consent(student_id, version=CONSENT_VERSION):
    with closing(connect()) as con, con:
        con.execute("UPDATE students SET consent_at = ?, consent_version = ? WHERE id = ?",
                    (datetime.now().isoformat(timespec="seconds"), version, student_id))


def has_consent(student):
    return bool(student and student.get("consent_at") and student.get("consent_version") == CONSENT_VERSION)


def export_student_data(student_id):
    """Everything stored about one student, as plain data (for the 'download my data' button)."""
    with closing(connect()) as con:
        def rows(sql):
            return [dict(r) for r in con.execute(sql, (student_id,))]
        student = _student(con.execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone())
        data = {"student": student,
                "attempts": rows("SELECT track, topic_id, score, passed, violations, auto_submitted, created_at "
                                 "FROM attempts WHERE student_id = ?"),
                "plans": rows("SELECT plan_key, chosen_title, data_json FROM plans WHERE student_id = ?"),
                "plan_sections": rows("SELECT plan_key, section_id, data_json FROM plan_sections WHERE student_id = ?"),
                "documents": rows("SELECT kind, doc_key, data_json, updated_at FROM documents WHERE student_id = ?"),
                "build_notes": rows("SELECT plan_key, section_id, note, confirmed FROM build_log WHERE student_id = ?"),
                "evidence": rows("SELECT plan_key, section_id, filename, note, review_json, answers_json, complete "
                                 "FROM evidence WHERE student_id = ?"),
                "question_reports": rows("SELECT track, topic_id, reason, detail, status, created_at "
                                         "FROM question_reports WHERE student_id = ?")}
    return data


def delete_student(student_id):
    """Remove the account and everything stored about it. If it owned a team, ownership passes to another member."""
    with closing(connect()) as con, con:
        row = con.execute("SELECT team_id FROM students WHERE id = ?", (student_id,)).fetchone()
        team_id = row["team_id"] if row else None
        for table in ("attempts", "plans", "plan_sections", "documents", "build_log", "evidence", "question_reports"):
            con.execute(f"DELETE FROM {table} WHERE student_id = ?", (student_id,))
        con.execute("DELETE FROM students WHERE id = ?", (student_id,))
        con.execute("DELETE FROM login_sessions WHERE student_id = ?", (student_id,))
        if team_id:
            others = con.execute("SELECT id FROM students WHERE team_id = ? ORDER BY id", (team_id,)).fetchall()
            if not others:
                con.execute("DELETE FROM teams WHERE id = ?", (team_id,))
            else:
                con.execute("UPDATE teams SET owner_id = ? WHERE id = ? AND owner_id = ?",
                            (others[0]["id"], team_id, student_id))


# =============================================================================
# Wrong-question reports
# =============================================================================
def question_hash(question):
    """A fingerprint of a question, so the same question is recognised later."""
    import hashlib
    text = " ".join(str(question.get("question", "")).lower().split())
    options = sorted(" ".join(str(o).lower().split()) for o in question.get("options", []))
    return hashlib.sha1((text + "|" + "|".join(options)).encode("utf-8")).hexdigest()[:16]


def add_report(student_id, attempt_id, track, topic_id, question, reason, detail=""):
    h = question_hash(question)
    with closing(connect()) as con, con:
        dup = con.execute("SELECT id FROM question_reports WHERE student_id = ? AND qhash = ? AND status = 'open'",
                          (student_id, h)).fetchone()
        if dup:
            return dup["id"]
        cur = con.execute(
            "INSERT INTO question_reports (student_id, attempt_id, track, topic_id, qhash, question_json, reason, detail,"
            " created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (student_id, attempt_id, track, topic_id, h, json.dumps(question), reason, detail[:500],
             datetime.now().isoformat(timespec="seconds")))
        return cur.lastrowid


def open_reports():
    with closing(connect()) as con:
        out = []
        for r in con.execute("SELECT q.*, s.name, s.roll_no FROM question_reports q JOIN students s ON s.id = q.student_id "
                             "WHERE q.status = 'open' ORDER BY q.id"):
            d = dict(r)
            d["question"] = json.loads(d.pop("question_json"))
            out.append(d)
        return out


def blocked_hashes():
    with closing(connect()) as con:
        return {r["qhash"] for r in con.execute("SELECT qhash FROM blocked_questions")}


def resolve_report(report_id, accept, note=""):
    """Staff decision. Accepting blocks the question for the future and re-marks every attempt that contained it."""
    import grading
    with closing(connect()) as con, con:
        rep = con.execute("SELECT * FROM question_reports WHERE id = ?", (report_id,)).fetchone()
        if rep is None:
            return 0
        con.execute("UPDATE question_reports SET status = ?, staff_note = ? WHERE id = ?",
                    ("accepted" if accept else "dismissed", note[:300], report_id))
        if not accept:
            return 0
        con.execute("INSERT OR IGNORE INTO blocked_questions (qhash, reason, created_at) VALUES (?, ?, ?)",
                    (rep["qhash"], rep["reason"], datetime.now().isoformat(timespec="seconds")))
        changed = 0
        for att in con.execute("SELECT * FROM attempts WHERE track = ? AND topic_id = ?",
                               (rep["track"], rep["topic_id"])).fetchall():
            questions = json.loads(att["questions_json"] or "[]")
            answers = json.loads(att["answers_json"] or "[]")
            keep = [i for i, q in enumerate(questions) if question_hash(q) != rep["qhash"]]
            if len(keep) == len(questions) or not keep:
                continue
            result = grading.grade([questions[i] for i in keep], [answers[i] for i in keep])
            con.execute("UPDATE attempts SET score = ?, passed = ?, questions_json = ?, answers_json = ? WHERE id = ?",
                        (result["score"], 1 if result["passed"] else 0, json.dumps([questions[i] for i in keep]),
                         json.dumps([answers[i] for i in keep]), att["id"]))
            changed += 1
        return changed


def forget_lesson(domain, topic_id):
    """Delete a saved lesson so it is written again next time (staff use this when a lesson has a wrong fact)."""
    with closing(connect()) as con, con:
        con.execute("DELETE FROM lessons WHERE domain = ? AND topic_id = ?", (domain, topic_id))


# =============================================================================
# Evidence check-ins
# =============================================================================
def save_evidence(student_id, plan_key, section_id, filename, mime, data, note, review, answers, complete):
    with closing(connect()) as con, con:
        con.execute("INSERT OR REPLACE INTO evidence (student_id, plan_key, section_id, filename, mime, data, note,"
                    " review_json, answers_json, complete, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (student_id, plan_key, section_id, filename, mime, data, note, json.dumps(review),
                     json.dumps(answers), 1 if complete else 0, datetime.now().isoformat(timespec="seconds")))


def load_evidence(student_id, plan_key, section_id):
    with closing(connect()) as con:
        r = con.execute("SELECT * FROM evidence WHERE student_id = ? AND plan_key = ? AND section_id = ?",
                        (student_id, plan_key, section_id)).fetchone()
    if r is None:
        return None
    d = dict(r)
    d["review"] = json.loads(d.pop("review_json") or "{}")
    d["answers"] = json.loads(d.pop("answers_json") or "[]")
    d["complete"] = bool(d["complete"])
    return d


# =============================================================================
# Teams
# =============================================================================
def _team_code(con):
    import secrets
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    while True:
        code = "".join(secrets.choice(alphabet) for _ in range(6))
        if not con.execute("SELECT 1 FROM teams WHERE code = ?", (code,)).fetchone():
            return code


def create_team(student_id, plan_key):
    with closing(connect()) as con, con:
        code = _team_code(con)
        cur = con.execute("INSERT INTO teams (code, owner_id, plan_key, created_at) VALUES (?, ?, ?, ?)",
                          (code, student_id, plan_key, datetime.now().isoformat(timespec="seconds")))
        con.execute("UPDATE students SET team_id = ? WHERE id = ?", (cur.lastrowid, student_id))
        return cur.lastrowid, code


def get_team(team_id):
    if not team_id:
        return None
    with closing(connect()) as con:
        r = con.execute("SELECT * FROM teams WHERE id = ?", (team_id,)).fetchone()
        if r is None:
            return None
        team = dict(r)
        team["members"] = [dict(m) for m in con.execute(
            "SELECT id, name, roll_no FROM students WHERE team_id = ? ORDER BY id", (team_id,))]
    return team


MAX_TEAM = 4


def join_team(student_id, code):
    """Returns (team, error). A team has at most four members."""
    code = (code or "").strip().upper()
    with closing(connect()) as con, con:
        t = con.execute("SELECT * FROM teams WHERE code = ?", (code,)).fetchone()
        if t is None:
            return None, "That team code was not found. Check it with your team lead."
        count = con.execute("SELECT COUNT(*) c FROM students WHERE team_id = ?", (t["id"],)).fetchone()["c"]
        me = con.execute("SELECT team_id FROM students WHERE id = ?", (student_id,)).fetchone()
        if me["team_id"] == t["id"]:
            return get_team(t["id"]), None
        if count >= MAX_TEAM:
            return None, f"This team already has {MAX_TEAM} members."
        con.execute("UPDATE students SET team_id = ? WHERE id = ?", (t["id"], student_id))
    return get_team(t["id"]), None


def leave_team(student_id):
    with closing(connect()) as con, con:
        row = con.execute("SELECT team_id FROM students WHERE id = ?", (student_id,)).fetchone()
        team_id = row["team_id"] if row else None
        con.execute("UPDATE students SET team_id = NULL WHERE id = ?", (student_id,))
        if team_id:
            others = con.execute("SELECT id FROM students WHERE team_id = ? ORDER BY id", (team_id,)).fetchall()
            if not others:
                con.execute("DELETE FROM teams WHERE id = ?", (team_id,))
            else:
                con.execute("UPDATE teams SET owner_id = ? WHERE id = ? AND owner_id = ?",
                            (others[0]["id"], team_id, student_id))


def copy_project(from_id, to_id):
    """Copy the idea, the plan and the build guides from one student to another (the team lead to a member).
    Test results, notes and documents are NOT copied: each member does their own work."""
    with closing(connect()) as con, con:
        src = con.execute("SELECT branch, domain, idea_json FROM students WHERE id = ?", (from_id,)).fetchone()
        if src is None or not src["idea_json"]:
            return False
        con.execute("UPDATE students SET branch = ?, domain = ?, idea_json = ? WHERE id = ?",
                    (src["branch"], src["domain"], src["idea_json"], to_id))
        for p in con.execute("SELECT plan_key, data_json, chosen_title FROM plans WHERE student_id = ?", (from_id,)):
            con.execute("INSERT OR REPLACE INTO plans (student_id, plan_key, data_json, chosen_title) VALUES (?, ?, ?, ?)",
                        (to_id, p["plan_key"], p["data_json"], p["chosen_title"]))
        for s in con.execute("SELECT plan_key, section_id, data_json FROM plan_sections WHERE student_id = ?", (from_id,)):
            con.execute("INSERT OR REPLACE INTO plan_sections (student_id, plan_key, section_id, data_json) "
                        "VALUES (?, ?, ?, ?)", (to_id, s["plan_key"], s["section_id"], s["data_json"]))
    return True


def best_scores(student_id, track):
    """{topic_id: best score} of the student's test attempts on one track (for the results table in the book)."""
    with closing(connect()) as con:
        return {r["topic_id"]: r["best"] for r in con.execute(
            "SELECT topic_id, MAX(score) best FROM attempts WHERE student_id = ? AND track = ? GROUP BY topic_id",
            (student_id, track))}


def passed_counts(student_id):
    """{track: number of different topics passed}, for the team progress table."""
    with closing(connect()) as con:
        return {r["track"]: r["n"] for r in con.execute(
            "SELECT track, COUNT(DISTINCT topic_id) n FROM attempts WHERE student_id = ? AND passed = 1 GROUP BY track",
            (student_id,))}


def adopt_old_foundations(student_id, old, new):
    """Move a student's foundation progress from the old shared key to the key of their current project (once).
    The syllabus and lessons are copied, since other students may still use them. Does nothing if the project already
    has foundations of its own, or the student had none under the old key."""
    with closing(connect()) as con, con:
        have_new = con.execute("SELECT 1 FROM attempts WHERE student_id = ? AND track IN (?, ?)",
                               (student_id, new, "demo:" + new)).fetchone() or \
            con.execute("SELECT 1 FROM syllabi WHERE domain = ?", (new,)).fetchone()
        if have_new:
            return False
        old_attempts = con.execute("SELECT 1 FROM attempts WHERE student_id = ? AND track IN (?, ?) LIMIT 1",
                                   (student_id, old, "demo:" + old)).fetchone()
        if not old_attempts:
            return False
        con.execute("INSERT OR IGNORE INTO syllabi (domain, data_json) SELECT ?, data_json FROM syllabi WHERE domain = ?", (new, old))
        con.execute("INSERT OR IGNORE INTO lessons (domain, topic_id, data_json) SELECT ?, topic_id, data_json FROM lessons WHERE domain = ?",
                    (new, old))
        con.execute("UPDATE attempts SET track = ? WHERE student_id = ? AND track = ?", (new, student_id, old))
        con.execute("UPDATE attempts SET track = ? WHERE student_id = ? AND track = ?", ("demo:" + new, student_id, "demo:" + old))
    return True


# ---- stay signed in after a page refresh ---------------------------------------------------------------------
SESSION_DAYS = 30


def _hash_token(token):
    import hashlib
    return hashlib.sha256(str(token).encode()).hexdigest()


def create_login_session(student_id):
    """A random token for the browser cookie. Only its hash is stored, so a copy of the database cannot be used to sign in."""
    import secrets
    token = secrets.token_urlsafe(32)
    now = datetime.now()
    with closing(connect()) as con, con:
        con.execute("DELETE FROM login_sessions WHERE expires_at < ?", (now.isoformat(timespec="seconds"),))
        con.execute("INSERT INTO login_sessions (token_hash, student_id, expires_at) VALUES (?, ?, ?)",
                    (_hash_token(token), student_id, (now + timedelta(days=SESSION_DAYS)).isoformat(timespec="seconds")))
    return token


def student_for_login_session(token):
    """The student a valid, unexpired cookie token belongs to, or None."""
    if not token:
        return None
    with closing(connect()) as con:
        row = con.execute("SELECT student_id, expires_at FROM login_sessions WHERE token_hash = ?",
                          (_hash_token(token),)).fetchone()
    if not row or row["expires_at"] < datetime.now().isoformat(timespec="seconds"):
        return None
    return get_student(row["student_id"])


def extend_login_session(token):
    """Keep a student who uses the app signed in: each return pushes the expiry out again."""
    if token:
        with closing(connect()) as con, con:
            con.execute("UPDATE login_sessions SET expires_at = ? WHERE token_hash = ?",
                        ((datetime.now() + timedelta(days=SESSION_DAYS)).isoformat(timespec="seconds"), _hash_token(token)))


def end_login_session(token):
    if token:
        with closing(connect()) as con, con:
            con.execute("DELETE FROM login_sessions WHERE token_hash = ?", (_hash_token(token),))


# ---- feedback from students and other users -----------------------------------------------------------------
FEEDBACK_ROLES = ("Student", "Teacher or guide", "Parent or other visitor")
FEEDBACK_ASPECTS = ("Easy to use", "Clear learning steps", "Software and hardware install steps",
                    "Project book and paper", "Speed")


def add_feedback(student_id, role, rating, ratings, liked="", improve="", suggestion="", page=""):
    """Save one feedback form. rating is 1 to 5 overall; ratings maps an aspect to 1 to 5."""
    rating = max(1, min(5, int(rating)))
    clean = {k: max(1, min(5, int(v))) for k, v in (ratings or {}).items() if k in FEEDBACK_ASPECTS}
    if role not in FEEDBACK_ROLES:
        role = FEEDBACK_ROLES[0]
    with closing(connect()) as con, con:
        cur = con.execute(
            "INSERT INTO feedback (student_id, role, rating, ratings_json, liked, improve, suggestion, page, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (student_id, role, rating, json.dumps(clean), (liked or "")[:1500], (improve or "")[:1500],
             (suggestion or "")[:2000], (page or "")[:40], datetime.now().isoformat(timespec="seconds")))
        return cur.lastrowid


def list_feedback(limit=500):
    with closing(connect()) as con:
        rows = con.execute(
            "SELECT f.*, s.name AS name, s.roll_no AS roll_no FROM feedback f LEFT JOIN students s ON s.id = f.student_id "
            "ORDER BY f.id DESC LIMIT ?", (limit,)).fetchall()
    out = []
    for r in rows:
        r = dict(r)
        r["ratings"] = json.loads(r.get("ratings_json") or "{}")
        out.append(r)
    return out


def feedback_summary():
    """Count, average overall rating and average per aspect."""
    rows = list_feedback(5000)
    if not rows:
        return {"count": 0, "average": None, "aspects": {}}
    aspects = {}
    for a in FEEDBACK_ASPECTS:
        vals = [r["ratings"][a] for r in rows if a in r["ratings"]]
        if vals:
            aspects[a] = round(sum(vals) / len(vals), 2)
    return {"count": len(rows), "average": round(sum(r["rating"] for r in rows) / len(rows), 2), "aspects": aspects}


# ---- several projects per student, with a limit ----------------------------------------------------------------
def max_projects():
    """Projects one student may keep: 3 by default. Set PMAI_MAX_PROJECTS to 4 (in Streamlit Secrets) to allow four."""
    try:
        return max(1, min(4, int(os.environ.get("PMAI_MAX_PROJECTS", "3"))))
    except ValueError:
        return 3


def _pkey(idea):
    return str((idea or {}).get("title") or "").strip()


def _now():
    return datetime.now().isoformat(timespec="seconds")


def adopt_current_project(student_id):
    """A student who chose a project before this list existed: put that project in the list so it is never lost."""
    st_ = get_student(student_id)
    if not st_ or not st_.get("idea") or not _pkey(st_["idea"]):
        return
    with closing(connect()) as con, con:
        if not con.execute("SELECT 1 FROM projects WHERE student_id = ? AND plan_key = ?",
                           (student_id, _pkey(st_["idea"]))).fetchone():
            con.execute("INSERT INTO projects (student_id, plan_key, branch, domain, idea_json, created_at, updated_at)"
                        " VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (student_id, _pkey(st_["idea"]), st_.get("branch"), st_.get("domain"),
                         json.dumps(st_["idea"]), _now(), _now()))


def list_projects(student_id):
    adopt_current_project(student_id)
    with closing(connect()) as con:
        rows = con.execute("SELECT * FROM projects WHERE student_id = ? ORDER BY id", (student_id,)).fetchall()
    cur = (get_student(student_id) or {}).get("idea")
    out = []
    for r in rows:
        r = dict(r)
        r["idea"] = json.loads(r.pop("idea_json"))
        r["current"] = bool(cur) and _pkey(cur) == r["plan_key"]
        out.append(r)
    return out


def can_add_project(student_id, idea=None):
    """True if the student may start this project: it is already in their list, or the list has room."""
    projects = list_projects(student_id)
    if idea is not None and any(p["plan_key"] == _pkey(idea) for p in projects):
        return True
    return len(projects) < max_projects()


def choose_project(student_id, branch, domain, idea):
    """Make this the current project and keep it in the list. Returns False (and changes nothing) if the list is full."""
    if not can_add_project(student_id, idea):
        return False
    with closing(connect()) as con, con:
        if con.execute("SELECT 1 FROM projects WHERE student_id = ? AND plan_key = ?", (student_id, _pkey(idea))).fetchone():
            con.execute("UPDATE projects SET updated_at = ? WHERE student_id = ? AND plan_key = ?", (_now(), student_id, _pkey(idea)))
        else:
            con.execute("INSERT INTO projects (student_id, plan_key, branch, domain, idea_json, created_at, updated_at)"
                        " VALUES (?, ?, ?, ?, ?, ?, ?)", (student_id, _pkey(idea), branch, domain, json.dumps(idea), _now(), _now()))
        con.execute("UPDATE students SET branch = ?, domain = ?, idea_json = ? WHERE id = ?",
                    (branch, domain, json.dumps(idea), student_id))
    return True


def switch_project(student_id, project_id):
    with closing(connect()) as con:
        r = con.execute("SELECT * FROM projects WHERE id = ? AND student_id = ?", (project_id, student_id)).fetchone()
    if not r:
        return False
    return choose_project(student_id, r["branch"], r["domain"], json.loads(r["idea_json"]))


def project_progress(student_id, plan_key):
    """Small numbers that show how far a project has got: build sections written, proofs submitted, documents made."""
    with closing(connect()) as con:
        sections = con.execute("SELECT COUNT(*) AS n FROM plan_sections WHERE student_id = ? AND plan_key = ?",
                               (student_id, plan_key)).fetchone()["n"]
        proofs = con.execute("SELECT COUNT(*) AS n FROM evidence WHERE student_id = ? AND plan_key = ? AND complete = 1",
                             (student_id, plan_key)).fetchone()["n"]
        docs = {r["kind"] for r in con.execute("SELECT kind FROM documents WHERE student_id = ? AND doc_key = ?",
                                               (student_id, plan_key)).fetchall()}
        has_plan = con.execute("SELECT 1 FROM plans WHERE student_id = ? AND plan_key = ?", (student_id, plan_key)).fetchone()
    return {"plan": bool(has_plan), "sections": sections, "proofs": proofs,
            "paper": "paper" in docs, "book": "book" in docs}


def delete_project(student_id, project_id):
    """Delete a project and everything saved for it (plan, sections, proofs, notes, paper, book). Foundations and test
    scores belong to the domain, not the project, and are kept. If it was the current project, the student has none until
    they open or choose another."""
    with closing(connect()) as con, con:
        r = con.execute("SELECT * FROM projects WHERE id = ? AND student_id = ?", (project_id, student_id)).fetchone()
        if not r:
            return False
        key = r["plan_key"]
        for table in ("plans", "plan_sections", "evidence", "build_log"):
            con.execute(f"DELETE FROM {table} WHERE student_id = ? AND plan_key = ?", (student_id, key))
        con.execute("DELETE FROM documents WHERE student_id = ? AND doc_key = ?", (student_id, key))
        con.execute("DELETE FROM projects WHERE id = ?", (project_id,))
        cur = con.execute("SELECT idea_json FROM students WHERE id = ?", (student_id,)).fetchone()
        if cur and cur["idea_json"] and _pkey(json.loads(cur["idea_json"])) == key:
            con.execute("UPDATE students SET idea_json = NULL WHERE id = ?", (student_id,))
    return True


# ---- every idea a student has been shown stays saved, so nothing is lost by pressing "new ideas" ---------------------
def save_ideas(student_id, domain, ideas):
    with closing(connect()) as con, con:
        for idea in ideas or []:
            title = str(idea.get("title") or "").strip()
            if not title:
                continue
            if con.execute("SELECT 1 FROM idea_library WHERE student_id = ? AND domain = ? AND title = ?",
                           (student_id, domain, title)).fetchone():
                con.execute("UPDATE idea_library SET idea_json = ? WHERE student_id = ? AND domain = ? AND title = ?",
                            (json.dumps(idea), student_id, domain, title))
            else:
                con.execute("INSERT INTO idea_library (student_id, domain, title, idea_json, created_at) VALUES (?, ?, ?, ?, ?)",
                            (student_id, domain, title, json.dumps(idea), _now()))


def saved_ideas(student_id, domain, category=None, year=""):
    """All saved ideas for this student and domain, oldest first. Filter by project category (and study year for minor)."""
    with closing(connect()) as con:
        rows = con.execute("SELECT idea_json FROM idea_library WHERE student_id = ? AND domain = ? ORDER BY id",
                           (student_id, domain)).fetchall()
    out = [json.loads(r["idea_json"]) for r in rows]
    if category:
        out = [i for i in out if (i.get("category") or "major") == category and
               (category != "minor" or not year or (i.get("study_year") or "") == year)]
    return out


def _norm_title(text):
    """Lower-case letters and digits only, so quotes, dashes, numbering and spacing never block a match."""
    import re as _re
    t = str(text or "").lower()
    t = _re.sub(r"^\s*(?:\d+[.)]|[-*\u2022])\s+", "", t)           # a leading "1." or "-" from a pasted list
    return " ".join(_re.sub(r"[^a-z0-9]+", " ", t).split())


_STOP = {"a", "an", "and", "the", "of", "for", "to", "in", "on", "with", "using", "based", "by", "from", "via", "into"}


def search_ideas(student_id, query, domain=None):
    """Look through every idea this student was shown and every project they chose, in any domain.

    Returns [(domain, idea)], best first. If the query is an exact title (a pasted title), ONLY that project comes back.
    No AI is used, so the result is instant and always the project that was saved."""
    q = _norm_title(query)
    if not q:
        return []
    with closing(connect()) as con:
        rows = [(r["domain"], r["idea_json"]) for r in con.execute(
            "SELECT domain, idea_json FROM idea_library WHERE student_id = ?", (student_id,)).fetchall()]
        rows += [(r["domain"], r["idea_json"]) for r in con.execute(
            "SELECT domain, idea_json FROM projects WHERE student_id = ?", (student_id,)).fetchall()]
    words = [w for w in q.split() if w not in _STOP] or q.split()
    best = {}
    for dom, raw in rows:
        try:
            idea = json.loads(raw)
        except (TypeError, ValueError):
            continue
        title = _norm_title(idea.get("title"))
        if not title:
            continue
        text = " ".join(str(idea.get(k) or "") for k in ("problem", "novelty", "outcome")) + " " + " ".join(
            str(x) for k in ("key_components", "software_needed", "materials_needed") for x in (idea.get(k) or []))
        text = title + " " + _norm_title(text)
        if title == q:
            score = 100
        elif len(q) >= 12 and (q in title or (len(title) >= 12 and title in q)):
            score = 80
        else:
            in_title = sum(1 for w in words if w in title.split())
            in_text = sum(1 for w in words if w in text.split())
            if in_title == len(words):
                score = 60
            elif in_text == len(words):
                score = 40
            elif len(words) >= 3 and in_text / len(words) >= 0.7:
                score = 20 * in_text / len(words)
            else:
                continue
        score += 0.5 if dom == domain else 0
        if title not in best or score > best[title][0]:
            best[title] = (score, dom, idea)
    ranked = sorted(best.values(), key=lambda x: -x[0])
    if ranked and ranked[0][0] >= 100:
        ranked = [r for r in ranked if r[0] >= 100]
    return [(dom, idea) for _, dom, idea in ranked]


def adopt_chosen_ideas(student_id):
    """Projects chosen before the idea library existed go into it too."""
    for p in list_projects(student_id):
        if p.get("domain"):
            save_ideas(student_id, p["domain"], [p["idea"]])
