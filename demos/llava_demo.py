import json
import sys
import urllib.request

import _common

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8105
OLLAMA_URL = "http://127.0.0.1:11434"
MODEL = "llava"


class Handler(_common.DemoHandler):
    title = "LLaVA (via Ollama)"
    description = "Modèle vision-langage local : posez des questions sur une image (base64) ou un texte. Nécessite Ollama lancé."
    endpoint = "/api/run"
    example = '{"prompt": "Décris cette image", "image_b64": "..."}'

    def handle(self, body: dict) -> dict:
        prompt = body.get("prompt")
        if not prompt:
            raise ValueError("champ 'prompt' requis")
        payload = {"model": MODEL, "prompt": prompt, "stream": False}
        image_b64 = body.get("image_b64")
        if image_b64:
            payload["images"] = [image_b64]
        req = urllib.request.Request(
            f"{OLLAMA_URL}/api/generate",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=600) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise RuntimeError(f"Ollama a répondu {exc.code}: {exc.read().decode('utf-8', 'ignore')[:300]}. Lancez d'abord le projet Ollama.")
        return {"response": data.get("response", "")}


if __name__ == "__main__":
    _common.serve(Handler, PORT, f"LLaVA prêt sur http://127.0.0.1:{PORT} (Ollama requis sur {OLLAMA_URL})")
