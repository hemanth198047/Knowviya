"""TEST ONLY: speaks just enough of Ollama's HTTP API with canned replies. Not a model."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MODEL = "test-stub"
requests_seen: list[dict] = []


def reply_for(body: dict) -> str:
    schema = body.get("format") or {}
    properties = schema.get("properties", {})
    if "concepts" in properties:
        return json.dumps(
            {
                "concepts": [
                    {"name": "Photosynthesis", "definition": "Making food from light.", "source": 2,
                     "prerequisites": ["Chlorophyll", "Energy"]},
                    {"name": "Chlorophyll", "definition": "A light-absorbing pigment.", "source": 3,
                     "prerequisites": ["Photosynthesis"]},
                ]
            }
        )
    if "questions" in properties:
        return json.dumps(
            {
                "questions": [
                    {
                        "prompt": f"Stub question {n}: which option is marked right?",
                        "options": ["Right", "Wrong one", "Wrong two", "Wrong three"],
                        "answer": 0,
                        "explanation": f"Stub explanation {n}.",
                        "traps": ["", "Stub mix-up", "Stub mix-up", "Stub mix-up"],
                        "source": 1,
                    }
                    for n in (1, 2, 3)
                ]
            }
        )
    if "diagram" in properties:
        return json.dumps(
            {"diagram": 'flowchart TD\n  A["Light"] --> B["Chlorophyll"]\n  B --> C["Glucose"]', "caption": "Stub diagram."}
        )
    return "**Stub explanation** of the selection [S1]. A made-up label should vanish [S99].\n\nFor example, a stub example."


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self, payload: bytes):
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        self._send(json.dumps({"models": [{"name": MODEL}]}).encode())

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        requests_seen.append(body)
        text = reply_for(body)
        chunks = [text[i : i + 12] for i in range(0, len(text), 12)]
        self._send("".join(json.dumps({"message": {"content": c}}) + "\n" for c in chunks).encode())


def start(port: int = 0) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


if __name__ == "__main__":
    import sys

    start(int(sys.argv[1]))
    threading.Event().wait()
