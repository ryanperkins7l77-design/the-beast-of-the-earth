import json
import struct
import unittest
from pwa_assets import asset
from live_chat import PAGE

class PWATests(unittest.TestCase):
    def test_manifest(self):
        mime, data = asset("manifest")
        manifest = json.loads(data)
        self.assertEqual(mime, "application/manifest+json")
        self.assertEqual(manifest["display"], "standalone")
        self.assertEqual(manifest["start_url"], "/")
        self.assertEqual({i["sizes"] for i in manifest["icons"]}, {"192x192","512x512"})
    def test_icons(self):
        for size in (192,512):
            mime, data = asset("icon"+str(size))
            self.assertEqual(mime,"image/png")
            self.assertEqual(data[:8],b"\x89PNG\r\n\x1a\n")
            self.assertEqual(struct.unpack(">II",data[16:24]),(size,size))
    def test_no_chat_cache(self):
        mime,data=asset("sw")
        self.assertIn("javascript",mime)
        self.assertNotIn(b"caches.open",data)
        self.assertIn(b"navigate",data)
    def test_ui_wiring(self):
        for marker in ('rel="manifest"', 'beforeinstallprompt', 'serviceWorker.register', 'id="clear"', 'id="voice"'):
            self.assertIn(marker,PAGE)
    def test_attachment_wiring(self):
        for marker in ('id="attach"', 'id="file"', 'id="removeAttachment"', 'picker.onchange', 'file.text()', 'handoffText(content)', 'content.length>16000', 'prompt.length>20000', 'JSON.stringify({prompt,mode})', 'clearAttachment();q.value'):
            self.assertIn(marker, PAGE)
        # The only permitted confirmation is the deliberate destructive unpair action.
        unpair = next(line for line in PAGE.splitlines() if "getElementById('unlinkInbox').onclick=" in line)
        self.assertIn("if(!confirm('Unpair this device?", unpair)
        self.assertIn("localStorage.removeItem(inboxTokenKey)", unpair)
        self.assertNotIn("confirm(", PAGE.replace(unpair, "", 1))
        self.assertNotIn("innerHTML", PAGE)
    def test_file_vault_wiring(self):
        for marker in ('id="savedPanel"', 'indexedDB.open', 'saveOriginal(file)', 'tx.oncomplete', 'MAX_TOTAL', 'downloadSaved', 'removeSaved', 'readForChat(record.blob', 'navigator.storage?.persist'):
            self.assertIn(marker, PAGE)
    def test_unknown_asset(self):
        self.assertIsNone(asset("invalid"))
if __name__ == "__main__":
    unittest.main()
