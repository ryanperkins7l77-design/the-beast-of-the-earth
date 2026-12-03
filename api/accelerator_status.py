"""Protected preview read-only release diagnostic; never makes inference calls."""
import json
import os
from http.server import BaseHTTPRequestHandler
from free_model_pool import free_models, request

class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if os.getenv("VERCEL_ENV") != "preview":
            self.send_response(404)
            self.end_headers()
            return
        info = {"openrouter_configured": bool(os.getenv("OPENROUTER_API_KEY")),
                "gemini_configured": bool(os.getenv("GEMINI_API_KEY")),
                "openrouter_key_verified": False,
                "eligible_free_models": 0,
                "live_inference_verified": False,
                "cross_instance_limit_verified": False}
        try:
            data = request("key").get("data")
            info["openrouter_key_verified"] = isinstance(data, dict) and bool(data)
            info["eligible_free_models"] = len(free_models(request("models").get("data", [])))
        except Exception:
            info["provider_check_failed"] = True
        self.send_response(200 if info["openrouter_key_verified"] and info["eligible_free_models"] else 503)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(json.dumps(info).encode())
