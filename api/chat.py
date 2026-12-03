import json
import os
from http.server import BaseHTTPRequestHandler

from chat_routes import capabilities, parse_task, run_chat
from urllib.parse import parse_qs, urlsplit
from live_chat import PAGE
from beast_share import render_share_page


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
        if os.getenv("VERCEL_ENV") == "preview" and parse_qs(urlsplit(self.path).query).get("capabilities") == ["1"]:
            return self.reply(200, "application/json", json.dumps(capabilities()))
        self.reply(200, "text/html; charset=utf-8", render_share_page(PAGE))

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
            task = parse_task(payload)
        except (ValueError, TypeError, KeyError) as exc:
            return self.error(400, str(exc) if type(exc) is ValueError and str(exc) in (
                "Enter a question of up to 20,000 characters",
                "Only verified free OpenRouter models are supported",
                "Only free Gemma 4 models are supported",
                "Direct provider is not configured for verified free access",
                "Choose a supported AI route",
            ) else "Invalid chat request")
        status, result = run_chat(task)
        self.reply(status, "application/json", json.dumps(result))
