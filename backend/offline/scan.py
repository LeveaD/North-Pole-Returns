"""One offline fixture scan. Never imports a provider client or sends a request."""
import argparse
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from uuid import uuid4
from zoneinfo import ZoneInfo

from bureau.contracts import Assessment
from bureau.documents import File, Review, parse
from bureau.evidence import Document
from bureau.journal import Row, assess_inventory, source
from bureau.storage import database, scan_lock
from .reader import SCHEMA, read

ADAPTER = "offline-english"


@dataclass(frozen=True)
class Result:
    rows: list[Row]
    extracted: int
    error: str | None = None

    @property
    def total(self) -> int | None:
        if self.error:
            return None
        return sum(row.amount_cents or 0 for row in self.rows if row.assessment == Assessment.ELIGIBLE)


def local_files(paths: list[Path]) -> Iterable[File]:
    for directory in paths:
        for path in sorted(directory.iterdir()):
            if path.is_symlink() or not path.is_file():
                raise Review("UNSUPPORTED_ENTRY")
            with path.open("rb") as stream:
                content = stream.read(5 * 1024 * 1024 + 1)
            yield File(path.name, sha256(content).hexdigest(), path.name, content)


def scan(db: sqlite3.Connection, files: Iterable[File], *, merchant: str, zone: str,
         today: date, complete: bool = True) -> Result:
    """The caller supplies a full synthetic inventory and an explicit fixture date."""
    if type(today) is not date or not merchant.strip():
        raise ValueError("Expected fixture date and merchant")
    ZoneInfo(zone)
    run = uuid4().hex
    started = datetime.now(timezone.utc).isoformat()
    with scan_lock(db) as acquired:
        with db:
            db.execute("BEGIN IMMEDIATE")
            scope = db.execute("SELECT adapter,merchant,zone FROM store_scope").fetchone()
            if scope is None:
                if db.execute("SELECT 1 FROM runs LIMIT 1").fetchone():
                    raise ValueError("Use an empty, dedicated offline store")
                db.execute("INSERT INTO store_scope VALUES (1,?,?,?)", (ADAPTER, merchant, zone))
            elif scope != (ADAPTER, merchant, zone):
                raise ValueError("Use a separate database for a different adapter, merchant or zone")
            if not acquired:
                db.execute("INSERT INTO runs(run_id,started_at,finished_at,trigger,outcome,evaluated_on) "
                           "VALUES (?,?,?,'offline','skipped',?)", (run, started, started, today.isoformat()))
                return Result([], 0, "OVERLAP")
            db.execute("UPDATE runs SET outcome='interrupted',finished_at=? WHERE outcome='running'", (started,))
            db.execute("INSERT INTO runs(run_id,started_at,trigger,outcome,evaluated_on) "
                       "VALUES (?,?,'offline','running',?)", (run, started, today.isoformat()))
        return _investigate(db, run, files, merchant, zone, today, complete)


def _investigate(db: sqlite3.Connection, run: str, files: Iterable[File], merchant: str,
                 zone: str, today: date, complete: bool) -> Result:
    prepared: list[tuple[File, Document]] = []
    additions: dict[str, Document] = {}
    seen: set[str] = set()
    problem: File | None = None
    error: str | None = None
    try:
        if not complete:
            raise Review("PARTIAL_INVENTORY")
        for file in files:
            if len(seen) >= 50:
                raise Review("FILE_LIMIT")
            if file.file_id in seen:
                raise Review("DUPLICATE_FILE_ID")
            seen.add(file.file_id)
            prior = db.execute("SELECT digest FROM sources WHERE box_file_id=? AND revision=?",
                               (file.file_id, file.revision)).fetchone()
            if prior and prior[0] != file.digest:
                raise Review("REVISION_CHANGED_BYTES")
            problem = file
            file.validate()
            digest = file.digest
            cached = db.execute("SELECT document FROM extraction_cache WHERE adapter=? "
                                "AND schema_version=? AND digest=?", (ADAPTER, SCHEMA, digest)).fetchone()
            if cached:
                doc = Document.model_validate_json(cached[0])
            elif digest in additions:
                doc = additions[digest]
            else:
                doc = read(parse(file))
                additions[digest] = doc
            if doc.data.merchant != merchant:
                raise Review("UNASSIGNED_MERCHANT")
            prepared.append((file, doc))
            problem = None
    except Review as exc:
        error = str(exc)
    except OSError:
        error = "INVENTORY_IO"

    rows: list[Row] = []
    with db:
        db.execute("BEGIN IMMEDIATE")
        if error:
            if problem:
                key = source(db, problem, "unknown", "review")
                db.execute("INSERT OR REPLACE INTO review_queue VALUES (?,?,?)", (key, error, run))
        else:
            for digest, doc in additions.items():
                db.execute("INSERT INTO extraction_cache VALUES (?,?,?,?)",
                           (ADAPTER, SCHEMA, digest, doc.model_dump_json()))
            rows = assess_inventory(db, run, merchant, today, zone, prepared, SCHEMA)
        db.execute("UPDATE runs SET outcome=?,finished_at=?,counts=?,error_code=? WHERE run_id=?",
                   ("stale" if error else "complete", datetime.now(timezone.utc).isoformat(),
                    json.dumps({"files": len(seen), "extracted": len(additions), "cases": len(rows)}),
                    error, run))
    return Result(rows, len(additions), error)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", required=True, type=Path)
    parser.add_argument("--inbox", required=True, type=Path, action="append")
    parser.add_argument("--merchant", required=True)
    parser.add_argument("--zone", required=True)
    parser.add_argument("--as-of", required=True, type=date.fromisoformat)
    args = parser.parse_args()
    if any(args.data_dir.resolve().is_relative_to(path.resolve()) for path in args.inbox):
        parser.error("Choose a separate offline data directory")
    with database(args.data_dir / "offline") as db:
        result = scan(db, local_files(args.inbox), merchant=args.merchant, zone=args.zone, today=args.as_of)
    print("OFFLINE FIXTURE", args.as_of, args.zone)
    if result.error:
        print("STALE", result.error, "Potential return value unavailable")
        return 1
    for row in result.rows:
        print(row.order_id, row.assessment, row.deadline or "-", f"r{row.revision}")
    print("Potential return value (USD cents)", result.total, "New offline extractions", result.extracted)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
