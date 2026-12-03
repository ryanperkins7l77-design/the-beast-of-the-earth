"""Only distribute a separately verified public app entry, never the owner preview."""
import html
import os
import re
from urllib.parse import urlsplit

MARKER = '<meta name="beast-share-url" content="">'
STABLE_VERCEL_HOST = "the-beast-of-the-earth.vercel.app"

def public_share_url(env=None):
    env = os.environ if env is None else env
    if env.get("BEAST_PUBLIC_SHARE_VERIFIED") != "1":
        return ""
    raw = env.get("BEAST_PUBLIC_SHARE_URL", "").strip()
    try:
        p = urlsplit(raw)
        host = p.hostname or ""
        if (p.scheme != "https" or p.username or p.password or p.port is not None
            or p.query or p.fragment or p.path not in ("", "/")
            or not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}", host)
            or p.netloc.lower() != host):
            return ""
        if host == "vercel.com" or host.endswith(".vercel.com"):
            return ""
        if host.endswith(".vercel.app") and host != STABLE_VERCEL_HOST:
            return ""
        return "https://" + host + "/"
    except (ValueError, TypeError):
        return ""

def render_share_page(page, env=None):
    # Fail closed if the configured public app entry is not release-verified.
    url = html.escape(public_share_url(env), quote=True)
    return page.replace(MARKER, '<meta name="beast-share-url" content="' + url + '">', 1)
