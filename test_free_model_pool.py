import unittest
from unittest.mock import patch
from free_model_pool import free_models, execute_pool, execute_chat

def model(name, prompt="0", completion="0"):
    return {"id": name, "pricing":{"prompt":prompt,"completion":completion},
            "architecture":{"input_modalities":["text"],"output_modalities":["text"]}}

class PoolTests(unittest.TestCase):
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
    @patch("free_model_pool.request")
    def test_chat_router(self, req):
        req.return_value = {"model":"a/x", "choices":[{"message":{"content":"Four."}}], "usage":{"cost":0}}
        self.assertEqual(execute_chat("2+2")["text"], "Four.")
        self.assertEqual(req.call_count, 1)
        payload = req.call_args.args[1]
        self.assertEqual(payload["model"], "openrouter/free")
        self.assertEqual(payload["provider"]["max_price"]["completion"], 0)
    @patch("free_model_pool.request")
    def test_chat_empty(self, req):
        req.return_value = {"model":"a/x", "choices":[{"message":{"content":""}}]}
        with self.assertRaises(ValueError):
            execute_chat("Question")
    @patch("free_model_pool.request")
    def test_structured_text_retained_and_nonzero_cost_rejected(self, req):
        req.return_value = {"model":"a/x:free", "choices":[{"message":{"content":[
            {"type":"text","text":"Four."},{"type":"reasoning","text":"private"}]}}], "usage":{"cost":"0"}}
        self.assertEqual(execute_chat("2+2")["text"], "Four.")
        req.return_value["usage"] = {"cost":"0.01"}
        with self.assertRaisesRegex(ValueError, "Unexpected cost"):
            execute_chat("2+2")
    def test_bound(self):
        with self.assertRaises(ValueError):
            execute_pool("Public test",6)
if __name__ == "__main__":
    unittest.main()
