import os
import unittest
from unittest.mock import patch
from chat_routes import capabilities, parse_task, run_chat


class ChatRoutesTest(unittest.TestCase):
    def test_single_free_model_reaches_existing_guarded_pool(self):
        self.assertEqual(parse_task({"mode": "openrouter:org/model:free", "prompt": "hello"}),
                         {"kind": "free_pool", "count": 1, "models": ["org/model:free"], "prompt": "hello"})

    def test_paid_and_arbitrary_modes_rejected(self):
        for mode in ("openrouter:org/paid", "direct:unknown", "https://example.com", 42, {}):
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                parse_task({"mode": mode, "prompt": "hello"})

    def test_direct_requires_server_configuration(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(ValueError):
                parse_task({"mode": "direct:groq", "prompt": "hello"})
        with patch.dict(os.environ, {"GROQ_API_KEY": "not-real", "GROQ_FREE_MODEL": "test-model",
                                    "GROQ_FREE_ONLY_VERIFIED": "1"}, clear=True):
            self.assertEqual(parse_task({"mode":"direct:groq","prompt":"hello"})["provider"],"groq")

    def test_missing_key_prevents_inference(self):
        with patch.dict(os.environ, {}, clear=True), patch("chat_routes.execute") as mocked:
            self.assertEqual(run_chat({"kind":"free_pool","prompt":"hello"})[0],503)
            mocked.assert_not_called()

    def test_capabilities_return_only_free_catalog_models_and_no_credentials(self):
        with patch.dict(os.environ, {"OPENROUTER_API_KEY":"not-real"}, clear=True):
            with patch("chat_routes.request", return_value={"data":[
                {"id":"org/zero:free","pricing":{"prompt":"0","completion":"0"},
                 "architecture":{"input_modalities":["text"],"output_modalities":["text"]}},
                {"id":"org/nonzero:free","pricing":{"prompt":"1","completion":"0"},
                 "architecture":{"input_modalities":["text"],"output_modalities":["text"]}},
            ]}):
                result=capabilities()
        self.assertEqual(result["openrouter_models"],["org/zero:free"])
        self.assertNotIn("not-real",str(result))

    def test_auto_uses_one_free_router_request_with_zero_price_caps(self):
        from beast_runner import execute
        with patch("free_model_pool.request", return_value={
            "model": "org/actual:free", "choices":[{"message":{"content":"BEAST"}}],
        }) as mocked:
            result = execute(parse_task({"mode":"free_auto","prompt":"test"}))
        self.assertTrue(result["ok"])
        self.assertEqual(result["result"]["model"],"org/actual:free")
        mocked.assert_called_once()
        path, payload = mocked.call_args.args
        self.assertEqual(path,"chat/completions")
        self.assertEqual(payload["model"],"openrouter/free")
        self.assertEqual(payload["provider"]["max_price"],{"prompt": 0, "completion": 0, "request": 0})
        self.assertEqual(payload["provider"]["data_collection"],"deny")
        self.assertFalse(payload["provider"]["allow_fallbacks"])

    def test_all_failed_pool_keeps_sanitized_model_reason(self):
        from beast_runner import execute
        with patch("free_model_pool.execute_pool", return_value={
            "successful_models": 0,
            "results": [{"model":"org/zero:free","ok":False,"error":"OpenRouter free request limit reached"}],
        }):
            result = execute({"kind":"free_pool","prompt":"test"})
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"],"org/zero:free: OpenRouter free request limit reached")
