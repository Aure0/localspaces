import base64
import os
import sys
import tempfile

import _common

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8104
WEIGHTS = sys.argv[2] if len(sys.argv) > 2 else "yolov11n.pt"

_model = None


def get_model():
    global _model
    if _model is None:
        from ultralytics import YOLO
        print(f"[demo] Chargement des poids {WEIGHTS}…", flush=True)
        _model = YOLO(WEIGHTS)
    return _model


class Handler(_common.DemoHandler):
    title = "YOLOv11"
    description = "Détection et segmentation d'objets en local. Envoyez une image en base64."
    endpoint = "/api/run"
    example = '{"image_b64": "...", "format": "jpg"}'

    def handle(self, body: dict) -> dict:
        image_b64 = body.get("image_b64")
        if not image_b64:
            raise ValueError("champ 'image_b64' requis (image encodée en base64)")
        data = base64.b64decode(image_b64)
        suffix = "." + str(body.get("format") or "jpg")
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as fh:
            fh.write(data)
            path = fh.name
        try:
            results = get_model()(path, verbose=False)
            detections = []
            for r in results:
                names = r.names
                for box in r.boxes:
                    cls_id = int(box.cls[0])
                    detections.append({
                        "label": names.get(cls_id, str(cls_id)),
                        "confidence": round(float(box.conf[0]), 3),
                        "box": [round(float(v), 1) for v in box.xyxy[0]],
                    })
            return {"count": len(detections), "detections": detections}
        finally:
            os.unlink(path)


if __name__ == "__main__":
    _common.serve(Handler, PORT, f"YOLOv11 prêt sur http://127.0.0.1:{PORT}")
