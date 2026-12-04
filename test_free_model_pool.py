import unittest
from unittest.mock import patch
from free_model_pool import free_models, execute_pool, SAVED_FREE_MODELS, select_saved_models, infer, UNAVAILABLE_MODELS, RECENTLY_THROTTLED_MODELS

def model(name, prompt="0", completion="0"):
    return {"id": name, "pricing":{"prompt":prompt,"completion":completion},
            "architecture":{"input_modalities":["text"],"output_modalities":["text"]}}

class PoolTests(unittest.TestCase):
    def setUp(self):
        from adaptive_data_flow import CatalogCache, AdaptiveRouter
        for name, value in [('catalog_cache', CatalogCache()), ('router', AdaptiveRouter())]:
            p = patch('free_model_pool.' + name, value)
            p.start()
            self.addCleanup(p.stop)

    def test_only_free_text(self):
        self.assertEqual(free_models([model("a/x:free"),model("b/y"),model("c/z:free","1"),model("d/w:free","0","NaN")]),["a/x:free"])
    @patch("free_model_pool.request")
    def test_parallel_pool(self, req):
        def fake(path,payload=None):
            if path == "models/user":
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
    def test_saved_five_preferred_only_if_eligible(self):
        self.assertEqual(select_saved_models(list(reversed(SAVED_FREE_MODELS)), 5), list(SAVED_FREE_MODELS))
        self.assertEqual(select_saved_models([SAVED_FREE_MODELS[0], "other/text:free"], 5), [SAVED_FREE_MODELS[0], "other/text:free"])
    @patch("free_model_pool.request")
    def test_rate_limit_is_not_retried(self, req):
        req.side_effect = ValueError("OpenRouter HTTP 429 (openrouter_free_tier_per_day)")
        result = infer(SAVED_FREE_MODELS[0], "Public test")
        self.assertFalse(result["ok"])
        self.assertIn("openrouter_free_tier_per_day", result["error"])
        self.assertEqual(req.call_count, 1)
    @patch("free_model_pool.request")
    def test_unavailable_route_never_requested(self, req):
        unavailable = next(iter(UNAVAILABLE_MODELS))
        self.assertEqual(free_models([model(unavailable), model("a/x:free")]), ["a/x:free"])
        self.assertEqual(select_saved_models([unavailable, "a/x:free"], 5), ["a/x:free"])
        self.assertFalse(infer(unavailable, "Public test")["ok"])
        req.assert_not_called()

    def test_recent_throttle_is_deprioritized_not_retired(self):
        throttled = sorted(RECENTLY_THROTTLED_MODELS)[0]
        eligible = [throttled, SAVED_FREE_MODELS[0], "a/x:free"]
        self.assertEqual(select_saved_models(eligible, 2), [SAVED_FREE_MODELS[0], "a/x:free"])
        self.assertEqual(select_saved_models(eligible, 3), [SAVED_FREE_MODELS[0], "a/x:free", throttled])

    def test_bound(self):
        with self.assertRaises(ValueError):
            execute_pool("Public test",6)
if __name__ == "__main__":
    unittest.main()
