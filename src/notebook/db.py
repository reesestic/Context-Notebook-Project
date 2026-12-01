"""SQLite schema and connections.

History tables are append-only. Triggers reject UPDATE and DELETE, so an edit can
only add a row. Several processes open the same file at once (one MCP server per
connected AI, plus the web app), so every connection uses WAL and a busy timeout.
"""

from __future__ import annotations

import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

SCHEMA_VERSION = 1

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);

CREATE TABLE IF NOT EXISTS projects (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    source TEXT NOT NULL,
    via TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS entries (
    row_id INTEGER PRIMARY KEY AUTOINCREMENT,
    entry_id TEXT NOT NULL,
    version INTEGER NOT NULL,
    project_id TEXT NOT NULL REFERENCES projects(id),
    kind TEXT NOT NULL,
    text TEXT NOT NULL,
    why TEXT,
    key TEXT,
    date TEXT,
    state TEXT NOT NULL DEFAULT 'active',
    source TEXT NOT NULL,
    via TEXT NOT NULL,
    import_id TEXT,
    created_at TEXT NOT NULL,
    UNIQUE (entry_id, version)
);
CREATE INDEX IF NOT EXISTS entries_project ON entries(project_id, kind);

CREATE TABLE IF NOT EXISTS imports (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(id),
    ai TEXT NOT NULL,
    schema_version TEXT NOT NULL,
    raw_json TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    via TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS import_facts (
    id TEXT PRIMARY KEY,
    import_id TEXT NOT NULL REFERENCES imports(id),
    idx INTEGER NOT NULL,
    kind TEXT NOT NULL,
    text TEXT NOT NULL,
    why TEXT,
    key TEXT,
    date TEXT,
    confidence TEXT NOT NULL,
    evidence TEXT,
    classification TEXT NOT NULL,
    flags TEXT NOT NULL,
    matched_entry_id TEXT,
    matched_version INTEGER,
    similarity REAL,
    reason TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS review_actions (
    row_id INTEGER PRIMARY KEY AUTOINCREMENT,
    fact_id TEXT NOT NULL REFERENCES import_facts(id),
    action TEXT NOT NULL,
    entry_id TEXT,
    actor TEXT NOT NULL,
    note TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS workflow_versions (
    row_id INTEGER PRIMARY KEY AUTOINCREMENT,
    workflow_id TEXT NOT NULL,
    version INTEGER NOT NULL,
    parent TEXT,
    name TEXT NOT NULL,
    purpose TEXT NOT NULL,
    when_to_use TEXT NOT NULL,
    steps TEXT NOT NULL,
    source_type TEXT NOT NULL,
    citation_title TEXT,
    citation_url TEXT,
    tags TEXT NOT NULL,
    origin_project TEXT,
    evidence TEXT,
    source TEXT NOT NULL,
    via TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE (workflow_id, version)
);

CREATE TABLE IF NOT EXISTS workflow_events (
    row_id INTEGER PRIMARY KEY AUTOINCREMENT,
    workflow_id TEXT NOT NULL,
    version INTEGER NOT NULL,
    action TEXT NOT NULL,
    actor TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS activation_events (
    row_id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id TEXT NOT NULL REFERENCES projects(id),
    workflow_id TEXT NOT NULL,
    is_on INTEGER NOT NULL,
    source TEXT NOT NULL,
    via TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""

# Table, and the columns that identify a row. INSERT OR REPLACE would otherwise delete the
# old row without firing the DELETE trigger, so an insert that collides is refused too.
APPEND_ONLY = {
    "projects": [("rowid",), ("id",)],
    "entries": [("row_id",), ("entry_id", "version")],
    "imports": [("rowid",), ("id",)],
    "import_facts": [("rowid",), ("id",)],
    "review_actions": [("row_id",), ("fact_id",)],
    "workflow_versions": [("row_id",), ("workflow_id", "version")],
    "workflow_events": [("row_id",)],
    "activation_events": [("row_id",)],
}


def _triggers() -> dict[str, str]:
    out = {}
    for table, keys in APPEND_ONLY.items():
        same = " OR ".join("(" + " AND ".join(f"{c}=NEW.{c}" for c in cols) + ")" for cols in keys)
        out[f"{table}_no_replace"] = (
            f"CREATE TRIGGER {table}_no_replace BEFORE INSERT ON {table} "
            f"WHEN EXISTS (SELECT 1 FROM {table} WHERE {same}) BEGIN "
            f"SELECT RAISE(ABORT, '{table} is append-only'); END")
        for op in ("UPDATE", "DELETE"):
            out[f"{table}_no_{op.lower()}"] = (
                f"CREATE TRIGGER {table}_no_{op.lower()} BEFORE {op} ON {table} BEGIN "
                f"SELECT RAISE(ABORT, '{table} is append-only'); END")
    return out


def connect(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(path, timeout=15, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 15000")
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA recursive_triggers = ON")
    return conn


def initialize(path: Path) -> None:
    """Switching to WAL ignores the busy timeout, so several servers starting at once need a retry."""
    path.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(60):
        try:
            return _initialize(path)
        except sqlite3.OperationalError as exc:
            if "locked" not in str(exc) or attempt == 59:
                raise
            time.sleep(0.05)


def _existing_triggers(conn: sqlite3.Connection) -> dict[str, str]:
    rows = conn.execute("SELECT name, sql FROM sqlite_master WHERE type='trigger'")
    return {r["name"]: r["sql"] for r in rows}


def _initialize(path: Path) -> None:
    conn = connect(path)
    try:
        if conn.execute("PRAGMA journal_mode").fetchone()[0] != "wal":
            conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript(SCHEMA)
        wanted = _triggers()
        if _existing_triggers(conn) != wanted:  # first start, or a notebook written by an earlier version
            conn.execute("BEGIN IMMEDIATE")
            have = _existing_triggers(conn)  # again, now that no other server can be doing the same
            conn.execute("DROP INDEX IF EXISTS one_decision_per_fact")
            for name in have:
                conn.execute(f"DROP TRIGGER IF EXISTS {name}")
            for sql in wanted.values():
                conn.execute(sql)
            conn.execute("COMMIT")
        conn.execute(
            "INSERT OR IGNORE INTO meta(key, value) VALUES ('schema_version', ?)",
            (str(SCHEMA_VERSION),),
        )
        found = conn.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()
        if int(found["value"]) > SCHEMA_VERSION:
            raise RuntimeError(
                f"This notebook was written by a newer version (schema {found['value']})."
            )
    finally:
        conn.close()


@contextmanager
def transaction(path: Path) -> Iterator[sqlite3.Connection]:
    """One short write transaction. BEGIN IMMEDIATE avoids lock upgrades mid-write."""
    conn = connect(path)
    try:
        conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.execute("COMMIT")
    except BaseException:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise
    finally:
        conn.close()


@contextmanager
def reading(path: Path) -> Iterator[sqlite3.Connection]:
    conn = connect(path)
    try:
        yield conn
    finally:
        conn.close()
