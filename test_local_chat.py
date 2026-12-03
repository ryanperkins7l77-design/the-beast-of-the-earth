"""Local HTTP route regression tests; provider calls are mocked."""
import io
import json
import unittest
from unittest.mock import Mock, patch
from live_chat import Handler

class LocalChatTests(unittest.TestCase):
    def post(self, payload):
        data = json.dumps(payload).encode()
        h = Mock()
        h.path = "/ask"
        h.headers = {"Origin": "http://127.0.0.1:8765", "Content-Length": str(len(data))}
        h.rfile = io.BytesIO(data)
        h.wfile = io.BytesIO()
        with patch("live_chat.execute", return_value={"ok": True, "result": {"text": "READY"}}) as run:
            Handler.do_POST(h)
        return json.loads(h.wfile.getvalue()), run

    def test_fast_mode_reaches_runner(self):
        response, run = self.post({"prompt": "test", "mode": "free_fast"})
        self.assertTrue(response["ok"])
        run.assert_called_once_with({"kind": "free_fast", "prompt": "test"})

    def test_invalid_prompt_never_reaches_runner(self):
        for prompt in ("", "  ", 42, "x" * 20001):
            with self.subTest(prompt_type=type(prompt)):
                response, run = self.post({"prompt": prompt, "mode": "free_fast"})
                self.assertFalse(response["ok"])
                run.assert_not_called()

    def test_unknown_mode_never_reaches_runner(self):
        response, run = self.post({"prompt": "test", "mode": "unknown"})
        self.assertFalse(response["ok"])
        run.assert_not_called()

if __name__ == "__main__":
    unittest.main()
