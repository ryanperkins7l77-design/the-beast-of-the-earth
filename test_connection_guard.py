import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request

from connection_guard import guarded_open, preflight


class ModelCooldownTests(unittest.TestCase):
    def run_error(self, code):
        r = Request("https://generativelanguage.googleapis.com/v1beta/models/gemma:generateContent")
        exc = HTTPError(r.full_url, code, "test", {}, None)
        with patch("connection_guard.urllib.request.build_opener") as op:
            op.return_value.open.side_effect = exc
            with self.assertRaises(HTTPError), guarded_open(r, route="gemma"):
                pass
        return r

    def test_model_server_error_does_not_disable_other_models(self):
        with patch("connection_guard._blocked", {}):
            r = self.run_error(503)
            with self.assertRaisesRegex(ValueError, "AI model temporarily isolated"):
                preflight(r, "gemma")
            self.assertEqual(preflight(r, "gemini"), "generativelanguage.googleapis.com")

    def test_auth_and_quota_remain_provider_wide(self):
        for code in (401, 403, 429):
            with self.subTest(code=code), patch("connection_guard._blocked", {}):
                r = self.run_error(code)
                with self.assertRaisesRegex(ValueError, "Provider temporarily isolated"):
                    preflight(r, "gemini")
