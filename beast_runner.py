import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import os
import re
import urllib.request
import urllib.error
from connection_guard import guarded_open

GEMMA_FREE_MODELS = ("gemma-4-26b-a4b-it", "gemma-4-31b-it")

def gemini(task, *, timeout=45):
    use_gemma = task.get("kind") == "gemma"
    key = os.environ.get("GEMINI_API_KEY")
    model = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
    if use_gemma:
        model = task.get("model")
        if model not in GEMMA_FREE_MODELS:
            raise ValueError("Only free Gemma 4 models are supported")
    prompt = task.get("prompt")
    if not key:
        raise ValueError("GEMINI_API_KEY missing")
    if os.environ.get("BEAST_GEMINI_ENABLED") != "1":
        raise ValueError("Gemini disabled; enable only with verified free-tier quota")
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 20000:
        raise ValueError("Invalid prompt")
    if not re.fullmatch(r"[a-zA-Z0-9._-]+", model):
        raise ValueError("Invalid model")
    payload = {"contents":[{"parts":[{"text":prompt}]}], "generationConfig":{"maxOutputTokens":512}}
    if use_gemma:
        payload["generationConfig"]["maxOutputTokens"] = 1024
    req = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models/"+model+":generateContent", data=json.dumps(payload).encode(), headers={"Content-Type":"application/json","x-goog-api-key":key})
    try:
        with guarded_open(req, timeout=timeout, route=model) as response:
            data = json.load(response)
    except urllib.error.HTTPError as exc:
        if use_gemma:
            reason = {400: "Google rejected the Gemma request", 401: "Google rejected the credential",
                      403: "Gemma is not available for this Google project",
                      404: "Gemma model unavailable", 429: "Gemma free request limit reached"}
            raise ValueError(reason.get(exc.code, "Gemma service temporarily unavailable")) from None
        try:
            detail = json.loads(exc.read(16384)).get('error', {})
            message = str(detail.get('message', '')).replace(key, '[redacted]')
            message = re.sub(r'AIza[0-9A-Za-z_-]+', '[redacted]', message)[:1000]
        except (ValueError, TypeError, AttributeError):
            message = 'No structured error detail'
        if exc.code == 404:
            # Discover supported models without generating tokens or changing billing.
            available = []
            page = ""
            try:
                for _ in range(10):
                    url = "https://generativelanguage.googleapis.com/v1beta/models?pageSize=100"
                    if page:
                        from urllib.parse import quote
                        url += "&pageToken=" + quote(page, safe="")
                    listing = urllib.request.Request(url, headers={"x-goog-api-key": key})
                    with guarded_open(listing, timeout=15) as response:
                        catalog = json.load(response)
                    available.extend(m["name"] for m in catalog.get("models", [])
                                     if "generateContent" in m.get("supportedGenerationMethods", [])
                                     and re.fullmatch(r"models/[a-zA-Z0-9._-]+", m.get("name", "")))
                    page = catalog.get("nextPageToken", "")
                    if not page:
                        break
            except (urllib.error.URLError, ValueError, KeyError):
                raise ValueError("Gemini model unavailable; model discovery failed") from None
            raise ValueError("Gemini model unavailable: " + model +
                             "; Google error: " + message + "; supported models (verify free-tier eligibility before selection): " +
                             ", ".join(available[:100])) from None
        raise ValueError("Gemini HTTP status "+str(exc.code)+": "+message) from None
    except urllib.error.URLError:
        raise ValueError(("Gemma" if use_gemma else "Gemini") + " network failure") from None
    candidates = data.get("candidates", [])
    parts = candidates[0].get("content", {}).get("parts", []) if candidates else []
    answer = "".join(p.get("text", "") for p in parts if not p.get("thought"))
    if not answer.strip():
        raise ValueError(("Gemma" if use_gemma else "Gemini") + " returned no text")
    return {"model":model,"text":answer}

