import cv2

_cascade = cv2.CascadeClassifier(
    cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
)
if _cascade.empty():
    raise SystemExit("Could not load the face detector file.")

SCALE = 0.5  # shrink the video a bit so detection is faster
WINDOW = "Eyes (press q to quit)"


def detect_faces(frame):
    """Return face boxes (x, y, w, h) in the original frame size, biggest first."""
    small = cv2.resize(frame, None, fx=SCALE, fy=SCALE)
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    gray = cv2.equalizeHist(gray)
    faces = _cascade.detectMultiScale(
        gray, scaleFactor=1.1, minNeighbors=6, minSize=(40, 40)
    )
    boxes = [
        (int(x / SCALE), int(y / SCALE), int(w / SCALE), int(h / SCALE))
        for (x, y, w, h) in faces
    ]
    boxes.sort(key=lambda b: b[2] * b[3], reverse=True)
    return boxes


def open_camera(index=0):
    """Open the webcam. Returns None if it can't be opened."""
    cap = cv2.VideoCapture(index, cv2.CAP_DSHOW)
    if not cap.isOpened():
        cap.release()
        cap = cv2.VideoCapture(index)
    if not cap.isOpened():
        cap.release()
        return None
    return cap


def run_test_window():
    cap = open_camera()
    if cap is None:
        print("Can't open the camera. Close other apps using it and check "
              "Windows Settings > Privacy > Camera.")
        return
    print("Camera ON. Press q in the video window to quit.")
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                print("Lost the camera feed.")
                break
            boxes = detect_faces(frame)
            for i, (x, y, w, h) in enumerate(boxes):
                color = (0, 255, 0) if i == 0 else (0, 180, 255)  # biggest face = green
                cv2.rectangle(frame, (x, y), (x + w, y + h), color, 2)
            cv2.putText(frame, f"Camera ON | Faces: {len(boxes)}", (10, 25),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
            cv2.imshow(WINDOW, frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break
            if cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
                break  # window closed with the X button
    finally:
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    run_test_window()