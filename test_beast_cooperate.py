import tempfile, unittest, os, threading
from beast_cooperate import cooperate, SharedText

class CooperationTests(unittest.TestCase):
    def test_parallel_routes(self):
        barrier = threading.Barrier(2, timeout=5)
        def adapter(task):
            barrier.wait()
            return {"ok": True}
        results = cooperate([{"id":"a","prompt":"first"},{"id":"b","prompt":"second"}], {"one":adapter,"two":adapter})
        self.assertEqual({r["provider"] for r in results},{"one","two"})
        self.assertTrue(all(r["result"]["ok"] for r in results))
    def test_conflict_and_scope(self):
        with tempfile.TemporaryDirectory() as d:
            s = SharedText(os.path.join(d,"test.db"), ["project.txt"])
            a = s.write("project.txt",None,"first","agent1")
            self.assertTrue(a["ok"])
            self.assertTrue(s.write("project.txt",None,"stale","agent2")["conflict"])
            self.assertEqual(s.read("project.txt")[1],"first")
            self.assertTrue(s.write("project.txt",a["revision"],"second","agent2")["ok"])
            with self.assertRaises(PermissionError):
                s.write("outside",None,"bad","agent1")
    def test_missing_routes(self):
        with self.assertRaises(RuntimeError):
            cooperate([], {})
    def test_duplicate(self):
        with self.assertRaises(ValueError):
            cooperate([{"id":"a","prompt":"x"}]*2, {"mock":lambda t: {}})
if __name__ == "__main__":
    unittest.main()
