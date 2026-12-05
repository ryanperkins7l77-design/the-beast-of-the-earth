"""Perkins fixed topology; logical workers are not provisioned AI accounts."""
from concurrent.futures import ThreadPoolExecutor
from types import MappingProxyType
from beast_runner import execute
import argparse
import json

SLOTS = MappingProxyType({i: ("Dot" if i == 7 else "ChatGPT") for i in range(1, 8)})
BEASTS_PER_SLOT = 9
WORKERS_PER_BEAST = 5
# Preserve existing global provider concurrency ceiling until quota is verified.
GLOBAL_LIMIT = 5

def topology():
    return [{"slot": s, "coordinator": c, "beasts": [
        {"id": f"slot-{s}-beast-{b}", "workers": [
            f"slot-{s}-beast-{b}-worker-{w}" for w in range(1, 6)]}
        for b in range(1, 10)]} for s, c in SLOTS.items()]

def dispatch(tasks, handler=execute):
    """Execute explicitly supplied independent tasks; never replicate a prompt."""
    if not isinstance(tasks, list) or len(tasks) > 315:
        raise ValueError("Expected at most 315 tasks")
    seen = set()
    assigned = []
    counters = {}
    for task in tasks:
        if not isinstance(task, dict):
            raise ValueError("Invalid task")
        slot = task.get("slot")
        ident = task.get("id")
        if type(slot) is not int or slot not in SLOTS or not isinstance(ident, str) or not ident or ident in seen:
            raise ValueError("Invalid slot or duplicate/missing task ID")
        seen.add(ident)
        n = counters.get(slot, 0)
        if n >= 45:
            raise ValueError("At most 45 tasks per slot per batch")
        counters[slot] = n + 1
        assigned.append((task, f"slot-{slot}-beast-{n//5+1}-worker-{n%5+1}"))
    def worker(item):
        task, lane = item
        result = handler(task)
        return {"slot": task["slot"], "lane": lane, "execution": result}
    with ThreadPoolExecutor(max_workers=GLOBAL_LIMIT) as pool:
        return list(pool.map(worker, assigned))

def self_test():
    t = topology()
    assert len(t) == 7 and t[-1]["coordinator"] == "Dot"
    assert sum(len(s["beasts"]) for s in t) == 63
    assert sum(len(b["workers"]) for s in t for b in s["beasts"]) == 315
    tasks = [{"id": f"{s}-{n}", "slot": s, "kind": "health"} for s in SLOTS for n in range(45)]
    results = dispatch(tasks)
    assert len(results) == 315 and len({r["lane"] for r in results}) == 315
    assert all(r["execution"]["ok"] for r in results)
    for bad in ([tasks[0], tasks[0]], [{"id":"bad","slot":8}], tasks[:45]+[{"id":"overflow","slot":1}]):
        try:
            dispatch(bad)
        except ValueError:
            continue
        raise AssertionError("Invalid batch accepted")
    print("PASS: 7 slots, 63 logical Beasts, 315 unique local health tasks; global concurrency capped at 5")

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--self-test", action="store_true")
    p.add_argument("--tasks")
    a = p.parse_args()
    if a.self_test:
        self_test()
    elif a.tasks:
        print(json.dumps(dispatch(json.loads(a.tasks)), indent=2))
    else:
        print(json.dumps(topology(), indent=2))
