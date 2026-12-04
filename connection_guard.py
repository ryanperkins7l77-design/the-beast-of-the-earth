"""Local preventive HTTP checks and cooldowns; no retries or extra inference.
Hosted requests also use a shared database-backed five-slot gate.
"""
import contextlib
import json
import os
import re
import uuid
import threading
import time
import urllib.request
import urllib.error
from urllib.parse import urlsplit

HOSTS = frozenset({
    "openrouter.ai", "generativelanguage.googleapis.com", "api.groq.com",
    "api.sambanova.ai", "integrate.api.nvidia.com", "api.cohere.com",
    "api.cerebras.ai", "api.siliconflow.com", "api.hyperbolic.xyz",
    "api.cloudflare.com", "gen.pollinations.ai",
})
_lock = threading.Lock()
# Shared across all provider paths within one Python process.
_provider_slots = threading.BoundedSemaphore(5)
_blocked = {}

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def preflight(req):
    parsed = urlsplit(req.full_url)
    if (parsed.scheme != "https" or parsed.hostname not in HOSTS
            or parsed.port not in (None, 443) or parsed.username or parsed.password):
        raise ValueError("Unapproved provider endpoint")
    for name, value in req.header_items():
        if "\r" in value or "\n" in value:
            raise ValueError("Invalid provider header")
    with _lock:
        if _blocked.get(parsed.hostname, 0) > time.monotonic():
            raise ValueError("Provider temporarily isolated after connection failure")
    return parsed.hostname

def cooldown(host, seconds):
    with _lock:
        _blocked[host] = max(_blocked.get(host, 0), time.monotonic() + seconds)

def remote_slot(action, token):
    url = os.getenv("BEAST_MESSAGES_SUPABASE_URL", "").rstrip("/")
    key = os.getenv("BEAST_MESSAGES_BRIDGE_KEY", "")
    if not re.fullmatch(r"https://[a-z0-9]+\.supabase\.co", url) or not key:
        raise ValueError("Distributed provider gate not configured")
    req = urllib.request.Request(url + "/functions/v1/beast-accelerator-gate",
        data=json.dumps({"p_action":action,"p_token":token}).encode(),
        headers={"x-beast-relay-key":key,"Content-Type":"application/json"},method="POST")
    try:
        with urllib.request.build_opener(NoRedirect()).open(req, timeout=8) as res:
            return json.load(res).get("ok") is True
    except Exception:
        raise ValueError("Distributed provider gate unavailable") from None

@contextlib.contextmanager
def guarded_open(req, timeout=20):
    if not _provider_slots.acquire(timeout=timeout):
        raise TimeoutError("Provider concurrency limit reached")
    token = None
    completed = False
    host = None
    try:
        host = preflight(req)
        if os.getenv("VERCEL_ENV") in ("preview", "production"):
            candidate = str(uuid.uuid4())
            if not remote_slot("claim", candidate):
                raise ValueError("All five distributed provider slots are occupied")
            token = candidate
        with urllib.request.build_opener(NoRedirect()).open(req, timeout=timeout) as response:
            yield response
        completed = True
    except urllib.error.HTTPError as exc:
        completed = True
        if exc.code in (401, 402, 403):
            cooldown(host, 900)
        elif exc.code == 429:
            try:
                delay = max(60, int(exc.headers.get("Retry-After", "60")))
            except (ValueError, TypeError, AttributeError):
                delay = 60
            cooldown(host, delay)
        elif 500 <= exc.code <= 599:
            cooldown(host, 30)
        raise
    except (urllib.error.URLError, TimeoutError):
        if host:
            cooldown(host, 30)
        raise
    finally:
        try:
            # Uncertain requests retain their slot; never automatically replay them.
            if token and completed:
                if not remote_slot("release", token):
                    raise ValueError("Distributed provider slot release failed")
        finally:
            _provider_slots.release()
