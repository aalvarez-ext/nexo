"""Acceso a SQLite: esquema, conexión y utilidades."""
from __future__ import annotations

import json
import os
import re
import sqlite3
import unicodedata
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

DATA_DIR = Path(os.environ.get("NEXO_DATA", Path.home() / ".local/share/nexo")).expanduser()
BOOKS_DIR = DATA_DIR / "libros"
COVERS_DIR = DATA_DIR / "portadas"
DB_PATH = DATA_DIR / "nexo.db"

STATUSES = ["backlog", "todo", "doing", "blocked", "done"]
PRIORITIES = ["baja", "media", "alta", "critica"]
WIKI_KINDS = ["guia", "restriccion", "procedimiento", "referencia", "decision", "nota"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS projects (
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL UNIQUE,
  color TEXT NOT NULL DEFAULT '#a35cff',
  description TEXT NOT NULL DEFAULT '',
  archived INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tasks (
  id INTEGER PRIMARY KEY,
  title TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'todo',
  priority TEXT NOT NULL DEFAULT 'media',
  project_id INTEGER REFERENCES projects(id) ON DELETE SET NULL,
  due_date TEXT,
  tags TEXT NOT NULL DEFAULT '[]',
  checklist TEXT NOT NULL DEFAULT '[]',
  position REAL NOT NULL DEFAULT 0,
  archived INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  started_at TEXT,
  done_at TEXT
);
CREATE INDEX IF NOT EXISTS ix_tasks_status ON tasks(status, position);
CREATE TABLE IF NOT EXISTS task_log (
  id INTEGER PRIMARY KEY,
  task_id INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
  ts TEXT NOT NULL,
  kind TEXT NOT NULL DEFAULT 'nota',
  text TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS wiki_pages (
  id INTEGER PRIMARY KEY,
  slug TEXT NOT NULL UNIQUE,
  title TEXT NOT NULL,
  project_id INTEGER REFERENCES projects(id) ON DELETE SET NULL,
  kind TEXT NOT NULL DEFAULT 'nota',
  tags TEXT NOT NULL DEFAULT '[]',
  summary TEXT NOT NULL DEFAULT '',
  content TEXT NOT NULL DEFAULT '',
  pinned INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS wiki_revisions (
  id INTEGER PRIMARY KEY,
  page_id INTEGER NOT NULL REFERENCES wiki_pages(id) ON DELETE CASCADE,
  title TEXT NOT NULL,
  content TEXT NOT NULL,
  ts TEXT NOT NULL
);
CREATE VIRTUAL TABLE IF NOT EXISTS wiki_fts USING fts5(title, summary, tags, content, tokenize='unicode61 remove_diacritics 2');
CREATE TABLE IF NOT EXISTS books (
  id INTEGER PRIMARY KEY,
  title TEXT NOT NULL,
  author TEXT NOT NULL DEFAULT '',
  filename TEXT NOT NULL,
  size INTEGER NOT NULL DEFAULT 0,
  pages INTEGER NOT NULL DEFAULT 0,
  current_page INTEGER NOT NULL DEFAULT 1,
  status TEXT NOT NULL DEFAULT 'pendiente',
  tags TEXT NOT NULL DEFAULT '[]',
  zoom REAL NOT NULL DEFAULT 0,
  has_cover INTEGER NOT NULL DEFAULT 0,
  added_at TEXT NOT NULL,
  last_read_at TEXT,
  finished_at TEXT
);
CREATE TABLE IF NOT EXISTS book_marks (
  id INTEGER PRIMARY KEY,
  book_id INTEGER NOT NULL REFERENCES books(id) ON DELETE CASCADE,
  page INTEGER NOT NULL,
  note TEXT NOT NULL DEFAULT '',
  ts TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS reading_log (
  day TEXT NOT NULL,
  book_id INTEGER NOT NULL REFERENCES books(id) ON DELETE CASCADE,
  pages INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (day, book_id)
);
"""


def now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def today() -> str:
    return datetime.now().astimezone().date().isoformat()


def slugify(text: str) -> str:
    t = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    t = re.sub(r"[^a-z0-9]+", "-", t).strip("-")
    return t or "pagina"


def connect() -> sqlite3.Connection:
    con = sqlite3.connect(DB_PATH, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA journal_mode = WAL")
    return con


@contextmanager
def tx():
    con = connect()
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def init() -> None:
    for d in (DATA_DIR, BOOKS_DIR, COVERS_DIR):
        d.mkdir(parents=True, exist_ok=True)
    with tx() as con:
        con.executescript(SCHEMA)


JSON_COLS = {"tags", "checklist"}


def row(r: sqlite3.Row | None) -> dict | None:
    if r is None:
        return None
    d = dict(r)
    for k in JSON_COLS & d.keys():
        try:
            d[k] = json.loads(d[k])
        except (TypeError, ValueError):
            d[k] = []
    return d


def rows(rs) -> list[dict]:
    return [row(r) for r in rs]


def fts_index(con: sqlite3.Connection, page_id: int) -> None:
    con.execute("DELETE FROM wiki_fts WHERE rowid = ?", (page_id,))
    p = con.execute("SELECT title, summary, tags, content FROM wiki_pages WHERE id = ?", (page_id,)).fetchone()
    if p:
        tags = " ".join(json.loads(p["tags"] or "[]"))
        con.execute(
            "INSERT INTO wiki_fts(rowid, title, summary, tags, content) VALUES (?,?,?,?,?)",
            (page_id, p["title"], p["summary"], tags, p["content"]),
        )


def fts_query(q: str) -> str:
    """Convierte texto libre en una consulta FTS5 segura (prefijos, AND implícito)."""
    words = re.findall(r"[\w\-]+", q, flags=re.UNICODE)
    return " ".join(f'"{w}"*' for w in words if w)
