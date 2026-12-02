"""Local-only chat UI; uses existing runner and environment credentials."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from beast_runner import execute

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><meta name="theme-color" content="#131d2d"><meta name="apple-mobile-web-app-capable" content="yes"><link rel="manifest" href="/api/pwa?asset=manifest"><link rel="apple-touch-icon" href="/api/pwa?asset=icon192"><title>Beast of the Earth</title>
<style>
*{box-sizing:border-box}html{color-scheme:dark}body{margin:0;background:#111923;color:#eef2f7;font:16px system-ui,sans-serif}main{width:min(100%,900px);margin:auto;padding:clamp(12px,4vw,32px);padding-bottom:max(24px,env(safe-area-inset-bottom))}header{display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin:0 0 20px}.mark{display:grid;place-items:center;background:#263449;color:#f4c35b;width:48px;height:48px;border-radius:14px;font-size:30px;font-weight:800}h1{font-size:clamp(20px,4vw,28px);margin:0;flex:1}button,select,textarea{font:inherit;color:inherit;border:1px solid #516078;background:#202c3b;border-radius:10px;padding:12px;min-height:44px}button{cursor:pointer}button:disabled{opacity:.5;cursor:default}textarea{width:100%;resize:vertical;min-height:120px;line-height:1.5}label{display:block;margin-bottom:8px}.tools{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0}.primary{background:#f4c35b;color:#131d2d;font-weight:700;border-color:#f4c35b}.reply{border:1px solid #39475c;background:#172230;border-radius:14px;padding:18px;min-height:140px;white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.55}.muted{color:#bec9d7;font-size:14px;line-height:1.5}[hidden]{display:none!important}button:focus-visible,textarea:focus-visible,select:focus-visible{outline:2px solid #f4c35b;outline-offset:2px}
</style></head><body><main><header><div class="mark" aria-hidden="true">B</div><h1>The Beast of the Earth</h1><button id="install" hidden>Install app</button></header><p class="muted" id="installHelp">Install from your browser menu where supported. On iPhone or iPad, use Safari Share → Add to Home Screen.</p>
<label for="mode">AI mode</label><select id="mode"><option value="gemini">Gemini</option><option value="free_pool">Parallel free AI pool</option></select><p class="muted">Use public, non-confidential prompts with the free AI pool.</p><label for="q">Your command</label><textarea id="q" placeholder="Ask the Beast anything…"></textarea><div class="tools"><button id="send" class="primary">Ask Beast</button><button id="clear">Clear</button><button id="voice" aria-pressed="false" hidden>🎙 Voice</button></div><p id="voiceHelp" class="muted" hidden>Voice uses your browser speech service and microphone permission.</p><div id="out" class="reply" role="status" aria-live="polite"></div><p class="muted" id="status" role="status"></p></main>
<script>
const q=document.getElementById('q'),b=document.getElementById('send'),o=document.getElementById('out'),s=document.getElementById('status'),install=document.getElementById('install');
let controller=null, pendingInstall=null;
b.onclick=async()=>{if(!q.value.trim()||controller)return;const active=new AbortController();controller=active;b.disabled=true;o.textContent='Processing…';s.textContent='';try{const r=await fetch('/ask',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({prompt:q.value,mode:document.getElementById('mode').value}),signal:active.signal});if(!(r.headers.get('content-type')||'').includes('application/json'))throw Error('Unexpected response');const d=await r.json();if(controller===active)o.textContent=d.ok?d.result.text:'Error: '+d.error}catch(e){if(controller===active&&e.name!=='AbortError')o.textContent='Connection failed. Please check your internet or sign in again.'}finally{if(controller===active){controller=null;b.disabled=false}}};
document.getElementById('clear').onclick=()=>{if(controller)controller.abort();controller=null;b.disabled=false;q.value='';o.textContent='';s.textContent='';q.focus()};
window.addEventListener('beforeinstallprompt',e=>{e.preventDefault();pendingInstall=e;install.hidden=false});install.onclick=async()=>{if(!pendingInstall)return;const p=pendingInstall;pendingInstall=null;install.hidden=true;try{await p.prompt();await p.userChoice}catch(e){s.textContent='Use your browser installation menu.'}};window.addEventListener('appinstalled',()=>{install.hidden=true;document.getElementById('installHelp').hidden=true});
if(window.matchMedia('(display-mode: standalone)').matches||navigator.standalone)document.getElementById('installHelp').hidden=true;
if('serviceWorker'in navigator)navigator.serviceWorker.register('/api/pwa?asset=sw',{scope:'/'}).catch(()=>{});
const Speech=window.SpeechRecognition||window.webkitSpeechRecognition,voice=document.getElementById('voice'),voiceHelp=document.getElementById('voiceHelp');let recognition=null;function resetVoice(){recognition=null;voice.textContent='🎙 Voice';voice.setAttribute('aria-pressed','false')}if(Speech){voice.hidden=false;voiceHelp.hidden=false;voice.onclick=()=>{if(recognition){recognition.stop();return}try{const sr=new Speech();recognition=sr;sr.lang='en-US';sr.onstart=()=>{if(recognition===sr){voice.textContent='■ Stop';voice.setAttribute('aria-pressed','true');s.textContent='Listening…'}};sr.onresult=e=>{if(recognition===sr)q.value+=(q.value?' ':'')+e.results[0][0].transcript};sr.onerror=()=>{if(recognition===sr){resetVoice();s.textContent='Voice input unavailable. Check microphone permission or use your keyboard microphone.'}};sr.onend=()=>{if(recognition===sr){resetVoice();if(s.textContent==='Listening…')s.textContent=''}};sr.start()}catch(e){resetVoice();s.textContent='Voice input unavailable.'}};document.getElementById('clear').addEventListener('click',()=>{if(recognition){const active=recognition;resetVoice();active.abort()}})}
</script></body></html>"""
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        from urllib.parse import urlsplit, parse_qs
        from pwa_assets import asset
        parsed = urlsplit(self.path)
        if parsed.path == "/api/pwa":
            name = parse_qs(parsed.query).get("asset", [""])[0]
            result = asset(name)
            if result is None:
                self.send_error(404)
                return
            mime, body = result
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-cache")
            if name == "sw":
                self.send_header("Service-Worker-Allowed", "/")
            self.end_headers()
            self.wfile.write(body)
            return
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
