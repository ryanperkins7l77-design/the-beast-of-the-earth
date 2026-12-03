"""Opt-in local-only fast path; no provider calls are cached or bypassed."""
from concurrent.futures import ThreadPoolExecutor

def run_candidate(tasks, execute):
    if not isinstance(tasks, list) or len(tasks) > 100:
        raise ValueError("Expected up to 100 tasks")
    # Only pure local operations qualify. Mixed batches retain existing scheduling.
    if all(type(t) is dict and t.get("kind") in ("health", "sum") for t in tasks):
        return [execute(t) for t in tasks]
    with ThreadPoolExecutor(max_workers=5) as pool:
        return list(pool.map(execute, tasks))
