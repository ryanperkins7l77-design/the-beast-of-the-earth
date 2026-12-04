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
        if os.getenv("VERCEL_ENV") == "production":
            self.send_response(307)
            self.send_header("Location", "https://the-beast-of-the-earth-e4xwhn9a5-ryanperkins7l77-8810.vercel.app/")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            return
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
            prompt = json.loads(self.rfile.read(size))["prompt"]
            if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 20000:
                raise ValueError
        except (ValueError, TypeError, KeyError):
            return self.error(400, "Enter a question of up to 20,000 characters")
        if not os.getenv("GEMINI_API_KEY"):
            return self.error(503, "The Gemini key is missing from the Vercel preview")
        result = execute({"kind": "gemini", "prompt": prompt})
        self.reply(200 if result["ok"] else 502, "application/json", json.dumps(result))
