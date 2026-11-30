import base64
import os
import sys
import tempfile

import _common

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8101
MODEL_PATH = sys.argv[2] if len(sys.argv) > 2 else "Systran/faster-whisper-small"

_model = None


def _cuda() -> bool:
    try:
        import torch
        return torch.cuda.is_available()
    except Exception:
        return False


def get_model():
    global _model
    if _model is None:
        from faster_whisper import WhisperModel
        device = "cuda" if _cuda() else "cpu"
        compute_type = "float16" if device == "cuda" else "int8"
        print(f"[demo] Chargement du modèle {MODEL_PATH} ({device})…", flush=True)
        _model = WhisperModel(MODEL_PATH, device=device, compute_type=compute_type)
    return _model


class Handler(_common.DemoHandler):
    title = "faster-whisper"
    description = "Transcription audio 100 % locale (speech-to-text). Envoyez un audio encodé en base64."
    endpoint = "/api/run"
    example = '{"audio_b64": "...", "language": "fr", "format": "wav"}'

    def handle(self, body: dict) -> dict:
        audio_b64 = body.get("audio_b64")
        if not audio_b64:
            raise ValueError("champ 'audio_b64' requis (audio encodé en base64)")
        data = base64.b64decode(audio_b64)
        suffix = "." + str(body.get("format") or "wav")
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as fh:
            fh.write(data)
            path = fh.name
        try:
            segments, info = get_model().transcribe(path, language=body.get("language") or None)
            text = " ".join(s.text for s in segments).strip()
            return {"text": text, "language": info.language, "duration_s": round(info.duration, 2)}
        finally:
            os.unlink(path)


if __name__ == "__main__":
    _common.serve(Handler, PORT, f"faster-whisper prêt sur http://127.0.0.1:{PORT}")
