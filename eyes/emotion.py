import json
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
MODEL_PATH = HERE / "models" / "emotion_model.onnx"
LABELS_PATH = HERE / "models" / "labels.json"
UNSURE_BELOW = 0.40  # under this confidence, we say "unsure" instead of guessing

if not MODEL_PATH.exists() or not LABELS_PATH.exists():
    raise SystemExit("Model files not found in eyes\\models. Finish Step 2.3 first.")

_meta = json.loads(LABELS_PATH.read_text())
CLASSES = _meta["classes"]
_net = cv2.dnn.readNetFromONNX(str(MODEL_PATH))


def crop_face(frame, box):
    """Cut the face out of a camera frame (BGR) and return a 48x48 grayscale image."""
    x, y, w, h = box
    H, W = frame.shape[:2]
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(W, x + w), min(H, y + h)
    face = frame[y0:y1, x0:x1]
    if face.size == 0:
        return None
    gray = cv2.cvtColor(face, cv2.COLOR_BGR2GRAY)
    return cv2.resize(gray, (48, 48), interpolation=cv2.INTER_AREA)


def predict_emotion(gray48):
    """gray48: 48x48 uint8 grayscale face. Returns a dict with the result."""
    x = gray48.astype(np.float32) / 255.0
    x = (x - _meta["mean"]) / _meta["std"]  # same math as the Colab training
    _net.setInput(x.reshape(1, 1, 48, 48))
    logits = _net.forward()[0]
    e = np.exp(logits - logits.max())
    probs = e / e.sum()
    i = int(probs.argmax())
    conf = float(probs[i])
    return {
        "label": CLASSES[i] if conf >= UNSURE_BELOW else "unsure",
        "top": CLASSES[i],
        "confidence": conf,
        "probs": {c: float(p) for c, p in zip(CLASSES, probs)},
    }