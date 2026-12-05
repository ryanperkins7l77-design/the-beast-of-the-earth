"""Compare serial baseline, previous five-worker path, and released runner.
Live mode requires explicit free-quota confirmation; never logs prompts or secrets.
Run from repository root: python benchmark_live_5x.py --confirm-free-quota
"""
import argparse, json, time, statistics, re
from concurrent.futures import ThreadPoolExecutor
import beast_runner as runner

def serial(tasks):
    return [runner.execute(t) for t in tasks]

def previous(tasks):
    with ThreadPoolExecutor(max_workers=5) as pool:
        return list(pool.map(runner.execute, tasks))

def measure(fn, tasks):
    start = time.perf_counter()
    results = fn(tasks)
    elapsed = time.perf_counter() - start
    valid = len(results) == len(tasks) and all(
        r.get("ok") and r.get("id") == t["id"] and
        isinstance(r.get("result"), dict) and
        re.fullmatch(r"\s*" + str(t["expected"]) + r"\s*", str(r["result"].get("text", "")))
        for r, t in zip(results, tasks))
    return {"seconds": elapsed, "valid": bool(valid), "count": len(results)}

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--confirm-free-quota", action="store_true")
    p.add_argument("--tasks", type=int, default=100)
    p.add_argument("--repeats", type=int, default=3)
    p.add_argument("--kind", choices=["auto", "gemini", "free_fast", "direct_ai"], default="auto")
    p.add_argument("--provider")
    a = p.parse_args()
    if not a.confirm_free_quota:
        p.error("Confirm sufficient free quota for all calls before running.")
    if not 1 <= a.tasks <= 100 or not 3 <= a.repeats <= 10:
        p.error("Use 1–100 tasks and 3–10 repetitions.")
    if a.kind == "direct_ai" and not a.provider:
        p.error("Specify a verified free provider.")
    modes = {"serial": serial, "previous": previous, "accelerated": runner.run}
    samples = {k: [] for k in modes}
    for n in range(a.repeats):
        tasks = [{"id": str(i), "kind": a.kind, "provider": a.provider,
                  "prompt": f"Return only the integer result of {i+n*100}+{i+1}.",
                  "expected": 2*i+n*100+1} for i in range(a.tasks)]
        order = list(modes)
        order = order[n%3:] + order[:n%3]
        for name in order:
            runner.auto_router = runner.AdaptiveRouter()
            result = measure(modes[name], tasks)
            samples[name].append(result)
            if not result["valid"]:
                print(json.dumps({"status":"FAIL_OR_PROVIDER_ERROR","samples":samples}, indent=2))
                return 1
    med = {k: statistics.median(x["seconds"] for x in v) for k,v in samples.items()}
    ratios = {k: med[k]/med["accelerated"] for k in ("serial","previous")}
    passed = a.tasks == 100 and all(
        samples["previous"][i]["seconds"]/samples["accelerated"][i]["seconds"] >= 5
        for i in range(a.repeats))
    print(json.dumps({"status":"PASS" if passed else "NOT_ESTABLISHED",
                      "tasks":a.tasks,"samples":samples,"median_seconds":med,
                      "speedup":ratios,"primary_baseline":"previous",
                      "provider_mode":a.kind}, indent=2))
    return 0 if passed else 1

if __name__ == "__main__":
    raise SystemExit(main())
