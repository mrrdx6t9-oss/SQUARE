"""Local ONNX facial-expression estimate. Scores are not proof of someone's mood."""
from __future__ import annotations

from numbers import Integral
from pathlib import Path
import threading

if __package__:
    from .check_dataset import CLASSES as EXPECTED_CLASSES, SIZE, LABELS, DatasetError, verify_contract
else:  # Original direct scripts and brain/chat.py put eyes/ on sys.path.
    from check_dataset import CLASSES as EXPECTED_CLASSES, SIZE, LABELS, DatasetError, verify_contract

HERE = Path(__file__).resolve().parent
MODEL_PATH = HERE / "models" / "emotion_model.onnx"
LABELS_PATH = LABELS
CLASSES = list(EXPECTED_CLASSES)  # compatibility with the original visual test
UNSURE_BELOW = 0.40             # original threshold, not a calibrated probability


class ModelError(RuntimeError):
    """Safe local model, input or dependency error."""


def numpy_module():
    try:
        import numpy as np
        return np
    except (ImportError, OSError) as exc:
        raise ModelError("NumPy is unavailable. Install the original requirements in your venv.") from exc


def opencv_module():
    try:
        import cv2
        return cv2
    except (ImportError, OSError) as exc:
        raise ModelError("OpenCV is unavailable. Install the original requirements in your venv.") from exc


def prepare_tensor(gray48):
    """Exactly the original training/export contract: uint8 -> 1x1x48x48 float32."""
    np = numpy_module()
    if not isinstance(gray48, np.ndarray) or gray48.shape != (SIZE, SIZE) or gray48.dtype != np.uint8:
        raise ModelError("Expected one 48x48 uint8 grayscale image.")
    normalized = (gray48.astype(np.float32) / np.float32(255.0) - np.float32(0.5)) / np.float32(0.5)
    return np.ascontiguousarray(normalized.reshape(1, 1, SIZE, SIZE), dtype=np.float32)


def score_logits(logits):
    """Stable softmax; validate the actual ONNX batch/class shape and all values."""
    np = numpy_module()
    try:
        logits = np.asarray(logits)
    except (TypeError, ValueError) as exc:
        raise ModelError("Classifier returned invalid output.") from exc
    if logits.shape != (1, len(EXPECTED_CLASSES)) or logits.dtype.kind != "f" or not np.isfinite(logits).all():
        raise ModelError("Classifier returned invalid output. Expected seven finite logits.")
    values = logits[0].astype(np.float64)
    # Convert float32 network outputs before subtraction; no overflow/underflow
    # is allowed to turn an invalid output into an arbitrary expression label.
    with np.errstate(over="ignore", under="ignore", invalid="ignore"):
        exp = np.exp(values - values.max())
        probs = exp / exp.sum()
    if not np.isfinite(probs).all() or not np.isclose(float(probs.sum()), 1.0):
        raise ModelError("Classifier returned invalid scores.")
    i = int(probs.argmax())
    conf = float(probs[i])
    return {"label": EXPECTED_CLASSES[i] if conf >= UNSURE_BELOW else "unsure",
            "top": EXPECTED_CLASSES[i], "confidence": conf,
            "probs": {label: float(p) for label, p in zip(EXPECTED_CLASSES, probs)}}


def crop_face(frame, box):
    """Crop a clipped BGR camera box, preserving the original grayscale resize."""
    np = numpy_module()
    if (not isinstance(frame, np.ndarray) or frame.dtype != np.uint8 or frame.ndim != 3
            or frame.shape[2] != 3 or not frame.shape[0] or not frame.shape[1]):
        return None
    try:
        x, y, w, h = box
        if not all(isinstance(n, Integral) and not isinstance(n, (bool, np.bool_)) for n in (x, y, w, h)):
            return None
        x, y, w, h = map(int, (x, y, w, h))
    except (TypeError, ValueError):
        return None
    if w <= 0 or h <= 0:
        return None
    height, width = frame.shape[:2]
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(width, x + w), min(height, y + h)
    if x0 >= x1 or y0 >= y1:
        return None
    cv2 = opencv_module()
    try:
        gray = cv2.cvtColor(frame[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY)
        result = cv2.resize(gray, (SIZE, SIZE), interpolation=cv2.INTER_AREA)
    except Exception as exc:
        raise ModelError("Could not prepare the local face crop.") from exc
    if result.shape != (SIZE, SIZE) or result.dtype != np.uint8:
        raise ModelError("Could not prepare the local face crop.")
    return result


class ExpressionClassifier:
    """Own one OpenCV Net. setInput()/forward() are serialized across threads."""

    def __init__(self, net):
        self._net = net
        self._lock = threading.Lock()

    def predict(self, gray48):
        tensor = prepare_tensor(gray48)
        try:
            with self._lock:
                self._net.setInput(tensor)
                # Keep a private output copy while the lock protects the mutable Net.
                logits = numpy_module().array(self._net.forward(), copy=True)
        except Exception as exc:
            raise ModelError("Local ONNX inference failed. Check the model and OpenCV installation.") from exc
        return score_logits(logits)


def load_classifier(model_path=MODEL_PATH, labels_path=LABELS_PATH):
    """Validate metadata before loading the original local ONNX bytes."""
    try:
        verify_contract(Path(labels_path))
    except DatasetError as exc:
        raise ModelError(str(exc)) from exc
    model_path = Path(model_path)
    if not model_path.is_file():
        raise ModelError("Expression ONNX model is missing. Restore eyes/models/emotion_model.onnx.")
    numpy_module()
    cv2 = opencv_module()
    try:
        net = cv2.dnn.readNetFromONNX(str(model_path))
        if net.empty():
            raise ModelError("Expression ONNX model is empty.")
        # Explicit CPU inference; no remote provider, no GPU required.
        net.setPreferableBackend(cv2.dnn.DNN_BACKEND_OPENCV)
        net.setPreferableTarget(cv2.dnn.DNN_TARGET_CPU)
    except Exception as exc:
        raise ModelError("Could not load the local expression ONNX model.") from exc
    return ExpressionClassifier(net)


_cached = None
_cache_lock = threading.Lock()


def get_classifier():
    """Lazy shared model for original live_mood and mood_engine callers."""
    global _cached
    with _cache_lock:
        if _cached is None:
            _cached = load_classifier()
        return _cached


def predict_emotion(gray48):
    """Original public dictionary API; does not open the camera or save anything."""
    return get_classifier().predict(gray48)


def ensure_ready():
    """Probe a synthetic image before a caller acquires the camera."""
    classifier = get_classifier()
    np = numpy_module()
    classifier.predict(np.zeros((SIZE, SIZE), dtype=np.uint8))
    return classifier
