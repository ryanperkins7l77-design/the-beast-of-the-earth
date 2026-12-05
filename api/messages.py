import hashlib
import json
import os
import re
import uuid
from http.server import BaseHTTPRequestHandler
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError

from private_messages import PAGE

ACTIONS = {"create", "accept", "decline", "read", "send", "revoke"}

def protected_environment():
    return os.getenv("VERCEL_ENV") == "preview" or (os.getenv("VERCEL_ENV") == "production" and os.getenv("BEAST_PROTECTED_PRODUCTION_ENABLED") == "1")

def credentials():
    url = os.getenv("BEAST_MESSAGES_SUPABASE_URL", "").rstrip("/")
    key = os.getenv("BEAST_MESSAGES_BRIDGE_KEY", "")
    return (url, key) if re.fullmatch(r"https://[a-z0-9]+\.supabase\.co", url) and key else None

def hash_token(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
        raise ValueError("Invalid credential")
    return hashlib.sha256(bytes.fromhex(value)).hexdigest()

def build_request(data):
    action = data["action"]
    if action not in ACTIONS:
        raise ValueError("Invalid operation")
    payload = {}
    if action == "create":
        payload["guest_hash"] = hash_token(data["guest_token"])
    if action in ("accept", "decline"):
        payload["new_hash"] = hash_token(data["new_token"])
    if action == "send":
        for name in ("kind", "nonce", "ciphertext", "message_id"):
            payload[name] = data[name]
        if payload["kind"] not in ("text", "voice") or not isinstance(payload["ciphertext"], str) or len(payload["ciphertext"]) > 350000:
            raise ValueError("Invalid message")
        payload["message_id"] = str(uuid.UUID(payload["message_id"]))
    return {"p_action":action,"p_id":str(uuid.UUID(data["id"])),"p_hash":hash_token(data["token"]),"p_payload":payload}

class handler(BaseHTTPRequestHandler):
    def reply(self, status, mime, body):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; media-src blob:; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(body.encode("utf-8"))

    def result(self, status, data):
        self.reply(status, "application/json", json.dumps(data))

    def do_GET(self):
        if not protected_environment():
            return self.result(403, {"error":"Protected messaging access is not enabled"})
        if self.path.split("?", 1)[-1] == "health=1":
            conf = credentials()
            if not conf:
                return self.result(503, {"ok":False,"relay":"configuration missing"})
            url, key = conf
            probe = {"p_action":"read","p_id":str(uuid.uuid4()),"p_hash":hashlib.sha256(os.urandom(32)).hexdigest(),"p_payload":{}}
            request = Request(url + "/functions/v1/beast-messaging-bridge", data=json.dumps(probe).encode(), headers={"x-beast-relay-key":key,"Content-Type":"application/json"}, method="POST")
            try:
                with urlopen(request, timeout=12):
                    return self.result(502, {"ok":False,"relay":"unexpected authorization result"})
            except HTTPError as error:
                try:
                    body = json.loads(error.read(4096))
                except (ValueError, OSError):
                    body = {}
                if error.code == 403 and body.get("error") == "Relay rejected operation":
                    return self.result(200, {"ok":True,"relay":"bridge reached; unknown conversation denied"})
                return self.result(503, {"ok":False,"relay":"bridge probe failed"})
            except (URLError, TimeoutError, ValueError):
                return self.result(503, {"ok":False,"relay":"unreachable"})
        self.reply(200, "text/html; charset=utf-8", PAGE)

    def do_POST(self):
        if not protected_environment() or self.headers.get("Origin") != "https://" + self.headers.get("Host", ""):
            return self.result(403, {"error":"Access denied"})
        conf = credentials()
        if not conf:
            return self.result(503, {"error":"Private messaging relay not configured. No message was sent."})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 390000:
                raise ValueError()
            data = build_request(json.loads(self.rfile.read(size)))
        except (ValueError, KeyError, TypeError, AttributeError):
            return self.result(400, {"error":"Invalid request"})
        url, key = conf
        request = Request(url + "/functions/v1/beast-messaging-bridge", data=json.dumps(data).encode(), headers={"x-beast-relay-key":key,"Content-Type":"application/json"}, method="POST")
        try:
            with urlopen(request, timeout=12) as response:
                result = json.loads(response.read(12000000))
            return self.result(200, result)
        except HTTPError as error:
            return self.result(403 if error.code in (400,401,403) else 502, {"error":"Relay rejected the operation. Check invitation or storage limits."})
        except (URLError, TimeoutError, ValueError):
            return self.result(502, {"error":"Relay unavailable. Try refreshing before resending."})
