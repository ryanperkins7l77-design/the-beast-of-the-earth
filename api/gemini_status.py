"""Protected Gemini model availability check; no token generation or billing change."""
import json
import os
import re
import urllib.request
import urllib.error
from http.server import BaseHTTPRequestHandler
from connection_guard import guarded_open

class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if os.getenv("VERCEL_ENV") != "preview":
            self.send_response(404)
            self.end_headers()
            return
        key = os.getenv("GEMINI_API_KEY")
        model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
        info = {"credential_present": bool(key), "configured_model": model,
                "adapter_enabled": os.getenv("BEAST_GEMINI_ENABLED") == "1",
                "key_authenticated": False, "model_available": False,
                "project_free_tier_verified": False, "inference_attempted": False}
        if key and re.fullmatch(r"[a-zA-Z0-9._-]+", model):
            req = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models/"+model,
                                         headers={"x-goog-api-key":key})
            try:
                with guarded_open(req, timeout=12) as response:
                    data = json.load(response)
                info["key_authenticated"] = True
                info["model_available"] = "generateContent" in data.get("supportedGenerationMethods", [])
            except urllib.error.HTTPError as exc:
                info["provider_http_status"] = exc.code
            except Exception:
                info["provider_check_failed"] = True
        self.send_response(200)
        self.send_header("Content-Type","application/json")
        self.send_header("Cache-Control","no-store")
        self.end_headers()
        self.wfile.write(json.dumps(info).encode())
