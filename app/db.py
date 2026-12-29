import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import HTTPException

SCHEMA = """
CREATE TABLE IF NOT EXISTS projects(
 id INTEGER PRIMARY KEY, title TEXT NOT NULL, author TEXT NOT NULL,
 description TEXT NOT NULL, status TEXT NOT NULL, archived INTEGER DEFAULT 0,
 sample INTEGER, created TEXT NOT NULL, updated TEXT NOT NULL, favorite INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS assets(
 id TEXT PRIMARY KEY, project_id INTEGER REFERENCES projects(id),
 kind TEXT NOT NULL, name TEXT NOT NULL, mime TEXT NOT NULL, size INTEGER NOT NULL,
 pages INTEGER, created TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS project_assets ON assets(project_id,kind);
CREATE TABLE IF NOT EXISTS brands(
 version INTEGER PRIMARY KEY, config TEXT NOT NULL, created TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS logs(
 id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects(id),
 action TEXT NOT NULL, prompt TEXT NOT NULL, brand_version INTEGER REFERENCES brands(version),
 scene TEXT, preview TEXT REFERENCES assets(id), error TEXT, created TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS project_logs ON logs(project_id,id);
CREATE TABLE IF NOT EXISTS extracts(
 pdf TEXT PRIMARY KEY REFERENCES assets(id), pages TEXT NOT NULL, created TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS analyses(
 id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects(id),
 kind TEXT NOT NULL, inputs TEXT NOT NULL, model TEXT NOT NULL, prompt TEXT NOT NULL,
 response TEXT, result TEXT, error TEXT, duration_ms INTEGER NOT NULL,
 input_tokens INTEGER, output_tokens INTEGER, created TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS project_analyses ON analyses(project_id,kind,id);
CREATE TABLE IF NOT EXISTS rule_reviews(
 run INTEGER REFERENCES analyses(id), position INTEGER, status TEXT NOT NULL,
 updated TEXT NOT NULL, PRIMARY KEY(run,position)
);
CREATE TABLE IF NOT EXISTS concept_choices(
 project_id INTEGER PRIMARY KEY REFERENCES projects(id), run INTEGER REFERENCES analyses(id),
 position INTEGER NOT NULL, updated TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS jobs(
 id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects(id),
 status TEXT NOT NULL CHECK(status IN ('pending','processing','completed','failed')),
 step TEXT NOT NULL, progress INTEGER NOT NULL, settings TEXT NOT NULL,
 steps TEXT NOT NULL DEFAULT '[]', result TEXT, error TEXT, created TEXT NOT NULL,
 updated TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS project_jobs ON jobs(project_id,id);
CREATE UNIQUE INDEX IF NOT EXISTS active_job ON jobs(project_id)
 WHERE status IN ('pending','processing');
"""


def now():
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def connect(root: Path):
    conn = sqlite3.connect(root / "studio.sqlite3", timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def db(request):
    return connect(request.app.state.root)


def project(conn, pid):
    row = conn.execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
    if not row:
        raise HTTPException(404, "Không tìm thấy dự án.")
    return dict(row)


def initialize(root, examples):
    (root / "files").mkdir(parents=True, exist_ok=True)
    with connect(root) as conn:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript(SCHEMA)
        conn.execute("BEGIN IMMEDIATE")
        if conn.execute("PRAGMA user_version").fetchone()[0] == 0:
            if examples:
                from .samples import seed
                seed(conn)
            conn.execute("PRAGMA user_version=1")
