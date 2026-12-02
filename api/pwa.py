from http.server import BaseHTTPRequestHandler
from urllib.parse import urlsplit, parse_qs
from pwa_assets import asset

class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        name = parse_qs(urlsplit(self.path).query).get("asset", [""])[0]
        result = asset(name)
        if result is None:
            self.send_error(404)
            return
        mime, body = result
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-cache" if name in ("sw","manifest") else "public, max-age=86400")
        if name == "sw":
            self.send_header("Service-Worker-Allowed", "/")
        self.end_headers()
        self.wfile.write(body)
