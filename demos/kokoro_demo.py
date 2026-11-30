import base64
import io
import sys

import _common

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8102

_pipes: dict = {}


def get_pipe(lang_code: str):
    if lang_code not in _pipes:
        from kokoro import KPipeline
        print(f"[demo] Chargement de Kokoro (lang={lang_code})…", flush=True)
        _pipes[lang_code] = KPipeline(lang_code=lang_code)
    return _pipes[lang_code]


class Handler(_common.DemoHandler):
    title = "Kokoro TTS"
    description = "Synthèse vocale locale et légère (82 M de paramètres). Renvoie un WAV en base64."
    endpoint = "/api/run"
    example = '{"text": "Bonjour, ceci est un test.", "lang": "f", "voice": "ff_siwis"}'

    def handle(self, body: dict) -> dict:
        text = body.get("text")
        if not text:
            raise ValueError("champ 'text' requis")
        lang_code = body.get("lang") or "f"
        voice = body.get("voice") or ("af_heart" if lang_code.startswith("a") else "ff_siwis")
        import soundfile as sf
        pipe = get_pipe(lang_code)
        buf = io.BytesIO()
        for _, _, audio in pipe(text, voice=voice):
            if hasattr(audio, "cpu"):
                audio = audio.cpu().numpy()
            sf.write(buf, audio, 24000, format="WAV")
            break
        return {"audio_b64": base64.b64encode(buf.getvalue()).decode("ascii"), "format": "wav", "sample_rate": 24000}


if __name__ == "__main__":
    _common.serve(Handler, PORT, f"Kokoro TTS prêt sur http://127.0.0.1:{PORT}")
