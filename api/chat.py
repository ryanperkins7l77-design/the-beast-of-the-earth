import json
import os
from http.server import BaseHTTPRequestHandler

from beast_runner import execute
from live_chat import PAGE

from urllib.parse import urlsplit, parse_qs
import struct
import zlib

MANIFEST = {
    "id": "/", "name": "The Beast of the Earth", "short_name": "Beast",
    "start_url": "/", "scope": "/", "display": "standalone",
    "background_color": "#101416", "theme_color": "#101416",
    "icons": [{"src": "/api/chat?asset=icon" + str(n), "sizes": f"{n}x{n}",
               "type": "image/png", "purpose": "any"} for n in (192, 512)]
}
# Network-only: never cache credentials, private pages, prompts or answers.
WORKER = """self.addEventListener('install',()=>self.skipWaiting());
self.addEventListener('activate',e=>e.waitUntil(self.clients.claim()));
self.addEventListener('fetch',()=>{});"""

def icon(size):
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
    # Bold geometric B in an inset, high-contrast square.
    rows = bytearray()
    for y in range(size):
        rows.append(0)
        for x in range(size):
            a, b = x / size, y / size
            mark = (0.29 <= a < 0.40 and 0.23 <= b < 0.77) or (
                0.40 <= a < 0.64 and (0.23 <= b < 0.33 or 0.45 <= b < 0.55 or 0.67 <= b < 0.77)) or (
                0.60 <= a < 0.71 and (0.30 <= b < 0.46 or 0.54 <= b < 0.70))
            rows.extend((158,216,191) if mark else (16,20,22))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")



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
            self.send_header("Location", "https://the-beast-of-the-earth-ju0v4rfbx-ryanperkins7l77-8810.vercel.app/")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            return
        asset = parse_qs(urlsplit(self.path).query).get("asset", [""])[0]
        if asset == "manifest":
            return self.reply(200, "application/manifest+json", json.dumps(MANIFEST))
        if asset == "sw":
            self.send_response(200)
            self.send_header("Content-Type", "application/javascript")
            self.send_header("Service-Worker-Allowed", "/")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(WORKER.encode())
            return
        if asset in ("icon192", "icon512"):
            data = icon(int(asset[4:]))
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)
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
            payload = json.loads(self.rfile.read(size))
            prompt = payload["prompt"]
            fast = payload.get("fast", True) is True
            if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 20000:
                raise ValueError
        except (ValueError, TypeError, KeyError):
            return self.error(400, "Enter a question of up to 20,000 characters")
        if not os.getenv("GEMINI_API_KEY"):
            return self.error(503, "The Gemini key is missing from the Vercel preview")
        result = execute({"kind": "gemini", "prompt": prompt, "fast": fast, "interactive": True})
        self.reply(200 if result["ok"] else 502, "application/json", json.dumps(result))
