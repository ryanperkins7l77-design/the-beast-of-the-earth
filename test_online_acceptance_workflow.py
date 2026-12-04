"""Acceptance workflow regression checks; no provider requests or live speed claims."""
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import textwrap
import types
import unittest
from unittest.mock import Mock, patch

WORKFLOW = Path(__file__).resolve().parent / ".github/workflows/beast-free-live-gate.yml"

def script():
    text = WORKFLOW.read_text(encoding="utf-8")
    body = text.split("python3 - <<'PY'\n", 1)[1].split("\n          PY", 1)[0]
    return compile(textwrap.dedent(body), str(WORKFLOW), "exec")

class OnlineAcceptanceTests(unittest.TestCase):
    def setUp(self):
        self.gemini = Mock(return_value={"model": "test-model", "text": "42"})
        self.request = Mock(return_value={"data": []})
        self.infer = Mock()
        self.direct = Mock()
        self.env = {"GEMINI_API_KEY": "synthetic-not-a-real-key",
                    "GEMINI_MODEL": "test-model", "BEAST_GEMINI_ENABLED": "1",
                    "GEMINI_FREE_ONLY_VERIFIED": "1",
                    "BEAST_ACCEPTANCE_MODE": "gemini_smoke"}
        self.modules = {
            "beast_runner": types.SimpleNamespace(gemini=self.gemini),
            "free_model_pool": types.SimpleNamespace(free_models=lambda _: [],
                request=self.request, infer=self.infer, SAVED_FREE_MODELS=(), RECENTLY_THROTTLED_MODELS=frozenset()),
            "direct_providers": types.SimpleNamespace(PROVIDERS={}, status=lambda: {},
                settings=Mock(), infer=self.direct),
            "accelerator_scheduler": types.SimpleNamespace(Task=Mock(), execute=Mock()),
        }

    def execute(self):
        output = io.StringIO()
        with patch.dict(os.environ, self.env, clear=True), patch.dict(sys.modules, self.modules), contextlib.redirect_stdout(output):
            with self.assertRaises(SystemExit) as stop:
                exec(script(), {})
        self.assertNotIn("synthetic-not-a-real-key", output.getvalue())
        return stop.exception.code, output.getvalue()

    def no_other_inference(self):
        self.request.assert_not_called()
        self.infer.assert_not_called()
        self.direct.assert_not_called()

    def test_smoke_one_online_call_not_benchmark(self):
        code, output = self.execute()
        self.assertEqual(code, 0)
        self.assertIn("not a 5x benchmark", output)
        self.gemini.assert_called_once()
        self.no_other_inference()

    def test_missing_free_flag_fails_closed(self):
        self.env.pop("GEMINI_FREE_ONLY_VERIFIED")
        code, _ = self.execute()
        self.assertIn("explicit free Gemini configuration", code)
        self.gemini.assert_not_called()
        self.no_other_inference()

    def test_invalid_mode_does_not_call_provider(self):
        self.env["BEAST_ACCEPTANCE_MODE"] = "invalid"
        code, _ = self.execute()
        self.assertIn("Unknown acceptance mode", code)
        self.gemini.assert_not_called()
        self.no_other_inference()

    def test_timeout_stops_without_retry(self):
        self.gemini.side_effect = TimeoutError("secret detail")
        code, _ = self.execute()
        self.assertEqual(code, "Gemini smoke failed: Timeout")
        self.gemini.assert_called_once()
        self.no_other_inference()

    def test_malformed_response_stops_without_retry(self):
        self.gemini.side_effect = json.JSONDecodeError("bad", "secret detail", 0)
        code, _ = self.execute()
        self.assertEqual(code, "Gemini smoke failed: Malformed provider response")
        self.gemini.assert_called_once()
        self.no_other_inference()

    def test_benchmark_requires_five_routes(self):
        self.env["BEAST_ACCEPTANCE_MODE"] = "benchmark"
        code, _ = self.execute()
        self.assertIn("fewer than five distinct eligible free routes", code)
        self.gemini.assert_not_called()
        self.no_other_inference()

    def test_independent_routes_precede_shared_openrouter(self):
        self.env.update({"BEAST_ACCEPTANCE_MODE": "concurrency_smoke",
                         "OPENROUTER_API_KEY": "synthetic-not-a-real-key"})
        self.modules["free_model_pool"].free_models = lambda _: ["example/model:free"]
        self.modules["free_model_pool"].SAVED_FREE_MODELS = ("example/model:free",)
        self.modules["direct_providers"].status = lambda: {"groq": "configured_unverified_live"}
        self.modules["direct_providers"].settings = Mock(return_value=("https://example.invalid", "dummy", "direct-model"))
        code, output = self.execute()
        self.assertIn("fewer than five distinct eligible free routes", code)
        self.assertLess(output.index("Candidate gemini:"), output.index("Candidate openrouter:"))
        self.assertLess(output.index("Candidate groq:"), output.index("Candidate openrouter:"))
        self.gemini.assert_not_called()
        self.direct.assert_not_called()
        self.infer.assert_not_called()

    def test_concurrency_check_requires_five_routes(self):
        self.env["BEAST_ACCEPTANCE_MODE"] = "concurrency_smoke"
        code, _ = self.execute()
        self.assertIn("fewer than five distinct eligible free routes", code)
        self.gemini.assert_not_called()
        self.no_other_inference()

    def test_preflight_never_generates(self):
        self.env["BEAST_ACCEPTANCE_MODE"] = "preflight"
        code, output = self.execute()
        self.assertEqual(code, 0)
        self.assertIn("BLOCKED; insufficient configured routes", output)
        self.assertIn("no inference attempted", output)
        self.gemini.assert_not_called()
        self.no_other_inference()

    def test_preflight_five_eligible_routes_still_does_not_generate(self):
        self.env.update({"BEAST_ACCEPTANCE_MODE": "preflight",
                         "OPENROUTER_API_KEY": "synthetic-not-a-real-key"})
        models = [f"example/model{i}:free" for i in range(4)]
        self.modules["free_model_pool"].free_models = lambda _: models
        self.modules["free_model_pool"].SAVED_FREE_MODELS = tuple(models)
        code, output = self.execute()
        self.assertEqual(code, 0)
        self.assertIn("ELIGIBLE; live capacity unverified", output)
        self.request.assert_called_once_with("models/user")
        self.gemini.assert_not_called()
        self.direct.assert_not_called()
        self.infer.assert_not_called()

if __name__ == "__main__":
    unittest.main()
