import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from accelerator_scheduler import Task, execute
from free_model_pool import execute_pool
from connection_guard import guarded_open
from urllib.request import Request

class AcceleratorTests(unittest.TestCase):
    def test_worker_bound_and_parallelism(self):
        gate = threading.Barrier(5, timeout=5)
        def work(_):
            gate.wait()
            return 1
        report = execute([Task(str(i), work) for i in range(5)])
        self.assertEqual(len(report.values), 5)
        self.assertFalse(report.failures)
        with self.assertRaises(ValueError):
            execute([], max_workers=6)

    def test_dependencies_and_failure_isolation(self):
        def fail(_):
            raise RuntimeError("private details")
        report = execute([Task("a", lambda _: 4), Task("b", lambda x: x["a"]+1, ("a",)),
                          Task("c", fail), Task("d", lambda _: 1, ("c",))])
        self.assertEqual(report.values, {"a": 4, "b": 5})
        self.assertEqual(report.failures, {"c": "RuntimeError"})
        self.assertIn("d", report.skipped)

    def test_reject_unsafe_retry_and_cycle(self):
        with self.assertRaises(ValueError):
            execute([Task("a", lambda _: 0, max_retries=1)])
        with self.assertRaises(ValueError):
            execute([Task("a", lambda _: 0, ("b",)), Task("b", lambda _: 0, ("a",))])

    def test_native_pool_routes_five_free_models(self):
        models = ["p/m"+str(i)+":free" for i in range(5)]
        catalog = {"data": [{"id": m, "pricing": {"prompt":"0","completion":"0"},
                    "architecture":{"input_modalities":["text"],"output_modalities":["text"]}} for m in models]}
        gate = threading.Barrier(5, timeout=5)
        def infer(model, prompt):
            gate.wait()
            return {"model":model,"ok":True,"text":prompt}
        with patch("free_model_pool.request", return_value=catalog), patch("free_model_pool.infer", side_effect=infer):
            result = execute_pool("test", 5, models)
        self.assertEqual(result["successful_models"], 5)
        self.assertEqual([r["model"] for r in result["results"]], models)

    def test_guard_caps_nested_provider_calls(self):
        lock = threading.Lock()
        active = peak = 0
        class Response:
            def __enter__(self):
                nonlocal active, peak
                with lock:
                    active += 1
                    peak = max(peak, active)
                time.sleep(.03)
                return self
            def __exit__(self, *args):
                nonlocal active
                with lock:
                    active -= 1
        class Opener:
            def open(self, *args, **kwargs):
                return Response()
        def call(_):
            with guarded_open(Request("https://openrouter.ai/api/v1/models")):
                pass
        with patch("connection_guard.urllib.request.build_opener", return_value=Opener()):
            with ThreadPoolExecutor(max_workers=12) as pool:
                list(pool.map(call, range(20)))
        self.assertLessEqual(peak, 5)
        self.assertEqual(active, 0)

    def test_fast_route_preserves_free_and_privacy_limits(self):
        from free_model_pool import execute_fast
        from adaptive_data_flow import CatalogCache
        catalog={"data":[{"id":"p/m:free","pricing":{"prompt":"0","completion":"0"},"architecture":{"input_modalities":["text"],"output_modalities":["text"]}}]}
        def respond(path,payload=None):
            if path=="models": return catalog
            self.assertEqual(payload["model"],"openrouter/free")
            self.assertEqual(payload["provider"]["data_collection"],"deny")
            self.assertEqual(payload["provider"]["max_price"]["prompt"],0)
            return {"model":"p/m:free","choices":[{"message":{"content":"READY"}}]}
        with patch("free_model_pool.catalog_cache",CatalogCache()),patch("free_model_pool.request",side_effect=respond):
            self.assertEqual(execute_fast("test")["text"],"READY")

    def test_synthetic_speed_report(self):
        def task(_):
            time.sleep(.04)
            return 1
        tasks = [Task(str(i), task) for i in range(10)]
        times = []
        for workers in (1, 5):
            start = time.perf_counter()
            result = execute(tasks, max_workers=workers)
            times.append(time.perf_counter()-start)
            self.assertEqual(len(result.values), 10)
        print("Synthetic independent wait workload: serial %.3fs, parallel %.3fs, ratio %.2fx" % (*times, times[0]/times[1]))

if __name__ == "__main__":
    unittest.main()
