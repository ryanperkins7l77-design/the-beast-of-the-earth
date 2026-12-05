"""Synthetic dispatcher benchmark, not a ChatGPT or live AI speed comparison."""
import json,time,statistics,threading
from beast_cooperate import cooperate
N=45
DELAY=.03
def trial(lanes):
    active=peak=0
    lock=threading.Lock()
    def work(t):
        nonlocal active,peak
        with lock:
            active+=1
            peak=max(peak,active)
        try:
            time.sleep(DELAY)
            return {"ok":True,"answer":int(t["prompt"])**2}
        finally:
            with lock: active-=1
    tasks=[{"id":str(i),"prompt":str(i),"category":"general"} for i in range(N)]
    start=time.perf_counter()
    rows=cooperate(tasks,{f"mock-{i}":work for i in range(lanes)})
    elapsed=time.perf_counter()-start
    assert len(rows)==N and len({r["id"] for r in rows})==N
    assert all(r["result"]["ok"] and r["result"]["answer"]==int(r["id"])**2 for r in rows)
    return {"seconds":elapsed,"peak":peak,"correct":len(rows)}
if __name__=="__main__":
    results={n:[trial(n) for _ in range(3)] for n in (1,5,9)}
    base=statistics.median(r["seconds"] for r in results[1])
    for n,rows in results.items():
        sec=statistics.median(r["seconds"] for r in rows)
        print("BENCHMARK "+json.dumps({"mock_routes":n,"trials":3,"tasks":N,"median_seconds":round(sec,4),"speedup":round(base/sec,3),"peak_concurrency":max(r["peak"] for r in rows),"correct_per_trial":N,"live_ai":False}))
