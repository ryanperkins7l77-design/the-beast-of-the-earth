"""Free-only OpenRouter catalog and bounded parallel inference."""
import json
import os
import random
import urllib.request
import urllib.error
from connection_guard import guarded_open
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal, InvalidOperation

BASE = "https://openrouter.ai/api/v1/"
MAX_WORKERS = 5
FREE_ROUTER = "openrouter/free"

def request(path, payload=None):
    key = os.getenv("OPENROUTER_API_KEY")
    if not key:
        raise ValueError("OpenRouter credential missing")
    headers = {"Authorization": "Bearer " + key, "Content-Type": "application/json"}
    req = urllib.request.Request(BASE + path, headers=headers,
        data=None if payload is None else json.dumps(payload).encode())
    try:
        with guarded_open(req, timeout=20) as res:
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

def infer(model, prompt):
    try:
        data = request("chat/completions", {
            "model": model, "messages": [{"role": "system", "content": "Answer the question directly and accurately. State uncertainty. Never claim actions you did not perform."}, {"role": "user", "content": prompt}],
            "max_tokens": 2048, "stream": False,
            "provider": {"allow_fallbacks": True, "data_collection": "deny",
                         "max_price": {"prompt": 0, "completion": 0, "request": 0}}
        })
        actual = data.get("model", "")
        if not actual or (model != FREE_ROUTER and actual not in (model, model.removesuffix(":free"))):
            raise ValueError("Unexpected model returned")
        if data.get("error") or data["choices"][0].get("finish_reason") in ("error", "content_filter"):
            raise ValueError("Provider failed")
        cost = (data.get("usage") or {}).get("cost")
        if cost is not None and Decimal(str(cost)) != 0:
            raise ValueError("Nonzero cost reported")
        answer = data["choices"][0]["message"]["content"]
        if isinstance(answer, list):
            answer = "".join(part.get("text", "") for part in answer if isinstance(part, dict) and part.get("type") == "text")
        if not isinstance(answer, str) or not answer.strip():
            raise ValueError("No text returned")
        return {"model": actual, "ok": True, "text": answer.strip()}
    except (ValueError, KeyError, IndexError, TypeError, InvalidOperation) as exc:
        detail = str(exc)
        if not detail.startswith("OpenRouter "):
            detail = "Free model returned no usable answer"
        return {"model": model, "ok": False, "error": detail}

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


def execute_chat(prompt):
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 20000:
        raise ValueError("Invalid prompt")
    result = infer(FREE_ROUTER, prompt)
    if not result["ok"]:
        raise ValueError(result["error"] + ". Free-only mode; no paid fallback.")
    return {"text": result["text"], "model": result["model"], "successful_models": 1}
