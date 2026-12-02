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

    def test_gemma_uses_only_approved_free_models_and_existing_google_key(self):
        import io
        import json
        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key", "BEAST_GEMINI_ENABLED": "1"}, clear=True):
            self.assertEqual(capabilities()["gemma_models"], ["gemma-4-26b-a4b-it", "gemma-4-31b-it"])
            with self.assertRaises(ValueError):
                parse_task({"mode": "gemma:gemini-4-argon", "prompt": "hello"})
            with patch("beast_runner.guarded_open", return_value=io.BytesIO(
                b'{"candidates":[{"content":{"parts":[{"thought":true,"text":"private"}, {"text":"BEAST"}]}}]}'
            )) as client:
                code, result = run_chat(parse_task({"mode":"gemma:gemma-4-26b-a4b-it","prompt":"hello"}))
            self.assertEqual(code, 200)
            self.assertEqual(result["result"], {"model": "gemma-4-26b-a4b-it", "text": "BEAST"})
            req = client.call_args.args[0]
            self.assertEqual(req.full_url,
                             "https://generativelanguage.googleapis.com/v1beta/models/gemma-4-26b-a4b-it:generateContent")
            self.assertNotIn("test-key", req.full_url)
            self.assertEqual(set(json.loads(req.data)), {"contents", "generationConfig"})

    def test_gemma_missing_credentials_never_calls_google(self):
        with patch.dict(os.environ, {}, clear=True), patch("beast_runner.guarded_open") as client:
            self.assertEqual(capabilities()["gemma_models"], [])
            self.assertEqual(run_chat(parse_task({"mode":"gemma:gemma-4-31b-it","prompt":"hello"}))[0],503)
            client.assert_not_called()

    def test_cross_provider_fallback_only_calls_verified_free_gemma_once(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": "test", "BEAST_GEMINI_ENABLED": "1",
                                     "OPENROUTER_API_KEY": "test"}, clear=True):
            with patch("free_model_pool.infer", return_value={"ok": False, "error": "OpenRouter free request limit reached"}) as router:
                with patch("beast_runner.gemini", return_value={"model":"gemma-4-26b-a4b-it","text":"BEAST"}) as google:
                    code, result = run_chat(parse_task({"mode":"auto_free","prompt":"hello"}))
            self.assertEqual(code, 200)
            self.assertEqual(result["result"]["provider"], "Google Gemma")
            self.assertTrue(result["result"]["fallback"])
            router.assert_called_once_with("openrouter/free", "hello", timeout=8)
            google.assert_called_once_with({"kind":"gemma","model":"gemma-4-26b-a4b-it","prompt":"hello"}, timeout=18)

    def test_successful_openrouter_response_does_not_share_prompt_with_google(self):
        with patch.dict(os.environ, {"OPENROUTER_API_KEY": "test"}, clear=True):
            with patch("free_model_pool.infer", return_value={"ok": True,"model":"org/zero:free","text":"Hi"}):
                with patch("beast_runner.gemini") as google:
                    code, result = run_chat(parse_task({"mode":"auto_free","prompt":"hello"}))
            self.assertEqual(code, 200)
            self.assertEqual(result["result"]["provider"], "OpenRouter")
            google.assert_not_called()

    def test_cross_provider_route_does_not_call_google_when_not_enabled(self):
        with patch.dict(os.environ, {"OPENROUTER_API_KEY": "test","GEMINI_API_KEY":"test"}, clear=True):
            with patch("free_model_pool.infer", return_value={"ok": False,"error":"OpenRouter limit"}):
                with patch("beast_runner.gemini") as google:
                    code, result = run_chat(parse_task({"mode":"auto_free","prompt":"hello"}))
            self.assertEqual(code, 502)
            self.assertEqual(result["error"], "OpenRouter limit")
            google.assert_not_called()
