"""Free-only OpenRouter catalog and bounded parallel inference."""
import json
import os
import random
import re
import urllib.request
import urllib.error
from connection_guard import guarded_open
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal, InvalidOperation

BASE = "https://openrouter.ai/api/v1/"
MAX_WORKERS = 5

def request(path, payload=None, *, timeout=20):
    key = os.getenv("OPENROUTER_API_KEY")
    if not key:
        raise ValueError("OpenRouter credential missing")
    headers = {"Authorization": "Bearer " + key, "Content-Type": "application/json"}
    req = urllib.request.Request(BASE + path, headers=headers,
        data=None if payload is None else json.dumps(payload).encode())
    try:
        with guarded_open(req, timeout=timeout) as res:
            return json.load(res)
    except urllib.error.HTTPError as exc:
        raise ValueError("OpenRouter HTTP " + str(exc.code)) from None
    except (urllib.error.URLError, TimeoutError, ValueError):
        raise ValueError("OpenRouter request failed") from None

def free_models(catalog):
    ids = set()
    for m in catalog:
        model = m.get("id", "")
        pricing = m.get("pricing") or {}
        arch = m.get("architecture") or {}
        if not isinstance(model, str) or not model.endswith(":free"):
            continue
        if "text" not in arch.get("input_modalities", []) or "text" not in arch.get("output_modalities", []):
            continue
        try:
            if not all(k in pricing for k in ("prompt", "completion")):
                continue
            if not all(Decimal(str(v)).is_finite() and Decimal(str(v)) == 0 for v in pricing.values()):
                continue
        except (InvalidOperation, ValueError, TypeError):
            continue
        ids.add(model)
    return sorted(ids)

AUTO_MODEL = "openrouter/free"

def infer(model, prompt, *, timeout=None):
    try:
        options = {} if timeout is None else {"timeout": timeout}
        data = request("chat/completions", {
            "model": model, "messages": [{"role": "system", "content": "Answer directly and accurately. State uncertainty. Do not claim actions you did not perform."}, {"role": "user", "content": prompt}],
            "max_tokens": 512, "stream": False,
            "provider": {"allow_fallbacks": False, "data_collection": "deny",
                         "max_price": {"prompt": 0, "completion": 0, "request": 0}}
        }, **options)
        actual = data.get("model", "")
        if model == AUTO_MODEL:
            if not isinstance(actual, str) or not re.fullmatch(r"[a-zA-Z0-9._:/-]{1,180}", actual):
                raise ValueError("Unexpected model returned")
        elif actual != model:
            raise ValueError("Unexpected model returned")
        choice = data["choices"][0]
        if data.get("error") or choice.get("finish_reason") in ("error", "content_filter"):
            raise ValueError("Provider did not complete the answer")
        cost = (data.get("usage") or {}).get("cost")
        if cost is not None and Decimal(str(cost)) != 0:
            raise ValueError("Nonzero provider cost reported")
        answer = choice["message"]["content"]
        if isinstance(answer, list):
            answer = "".join(part["text"] for part in answer
                             if isinstance(part, dict) and part.get("type") == "text"
                             and isinstance(part.get("text"), str))
        if not isinstance(answer, str) or not answer.strip():
            raise ValueError("No text returned")
        return {"model": actual, "ok": True, "text": answer}
    except (ValueError, KeyError, IndexError, TypeError, AttributeError, InvalidOperation) as exc:
        # Only predefined categories, never return raw upstream messages or credentials.
        category = {
            "OpenRouter HTTP 401": "OpenRouter authentication failed",
            "OpenRouter HTTP 402": "OpenRouter credit or account limit reached; no paid fallback",
            "OpenRouter HTTP 403": "OpenRouter denied this route",
            "OpenRouter HTTP 404": "No eligible endpoint for this free model",
            "OpenRouter HTTP 429": "OpenRouter free request limit reached",
            "OpenRouter request failed": "OpenRouter connection or cooldown",
            "Unexpected model returned": "OpenRouter returned a different model; result discarded",
            "No text returned": "OpenRouter returned no text",
            "Nonzero provider cost reported": "Unexpected cost reported; response blocked",
        }.get(str(exc), "Free model did not return a usable response")
        return {"model": model, "ok": False, "error": category}

def execute_chat(prompt):
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 20000:
        raise ValueError("Invalid prompt")
    result = infer(AUTO_MODEL, prompt)
    if not result["ok"]:
        raise ValueError(result["error"])
    return {"text": result["text"], "model": result["model"], "successful_models": 1}


def execute_pool(prompt, count=5, selected=None):
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 20000:
        raise ValueError("Invalid prompt")
    if type(count) is not int or not 1 <= count <= MAX_WORKERS:
        raise ValueError("Pool size must be 1–5")
    models = free_models(request("models").get("data", []))
    if not models:
        raise ValueError("No eligible free chat models found")
    if selected is not None:
        if not isinstance(selected, list) or not selected or len(selected) > count or any(not isinstance(m, str) or m not in models for m in selected):
            raise ValueError("Selected model is not eligible")
        chosen = list(dict.fromkeys(selected))
    else:
        # Prefer diverse model families; expose the entire eligible catalog.
        groups = {}
        for model in models:
            groups.setdefault(model.split("/")[0], []).append(model)
        families = list(groups)
        random.shuffle(families)
        chosen = [random.choice(groups[f]) for f in families[:count]]
        rest = [m for m in models if m not in chosen]
        chosen += random.sample(rest, min(count-len(chosen), len(rest)))
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        results = list(pool.map(lambda model: infer(model, prompt), chosen))
    return {"eligible_models": models, "results": results,
            "text": "\n\n".join(r["model"] + ":\n" + r.get("text", r.get("error", "")) for r in results),
            "successful_models": sum(r["ok"] for r in results)}
