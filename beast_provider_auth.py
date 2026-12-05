"""Credential presence and read-only authentication check; never logs secrets or generates tokens."""
import os,json,urllib.request,urllib.error
from concurrent.futures import ThreadPoolExecutor
ENDPOINTS={
"gemini":"https://generativelanguage.googleapis.com/v1beta/models?pageSize=1",
"openrouter":"https://openrouter.ai/api/v1/key",
"openai":"https://api.openai.com/v1/models",
"grok":"https://api.x.ai/v1/api-key",
"groq":"https://api.groq.com/openai/v1/models",
"mistral":"https://api.mistral.ai/v1/models",
"cerebras":"https://api.cerebras.ai/v1/models",
"deepseek":"https://api.deepseek.com/models",
"together":"https://api.together.xyz/v1/models",
"fireworks":"https://api.fireworks.ai/v1/accounts",
"perplexity":None,
"huggingface":"https://huggingface.co/api/whoami-v2",
"anthropic":"https://api.anthropic.com/v1/models?limit=1",
}
# Some model catalogs may be public; a successful response is not proof of inference entitlement.
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None
def check(name):
    prefix=name.upper()
    key=os.getenv(prefix+"_API_KEY","").strip()
    result={"provider":name,"credential_present":bool(key),"inference_verified":False}
    if not key:
        return dict(result,status="missing_credential")
    if not ENDPOINTS[name]:
        return dict(result,status="no_read_only_auth_probe")
    headers={"Authorization":"Bearer "+key}
    if name=="gemini":
        headers={"x-goog-api-key":key}
    if name=="anthropic":
        headers={"x-api-key":key,"anthropic-version":"2023-06-01"}
    try:
        req=urllib.request.Request(ENDPOINTS[name],headers=headers)
        with urllib.request.build_opener(NoRedirect()).open(req,timeout=12) as r:
            code=r.status
        return dict(result,status="read_endpoint_accepted",http=code)
    except urllib.error.HTTPError as e:
        return dict(result,status="rejected_or_unavailable",http=e.code)
    except Exception as e:
        return dict(result,status="connection_failure",error=type(e).__name__)
if __name__=="__main__":
    with ThreadPoolExecutor(max_workers=5) as p:
        print(json.dumps(list(p.map(check,ENDPOINTS)),indent=2))
