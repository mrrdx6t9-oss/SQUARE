"""One native Echo process per consent. Stdout carries fixed labels only."""
import os
import sys
import threading
import time
from pathlib import Path

if not __package__:
    # Support the desktop host's isolated (-I) interpreter.
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from eyes import emotion

LABELS = frozenset(emotion.CLASSES) | {"unsure"}
LIMIT = 30


def estimate(frame, detect, classifier, crop=emotion.crop_face):
    boxes = detect(frame)
    if not boxes:
        return "no-face"
    if len(boxes) != 1:
        return "multiple"
    face = crop(frame, boxes[0])
    if face is None:
        return "unsure"
    label = classifier.predict(face)["label"]
    return label if label in LABELS else "unsure"


def session(camera, detect, ready, authorize, emit, stop, deadline, clock=time.monotonic):
    classifier = ready()  # Includes an actual forward pass before any camera access.
    if stop.is_set() or clock() >= deadline or not authorize():
        return
    if stop.is_set() or clock() >= deadline:
        return
    cap = camera()
    if cap is None:
        emit("unavailable")
        return
    try:
        for _ in range(120):
            if stop.is_set() or clock() >= deadline:
                return
            ok, frame = cap.read()
            if not ok or frame is None:
                emit("unavailable")
                return
            if stop.is_set() or clock() >= deadline:
                return
            label = estimate(frame, detect, classifier)
            del frame
            if stop.is_set() or clock() >= deadline:
                return
            emit(label)
            if stop.wait(.25):
                return
    finally:
        cap.release()


def main():
    stop = threading.Event()
    deadline = time.monotonic() + LIMIT

    def abort():
        stop.set()
        # A blocked camera driver must not outlive a dead Electron parent.
        time.sleep(.5)
        os._exit(1)

    def emit(token):
        print(token, flush=True)

    def authorize():
        emit("ready")
        if os.read(0, 1) != b"G":
            return False

        def watch():
            try:
                os.read(0, 1)  # EOF, broken pipe or a protocol violation.
            finally:
                abort()

        threading.Thread(target=watch, daemon=True).start()
        return True

    timer = threading.Timer(LIMIT, abort)
    timer.daemon = True
    timer.start()
    try:
        from eyes.face_detect import open_camera, detect_faces
        session(open_camera, detect_faces, emotion.ensure_ready, authorize,
                emit, stop, deadline)
    except (Exception, SystemExit):
        emit("unavailable")


if __name__ == "__main__":
    main()
