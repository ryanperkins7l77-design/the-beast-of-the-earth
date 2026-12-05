"""Extensible registry for OpenAI-compatible APIs; all external calls opt-in.
No consumer subscription or Dot session is treated as an API credential.
"""
import os, json, urllib.request, urllib.error, re
from functools import partial

# Endpoint compatibility only; no claim of free pricing or current entitlement.
CATALOG = {
    "openai": "https://api.openai.com/v1/chat/completions",
    "grok": "https://api.x.ai/v1/chat/completions",
    "groq": "https://api.groq.com/openai/v1/chat/completions",
    "mistral": "https://api.mistral.ai/v1/chat/completions",
    "cerebras": "https://api.cerebras.ai/v1/chat/completions",
    "deepseek": "https://api.deepseek.com/chat/completions",
    "together": "https://api.together.xyz/v1/chat/completions",
    "fireworks": "https://api.fireworks.ai/inference/v1/chat/completions",
    "perplexity": "https://api.perplexity.ai/chat/completions",
    "huggingface": "https://router.huggingface.co/v1/chat/completions",
}
def invoke(name, endpoint, model, key, task):
    payload = {"model":model,"messages":[{"role":"user","content":task["prompt"]}],"max_tokens":512}
    request = urllib.request.Request(endpoint, data=json.dumps(payload).encode(),
        headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(request,timeout=45) as response:
            data=json.load(response)
        answer=data["choices"][0]["message"]["content"]
        if not isinstance(answer,str) or not answer.strip():
            raise ValueError("Empty answer")
        return {"ok":True,"result":{"provider":name,"model":model,"text":answer}}
    except urllib.error.HTTPError as exc:
        return {"ok":False,"error":"Provider HTTP "+str(exc.code)}
    except Exception:
        return {"ok":False,"error":"Provider response or network failure"}

def anthropic(task, model, key):
    request = urllib.request.Request("https://api.anthropic.com/v1/messages",
        data=json.dumps({"model":model,"max_tokens":512,"messages":[{"role":"user","content":task["prompt"]}]}).encode(),
        headers={"x-api-key":key,"anthropic-version":"2023-06-01","Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(request,timeout=45) as response:
            data=json.load(response)
        answer="".join(p.get("text","") for p in data.get("content",[]) if p.get("type")=="text")
        if not answer.strip():
            raise ValueError("Empty answer")
        return {"ok":True,"result":{"provider":"anthropic","model":model,"text":answer}}
    except urllib.error.HTTPError as exc:
        return {"ok":False,"error":"Provider HTTP "+str(exc.code)}
    except Exception:
        return {"ok":False,"error":"Provider response or network failure"}

def extra_routes():
    routes={}
    for name, endpoint in CATALOG.items():
        prefix=name.upper()
        key=os.getenv(prefix+"_API_KEY","").strip()
        model=os.getenv(prefix+"_MODEL","").strip()
        # Require actual provider-side hard spend protection, not merely a free model name.
        if not key or not model or not re.fullmatch(r"[a-zA-Z0-9._:/-]+",model):
            continue
        if os.getenv("BEAST_"+prefix+"_ENABLED")!="1" or os.getenv(prefix+"_FREE_ONLY_VERIFIED")!="1":
            continue
        routes[name]=partial(invoke,name,endpoint,model,key)
    key=os.getenv("ANTHROPIC_API_KEY","").strip()
    model=os.getenv("ANTHROPIC_MODEL","").strip()
    if key and re.fullmatch(r"[a-zA-Z0-9._:/-]+",model) and os.getenv("BEAST_ANTHROPIC_ENABLED")=="1" and os.getenv("ANTHROPIC_FREE_ONLY_VERIFIED")=="1":
        routes["anthropic"]=partial(anthropic,model=model,key=key)
    return routes

def ranked_routes(task, names, metrics=None):
    """Rank using measured per-task-type success/latency, then stable name."""
    metrics=metrics or {}
    kind=task.get("category","general")
    def score(name):
        record=metrics.get((name,kind),{})
        attempts=record.get("attempts",0)
        success=record.get("successes",0)
        latency=record.get("mean_seconds",1)
        return (-(success+1)/(attempts+2),max(0,latency),name)
    return sorted(names,key=score)
