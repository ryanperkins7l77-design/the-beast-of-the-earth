import json
import os
from http.server import BaseHTTPRequestHandler

from beast_runner import execute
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
        self.reply(200, "text/html; charset=utf-8", PAGE)

    def do_POST(self):
        if os.getenv("VERCEL_ENV") != "preview" and not (os.getenv("VERCEL_ENV") == "production" and os.getenv("BEAST_PROTECTED_PRODUCTION_ENABLED") == "1"):
            return self.error(403, "Protected AI access is not enabled")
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
            if mode not in ("gemini", "free_pool", "free_fast", "auto"):
                raise ValueError
            if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 20000:
                raise ValueError
        except (ValueError, TypeError, KeyError):
            return self.error(400, "Enter a question of up to 20,000 characters")
        if mode == "gemini" and not os.getenv("GEMINI_API_KEY"):
            return self.error(503, "The Gemini key is missing from this deployment")
        result = execute({"kind": mode, "prompt": prompt})
        self.reply(200 if result["ok"] else 502, "application/json", json.dumps(result))
