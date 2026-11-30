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
        from transformers import AutoModelForTextToWaveform, AutoProcessor
        print(f"[demo] Chargement de {MODEL_PATH}…", flush=True)
        _processor = AutoProcessor.from_pretrained(MODEL_PATH)
        _model = AutoModelForTextToWaveform.from_pretrained(MODEL_PATH)
        _model.eval()
    return _model, _processor


def sampling_rate() -> int:
    try:
        return int(_model.config.audio_encoder.sampling_rate)
    except Exception:
        return 32000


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
        import numpy as np
        import torch
        inputs = processor(text=[prompt], return_tensors="pt")
        max_new_tokens = int(seconds * 50)
        with torch.no_grad():
            outputs = model.generate(**inputs, max_new_tokens=max_new_tokens, do_sample=True)
        wav = getattr(outputs, "audio_values", outputs)
        wav = wav[0]
        if hasattr(wav, "cpu"):
            wav = wav.cpu().float().numpy()
        wav = np.asarray(wav, dtype="float32")
        if wav.ndim == 2 and wav.shape[0] <= 2 and wav.shape[0] < wav.shape[1]:
            wav = wav.T
        sr = sampling_rate()
        import soundfile as sf
        buf = io.BytesIO()
        sf.write(buf, wav, sr, format="WAV")
        return {"audio_b64": base64.b64encode(buf.getvalue()).decode("ascii"), "format": "wav", "sample_rate": sr, "prompt": prompt}


if __name__ == "__main__":
    _common.serve(Handler, PORT, f"MusicGen prêt sur http://127.0.0.1:{PORT}")
