import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path


def now():
    return datetime.now(timezone.utc).isoformat()


class Store:
    def __init__(self, data: Path):
        data.mkdir(parents=True, exist_ok=True)
        self.path = data / "bugtrace.sqlite3"
        self.lock = threading.RLock()
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS schema_version(version INTEGER NOT NULL);
                INSERT INTO schema_version SELECT 1 WHERE NOT EXISTS(SELECT 1 FROM schema_version);
                CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, document TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT,
                    document TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS benchmarks(id TEXT PRIMARY KEY, document TEXT NOT NULL);
            """)
            # Interrupted jobs cannot safely resume untrusted processes.
            for rid, document in db.execute("SELECT id, document FROM runs").fetchall():
                run = json.loads(document)
                if run["status"] == "running":
                    run.update(
                        status="inconclusive",
                        category="INCONCLUSIVE",
                        message="Engine restarted; start a new run from the recorded configuration.",
                    )
                    db.execute("UPDATE runs SET document=? WHERE id=?", (json.dumps(run), rid))

    def connect(self):
        return sqlite3.connect(self.path, timeout=20)

    def save(self, run):
        with self.lock, self.connect() as db:
            db.execute("INSERT OR REPLACE INTO runs VALUES(?,?)", (run["id"], json.dumps(run)))

    def get(self, rid):
        with self.connect() as db:
            row = db.execute("SELECT document FROM runs WHERE id=?", (rid,)).fetchone()
        return json.loads(row[0]) if row else None

    def history(self):
        with self.connect() as db:
            return [
                json.loads(r[0])
                for r in db.execute("SELECT document FROM runs ORDER BY rowid DESC LIMIT 100")
            ]

    def event(self, rid, stage, status, **extra):
        event = dict(timestamp=now(), stage=stage, status=status, **extra)
        with self.lock, self.connect() as db:
            cursor = db.execute("INSERT INTO events(run_id,document) VALUES(?,?)", (rid, json.dumps(event)))
            event["id"] = cursor.lastrowid
        return event

    def events(self, rid, after=0):
        with self.connect() as db:
            return [
                dict(json.loads(doc), id=eid)
                for eid, doc in db.execute(
                    "SELECT id,document FROM events WHERE run_id=? AND id>? ORDER BY id", (rid, after)
                )
            ]

    def benchmark(self, document):
        with self.lock, self.connect() as db:
            db.execute(
                "INSERT OR REPLACE INTO benchmarks VALUES(?,?)", (document["id"], json.dumps(document))
            )

    def results(self):
        with self.connect() as db:
            return [
                json.loads(r[0]) for r in db.execute("SELECT document FROM benchmarks ORDER BY rowid DESC")
            ]
