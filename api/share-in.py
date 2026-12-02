"""Fallback when local share receiver is inactive; do not read or store the payload."""
from http.server import BaseHTTPRequestHandler

class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        self.send_response(303)
        self.send_header("Location", "/?shared=not-ready")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", "0")
        self.end_headers()
    do_GET = do_POST
