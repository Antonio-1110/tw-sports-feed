"""
Copy the history databases to the laptop's HDD (standard library only). server/tick.sh runs it once a
day, after this folder has followed main.

  python3 server/archive.py

Copies data/*.sqlite to ARCHIVE_DIR (default /mnt/data/tw-sports-archive). The folder must already
exist: if the HDD is not mounted it doesn't, and nothing is written to the SSD by mistake.
A copy that is damaged or holds fewer games than the one already there is refused, so a bad day on
GitHub can't wipe the archive.
"""
from __future__ import annotations

import os
import pathlib
import shutil
import sqlite3
import sys

DATA = pathlib.Path(__file__).resolve().parents[1] / "data"
DEST = pathlib.Path(os.environ.get("ARCHIVE_DIR", "/mnt/data/tw-sports-archive"))


def games(path):
    """Number of games in a database; raises sqlite3.DatabaseError if the file is damaged."""
    db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise sqlite3.DatabaseError("integrity check failed")
        return db.execute("SELECT COUNT(*) FROM games").fetchone()[0]
    finally:
        db.close()


def copy(src, dest):
    """Copy one database; returns a line for the log, raises ValueError if the copy is refused."""
    tmp = dest.with_suffix(".tmp")
    try:
        shutil.copyfile(src, tmp)
        n = games(tmp)
        old = games(dest) if dest.exists() else 0
        if n < old:
            raise ValueError(f"has {n} games, the archive has {old}")
        os.replace(tmp, dest)
        return f"{dest.name}: {n} games (+{n - old})"
    finally:
        tmp.unlink(missing_ok=True)


def main():
    if not DEST.is_dir():
        print(f"archive: {DEST} not found (HDD not mounted?); nothing copied")
        return 1
    rc = 0
    for src in sorted(DATA.glob("*.sqlite")):
        try:
            print("archive:", copy(src, DEST / src.name))
        except (OSError, ValueError, sqlite3.Error) as e:
            print(f"archive: {src.name} NOT copied: {e}")
            rc = 1
    return rc


if __name__ == "__main__":
    sys.exit(main())
