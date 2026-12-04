"""Opt-in direct provider adapters. Never enable on a billable account.
All provider settings are server-side; request data cannot override endpoints.
"""
import json
import os
import urllib.request
import urllib.error
from connection_guard import guarded_open
import re

PROVIDERS = {
    "groq": ("https://api.groq.com/openai/v1/chat/completions", "GROQ"),
    "sambanova": ("https://api.sambanova.ai/v1/chat/completions", "SAMBANOVA"),
    "nvidia": ("https://integrate.api.nvidia.com/v1/chat/completions", "NVIDIA"),
    "cohere": ("https://api.cohere.com/v2/chat", "COHERE"),
    "cerebras": ("https://api.cerebras.ai/v1/chat/completions", "CEREBRAS"),
    "siliconflow": ("https://api.siliconflow.com/v1/chat/completions", "SILICONFLOW"),
    "hyperbolic": ("https://api.hyperbolic.xyz/v1/chat/completions", "HYPERBOLIC"),
    "cloudflare": (None, "CLOUDFLARE"),
    "pollinations": ("https://gen.pollinations.ai/v1/chat/completions", "POLLINATIONS"),
}

def settings(provider):
    if provider not in PROVIDERS:
        raise ValueError("Unknown provider")
    url, prefix = PROVIDERS[provider]
    key = os.getenv(prefix + "_API_KEY")
    model = os.getenv(prefix + "_FREE_MODEL", "")
    if not key or not model or os.getenv(prefix + "_FREE_ONLY_VERIFIED") != "1":
        raise ValueError("Provider inactive: credential, model and verified hard free limit required")
    if not re.fullmatch(r"[@a-zA-Z0-9._:/-]+", model) or ".." in model:
        raise ValueError("Invalid model")
    if provider == "cloudflare":
        account = os.getenv("CLOUDFLARE_ACCOUNT_ID", "")
        if not re.fullmatch(r"[a-fA-F0-9]{32}", account):
            raise ValueError("Invalid Cloudflare account")
        url = "https://api.cloudflare.com/client/v4/accounts/" + account + "/ai/run/" + model
    return url, key, model

def status():
    result = {}
    for provider in PROVIDERS:
        try:
            settings(provider)
            result[provider] = "configured_unverified_live"
        except ValueError:
            result[provider] = "disabled"
    return result

def infer(provider, prompt):
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 20000:
        raise ValueError("Invalid prompt")
    url, key, model = settings(provider)
    messages = [{"role":"user","content":prompt}]
    payload = {"model":model,"messages":messages,"max_tokens":512,"stream":False}
    if provider == "cloudflare":
        payload.pop("model")
    req = urllib.request.Request(url, data=json.dumps(payload).encode(),
        headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"})
    try:
        with guarded_open(req, timeout=20) as response:
            data = json.load(response)
        if provider == "cohere":
            answer = "".join(p.get("text","") for p in data["message"]["content"] if p.get("type")=="text")
        elif provider == "cloudflare":
            answer = data["result"]["response"]
        else:
            answer = data["choices"][0]["message"]["content"]
        if not isinstance(answer,str) or not answer.strip():
            raise ValueError("No text")
    except urllib.error.HTTPError as exc:
        raise ValueError(provider + " HTTP " + str(exc.code)) from None
    except (urllib.error.URLError, TimeoutError, KeyError, IndexError, TypeError, ValueError):
        raise ValueError(provider + " inference unavailable") from None
    return {"provider":provider,"model":model,"text":answer}
