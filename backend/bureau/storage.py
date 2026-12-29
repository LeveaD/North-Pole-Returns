"""Local schema installation. Never opens an owner database on API import."""
import argparse
import errno
import os
import sqlite3
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

SQL = Path(__file__).parent / "migrations"
MIGRATIONS = (SQL / "001_initial.sql", SQL / "002_inventory.sql")
REPOSITORY = Path(__file__).resolve().parents[2]


def migrate(db: sqlite3.Connection) -> None:
    # Serialize the version check with every DDL change. executescript would
    # implicitly commit an existing transaction on Python 3.11.
    with db:
        db.execute("BEGIN IMMEDIATE")
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if not 0 <= version <= len(MIGRATIONS):
            raise ValueError("Unknown database version")
        if version == 0 and db.execute("SELECT 1 FROM sqlite_schema LIMIT 1").fetchone():
            raise ValueError("Refusing unversioned existing database")
        for index, path in enumerate(MIGRATIONS[version:], start=version + 1):
            statement = ""
            for line in path.read_text(encoding="utf-8").splitlines(keepends=True):
                statement += line
                if sqlite3.complete_statement(statement):
                    db.execute(statement)
                    statement = ""
            if statement.strip():
                raise ValueError("Incomplete migration")
            db.execute(f"PRAGMA user_version = {index}")


@contextmanager
def database(directory: Path) -> Iterator[sqlite3.Connection]:
    if not directory.is_absolute() or directory.resolve().is_relative_to(REPOSITORY):
        raise ValueError("Expected an absolute data directory outside the repository")
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    if os.name == "posix" and directory.stat().st_mode & 0o077:
        raise ValueError("Data directory must be private")
    path = directory / "bureau.sqlite3"
    if path.is_symlink():
        raise ValueError("Refusing a linked database")
    db = sqlite3.connect(path, timeout=3)
    try:
        db.execute("PRAGMA foreign_keys = ON")
        migrate(db)
        yield db
    finally:
        db.close()


@contextmanager
def scan_lock(db: sqlite3.Connection) -> Iterator[bool]:
    """Use an OS lock independent of SQLite so reads remain possible during parsing."""
    path = Path(db.execute("PRAGMA database_list").fetchone()[2]).with_name("scan.lock")
    with path.open("a+b") as handle:
        try:
            if sys.platform == "win32":
                import msvcrt
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            if exc.errno not in (errno.EACCES, errno.EAGAIN):
                raise
            yield False
        else:
            yield True  # Closing the handle also releases the lock on exceptions.


def main() -> None:
    parser = argparse.ArgumentParser(description="Initialize or upgrade a private Bureau database")
    parser.add_argument("--data-dir", type=Path, required=True)
    args = parser.parse_args()
    with database(args.data_dir) as db:
        print("Schema version", db.execute("PRAGMA user_version").fetchone()[0])


if __name__ == "__main__":
    main()
