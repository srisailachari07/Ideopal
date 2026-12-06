"""
pgcompat.py - lets Ideopal keep its data in a free online Postgres database (Neon, Supabase and similar).

Ideopal's database code is written for SQLite. This file gives a Postgres connection the same small interface
(execute, fetchone, fetchall, lastrowid, "with con:" to commit) and rewrites the few SQLite-only words in each statement.
db.py uses it only when a DATABASE_URL is set. Without one, Ideopal keeps using the local pmai.db file as before.
"""
import atexit
import re
import threading

# The columns that identify a row, for "INSERT OR REPLACE" (called "ON CONFLICT ... DO UPDATE" in Postgres).
PRIMARY_KEYS = {
    "syllabi": ("domain",),
    "lessons": ("domain", "topic_id"),
    "plans": ("student_id", "plan_key"),
    "plan_sections": ("student_id", "plan_key", "section_id"),
    "documents": ("student_id", "kind", "doc_key"),
    "evidence": ("student_id", "plan_key", "section_id"),
    "build_log": ("student_id", "plan_key", "section_id"),
}
ID_TABLES = ("attempts", "question_reports", "teams", "students")      # tables whose id is made by the database


def translate(sql):
    """Rewrite one SQLite statement for Postgres."""
    text = sql.strip().rstrip(";")
    pragma = re.match(r"PRAGMA\s+table_info\((\w+)\)", text, re.I)
    if pragma:
        return ("SELECT column_name AS name FROM information_schema.columns "
                f"WHERE table_name = '{pragma.group(1)}' AND table_schema = current_schema()")
    text = text.replace("%", "%%").replace("?", "%s")
    text = re.sub(r"INTEGER PRIMARY KEY AUTOINCREMENT", "SERIAL PRIMARY KEY", text, flags=re.I)
    text = re.sub(r"\bBLOB\b", "BYTEA", text, flags=re.I)
    replace = re.match(r"INSERT\s+OR\s+REPLACE\s+INTO\s+(\w+)\s*\(([^)]*)\)", text, re.I)
    if replace:
        table = replace.group(1).lower()
        columns = [c.strip() for c in replace.group(2).split(",")]
        keys = PRIMARY_KEYS[table]
        updates = ", ".join(f"{c} = EXCLUDED.{c}" for c in columns if c not in keys)
        text = re.sub(r"INSERT\s+OR\s+REPLACE", "INSERT", text, count=1, flags=re.I)
        text += f" ON CONFLICT ({', '.join(keys)}) " + (f"DO UPDATE SET {updates}" if updates else "DO NOTHING")
    elif re.match(r"INSERT\s+OR\s+IGNORE", text, re.I):
        text = re.sub(r"INSERT\s+OR\s+IGNORE", "INSERT", text, count=1, flags=re.I) + " ON CONFLICT DO NOTHING"
    else:
        insert = re.match(r"INSERT\s+INTO\s+(\w+)", text, re.I)
        if insert and insert.group(1).lower() in ID_TABLES and "RETURNING" not in text.upper():
            text += " RETURNING id"
    return text


class Row(dict):
    """A row you can read by column name (row["name"]) or by position (row[0]), like sqlite3.Row."""
    def __getitem__(self, key):
        if isinstance(key, int):
            return list(self.values())[key]
        return dict.__getitem__(self, key)


def _plain(value):
    return bytes(value) if isinstance(value, memoryview) else value


class Cursor:
    def __init__(self, cur, returned_id=False):
        self._cur = cur
        self.rowcount = cur.rowcount
        self.lastrowid = None
        if returned_id:
            got = cur.fetchone()
            self.lastrowid = got[0] if got else None

    def _row(self, values):
        names = [d.name for d in self._cur.description]
        return Row(zip(names, (_plain(v) for v in values)))

    def fetchone(self):
        if self._cur.description is None:
            return None
        got = self._cur.fetchone()
        return None if got is None else self._row(got)

    def fetchall(self):
        if self._cur.description is None:
            return []
        return [self._row(v) for v in self._cur.fetchall()]

    def __iter__(self):
        return iter(self.fetchall())


class Connection:
    """Same use as the sqlite3 connection: `with closing(connect()) as con, con:` saves the changes when the block ends."""
    def __init__(self, pooled):
        self._con = pooled
        self._open = True

    def execute(self, sql, params=()):
        statement = translate(sql)
        cur = self._con.cursor()
        cur.execute(statement, tuple(params))
        return Cursor(cur, returned_id=statement.endswith("RETURNING id"))

    def executescript(self, script):
        for statement in script.split(";"):
            if statement.strip():
                self._con.execute(translate(statement))

    def __enter__(self):
        return self

    def __exit__(self, kind, error, trace):
        if kind is None:
            self._con.commit()
        else:
            self._con.rollback()
        return False

    def close(self):
        if self._open:
            self._open = False
            self._con.rollback()                   # nothing is left half done
            _pool.putconn(self._con)


_pool = None
_lock = threading.Lock()


def connect(url):
    """A connection from a small pool (new connections to an online database are slow, so they are reused)."""
    global _pool
    with _lock:
        if _pool is None or getattr(_pool, "_pmai_url", None) != url:
            from psycopg_pool import ConnectionPool
            pool = ConnectionPool(url, min_size=1, max_size=6, timeout=30, open=True,
                                  kwargs={"autocommit": False, "prepare_threshold": None},
                                  check=ConnectionPool.check_connection)
            pool._pmai_url = url
            _pool = pool
    return Connection(_pool.getconn())


def _close_pool():
    if _pool is not None:
        try:
            _pool.close(timeout=2)
        except Exception:
            pass


atexit.register(_close_pool)
