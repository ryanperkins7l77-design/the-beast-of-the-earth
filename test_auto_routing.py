import unittest
from unittest.mock import patch
import beast_runner
from adaptive_data_flow import AdaptiveRouter

class AutoRoutingTests(unittest.TestCase):
    def setUp(self):
        p=patch.object(beast_runner,"auto_router",AdaptiveRouter())
        p.start()
        self.addCleanup(p.stop)

    @patch.dict("os.environ", {}, clear=True)
    @patch("direct_providers.status", return_value={})
    def test_no_provider(self, status):
        self.assertFalse(beast_runner.execute({"kind":"auto","prompt":"test"})["ok"])

    @patch.dict("os.environ", {}, clear=True)
    @patch("direct_providers.status", return_value={"groq":"configured_unverified_live","cohere":"configured_unverified_live","nvidia":"disabled"})
    def test_bounded_fallback(self, status):
        with patch("beast_runner.execute", side_effect=[{"ok":False},{"ok":True,"result":{"text":"ok"}}]) as call:
            self.assertEqual(beast_runner.auto_route("test")["text"],"ok")
            self.assertEqual(call.call_count,2)
            self.assertNotIn("nvidia",[c.args[0]["provider"] for c in call.call_args_list])

    @patch.dict("os.environ", {}, clear=True)
    @patch("direct_providers.status", return_value={"groq":"configured_unverified_live","cohere":"configured_unverified_live"})
    def test_stop_on_success(self, status):
        with patch("beast_runner.execute", return_value={"ok":True,"result":{"text":"ok"}}) as call:
            self.assertEqual(beast_runner.auto_route("test")["text"],"ok")
            self.assertEqual(call.call_count,1)

    def test_local_batch(self):
        tasks=[{"kind":"health"},{"kind":"sum","values":[2,3]}]
        with patch("beast_runner.ThreadPoolExecutor",side_effect=AssertionError("unneeded pool")):
            results=beast_runner.run(tasks)
        self.assertEqual(results[1]["result"],5)
        self.assertTrue(results[0]["ok"])
