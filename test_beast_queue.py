import tempfile
import unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from beast_queue import Queue

class QueueTests(unittest.TestCase):
    def test_restart_and_drain(self):
        with tempfile.TemporaryDirectory() as d:
            p = str(Path(d)/"queue.db")
            q = Queue(p)
            for i in range(12):
                q.submit({"id":str(i),"kind":"sum","values":[1,2]})
            q.submit({"id":"0","kind":"sum","values":[1,2]})
            with self.assertRaises(ValueError):
                q.submit({"id":"0","kind":"health"})
            q = Queue(p)
            q.drain()
            with q.transaction() as db:
                self.assertEqual(db.execute("SELECT count(*) FROM jobs WHERE state='done' AND attempts=1").fetchone()[0],12)
    def test_global_limit_and_fencing(self):
        with tempfile.TemporaryDirectory() as d:
            p = str(Path(d)/"queue.db")
            q = Queue(p)
            for i in range(12):
                q.submit({"id":str(i),"kind":"health"})
            with ThreadPoolExecutor(max_workers=12) as pool:
                claims = [c for c in pool.map(lambda _: Queue(p).claim(), range(12)) if c]
            self.assertEqual(len(claims),5)
            self.assertEqual(len({c[0] for c in claims}),5)
            job, token, _ = claims[0]
            self.assertFalse(q.finish(job,"wrong",{"ok":True}))
            self.assertTrue(q.finish(job,token,{"ok":True}))
            self.assertIsNotNone(q.claim())
            with q.transaction() as db:
                db.execute("UPDATE jobs SET deadline=0 WHERE state='running'")
            self.assertIsNone(q.claim())
            self.assertFalse(q.finish(claims[1][0],claims[1][1],{"ok":True}))

if __name__ == "__main__":
    unittest.main()
