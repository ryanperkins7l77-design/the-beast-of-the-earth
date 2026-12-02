"""Local-only chat UI; uses existing runner and environment credentials."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from beast_runner import execute

PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><meta name="theme-color" content="#101416"><link rel="manifest" href="/api/chat?asset=manifest" crossorigin="use-credentials"><link rel="icon" type="image/png" href="/api/chat?asset=icon192"><link rel="apple-touch-icon" href="/api/chat?asset=icon192"><title>Beast</title>
<style>
*{box-sizing:border-box}html,body{margin:0;height:100%;font:16px system-ui;background:#101416;color:#e9eeee}body{display:flex;flex-direction:column}header{display:flex;align-items:center;gap:12px;padding:15px 18px;border-bottom:1px solid #303939}h1{font-size:17px;margin:0}small{color:#a1b5b2}button{font:inherit;color:inherit;background:#222d2d;border:1px solid #3a4c4a;border-radius:12px;padding:10px;cursor:pointer}button:disabled{opacity:.45;cursor:default}header button:first-of-type{margin-left:auto}header{flex-wrap:wrap}#mode{font:inherit;font-size:13px;background:#222d2d;color:#e9eeee;border:1px solid #3a4c4a;border-radius:10px;padding:8px}header .brand{width:40px;height:40px;border-radius:10px;flex-shrink:0}#install{background:#9ed8bf;color:#10251d;font-weight:700;white-space:nowrap}#install-help{max-width:820px;margin:0 auto 10px;padding:10px 14px;border:1px solid #3a4c4a;border-radius:12px;color:#cfe4df;font-size:14px}#install-help[hidden]{display:none}@media(max-width:420px){header{gap:8px;padding:10px}h1{font-size:13px}header button{font-size:13px;padding:8px}}main{flex:1;overflow:auto;width:100%;max-width:820px;margin:auto;padding:20px 16px;display:flex;flex-direction:column;gap:18px}.welcome{margin:auto;text-align:center;color:#b2c4c1}.welcome strong{display:block;font-size:25px;color:#edf9f6;margin-bottom:10px}.message{white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.55;max-width:92%;padding:12px 16px;border-radius:17px}.user{align-self:flex-end;background:#253b38}.assistant{align-self:flex-start;background:#182021;border:1px solid #293a39}.error{color:#ffb9ad}.meta{font-size:12px;white-space:normal;color:#9bb0ac;margin-top:9px}footer{border-top:1px solid #303939;padding:12px 14px max(12px,env(safe-area-inset-bottom));width:100%}form{max-width:820px;margin:auto;display:flex;align-items:flex-end;gap:8px;background:#1c2525;border:1px solid #3a4c4a;border-radius:20px;padding:8px}textarea{flex:1;min-width:0;min-height:44px;max-height:150px;resize:vertical;background:transparent;color:inherit;border:none;outline:none;font:inherit;padding:10px}#send{background:#9ed8bf;color:#10251d;border:0;font-weight:700}#status{max-width:820px;margin:7px auto 0;font-size:12px;color:#a1b5b2;text-align:center}#install[hidden]{display:none}button:focus-visible,textarea:focus-visible{outline:2px solid #9ed8bf;outline-offset:2px}
</style></head><body>
<header><img class="brand" src="/api/chat?asset=icon192" alt="Beast"><div><h1>THE BEAST OF THE EARTH</h1><small>AI command center</small></div><button id="install">Install Beast</button><button id="share" title="Share the app link">Share</button><button id="clear" title="Clear question and conversation">Clear</button></header>
<main id="chat" aria-live="polite" aria-label="Conversation"><div class="welcome"><strong>What is your command?</strong>Ask the Beast a question to begin.</div></main>
<footer><div style="max-width:820px;margin:0 auto 8px;display:flex;align-items:center;gap:8px"><label for="mode" style="font-size:12px;color:#a1b5b2">Response mode</label><select id="mode"><option value="fast">Fast</option><option value="full">Detailed</option></select></div><div id="install-help" role="status" hidden></div><form id="form"><textarea id="q" rows="1" maxlength="20000" placeholder="Message the Beast" aria-label="Message the Beast"></textarea><button type="button" id="mic" aria-label="Voice input" title="Voice input">🎙</button><button id="send" type="submit">Send</button></form><div id="status" role="status">Gemini via the existing protected Beast endpoint.</div></footer>
<script>
const chat=document.querySelector('#chat'),q=document.querySelector('#q'),send=document.querySelector('#send'),status=document.querySelector('#status'),mic=document.querySelector('#mic'),install=document.querySelector('#install');
const idle='Gemini via the existing protected Beast endpoint.';let active=null,recognition=null,installPrompt=null;
function add(role,text){chat.querySelector('.welcome')?.remove();const el=document.createElement('div');el.className='message '+role;el.textContent=text;chat.append(el);chat.scrollTop=chat.scrollHeight;return el}
function reset(){active?.abort();active=null;recognition?.abort();q.value='';chat.replaceChildren();const el=document.createElement('div');el.className='welcome';const title=document.createElement('strong');title.textContent='What is your command?';el.append(title,document.createTextNode('Ask the Beast a question to begin.'));chat.append(el);send.disabled=false;status.textContent=idle;q.focus()}
document.querySelector('#clear').onclick=reset;
document.querySelector('#form').onsubmit=async(e)=>{e.preventDefault();const prompt=q.value.trim();if(!prompt||active)return;const ctl=new AbortController();active=ctl;add('user',prompt);q.value='';send.disabled=true;const reply=add('assistant','Thinking…');status.textContent='Request in progress';try{const r=await fetch('/ask',{method:'POST',headers:{'Content-Type':'application/json'},credentials:'same-origin',body:JSON.stringify({prompt,fast:document.querySelector("#mode").value==="fast"}),signal:ctl.signal});const d=await r.json();if(active!==ctl)return;if(!r.ok||!d.ok||typeof d.result?.text!=='string')throw Error(d.error||'Request failed');reply.textContent=d.result.text;const meta=document.createElement('div');meta.className='meta';meta.textContent=(d.result.model||'Gemini')+(Number.isFinite(d.seconds)?' · '+d.seconds.toFixed(1)+' s':'');reply.append(meta);status.textContent=idle}catch(err){if(active!==ctl)return;reply.classList.add('error');reply.textContent='Unable to get an answer: '+(err.message||'Connection error');status.textContent='Check your connection or protected preview session.'}finally{if(active===ctl){active=null;send.disabled=false;chat.scrollTop=chat.scrollHeight}}};
q.addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing&&!/Android|iPhone|iPad/i.test(navigator.userAgent)){e.preventDefault();document.querySelector('#form').requestSubmit()}});
const Speech=window.SpeechRecognition||window.webkitSpeechRecognition;
if(!Speech){mic.disabled=true;mic.title='Voice input unavailable in this browser'}else{mic.onclick=()=>{if(recognition){recognition.stop();return}const r=new Speech();recognition=r;r.lang=navigator.language||'en-US';r.interimResults=false;r.onstart=()=>{mic.textContent='■';status.textContent='Listening…'};r.onresult=e=>{q.value=(q.value+' '+e.results[0][0].transcript).trim().slice(0,20000)};r.onerror=e=>{status.textContent='Voice input unavailable: '+e.error};r.onend=()=>{recognition=null;mic.textContent='🎙';if(status.textContent==='Listening…')status.textContent=idle};try{r.start()}catch(e){recognition=null;status.textContent='Microphone could not start'}}}
const help=document.querySelector('#install-help');
document.querySelector('#share').onclick=async()=>{const url=location.origin+'/';try{if(navigator.share){await navigator.share({title:'Beast',text:'The Beast of the Earth AI app. Access approval may be required.',url});return}await navigator.clipboard.writeText(url);status.textContent='App link copied. Recipients may need access approval.'}catch(e){if(e.name==='AbortError')return;help.hidden=false;help.textContent='Copy this app address (access approval may be required): '+url}};

function installed(){install.hidden=true;help.hidden=true}
if(matchMedia('(display-mode: standalone)').matches||navigator.standalone)installed();
window.addEventListener('beforeinstallprompt',e=>{e.preventDefault();installPrompt=e;install.hidden=false;help.hidden=true});
install.onclick=async()=>{if(installPrompt){try{await installPrompt.prompt();const choice=await installPrompt.userChoice;installPrompt=null;if(choice.outcome==='accepted'){installed();return}}catch(e){installPrompt=null}}help.hidden=false;help.textContent='Chrome has not supplied an installation prompt. Open this page in regular Chrome (not the ChatGPT browser), sign in if asked, and choose ⋮ → Add to Home screen → Install. If Install is not offered, reload the page once.'};
window.addEventListener('appinstalled',installed);
if('serviceWorker' in navigator&&location.protocol==='https:')navigator.serviceWorker.register('/api/chat?asset=sw',{scope:'/'}).catch(()=>{help.hidden=false;help.textContent='Chrome could not register the app. Make sure you are signed in and open this page in regular Chrome, not an in-app browser.'});
</script></body></html>"""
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
            prompt = json.loads(self.rfile.read(n))["prompt"]
            result = execute({"kind":"gemini","prompt":prompt})
        except (ValueError, KeyError, TypeError):
            result = {"ok":False,"error":"Invalid request"}
        self.send_response(200)
        self.send_header("Content-Type","application/json")
        self.send_header("Cache-Control","no-store")
        self.end_headers()
        self.wfile.write(json.dumps(result).encode())
if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1",8765),Handler).serve_forever()
