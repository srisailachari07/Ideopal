"""
backup.py - make a safe copy of the student database.

Run:  python backup.py            (the copy goes to the backups folder, named with the date and time)
In Docker:  docker compose exec mentor python backup.py
Copy the backups folder somewhere else (another computer or cloud drive) regularly.
"""
import sqlite3
from datetime import datetime
from pathlib import Path

import config


def main():
    source = Path(config.DB_PATH)
    if not source.exists():
        print("No database found yet at", source)
        return
    folder = source.parent / "backups"
    folder.mkdir(exist_ok=True)
    target = folder / f"pmai-{datetime.now():%Y%m%d-%H%M%S}.db"
    with sqlite3.connect(source) as src, sqlite3.connect(target) as dst:
        src.backup(dst)                       # safe even while the app is running
    for old in sorted(folder.glob("pmai-*.db"))[:-30]:
        old.unlink()                           # keep the newest 30 copies
    print("Backup saved:", target)


if __name__ == "__main__":
    main()
