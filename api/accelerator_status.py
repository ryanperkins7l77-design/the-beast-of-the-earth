"""Protected preview release diagnostic; explicit bounded verification mode."""
import json
import os
from http.server import BaseHTTPRequestHandler
from free_model_pool import free_models, request, execute_fast
from connection_guard import remote_slot
import uuid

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
        if self.path.partition("?")[2] == "verify=1":
            held = []
            try:
                tokens = [str(uuid.uuid4()) for _ in range(6)]
                for token in tokens[:5]:
                    if not remote_slot("claim", token):
                        raise ValueError("Gate busy")
                    held.append(token)
                info["cross_instance_limit_verified"] = not remote_slot("claim", tokens[5])
                if not info["cross_instance_limit_verified"]:
                    held.append(tokens[5])
            except Exception:
                info["cross_instance_limit_verified"] = False
            finally:
                for token in held:
                    try:
                        if not remote_slot("release", token):
                            info["cross_instance_limit_verified"] = False
                    except Exception:
                        info["cross_instance_limit_verified"] = False
            if info["cross_instance_limit_verified"] and info["eligible_free_models"]:
                try:
                    result = execute_fast("Reply with exactly the word READY.")
                    info["live_inference_verified"] = result.get("ok") and result.get("text","").strip().strip("`.*!").strip().upper()=="READY"
                    info["model"] = result.get("model")
                except ValueError as exc:
                    info["inference_error"] = str(exc) if str(exc).startswith("OpenRouter HTTP ") else "Free route unavailable"
                except Exception:
                    info["inference_error"] = "Verification failed"
        self.send_response(200 if info["openrouter_key_verified"] and info["eligible_free_models"] else 503)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(json.dumps(info).encode())