def execute(task):
    start = time.monotonic()
    try:
        kind = task["kind"]
        if kind == "health":
            result = {"healthy": True}
        elif kind in ("gemini", "gemma"):
            result = gemini(task)
        elif kind == "provider_status":
            from direct_providers import status
            result = status()
        elif kind == "direct_ai":
            from direct_providers import infer
            result = infer(task.get("provider"), task.get("prompt"))
        elif kind == "auto_free":
            from free_model_pool import infer, AUTO_MODEL
            prompt = task.get("prompt")
            if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 20000:
                raise ValueError("Invalid prompt")
            result = None
            first_error = None
            if os.getenv("OPENROUTER_API_KEY"):
                routed = infer(AUTO_MODEL, prompt, timeout=8)
                if routed["ok"]:
                    result = {**routed, "provider": "OpenRouter"}
                else:
                    first_error = routed["error"]
            if result is None:
                if not os.getenv("GEMINI_API_KEY") or os.getenv("BEAST_GEMINI_ENABLED") != "1":
                    raise ValueError(first_error or "No free AI route is configured")
                try:
                    # No paid Gemini model, attachment, tool, or recursive fallback.
                    result = gemini({"kind": "gemma", "model": GEMMA_FREE_MODELS[0], "prompt": prompt}, timeout=18)
                except (ValueError, TimeoutError) as exc:
                    reason = str(exc) if isinstance(exc, ValueError) else "Gemma request timed out"
                    raise ValueError("; ".join(filter(None, (first_error, reason)))) from None
                result = {**result, "provider": "Google Gemma", "fallback": bool(first_error)}
        elif kind == "free_chat":
            from free_model_pool import execute_chat
            result = execute_chat(task.get("prompt"))
        elif kind == "free_auto":
            from free_model_pool import infer, AUTO_MODEL
            prompt = task.get("prompt")
            if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 20000:
                raise ValueError("Invalid prompt")
            result = infer(AUTO_MODEL, prompt)
            if not result["ok"]:
                raise ValueError(result["error"])
        elif kind == "free_pool":
            from free_model_pool import execute_pool
            result = execute_pool(task.get("prompt"), task.get("count", 5), task.get("models"))
            if not result["successful_models"]:
                # The pool produces only validated catalog IDs and bounded error categories.
                detail = "; ".join(f"{item['model']}: {item['error']}" for item in result["results"])
                raise ValueError(detail or "No free models returned a response")
        elif kind == "sum":
            values = task["values"]
            if not isinstance(values, list) or len(values) > 10000 or any(type(v) not in (int, float) for v in values):
                raise ValueError("Invalid values")
            result = sum(values)
        else:
            raise ValueError("Unsupported task type")
        return {"id": task.get("id"), "ok": True, "result": result, "seconds": time.monotonic()-start}
    except Exception as exc:
        return {"id": task.get("id") if isinstance(task, dict) else None, "ok": False, "error": str(exc)}

def run(tasks):
    if not isinstance(tasks, list) or len(tasks) > 100:
        raise ValueError("Expected up to 100 tasks")
    with ThreadPoolExecutor(max_workers=5) as pool:
        return list(pool.map(execute, tasks))

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--tasks", default='[{"id":"worker-1","kind":"health"},{"id":"worker-2","kind":"health"},{"id":"worker-3","kind":"health"},{"id":"worker-4","kind":"health"},{"id":"worker-5","kind":"health"}]')
    args = parser.parse_args()
    if args.self_test:
        results = run([{"kind":"health"},{"kind":"sum","values":[2,3]},{"kind":"invalid"}])
        assert results[0]["ok"] and results[1]["result"] == 5 and not results[2]["ok"]
        print("Self-test passed")
    else:
        results = run(json.loads(args.tasks))
        print(json.dumps(results, indent=2))
        sys.exit(0 if all(r["ok"] for r in results) else 1)
