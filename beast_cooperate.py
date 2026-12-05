"""Cooperative provider dispatch and revision-safe shared project text.
Provider calls are explicit, authorized, and bounded; no arbitrary tool execution.
"""
import os, sqlite3, json, hashlib
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from beast_runner import execute
from beast_providers import extra_routes, ranked_routes

def configured_routes():
    routes = {}
    if os.getenv("GEMINI_API_KEY") and os.getenv("BEAST_GEMINI_ENABLED") == "1" and os.getenv("GEMINI_FREE_ONLY_VERIFIED") == "1":
        routes["gemini"] = lambda task: execute(dict(task, kind="gemini"))
    if os.getenv("OPENROUTER_API_KEY") and os.getenv("BEAST_OPENROUTER_ENABLED") == "1":
        routes["openrouter"] = lambda task: execute(dict(task, kind="openrouter"))
    routes.update(extra_routes())
    return routes

def cooperate(tasks, routes=None, metrics=None):
    """Run independent tasks across every available authorized route in parallel.
    Missing adapters are never represented as live providers.
    """
    routes = configured_routes() if routes is None else routes
    if not routes:
        raise RuntimeError("No authorized free provider routes configured")
    if not isinstance(tasks, list) or len(tasks) > 315:
        raise ValueError("Invalid task batch")
    ids = set()
    for task in tasks:
        if not isinstance(task, dict) or not isinstance(task.get("id"), str) or not task["id"] or task["id"] in ids:
            raise ValueError("Missing or duplicate task ID")
        if not isinstance(task.get("prompt"), str) or not task["prompt"].strip() or len(task["prompt"]) > 20000:
            raise ValueError("Invalid prompt")
        ids.add(task["id"])
    names = sorted(routes)
    batches = {name: [] for name in names}
    for task in tasks:
        order = ranked_routes(task, names, metrics)
        chosen = min(order, key=lambda name: (len(batches[name]), order.index(name)))
        batches[chosen].append(task)
    def run_lane(name, batch):
        results = []
        for task in batch:
            try:
                result = routes[name](task)
            except Exception:
                result = {"ok": False, "error": "Provider adapter failed"}
            results.append({"id": task["id"], "provider": name, "result": result})
        return results
    # One active request per route, bounded globally; no automatic replay of uncertain calls.
    with ThreadPoolExecutor(max_workers=min(5, len(names))) as pool:
        futures = [pool.submit(run_lane, name, batches[name]) for name in names if batches[name]]
        return [r for f in futures for r in f.result()]

class SharedText:
    """Transactional project document store; caller must enforce agent authorization."""
    def __init__(self, db_path, allowed_paths):
        self.path = db_path
        self.allowed = frozenset(allowed_paths)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS docs(path TEXT PRIMARY KEY, revision TEXT NOT NULL, body TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS history(path TEXT, revision TEXT, parent TEXT, actor TEXT, body TEXT)")
    def read(self, path):
        if path not in self.allowed:
            raise PermissionError("Path outside authorized scope")
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute("SELECT revision,body FROM docs WHERE path=?", (path,)).fetchone()
        return row or (None, "")
    def write(self, path, base, body, actor):
        if path not in self.allowed:
            raise PermissionError("Path outside authorized scope")
        if not isinstance(body, str) or len(body) > 1000000 or not isinstance(actor,str) or not actor:
            raise ValueError("Invalid edit")
        with closing(sqlite3.connect(self.path, timeout=30)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT revision FROM docs WHERE path=?", (path,)).fetchone()
            if (row[0] if row else None) != base:
                return {"ok": False, "conflict": True, "current_revision": row[0] if row else None}
            revision = hashlib.sha256(json.dumps([path,base,body,actor]).encode()).hexdigest()
            db.execute("INSERT INTO docs VALUES(?,?,?) ON CONFLICT(path) DO UPDATE SET revision=excluded.revision, body=excluded.body", (path,revision,body))
            db.execute("INSERT INTO history VALUES(?,?,?,?,?)", (path,revision,base,actor,body))
            return {"ok": True, "revision": revision}
