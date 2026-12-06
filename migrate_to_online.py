"""
migrate_to_online.py - copy everything from your local pmai.db into your online Postgres database (Neon or Supabase).

Use it once, before students start using the hosted app, so the accounts, progress, plans, screenshots and
documents you already have on your computer are also there online.

Run (in the project folder):
    python migrate_to_online.py "postgresql://user:password@host/dbname?sslmode=require"
    python migrate_to_online.py "postgresql://..." path\\to\\pmai.db        (if your pmai.db is somewhere else)

It only ADDS rows. It does not change or delete anything in your pmai.db. It stops if the online database already has
students, so it can never mix two sets of accounts (add --force if you are sure).
"""
import os
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

TABLES = ["students", "syllabi", "lessons", "attempts", "plans", "plan_sections", "documents", "question_reports",
          "blocked_questions", "evidence", "teams", "build_log", "projects", "feedback"]       # login sessions and exam codes are temporary: skipped
COUNTERS = ["students", "attempts", "question_reports", "teams", "projects", "feedback"]


def main(argv):
    force = "--force" in argv
    args = [a for a in argv if not a.startswith("--")]
    if not args:
        print(__doc__)
        return 1
    os.environ["DATABASE_URL"] = args[0]
    source = Path(args[1]) if len(args) > 1 else Path(__file__).resolve().parent / "pmai.db"
    if not source.exists():
        print("No local database found at", source)
        return 1
    import db
    db.init_db()                                              # makes the tables online if they are not there yet
    with closing(db.connect()) as online:
        have = online.execute("SELECT COUNT(*) c FROM students").fetchone()["c"]
    if have and not force:
        print(f"The online database already has {have} students. Nothing was copied.\n"
              "Run this only on an empty online database (or add --force if you are sure).")
        return 1
    local = sqlite3.connect(source)
    local.row_factory = sqlite3.Row
    copied = {}
    with closing(db.connect()) as online, online:
        for table in TABLES:
            try:
                local_cols = [r["name"] for r in local.execute(f"PRAGMA table_info({table})")]
            except sqlite3.Error:
                continue
            online_cols = {r["name"] for r in online.execute(f"PRAGMA table_info({table})")}
            cols = [c for c in local_cols if c in online_cols]
            if not cols:
                continue
            sql = f"INSERT OR IGNORE INTO {table} ({', '.join(cols)}) VALUES ({', '.join('?' for _ in cols)})"
            n = 0
            for row in local.execute(f"SELECT {', '.join(cols)} FROM {table}"):
                online.execute(sql, tuple(row[c] for c in cols))
                n += 1
            copied[table] = n
        for table in COUNTERS:                                # new rows online must continue after the copied ids
            online._con.execute(f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), "
                                f"COALESCE((SELECT MAX(id) FROM {table}), 1))")
    for table, n in copied.items():
        print(f"  {table}: {n} rows copied")
    print("Done. Your local pmai.db was not changed.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
