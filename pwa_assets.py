"""Public PWA assets only. Never cache chat, authentication or API responses."""
import json
import struct
import zlib

def png_icon(size):
    # A high-contrast B, inset within the maskable safe area.
    pixels = bytearray()
    for y in range(size):
        pixels.append(0)
        for x in range(size):
            u, v = x / size, y / size
            stem = .32 <= u <= .41 and .24 <= v <= .76
            top = .40 <= u <= .58 and (.24 <= v <= .32 or .46 <= v <= .54)
            bottom = .40 <= u <= .59 and .68 <= v <= .76
            bowl1 = ((u-.53)/.16)**2 + ((v-.39)/.15)**2 <= 1 and ((u-.53)/.077)**2 + ((v-.39)/.075)**2 >= 1 and u >= .41
            bowl2 = ((u-.54)/.18)**2 + ((v-.60)/.16)**2 <= 1 and ((u-.54)/.09)**2 + ((v-.60)/.08)**2 >= 1 and u >= .41
            pixels.extend((244, 195, 91) if stem or top or bottom or bowl1 or bowl2 else (19, 29, 45))
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind+data)&0xffffffff)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB",size,size,8,2,0,0,0)) + chunk(b"IDAT",zlib.compress(pixels,9)) + chunk(b"IEND",b"")

MANIFEST = {
    "id": "/", "name": "The Beast of the Earth", "short_name": "Beast",
    "start_url": "/", "scope": "/", "display": "standalone",
    "background_color": "#131d2d", "theme_color": "#131d2d",
    "share_target": {"action": "/share-in", "method": "POST", "enctype": "multipart/form-data", "params": {"title": "title", "text": "text", "url": "url", "files": [{"name": "files", "accept": ["*/*", "image/*", "video/*", "audio/*", "text/*", "application/pdf", "application/json", "application/octet-stream"]}]}},
    "icons": [{"src":"/api/pwa?asset=icon"+str(s),"sizes":str(s)+"x"+str(s),"type":"image/png","purpose":"any maskable"} for s in (192,512)]
}
SW = """self.addEventListener('install',event=>event.waitUntil(self.skipWaiting()));
self.addEventListener('activate',event=>event.waitUntil(self.clients.claim()));
// Network-only: do not persist credentials, user prompts, chat or protected pages.

const SHARE_MAX_FILE=10*1024*1024, SHARE_MAX_TOTAL=100*1024*1024, SHARE_MAX_FILES=100;
function shareVault(){
 return new Promise((resolve,reject)=>{
  const req=indexedDB.open('beast-file-vault',1);
  req.onupgradeneeded=()=>{if(!req.result.objectStoreNames.contains('files'))req.result.createObjectStore('files',{keyPath:'id'});};
  req.onsuccess=()=>resolve(req.result);req.onerror=()=>reject(Error('storage'));req.onblocked=()=>reject(Error('storage'));
 });
}
async function storeShared(files){
 if(!files.length||files.length>SHARE_MAX_FILES||files.some(f=>f.size>SHARE_MAX_FILE))throw Error('too-large');
 const total=files.reduce((n,f)=>n+f.size,0);
 if(total>SHARE_MAX_TOTAL)throw Error('too-large');
 const db=await shareVault();
 try{await new Promise((resolve,reject)=>{
  const tx=db.transaction('files','readwrite'),store=tx.objectStore('files'),req=store.getAll();
  let failure='storage';
  req.onsuccess=()=>{try{
   const all=req.result;
   if(all.length+files.length>SHARE_MAX_FILES||all.reduce((n,r)=>n+r.size,0)+total>SHARE_MAX_TOTAL){failure='full';tx.abort();return;}
   for(const f of files)store.add({id:crypto.randomUUID(),name:f.name||'Shared file',size:f.size,savedAt:Date.now(),blob:f});
  }catch(e){try{tx.abort();}catch(ignore){}reject(Error('storage'));}};
  tx.oncomplete=resolve;tx.onabort=()=>reject(Error(failure));tx.onerror=()=>reject(Error('storage'));
 });}finally{db.close();}
}
async function receiveShare(request){
 let result='failed';
 try{
  const form=await request.formData(), files=form.getAll('files').filter(f=>typeof f!=='string'&&(f.name||f.size>0));
  const info=['title','text','url'].map(k=>form.get(k)).filter(v=>typeof v==='string'&&v.trim()).join(String.fromCharCode(10,10));
  if(info)files.unshift(new File([info],'Shared text and links.txt',{type:'text/plain'}));
  if(!files.length)result='empty';
  else{await storeShared(files);result='saved';}
 }catch(e){result=['too-large','full','storage'].includes(e.message)?e.message:'failed';}
 return Response.redirect(new URL('/?shared='+result,self.location.origin).href,303);
}

self.addEventListener('fetch',event=>{
 const url=new URL(event.request.url);
 if(url.origin===self.location.origin&&url.pathname==='/share-in'&&event.request.method==='POST'){event.respondWith(receiveShare(event.request));return;}
 if(event.request.mode!=='navigate'||event.request.method!=='GET')return;
 event.respondWith(fetch(event.request).catch(()=>new Response(
 '<!doctype html><meta name="viewport" content="width=device-width"><title>Beast offline</title><body style="font:system-ui;color:#eee;background:#131d2d;padding:24px"><h1>Beast is offline</h1><p>Reconnect to the internet and reload to continue.</p></body>',
 {status:503,headers:{'Content-Type':'text/html; charset=utf-8','Cache-Control':'no-store'}})));
});"""
def asset(name):
    if name == "manifest":
        return "application/manifest+json", json.dumps(MANIFEST).encode()
    if name in ("icon192","icon512"):
        return "image/png", png_icon(int(name[4:]))
    if name == "sw":
        return "application/javascript; charset=utf-8", SW.encode()
    return None
