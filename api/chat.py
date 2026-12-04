import json
import os
from http.server import BaseHTTPRequestHandler

from beast_runner import execute
from direct_providers import PROVIDERS, status
from accelerator_scheduler import Task, execute as schedule
from live_chat import PAGE


class handler(BaseHTTPRequestHandler):
    def reply(self, status, mime, body):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body.encode())

    def error(self, status, message):
        self.reply(status, "application/json", json.dumps({"ok": False, "error": message}))

    def do_GET(self):
        if os.getenv("VERCEL_ENV") == "production":
            self.send_response(307)
            self.send_header("Location", "https://the-beast-of-the-earth-g6koa2tjn-ryanperkins7l77-8810.vercel.app/")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            return
        if self.path == "/api/chat?provider_status=1":
            states = status()
            states["gemini"] = "configured_unverified_live" if os.getenv("GEMINI_API_KEY") and os.getenv("BEAST_GEMINI_ENABLED") == "1" and os.getenv("GEMINI_FREE_ONLY_VERIFIED") == "1" and os.getenv("GEMINI_MODEL") else "disabled"
            states["openrouter"] = "configured_unverified_live" if os.getenv("OPENROUTER_API_KEY") else "disabled"
            return self.reply(200, "application/json", json.dumps(states))
        if self.path == "/api/chat?free_catalog=1":
            from free_model_pool import free_models, request
            try:
                models = free_models(request("models/user").get("data", []))
                return self.reply(200, "application/json", json.dumps({"models": models}))
            except Exception:
                return self.error(503, "Free catalog unavailable")
        self.reply(200, "text/html; charset=utf-8", PAGE)

    def do_POST(self):
        if os.getenv("VERCEL_ENV") != "preview":
            return self.error(403, "Use the protected preview")
        if self.headers.get("Origin") != "https://" + self.headers.get("Host", ""):
            return self.error(403, "Open the chat page and try again")
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 100000:
                raise ValueError
            payload = json.loads(self.rfile.read(size))
            if not isinstance(payload, dict):
                raise ValueError
            prompt = payload["prompt"]
            mode = payload.get("mode", "gemini")
            if not isinstance(mode, str) or (mode not in ("gemini", "free_pool", "free_fast", "all_ai", *PROVIDERS) and not mode.startswith("model:")):
                raise ValueError
            if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 20000:
                raise ValueError
        except (ValueError, TypeError, KeyError):
            return self.error(400, "Enter a question of up to 20,000 characters")
        if mode == "gemini" and not os.getenv("GEMINI_API_KEY"):
            return self.error(503, "The Gemini key is missing from the Vercel preview")
        if mode == "all_ai":
            available = [p for p, state in status().items() if state == "configured_unverified_live"]
            if os.getenv("OPENROUTER_API_KEY"):
                available.insert(0, "free_pool")
            if os.getenv("GEMINI_API_KEY") and os.getenv("BEAST_GEMINI_ENABLED") == "1" and os.getenv("GEMINI_FREE_ONLY_VERIFIED") == "1" and os.getenv("GEMINI_MODEL"):
                available.insert(0, "gemini")
            def call(p):
                return execute({"kind": "direct_ai" if p in PROVIDERS else p, "provider": p, "prompt": prompt})
            if not available:
                return self.error(503, "No eligible providers configured")
            report = schedule([Task(p, lambda _, p=p: call(p)) for p in available], max_workers=5)
            answers = [p + ":\n" + v["result"]["text"] for p, v in report.values.items() if v.get("ok") and isinstance(v.get("result"), dict) and v["result"].get("text")]
            result = {"ok": bool(answers), "result": {"text": "\n\n".join(answers), "attempted": available, "successful": [p for p,v in report.values.items() if v.get("ok")], "failed": [p for p in available if not report.values.get(p, {}).get("ok")]}} if answers else {"ok": False, "error": "No eligible provider returned text"}
        elif mode.startswith("model:"):
            result = execute({"kind": "free_pool", "prompt": prompt, "count": 1, "models": [mode[6:]]})
        elif mode in PROVIDERS:
            result = execute({"kind": "direct_ai", "provider": mode, "prompt": prompt})
        else:
            result = execute({"kind": mode, "prompt": prompt})
        self.reply(200 if result["ok"] else 502, "application/json", json.dumps(result))
