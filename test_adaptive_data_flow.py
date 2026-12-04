import unittest
import time
import threading
from concurrent.futures import ThreadPoolExecutor
from adaptive_data_flow import CatalogCache, AdaptiveRouter

class DataFlowTests(unittest.TestCase):
    def test_dedup_and_speed(self):
        cache = CatalogCache()
        count = 0
        def load():
            nonlocal count
            count += 1
            time.sleep(.05)
            return ["b/m:free","a/m:free","a/m:free"]
        start = time.perf_counter()
        for _ in range(10):
            load()
        baseline = time.perf_counter()-start
        count = 0
        start = time.perf_counter()
        with ThreadPoolExecutor(max_workers=5) as pool:
            results = list(pool.map(lambda _:cache.get("test",load),range(10)))
        elapsed = time.perf_counter()-start
        self.assertEqual(count,1)
        self.assertEqual(cache.hits,9)
        self.assertTrue(all(r==["a/m:free","b/m:free"] for r in results))
        print("Catalog workload: 10 requests -> 1; serial %.3fs, optimized %.3fs, %.2fx" % (baseline,elapsed,baseline/elapsed))

    def test_expiry_scope_and_no_stale_fallback(self):
        now=[0.]
        cache=CatalogCache(ttl=30,clock=lambda:now[0])
        self.assertEqual(cache.get("a",lambda:["a"]),["a"])
        self.assertEqual(cache.get("b",lambda:["b"]),["b"])
        now[0]=31
        def fail(): raise ValueError("failed")
        with self.assertRaises(ValueError):
            cache.get("b",fail)
        self.assertEqual(cache.get("b",lambda:[]),[])

    def test_router_prioritizes_fast_successful_and_diverse(self):
        r=AdaptiveRouter()
        for _ in range(8):
            r.observe("slow/m:free",9,False)
            r.observe("fast/m:free",.1,True)
            r.observe("fast/n:free",.2,True)
            r.observe("other/m:free",.3,True)
        self.assertEqual(r.choose(["slow/m:free","fast/m:free","fast/n:free","other/m:free"],2),["fast/m:free","other/m:free"])
        for i in range(300): r.observe(str(i),1,True)
        self.assertLessEqual(len(r.stats),256)

if __name__=="__main__": unittest.main()
