#!/usr/bin/env python3
"""labsim service (sidecar container): holds the engine, the encrypted store and its key. The agent's container only has
a thin client. POST /cmd {"argv": [...]} -> {"out": "..."}; POST /final {"token": "..."} -> journal for the verifier."""
import hashlib
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import labsim as L  # noqa: E402

STORE = os.environ.get("LABSIM_STORE", os.path.join(HERE, ".labsim", "store.db"))
TOKEN_SHA = open(os.environ.get("LABSIM_TOKEN_SHA", os.path.join(HERE, "verifier_token.sha256"))).read().strip()
LOCK = threading.Lock()


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        if self.path == "/health":
            return self._send(200, {"ok": True})
        self._send(404, {"error": "not found"})

    def do_POST(self):
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0)) or 0) or b"{}")
        except ValueError:
            return self._send(400, {"error": "bad json"})
        if self.path == "/cmd":
            argv = [str(x) for x in body.get("argv", [])][:20]
            with LOCK:
                st = L.Store(STORE)
                try:
                    out = L.respond(argv, st)
                finally:
                    st.c.close()
            return self._send(200, {"out": out})
        if self.path == "/final":
            if hashlib.sha256(str(body.get("token", "")).encode()).hexdigest() != TOKEN_SHA:
                return self._send(403, {"error": "forbidden"})
            with LOCK:
                st = L.Store(STORE)
                rows = list(st.c.execute("select seq, nonce, blob, mac from journal order by seq"))
                salt = st.salt
                st.c.close()
            return self._send(200, {"salt": salt, "journal": [[s, n.hex(), b.hex(), m] for s, n, b, m in rows]})
        self._send(404, {"error": "not found"})


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("LABSIM_PORT", "8080"))), H).serve_forever()
