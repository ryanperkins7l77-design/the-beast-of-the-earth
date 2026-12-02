"""Local-only chat UI; uses existing runner and environment credentials."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from beast_runner import execute

PAGE = """<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1"><title>Beast of the Earth</title><style>body{font:16px system-ui;max-width:700px;margin:32px auto;padding:16px;background:#111;color:#eee}textarea,button{font:inherit;padding:12px;box-sizing:border-box}textarea{width:100%;min-height:120px}button{margin:12px 0}pre{white-space:pre-wrap;overflow-wrap:anywhere}</style><h1>Beast of the Earth</h1><p>Choose Gemini or up to five eligible free OpenRouter models. Use public, non-confidential prompts only in the pool.</p><label for="mode">AI mode: </label><select id="mode"><option value="gemini">Gemini</option><option value="free_pool">Parallel free AI pool</option></select><textarea id="q" placeholder="Enter your question"></textarea><button id="send">Ask Beast</button><pre id="out" aria-live="polite"></pre><script>const q=document.getElementById('q'),b=document.getElementById('send'),o=document.getElementById('out');b.onclick=async()=>{if(!q.value.trim())return;b.disabled=true;o.textContent='Waiting for AI responses…';try{const r=await fetch('/ask',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({prompt:q.value,mode:document.getElementById("mode").value})});const d=await r.json();o.textContent=d.ok?d.result.text:'Error: '+d.error}catch(e){o.textContent='Connection failed'}finally{b.disabled=false}};</script>"""
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/":
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(PAGE.encode())
    def do_POST(self):
        if self.path != "/ask" or self.headers.get("Origin") != "http://127.0.0.1:8765":
            self.send_error(403)
            return
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if not 0 < n <= 100000:
                raise ValueError("Invalid request length")
            payload = json.loads(self.rfile.read(n))
            prompt = payload["prompt"]
            mode = payload.get("mode", "gemini")
            if mode not in ("gemini", "free_pool"):
                raise ValueError("Invalid mode")
            result = execute({"kind":mode,"prompt":prompt})
        except (ValueError, KeyError, TypeError):
            result = {"ok":False,"error":"Invalid request"}
        self.send_response(200)
        self.send_header("Content-Type","application/json")
        self.send_header("Cache-Control","no-store")
        self.end_headers()
        self.wfile.write(json.dumps(result).encode())
if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1",8765),Handler).serve_forever()
