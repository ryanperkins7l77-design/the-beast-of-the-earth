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
    "icons": [{"src":"/api/pwa?asset=icon"+str(s),"sizes":str(s)+"x"+str(s),"type":"image/png","purpose":"any maskable"} for s in (192,512)]
}
SW = """self.addEventListener('install',event=>event.waitUntil(self.skipWaiting()));
self.addEventListener('activate',event=>event.waitUntil(self.clients.claim()));
// Network-only: do not persist credentials, user prompts, chat or protected pages.
self.addEventListener('fetch',event=>{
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
