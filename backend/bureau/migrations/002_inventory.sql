ALTER TABLE runs ADD COLUMN evaluated_on TEXT;

CREATE TABLE store_scope (
    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
    adapter TEXT NOT NULL,
    merchant TEXT NOT NULL,
    zone TEXT NOT NULL
) STRICT;

CREATE TABLE source_titles (
    source_id INTEGER PRIMARY KEY REFERENCES sources,
    title TEXT NOT NULL
) STRICT;

CREATE TABLE extraction_cache (
    adapter TEXT NOT NULL,
    schema_version INTEGER NOT NULL,
    digest TEXT NOT NULL,
    document TEXT NOT NULL CHECK (json_valid(document)),
    PRIMARY KEY (adapter, schema_version, digest)
) STRICT;
