"""Local preventive HTTP checks and cooldowns; no retries or extra inference.
Cross-instance quota enforcement must be provided separately before release.
"""
import contextlib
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
_blocked = {}

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def preflight(req, route=None):
    parsed = urlsplit(req.full_url)
    if (parsed.scheme != "https" or parsed.hostname not in HOSTS
            or parsed.port not in (None, 443) or parsed.username or parsed.password):
        raise ValueError("Unapproved provider endpoint")
    for name, value in req.header_items():
        if "\r" in value or "\n" in value:
            raise ValueError("Invalid provider header")
    with _lock:
        now = time.monotonic()
        if _blocked.get(parsed.hostname, 0) > now:
            raise ValueError("Provider temporarily isolated after connection failure")
        if route is not None and _blocked.get((parsed.hostname, route), 0) > now:
            raise ValueError("AI model temporarily isolated after a service error")
    return parsed.hostname

def cooldown(host, seconds):
    with _lock:
        _blocked[host] = max(_blocked.get(host, 0), time.monotonic() + seconds)

@contextlib.contextmanager
def guarded_open(req, timeout=20, *, route=None):
    host = preflight(req, route)
    try:
        with urllib.request.build_opener(NoRedirect()).open(req, timeout=timeout) as response:
            yield response
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 402, 403):
            cooldown(host, 900)
        elif exc.code == 429:
            try:
                delay = max(60, int(exc.headers.get("Retry-After", "60")))
            except (ValueError, TypeError, AttributeError):
                delay = 60
            cooldown(host, delay)
        elif 500 <= exc.code <= 599:
            # A model-specific server error must not trip the other models on
            # the same provider. Shared auth, quota and transport still do.
            cooldown((host, route) if route is not None else host, 30)
        raise
    except (urllib.error.URLError, TimeoutError):
        cooldown(host, 30)
        raise
