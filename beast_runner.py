import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import os
import re
import urllib.request
import urllib.error

GEMINI_DEFAULT_MODEL = "gemini-3.5-flash-lite"

def gemini(task):
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    model = os.environ.get("GEMINI_MODEL", GEMINI_DEFAULT_MODEL).strip()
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
    req = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models/"+model+":generateContent", data=json.dumps(payload).encode(), headers={"Content-Type":"application/json","x-goog-api-key":key})
    try:
        with urllib.request.urlopen(req, timeout=45) as response:
            data = json.load(response)
    except urllib.error.HTTPError as exc:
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
                    with urllib.request.urlopen(listing, timeout=15) as response:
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
    except (urllib.error.URLError, TimeoutError):
        raise ValueError("Gemini network failure") from None
    candidates = data.get("candidates", [])
    parts = candidates[0].get("content", {}).get("parts", []) if candidates else []
    answer = "".join(p.get("text", "") for p in parts if not p.get("thought"))
    if not answer.strip():
        raise ValueError("Gemini returned no text")
    return {"model":model,"text":answer}

def openrouter(task):
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        raise ValueError("OPENROUTER_API_KEY missing")
    if os.environ.get("BEAST_OPENROUTER_ENABLED") != "1":
        raise ValueError("OpenRouter disabled")
    prompt = task.get("prompt")
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 20000:
        raise ValueError("Invalid prompt")
    payload = {"model": "openrouter/free", "messages": [{"role": "user", "content": prompt}],
               "max_tokens": 512, "provider": {"max_price": {"prompt": 0, "completion": 0}}}
    req = urllib.request.Request("https://openrouter.ai/api/v1/chat/completions",
        data=json.dumps(payload).encode(), headers={"Content-Type": "application/json",
        "Authorization": "Bearer " + key})
    try:
        with urllib.request.urlopen(req, timeout=45) as response:
            data = json.load(response)
    except urllib.error.HTTPError as exc:
        raise ValueError("OpenRouter HTTP status " + str(exc.code)) from None
    except (urllib.error.URLError, TimeoutError):
        raise ValueError("OpenRouter network failure") from None
    choices = data.get("choices") or []
    answer = choices[0].get("message", {}).get("content") if choices else None
    if not isinstance(answer, str) or not answer.strip():
        raise ValueError("OpenRouter returned no text")
    cost = (data.get("usage") or {}).get("cost")
    if cost is not None and float(cost) != 0:
        raise ValueError("OpenRouter nonzero reported cost; investigate before further use")
    return {"provider": "openrouter", "model": data.get("model", "openrouter/free"), "text": answer}


def execute(task):
    start = time.monotonic()
    try:
        kind = task["kind"]
        if kind == "health":
            result = {"healthy": True}
        elif kind == "gemini":
            result = gemini(task)
        elif kind == "openrouter":
            result = openrouter(task)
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
