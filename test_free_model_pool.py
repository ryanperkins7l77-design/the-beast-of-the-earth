import unittest
from unittest.mock import patch
from free_model_pool import free_models, execute_pool
from adaptive_data_flow import CatalogCache, AdaptiveRouter

def model(name, prompt="0", completion="0"):
    return {"id": name, "pricing":{"prompt":prompt,"completion":completion},
            "architecture":{"input_modalities":["text"],"output_modalities":["text"]}}

class PoolTests(unittest.TestCase):
    def setUp(self):
        # Each mocked provider catalog must start with independent state.
        for name, value in (("catalog_cache", CatalogCache()), ("router", AdaptiveRouter())):
            p = patch("free_model_pool." + name, value)
            p.start()
            self.addCleanup(p.stop)
    def test_only_free_text(self):
        self.assertEqual(free_models([model("a/x:free"),model("b/y"),model("c/z:free","1"),model("d/w:free","0","NaN")]),["a/x:free"])
    @patch("free_model_pool.request")
    def test_parallel_pool(self, req):
        def fake(path,payload=None):
            if path == "models":
                return {"data":[model("a/x:free"),model("b/y:free")]}
            self.assertTrue(payload["model"].endswith(":free"))
            self.assertEqual(payload["provider"]["max_price"]["prompt"],0)
            self.assertFalse(payload["provider"]["allow_fallbacks"])
            return {"model":payload["model"],"choices":[{"message":{"content":"ok"}}]}
        req.side_effect=fake
        result=execute_pool("Public test",2)
        self.assertEqual(result["successful_models"],2)
        self.assertEqual(len(result["eligible_models"]),2)
    @patch("free_model_pool.request")
    def test_reject_paid(self, req):
        req.return_value={"data":[model("a/x:free")]}
        with self.assertRaises(ValueError):
            execute_pool("Public test",1,["a/x"])
        self.assertEqual(req.call_count,1)
    def test_bound(self):
        with self.assertRaises(ValueError):
            execute_pool("Public test",6)
if __name__ == "__main__":
    unittest.main()
