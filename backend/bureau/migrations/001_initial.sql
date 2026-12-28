CREATE TABLE runs (
    run_id TEXT PRIMARY KEY,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    trigger TEXT NOT NULL,
    outcome TEXT NOT NULL,
    counts TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(counts)),
    error_code TEXT
) STRICT;

CREATE TABLE sources (
    source_id INTEGER PRIMARY KEY,
    box_file_id TEXT NOT NULL,
    revision TEXT NOT NULL,
    digest TEXT NOT NULL,
    kind TEXT NOT NULL,
    active INTEGER NOT NULL CHECK (active IN (0, 1)),
    parse_status TEXT NOT NULL,
    UNIQUE (box_file_id, revision)
) STRICT;

CREATE UNIQUE INDEX one_active_revision ON sources(box_file_id) WHERE active = 1;

CREATE TABLE facts (
    fact_id INTEGER PRIMARY KEY,
    source_id INTEGER NOT NULL REFERENCES sources,
    field TEXT NOT NULL,
    typed_value TEXT NOT NULL CHECK (json_valid(typed_value)),
    location TEXT NOT NULL CHECK (location IN ('page', 'line')),
    page_or_line INTEGER NOT NULL CHECK (page_or_line > 0),
    quote TEXT NOT NULL CHECK (length(trim(quote)) > 0),
    validation_status TEXT NOT NULL CHECK (validation_status IN ('pending', 'verified', 'rejected')),
    schema_version INTEGER NOT NULL CHECK (schema_version > 0)
) STRICT;

CREATE TABLE cases (
    case_id TEXT PRIMARY KEY,
    merchant TEXT NOT NULL,
    order_id TEXT NOT NULL,
    current_revision INTEGER,
    UNIQUE (merchant, order_id),
    FOREIGN KEY (case_id, current_revision) REFERENCES decisions(case_id, revision)
        DEFERRABLE INITIALLY DEFERRED
) STRICT;

CREATE TABLE decisions (
    case_id TEXT NOT NULL REFERENCES cases,
    revision INTEGER NOT NULL CHECK (revision > 0),
    fingerprint TEXT NOT NULL CHECK (length(fingerprint) = 64 AND fingerprint NOT GLOB '*[^0-9a-f]*'),
    assessment TEXT NOT NULL CHECK (assessment IN ('SUSPENDED', 'EXCLUDED', 'EXPIRED', 'ELIGIBLE')),
    deadline TEXT,
    amount_cents INTEGER CHECK (amount_cents >= 0),
    rationale TEXT NOT NULL,
    rules_version TEXT NOT NULL,
    run_id TEXT NOT NULL REFERENCES runs,
    PRIMARY KEY (case_id, revision),
    CHECK ((deadline IS NOT NULL) = (assessment IN ('ELIGIBLE', 'EXPIRED'))),
    CHECK (assessment = 'SUSPENDED' OR amount_cents IS NOT NULL)
) STRICT;

CREATE TABLE decision_facts (
    case_id TEXT NOT NULL,
    revision INTEGER NOT NULL,
    fact_id INTEGER NOT NULL REFERENCES facts,
    role TEXT NOT NULL,
    PRIMARY KEY (case_id, revision, fact_id, role),
    FOREIGN KEY (case_id, revision) REFERENCES decisions
) STRICT;

CREATE TABLE events (
    event_id INTEGER PRIMARY KEY,
    case_id TEXT NOT NULL REFERENCES cases,
    run_id TEXT NOT NULL REFERENCES runs,
    timestamp TEXT NOT NULL,
    event_type TEXT NOT NULL,
    previous_revision INTEGER,
    new_revision INTEGER NOT NULL,
    reason TEXT NOT NULL,
    FOREIGN KEY (case_id, previous_revision) REFERENCES decisions,
    FOREIGN KEY (case_id, new_revision) REFERENCES decisions
) STRICT;

CREATE TABLE exports (
    case_id TEXT NOT NULL,
    revision INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('PENDING', 'VERIFIED', 'FAILED', 'SUPERSEDED')),
    digest TEXT CHECK (length(digest) = 64 AND digest NOT GLOB '*[^0-9a-f]*'),
    local_path TEXT,
    box_file_id TEXT,
    attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    error_code TEXT,
    PRIMARY KEY (case_id, revision),
    FOREIGN KEY (case_id, revision) REFERENCES decisions,
    CHECK (status <> 'VERIFIED' OR (digest IS NOT NULL AND coalesce(length(trim(box_file_id)), 0) > 0))
) STRICT;

CREATE TRIGGER require_eligible_export BEFORE INSERT ON exports
WHEN NOT EXISTS (
    SELECT 1 FROM decisions JOIN cases USING (case_id)
    WHERE case_id = NEW.case_id AND revision = NEW.revision
      AND current_revision = revision AND assessment = 'ELIGIBLE'
)
BEGIN
    SELECT RAISE(ABORT, 'export requires current eligible decision');
END;

CREATE TRIGGER keep_export_identity BEFORE UPDATE OF case_id, revision ON exports
BEGIN
    SELECT RAISE(ABORT, 'export identity is immutable');
END;

CREATE TABLE review_queue (
    source_id INTEGER PRIMARY KEY REFERENCES sources,
    reason TEXT NOT NULL,
    run_id TEXT NOT NULL REFERENCES runs
) STRICT;
