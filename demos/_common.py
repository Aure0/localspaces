import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def page(title: str, description: str, endpoint: str, example: str) -> str:
    return f"""<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} — LocalSpaces</title>
<style>
 body{{font-family:system-ui,-apple-system,sans-serif;background:#0b0e14;color:#e6e9f0;margin:0;display:flex;align-items:center;justify-content:center;min-height:100vh}}
 main{{max-width:680px;padding:2rem}}
 h1{{font-size:1.6rem;margin:.6rem 0 .4rem}}
 .card{{background:#141a26;border:1px solid #232c40;border-radius:12px;padding:1rem 1.25rem;margin-top:1rem}}
 code{{background:#0b0e14;padding:.15rem .4rem;border-radius:6px;color:#7ee0ff}}
 pre{{background:#0b0e14;border:1px solid #232c40;border-radius:8px;padding:.75rem;overflow:auto;color:#9fe8a9}}
 .badge{{display:inline-block;background:#1d2740;color:#8ab4ff;border-radius:999px;padding:.25rem .8rem;font-size:.8rem}}
</style>
</head>
<body>
<main>
 <span class="badge">LocalSpaces · démo 100 % locale</span>
 <h1>{title}</h1>
 <p>{description}</p>
 <div class="card"><b>API</b> — <code>POST {endpoint}</code></div>
 <pre>{example}</pre>
</main>
</body>
</html>"""


class DemoHandler(BaseHTTPRequestHandler):
    title = "Démo"
    description = ""
    endpoint = "/api/run"
    example = "{}"

    def _send(self, code: int, body, ctype: str = "application/json") -> None:
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        if self.path.startswith("/api/health"):
            self._send(200, json.dumps({"status": "ok", "service": self.title}))
        else:
            self._send(200, page(self.title, self.description, self.endpoint, self.example), "text/html; charset=utf-8")

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            body = json.loads(raw.decode("utf-8") or "{}")
        except Exception:
            self._send(400, json.dumps({"error": "JSON invalide"}))
            return
        try:
            result = self.handle(body)
            self._send(200, json.dumps(result, ensure_ascii=False))
        except Exception as exc:
            self._send(500, json.dumps({"error": str(exc)}, ensure_ascii=False))

    def handle(self, body: dict) -> dict:
        raise NotImplementedError

    def log_message(self, fmt, *args) -> None:
        print("[demo] " + fmt % args, flush=True)


def serve(handler_cls, port: int, startup_msg: str) -> None:
    print(startup_msg, flush=True)
    ThreadingHTTPServer(("127.0.0.1", port), handler_cls).serve_forever()
