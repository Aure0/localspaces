import base64
import io
import sys

import _common

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8107
MODEL_PATH = sys.argv[2] if len(sys.argv) > 2 else "facebook/musicgen-small"

_model = None
_processor = None


def get_model():
    global _model, _processor
    if _model is None:
        from transformers import AutoModelForCausalLM, AutoProcessor
        print(f"[demo] Chargement de {MODEL_PATH}…", flush=True)
        _processor = AutoProcessor.from_pretrained(MODEL_PATH)
        _model = AutoModelForCausalLM.from_pretrained(MODEL_PATH)
        _model.eval()
    return _model, _processor


class Handler(_common.DemoHandler):
    title = "MusicGen"
    description = "Génération de musique locale à partir d'une description textuelle. Renvoie un WAV en base64."
    endpoint = "/api/run"
    example = '{"prompt": "une mélodie de piano jazz calme", "seconds": 8}'

    def handle(self, body: dict) -> dict:
        prompt = body.get("prompt")
        if not prompt:
            raise ValueError("champ 'prompt' requis")
        seconds = max(1, min(int(body.get("seconds") or 8), 30))
        model, processor = get_model()
        import torch
        inputs = processor(text=[prompt], return_tensors="pt")
        max_new_tokens = int(seconds * 50)
        with torch.no_grad():
            audio = model.generate(**inputs, max_new_tokens=max_new_tokens)
        wav = audio[0].cpu().float()
        import soundfile as sf
        buf = io.BytesIO()
        sf.write(buf, wav.numpy(), 32000, format="WAV")
        return {"audio_b64": base64.b64encode(buf.getvalue()).decode("ascii"), "format": "wav", "sample_rate": 32000, "prompt": prompt}


if __name__ == "__main__":
    _common.serve(Handler, PORT, f"MusicGen prêt sur http://127.0.0.1:{PORT}")
