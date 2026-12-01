import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor

def execute(task):
    start = time.monotonic()
    try:
        kind = task["kind"]
        if kind == "health":
            result = {"healthy": True}
        elif kind == "sum":
            values = task["values"]
            if not isinstance(values, list) or len(values) > 10000 or any(type(v) not in (int, float) for v in values):
                raise ValueError("Invalid values")
            result = sum(values)
        else:
            raise ValueError("Unsupported task type")
        return {"id": task.get("id"), "ok": True, "result": result, "seconds": time.monotonic()-start}
    except Exception as exc:
        return {"id": task.get("id") if isinstance(task, dict) else None, "ok": False, "error": str(exc)}

def run(tasks):
    if not isinstance(tasks, list) or len(tasks) > 100:
        raise ValueError("Expected up to 100 tasks")
    with ThreadPoolExecutor(max_workers=5) as pool:
        return list(pool.map(execute, tasks))

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--tasks", default='[{"id":"worker-1","kind":"health"},{"id":"worker-2","kind":"health"},{"id":"worker-3","kind":"health"},{"id":"worker-4","kind":"health"},{"id":"worker-5","kind":"health"}]')
    args = parser.parse_args()
    if args.self_test:
        results = run([{"kind":"health"},{"kind":"sum","values":[2,3]},{"kind":"invalid"}])
        assert results[0]["ok"] and results[1]["result"] == 5 and not results[2]["ok"]
        print("Self-test passed")
    else:
        results = run(json.loads(args.tasks))
        print(json.dumps(results, indent=2))
        sys.exit(0 if all(r["ok"] for r in results) else 1)
