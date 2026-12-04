"""Free-only OpenRouter catalog and bounded parallel inference."""
import json
import os
import time
import re
from adaptive_data_flow import catalog_cache, router
import urllib.request
import urllib.error
from connection_guard import guarded_open
from accelerator_scheduler import Task, execute as schedule
from decimal import Decimal, InvalidOperation

BASE = "https://openrouter.ai/api/v1/"
MAX_WORKERS = 5
# Latest live evidence (2026-12-04, run 47312338623).
# Prefer the successful route; catalog presence alone does not prove inference.
SAVED_FREE_MODELS = (
    "recursive/flint-v1.1:free",
)
# A catalog-listed model returned 404. Exclude it from explicit routing until
# separately reverified. A 429 is temporary capacity pressure, not retirement.
UNAVAILABLE_MODELS = frozenset({"liquid/lfm-3-1.7b:free"})
RECENTLY_THROTTLED_MODELS = frozenset({
    "baidu/ernie-5.5-flash-preview:free",
    "google/gemma-4-26b-a4b-it:free",
    "google/gemma-4-31b-it:free",
})

def select_saved_models(eligible, count):
    # A saved ID is not authorization: intersect with current zero-price catalog.
    eligible = [m for m in eligible if m not in UNAVAILABLE_MODELS]
    approved = [m for m in SAVED_FREE_MODELS if m in eligible]
    if len(approved) >= count:
        return approved[:count]
    remaining = [m for m in eligible if m not in approved]
    preferred = [m for m in remaining if m not in RECENTLY_THROTTLED_MODELS]
    selected = router.choose(preferred, count-len(approved)) if preferred else []
    needed = count-len(approved)-len(selected)
    if needed > 0:
        selected += router.choose([m for m in remaining if m in RECENTLY_THROTTLED_MODELS], needed)
    return approved + selected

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
        source = ""
        if exc.code == 429:
            try:
                candidate = json.loads(exc.read(8192)).get("error", {}).get("metadata", {}).get("limit_source", "")
                if candidate in ("openrouter_free_tier_per_minute","openrouter_free_tier_per_day","upstream_provider_shared_pool"):
                    source = " (" + candidate + ")"
            except (ValueError, TypeError, AttributeError, OSError):
                pass
        raise ValueError("OpenRouter HTTP " + str(exc.code) + source) from None
    except ValueError as exc:
        if str(exc) == "Provider temporarily isolated after connection failure":
            raise ValueError("OpenRouter cooldown active") from None
        raise ValueError("OpenRouter request failed") from None
    except (urllib.error.URLError, TimeoutError):
        raise ValueError("OpenRouter request failed") from None

def free_models(catalog):
    ids = set()
    for m in catalog:
        model = m.get("id", "")
        pricing = m.get("pricing") or {}
        arch = m.get("architecture") or {}
        if not isinstance(model, str) or not model.endswith(":free") or model in UNAVAILABLE_MODELS:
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

def infer(model, prompt, eligible=None):
    if model in UNAVAILABLE_MODELS:
        return {"model": model, "ok": False, "error": "Model quarantined after live HTTP 404"}
    try:
        data = request("chat/completions", {
            "model": model, "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 512, "stream": False,
            "provider": {"allow_fallbacks": model == "openrouter/free", "data_collection": "deny",
                         "max_price": {"prompt": 0, "completion": 0, "request": 0}}
        })
        actual = data.get("model", "")
        # OpenRouter may report the resolved model without the :free suffix.
        # The explicit zero-price ceiling and data policy remain mandatory.
        allowed = (model, model.removesuffix(":free")) if model != "openrouter/free" else tuple(eligible or ()) + tuple(m.removesuffix(":free") for m in (eligible or ()))
        if actual not in allowed:
            raise ValueError("Unexpected model returned")
        answer = data["choices"][0]["message"]["content"]
        if not isinstance(answer, str) or not answer.strip():
            raise ValueError("No text returned")
        return {"model": actual, "ok": True, "text": answer}
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        detail = str(exc)
        safe = detail if detail == "OpenRouter cooldown active" or re.fullmatch(r"OpenRouter HTTP [0-9]{3}(?: \((?:openrouter_free_tier_per_minute|openrouter_free_tier_per_day|upstream_provider_shared_pool)\))?", detail) else "Free inference unavailable or quota exhausted"
        return {"model": model, "ok": False, "error": safe}

def execute_pool(prompt, count=5, selected=None):
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 20000:
        raise ValueError("Invalid prompt")
    if type(count) is not int or not 1 <= count <= MAX_WORKERS:
        raise ValueError("Pool size must be 1–5")
    models = catalog_cache.get(os.getenv("OPENROUTER_API_KEY", ""),
                               lambda: free_models(request("models/user").get("data", [])))
    if not models:
        raise ValueError("No eligible free chat models found")
    if selected is not None:
        if not isinstance(selected, list) or not selected or len(selected) > count or any(not isinstance(m, str) or m not in models for m in selected):
            raise ValueError("Selected model is not eligible")
        chosen = list(dict.fromkeys(selected))
    else:
        chosen = select_saved_models(models, count)
    def measured_inference(model):
        start = time.monotonic()
        result = infer(model, prompt)
        router.observe(model, time.monotonic()-start, result.get("ok", False))
        return result
    # The native chat pool uses the accelerator, with no automatic provider retries.
    report = schedule([Task(model, lambda _inputs, model=model: measured_inference(model))
                       for model in chosen], max_workers=min(count, MAX_WORKERS))
    results = [report.values.get(model, {"model": model, "ok": False,
                "error": "Free inference unavailable"}) for model in chosen]
    return {"eligible_models": models, "results": results,
            "text": "\n\n".join(r["model"] + ":\n" + r.get("text", r.get("error", "")) for r in results),
            "successful_models": sum(r["ok"] for r in results)}

def execute_fast(prompt):
    """One zero-price request; no retries or paid/privacy-policy fallback."""
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 20000:
        raise ValueError("Invalid prompt")
    models = catalog_cache.get(os.getenv("OPENROUTER_API_KEY", ""),
                               lambda: free_models(request("models").get("data", [])))
    if not models:
        raise ValueError("No eligible free models")
    report = schedule([Task("fast", lambda _: infer("openrouter/free", prompt, models))], max_workers=1)
    result = report.values.get("fast", {"ok":False,"error":"Free router unavailable"})
    if not result.get("ok"):
        raise ValueError(result.get("error","Free router unavailable"))
    return result
