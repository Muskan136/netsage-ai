import os, sqlite3, threading
from contextlib import contextmanager

DATA_DIR = os.environ.get("DATA_DIR", os.path.join(os.path.dirname(os.path.dirname(__file__)), "var"))
os.makedirs(os.path.join(DATA_DIR, "uploads"), exist_ok=True)
DB_PATH = os.path.join(DATA_DIR, "app.db")
_lock = threading.Lock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, pw TEXT NOT NULL, is_guest INTEGER DEFAULT 0, created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS cases(case_id TEXT PRIMARY KEY, topology TEXT, symptom TEXT, show_output TEXT, expected_fault TEXT, osi_layer TEXT, concept TEXT, severity TEXT, next_command TEXT, fix_steps TEXT);
CREATE TABLE IF NOT EXISTS diagnoses(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, case_id TEXT, title TEXT, symptom TEXT, show_output TEXT, result TEXT, flags TEXT, model TEXT, judge TEXT, run_id INTEGER, created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS reviews(id INTEGER PRIMARY KEY, diagnosis_id INTEGER UNIQUE NOT NULL, user_id INTEGER NOT NULL, verdict TEXT NOT NULL, note TEXT, corrected TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS eval_runs(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, model TEXT, total INTEGER, done INTEGER DEFAULT 0, status TEXT DEFAULT 'running', error TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
"""


@contextmanager
def conn():
    with _lock:
        c = sqlite3.connect(DB_PATH)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        try:
            yield c
            c.commit()
        finally:
            c.close()


def init():
    with conn() as c:
        c.executescript(SCHEMA)


def q(sql, args=(), one=False):
    with conn() as c:
        rows = [dict(r) for r in c.execute(sql, args).fetchall()]
    return (rows[0] if rows else None) if one else rows


def run(sql, args=()):
    with conn() as c:
        return c.execute(sql, args).lastrowid


