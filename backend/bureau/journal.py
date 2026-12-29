"""Commit a complete, verified inventory and record only material decision changes."""
from dataclasses import dataclass
from datetime import date
from hashlib import sha256
import json
import sqlite3
from uuid import uuid4

from .contracts import Assessment, Decision
from .documents import File, Review
from .evidence import Document, Receipt
from .policy import Finding, RULES_VERSION, evaluate


@dataclass(frozen=True)
class Row:
    case_id: str
    order_id: str
    assessment: Assessment
    deadline: date | None
    amount_cents: int | None
    revision: int

    def sort_key(self) -> tuple[int, date, int, str]:
        priority = [Assessment.ELIGIBLE, Assessment.SUSPENDED, Assessment.EXPIRED, Assessment.EXCLUDED]
        rank = priority.index(self.assessment)
        return rank, self.deadline if rank == 0 and self.deadline else date.max, \
            -(self.amount_cents or 0) if rank == 0 else 0, self.case_id

    def urgent(self, today: date) -> bool:
        return (self.assessment == Assessment.ELIGIBLE and self.deadline is not None
                and 0 <= (self.deadline - today).days <= 1)


def source(db: sqlite3.Connection, file: File, kind: str, status: str) -> int:
    existing = db.execute("SELECT source_id,digest FROM sources WHERE box_file_id=? AND revision=?",
                          (file.file_id, file.revision)).fetchone()
    if existing:
        if existing[1] != file.digest:
            raise Review("REVISION_CHANGED_BYTES")
        return int(existing[0])
    row = db.execute("INSERT INTO sources(box_file_id,revision,digest,kind,active,parse_status) "
                     "VALUES (?,?,?,?,0,?) RETURNING source_id",
                     (file.file_id, file.revision, file.digest, kind, status)).fetchone()
    db.execute("INSERT INTO source_titles VALUES (?,?)", (row[0], file.name))
    return int(row[0])


def register(db: sqlite3.Connection, file: File, doc: Document, schema: int) -> int:
    key = source(db, file, doc.data.kind, "verified")
    db.execute("UPDATE sources SET active=1, kind=?, parse_status='verified' WHERE source_id=?",
               (doc.data.kind, key))
    if not db.execute("SELECT 1 FROM facts WHERE source_id=? AND schema_version=?", (key, schema)).fetchone():
        for field, value in doc.data.model_dump(mode="json", exclude={"kind"}).items():
            span = doc.citations[field]
            db.execute("INSERT INTO facts(source_id,field,typed_value,location,page_or_line,quote,"
                       "validation_status,schema_version) VALUES (?,?,?,?,?,?,'verified',?)",
                       (key, field, json.dumps(value), span.location, span.number, span.quote, schema))
    return key


def record(db: sqlite3.Connection, case_id: str, finding: Finding, run: str, schema: int) -> int:
    previous = db.execute(
        "SELECT revision,fingerprint,assessment,deadline FROM cases JOIN decisions USING(case_id) "
        "WHERE case_id=? AND current_revision=revision", (case_id,)).fetchone()
    # Database source IDs stand for immutable file revisions. Bind fingerprints
    # to their external identity and digest, never enumeration order or scan time.
    refs = sorted(db.execute("SELECT box_file_id,revision,digest FROM sources WHERE source_id=?",
                             (key,)).fetchone() for key in finding.sources)
    status, deadline = finding.window.assessment, finding.window.deadline
    material = [RULES_VERSION, schema, refs, status, deadline.isoformat() if deadline else None, finding.amount]
    digest = sha256(json.dumps(material).encode()).hexdigest()
    if previous and previous[1] == digest:
        return int(previous[0])

    revision = previous[0] + 1 if previous else 1
    decision = Decision(case_id=case_id, revision=revision, fingerprint=digest,
                        assessment=status, deadline=deadline, amount_cents=finding.amount,
                        rationale=finding.reason, rules_version=RULES_VERSION, run_id=run)
    db.execute("INSERT INTO decisions VALUES (:case_id,:revision,:fingerprint,:assessment,:deadline,"
               ":amount_cents,:rationale,:rules_version,:run_id)", decision.model_dump(mode="json"))
    db.execute("UPDATE cases SET current_revision=? WHERE case_id=?", (revision, case_id))
    for key in finding.sources:
        role = "conflict" if key in finding.conflicts else "support"
        db.execute("INSERT INTO decision_facts SELECT ?,?,fact_id,? FROM facts "
                   "WHERE source_id=? AND schema_version=? AND validation_status='verified'",
                   (case_id, revision, role, key, schema))

    event = "initial"
    reason = finding.reason
    if previous:
        old = Assessment(previous[2])
        if old in (Assessment.EXPIRED, Assessment.EXCLUDED) and status == Assessment.ELIGIBLE:
            event = "reversal"
        elif old == Assessment.SUSPENDED and status != Assessment.SUSPENDED:
            event = "resumption"
        elif old == Assessment.ELIGIBLE and status == Assessment.EXPIRED and previous[3] == str(deadline):
            event = "expiry"
        else:
            event = "reassessment"
        reason = f"{old} ({previous[3] or 'no deadline'}) to {status} ({deadline or 'no deadline'}). " + reason
    db.execute("INSERT INTO events(case_id,run_id,timestamp,event_type,previous_revision,new_revision,reason) "
               "SELECT ?,run_id,started_at,?,?,?,? FROM runs WHERE run_id=?",
               (case_id, event, previous[0] if previous else None, revision, reason, run))
    db.execute("UPDATE exports SET status='SUPERSEDED' WHERE case_id=? AND status IN ('FAILED','PENDING')",
               (case_id,))
    if status == Assessment.ELIGIBLE:
        db.execute("INSERT INTO exports(case_id,revision,status) VALUES (?,?,'PENDING')", (case_id, revision))
    return int(revision)


def assess_inventory(db: sqlite3.Connection, run: str, merchant: str, today: date, zone: str,
                     inventory: list[tuple[File, Document]], schema: int) -> list[Row]:
    """Called inside the complete-scan transaction only."""
    db.execute("UPDATE sources SET active=0 WHERE active=1")
    db.execute("DELETE FROM review_queue")
    canonical: dict[str, int] = {}
    docs: dict[int, Document] = {}
    cited = {row[0] for row in db.execute(
        "SELECT DISTINCT source_id FROM decision_facts JOIN facts USING(fact_id) "
        "JOIN cases USING(case_id) WHERE revision=current_revision")}
    for file, doc in sorted(inventory, key=lambda pair: pair[0].file_id):
        key = register(db, file, doc, schema)
        # Ties on first discovery use file identity. Preserve an active citation
        # even when a newly arrived copy sorts before it.
        digest = file.digest
        if digest not in canonical or (key in cited and canonical[digest] not in cited):
            canonical[digest] = key
        docs[key] = doc
    evidence = {k: docs[k] for k in sorted(canonical.values())}
    for doc in evidence.values():
        if isinstance(doc.data, Receipt):
            db.execute("INSERT INTO cases(case_id,merchant,order_id) VALUES (?,?,?) "
                       "ON CONFLICT(merchant,order_id) DO NOTHING", (uuid4().hex, merchant, doc.data.order_id))
    rows = []
    for case_id, order in db.execute("SELECT case_id,order_id FROM cases WHERE merchant=?", (merchant,)):
        finding = evaluate(evidence, merchant, order, today, zone)
        revision = record(db, case_id, finding, run, schema)
        rows.append(Row(case_id, order, finding.window.assessment, finding.window.deadline,
                        finding.amount, revision))
    return sorted(rows, key=Row.sort_key)
