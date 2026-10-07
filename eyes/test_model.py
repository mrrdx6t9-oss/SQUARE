import json
import random
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
MODEL = HERE / "models" / "emotion_model.onnx"
LABELS = HERE / "models" / "labels.json"
TEST_DIR = HERE / "data" / "fer2013" / "test"
EXTS = {".jpg", ".jpeg", ".png"}


def load_model():
    meta = json.loads(LABELS.read_text())
    net = cv2.dnn.readNetFromONNX(str(MODEL))
    return net, meta


def predict(net, meta, gray48):
    """gray48: 48x48 uint8 grayscale image. Returns (label, probabilities)."""
    x = gray48.astype(np.float32) / 255.0
    x = (x - meta["mean"]) / meta["std"]
    net.setInput(x.reshape(1, 1, 48, 48))
    logits = net.forward()[0]
    e = np.exp(logits - logits.max())
    probs = e / e.sum()
    return meta["classes"][int(probs.argmax())], probs


def main():
    if not MODEL.exists() or not LABELS.exists():
        print("Model files not found in eyes\\models")
        return
    print("OpenCV:", cv2.__version__)
    net, meta = load_model()
    classes = meta["classes"]
    print("Classes:", classes, "\n")

    random.seed(1)
    right = total = 0
    for name in classes:
        folder = TEST_DIR / name
        files = [p for p in folder.iterdir() if p.suffix.lower() in EXTS]
        picks = random.sample(files, min(40, len(files)))
        ok = n = 0
        for p in picks:
            img = cv2.imread(str(p), cv2.IMREAD_GRAYSCALE)
            if img is None:
                continue
            if img.shape != (48, 48):
                img = cv2.resize(img, (48, 48))
            label, _ = predict(net, meta, img)
            ok += int(label == name)
            n += 1
        print(f"  {name:<10} {ok}/{n}  ({100 * ok / max(n, 1):.0f}%)")
        right += ok
        total += n
    print(f"\nOverall: {right}/{total} = {100 * right / max(total, 1):.1f}%")


if __name__ == "__main__":
    main()