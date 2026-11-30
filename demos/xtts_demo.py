import base64
import os
import sys
import tempfile

import _common

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8103

_tts = None


def get_tts():
    global _tts
    if _tts is None:
        from TTS.api import TTS
        print("[demo] Chargement de XTTS v2…", flush=True)
        _tts = TTS(model_name="tts_models/multilingual/multi-dataset/xtts_v2", progress_bar=False)
    return _tts


class Handler(_common.DemoHandler):
    title = "XTTS v2"
    description = "TTS multilingue avec clonage de voix : fournissez un extrait audio (base64) comme voix de référence."
    endpoint = "/api/run"
    example = '{"text": "Bonjour !", "language": "fr", "speaker_b64": "..."}'

    def handle(self, body: dict) -> dict:
        text = body.get("text")
        if not text:
            raise ValueError("champ 'text' requis")
        speaker_b64 = body.get("speaker_b64")
        if not speaker_b64:
            raise ValueError("champ 'speaker_b64' requis : extrait audio (base64, wav/mp3) de la voix à cloner")
        speaker_wav = None
        out_path = None
        suffix = "." + str(body.get("speaker_format") or "wav").lstrip(".")
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as fh:
            fh.write(base64.b64decode(speaker_b64))
            speaker_wav = fh.name
        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as out:
                out_path = out.name
            get_tts().tts_to_file(
                text=text,
                speaker_wav=speaker_wav,
                language=body.get("language") or "fr",
                file_path=out_path,
            )
            with open(out_path, "rb") as fh:
                data = fh.read()
            return {"audio_b64": base64.b64encode(data).decode("ascii"), "format": "wav"}
        finally:
            if speaker_wav:
                os.unlink(speaker_wav)
            if out_path and os.path.exists(out_path):
                os.unlink(out_path)


if __name__ == "__main__":
    _common.serve(Handler, PORT, f"XTTS v2 prêt sur http://127.0.0.1:{PORT}")
