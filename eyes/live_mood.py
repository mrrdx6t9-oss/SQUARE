import time

import cv2

if __package__:
    from .face_detect import detect_faces, open_camera
    from .emotion import crop_face, predict_emotion, CLASSES, ensure_ready, ModelError
else:
    from face_detect import detect_faces, open_camera
    from emotion import crop_face, predict_emotion, CLASSES, ensure_ready, ModelError

WINDOW = "Mood test (dev tool) - press q to quit"
GREEN = (0, 255, 0)
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)


def put(frame, text, org, scale=0.6, color=WHITE):
    """Text with a dark outline so it's readable on any background."""
    cv2.putText(frame, text, org, cv2.FONT_HERSHEY_SIMPLEX, scale, BLACK, 4)
    cv2.putText(frame, text, org, cv2.FONT_HERSHEY_SIMPLEX, scale, color, 1)


def draw_bars(frame, probs):
    x0, y0, bar_w, row_h = 10, 70, 120, 22
    for i, name in enumerate(CLASSES):
        p = probs[name] if probs else 0.0
        y = y0 + i * row_h
        put(frame, name, (x0, y + 12), 0.5)
        cv2.rectangle(frame, (x0 + 85, y), (x0 + 85 + bar_w, y + 14), (90, 90, 90), 1)
        cv2.rectangle(frame, (x0 + 85, y), (x0 + 85 + int(bar_w * p), y + 14), GREEN, -1)


def main():
    try:
        ensure_ready()
    except ModelError as exc:
        print(str(exc))
        return
    cap = open_camera()
    if cap is None:
        print("Can't open the camera. Close other apps using it and check "
              "Windows Settings > Privacy > Camera.")
        return
    print("Camera ON. Press q in the video window to quit.")
    fps, last = 0.0, time.time()
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                print("Lost the camera feed.")
                break

            probs = None
            boxes = detect_faces(frame)
            if boxes:
                face = crop_face(frame, boxes[0])  # biggest face only
                if face is not None:
                    r = predict_emotion(face)
                    probs = r["probs"]
                    x, y, w, h = boxes[0]
                    cv2.rectangle(frame, (x, y), (x + w, y + h), GREEN, 2)
                    if r["label"] == "unsure":
                        text = f"unsure (best guess: {r['top']} {r['confidence'] * 100:.0f}%)"
                    else:
                        text = f"{r['label']} {r['confidence'] * 100:.0f}%"
                    put(frame, text, (x, max(20, y - 8)), 0.7)
            else:
                put(frame, "No face", (10, 55), 0.6)

            now = time.time()
            fps = 0.9 * fps + 0.1 / max(now - last, 1e-6) if fps else 1.0 / max(now - last, 1e-6)
            last = now
            put(frame, f"Camera ON | DEV TEST | FPS: {fps:.0f}", (10, 25), 0.6)
            draw_bars(frame, probs)

            cv2.imshow(WINDOW, frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break
            if cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
                break  # window closed with the X button
    except ModelError as exc:
        print(str(exc))
    finally:
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()