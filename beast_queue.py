"""Local durable queue; use a persistent local filesystem, not ephemeral CI."""
import json
import sqlite3
import time
import uuid
from contextlib import closing, contextmanager
from concurrent.futures import ThreadPoolExecutor
from beast_runner import execute

class Queue:
    def __init__(self, path):
        self.path = path
        with closing(self.connect()) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY, payload TEXT NOT NULL,
                state TEXT NOT NULL DEFAULT 'queued',
                token TEXT, deadline REAL, result TEXT,
                attempts INTEGER NOT NULL DEFAULT 0)""")
    def connect(self):
        return sqlite3.connect(self.path, timeout=30, isolation_level=None)
    @contextmanager
    def transaction(self):
        with closing(self.connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                yield db
                db.commit()
            except BaseException:
                db.rollback()
                raise
    def submit(self, task):
        if not isinstance(task, dict) or not isinstance(task.get("id"), str) or not task["id"]:
            raise ValueError("Task requires a nonempty string id")
        payload = json.dumps(task, sort_keys=True, allow_nan=False)
        with self.transaction() as db:
            db.execute("INSERT OR IGNORE INTO jobs(id,payload) VALUES (?,?)", (task["id"], payload))
            if db.execute("SELECT payload FROM jobs WHERE id=?", (task["id"],)).fetchone()[0] != payload:
                raise ValueError("Task id already used for different payload")
    def claim(self):
        with self.transaction() as db:
            now = time.time()
            # Uncertain external calls must not be automatically replayed.
            db.execute("UPDATE jobs SET state='uncertain' WHERE state='running' AND deadline<=?", (now,))
            if db.execute("SELECT count(*) FROM jobs WHERE state IN ('running','uncertain')").fetchone()[0] >= 5:
                return None
            row = db.execute("SELECT id,payload FROM jobs WHERE state='queued' ORDER BY rowid LIMIT 1").fetchone()
            if row is None:
                return None
            token = uuid.uuid4().hex
            db.execute("UPDATE jobs SET state='running',token=?,deadline=?,attempts=attempts+1 WHERE id=?", (token, now+300, row[0]))
            return row[0], token, json.loads(row[1])
    def finish(self, job_id, token, result):
        with self.transaction() as db:
            return db.execute("UPDATE jobs SET state=?,result=? WHERE id=? AND token=? AND state='running' AND deadline>?", ("done" if result.get("ok") else "failed", json.dumps(result), job_id, token, time.time())).rowcount == 1
    def drain(self, handler=execute):
        def worker():
            while True:
                claim = self.claim()
                if claim is None:
                    return
                job_id, token, task = claim
                try:
                    result = handler(task)
                except Exception:
                    result = {"ok": False, "error": "Worker exception"}
                self.finish(job_id, token, result)
        with ThreadPoolExecutor(max_workers=5) as pool:
            list(pool.map(lambda _: worker(), range(5)))


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Run the durable Beast task queue")
    parser.add_argument("--db", required=True, help="Persistent local SQLite database path")
    parser.add_argument("--tasks", default="[]", help="JSON array of authorized tasks")
    args = parser.parse_args()
    tasks = json.loads(args.tasks)
    if not isinstance(tasks, list) or len(tasks) > 100:
        parser.error("Expected up to 100 tasks")
    queue = Queue(args.db)
    for task in tasks:
        queue.submit(task)
    queue.drain()
    with queue.transaction() as db:
        rows = db.execute("SELECT id,state,result FROM jobs ORDER BY rowid").fetchall()
    print(json.dumps([{"id": job, "state": state, "result": json.loads(result) if result else None}
                      for job, state, result in rows], indent=2))
    raise SystemExit(0 if all(state == "done" for _, state, _ in rows) else 1)
