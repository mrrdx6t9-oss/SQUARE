import json
import threading
import time
from collections import deque
from pathlib import Path

if __package__:
    from .face_detect import detect_faces, open_camera
    from .emotion import crop_face, predict_emotion, ensure_ready, ModelError
else:
    from face_detect import detect_faces, open_camera
    from emotion import crop_face, predict_emotion, ensure_ready, ModelError

SETTINGS_PATH = Path(__file__).resolve().parent / "mood_settings.json"

DEFAULTS = {
    "check_per_second": 2,
    "average_seconds": 6,
    "hold_seconds": 4,
    "min_samples": 4,
    "min_group_probability": 0.5,
    "groups": {
        "positive": ["happy", "surprise"],
        "neutral": ["neutral"],
        "negative": ["angry", "sad", "fear", "disgust"],
    },
    "group_to_mood": {"positive": "playful", "neutral": "chill", "negative": "caring"},
}


def load_settings():
    settings = dict(DEFAULTS)
    if SETTINGS_PATH.exists():
        try:
            settings.update(json.loads(SETTINGS_PATH.read_text(encoding="utf-8-sig")))
        except json.JSONDecodeError as e:
            raise ValueError(f"mood_settings.json has a typo: {e}")
    return settings


class MoodEngine:
    """Reads the camera in the background and keeps a smoothed mood.
    Only the mood label is kept. No frames are saved anywhere."""

    def __init__(self, *, native=False):
        s = load_settings()
        if native:
            for key, low, high in (("check_per_second", 1, 4), ("average_seconds", 1, 12),
                                   ("hold_seconds", 1, 12), ("min_samples", 2, 48),
                                   ("min_group_probability", .5, 1)):
                if type(s[key]) not in (float, int) or not low <= s[key] <= high:
                    raise ValueError("Invalid native smoothing limits")
            if (type(s["min_samples"]) is not int or s["groups"] != DEFAULTS["groups"]
                    or s["group_to_mood"] != DEFAULTS["group_to_mood"]):
                raise ValueError("Invalid native mood mapping")
        self.interval = 1.0 / max(float(s["check_per_second"]), 0.2)
        self.average_seconds = float(s["average_seconds"])
        self.hold_seconds = float(s["hold_seconds"])
        self.min_samples = int(s["min_samples"])
        self.min_prob = float(s["min_group_probability"])
        self.groups = s["groups"]
        self.group_to_mood = s["group_to_mood"]

        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = None
        self._samples = deque()          # (time, {group: probability})
        self._group = None               # the current decided group
        self._pending = None             # a new group waiting to hold long enough
        self._pending_since = 0.0
        self._avg = {}
        self._error = None

    # ---------- public ----------
    def is_running(self):
        return self._thread is not None and self._thread.is_alive()

    def start(self):
        if self.is_running():
            return True, "Eyes are already on."
        try:
            ensure_ready()
        except ModelError as exc:
            return False, str(exc)
        cap = open_camera()
        if cap is None:
            return False, ("Can't open the camera. Close other apps using it (like live_mood.py) "
                           "and check Windows Settings > Privacy > Camera.")
        self._stop = threading.Event()
        self._samples.clear()
        with self._lock:
            self._group = self._pending = None
            self._pending_since = 0.0
            self._avg = {}
            self._error = None
        self._thread = threading.Thread(target=self._run, args=(cap,), daemon=True)
        self._thread.start()
        return True, "Eyes ON (your camera light should be on). My mood will follow yours in a few seconds."

    def stop(self):
        self._stop.set()
        t = self._thread
        if t is not None:
            t.join(timeout=3)
        self._thread = None
        self._samples.clear()
        with self._lock:
            self._group = self._pending = None
            self._pending_since = 0.0
            self._avg = {}

    def get_group(self):
        with self._lock:
            return self._group

    def get_mood(self):
        """The mood name for the brain, or None if not decided yet / eyes off."""
        if not self.is_running():
            return None
        with self._lock:
            group = self._group
        return self.group_to_mood.get(group) if group else None

    def status(self):
        with self._lock:
            group, pending, avg, err = self._group, self._pending, dict(self._avg), self._error
        run = "ON" if self.is_running() else "OFF"
        mood = self.group_to_mood.get(group) if group else None
        text = f"Eyes {run} | group: {group or 'not decided yet'} | mood: {mood or '-'}"
        if avg:
            text += " | " + "  ".join(f"{g} {p:.2f}" for g, p in avg.items())
        if pending:
            text += f" | switching to: {pending}"
        if err:
            text += f" | note: {err}"
        return text

    # ---------- worker thread ----------
    def _run(self, cap):
        last_sample, fails = 0.0, 0
        try:
            while not self._stop.is_set():
                if not cap.grab():
                    fails += 1
                    if fails > 40:
                        with self._lock:
                            self._error = "Lost the camera feed."
                        break
                    time.sleep(0.05)
                    continue
                fails = 0
                now = time.time()
                if now - last_sample < self.interval:
                    continue
                last_sample = now
                ok, frame = cap.retrieve()
                if not ok or frame is None:
                    continue
                self._process(frame, now)
        except Exception as e:
            with self._lock:
                self._error = f"Eyes stopped: {e}"
        finally:
            cap.release()

    def live_cue(self, prediction, now):
        """Single-worker adapter. Never start the background capture for Echo."""
        if (prediction is None or prediction["label"] == "unsure" or
                (self._samples and not 0 < now - self._samples[-1][0] <= 3 * self.interval)):
            self._samples.clear()
            self._pending = self._group = None
            self._avg = {}
            if prediction is None or prediction["label"] == "unsure":
                return None
        probs = prediction["probs"]
        grouped = {g: sum(probs[n] for n in names) for g, names in self.groups.items()}
        self._samples.append((now, grouped))
        while self._samples and now - self._samples[0][0] > self.average_seconds:
            self._samples.popleft()
        # A tied winner cannot establish a continuous lead.
        totals = [sum(row[g] for _, row in self._samples) for g in self.groups]
        if totals.count(max(totals)) > 1:
            self._pending = None
            return None
        self._decide(now)
        if self._group and self._group == max(self._avg, key=self._avg.get):
            if self._avg[self._group] >= self.min_prob:
                return self.group_to_mood[self._group]
        return None

    def _process(self, frame, now):
        boxes = detect_faces(frame)
        if boxes:
            face = crop_face(frame, boxes[0])  # biggest face only
            if face is not None:
                probs = predict_emotion(face)["probs"]
                gp = {g: sum(probs.get(n, 0.0) for n in names) for g, names in self.groups.items()}
                self._samples.append((now, gp))
        while self._samples and now - self._samples[0][0] > self.average_seconds:
            self._samples.popleft()
        self._decide(now)

    def _decide(self, now):
        n = len(self._samples)
        if n < self.min_samples:
            with self._lock:
                self._avg = {}
            return
        avg = {g: sum(s[1][g] for s in self._samples) / n for g in self.groups}
        best = max(avg, key=avg.get)
        candidate = best if avg[best] >= self.min_prob else None
        with self._lock:
            self._avg = avg
            if candidate is None or candidate == self._group:
                self._pending, self._pending_since = None, 0.0
                return
            if candidate != self._pending:
                self._pending, self._pending_since = candidate, now
                return
            if now - self._pending_since >= self.hold_seconds:
                self._group, self._pending, self._pending_since = candidate, None, 0.0


if __name__ == "__main__":
    # quick test without the chat: prints the status every second. Ctrl+C to stop.
    engine = MoodEngine()
    ok, msg = engine.start()
    print(msg)
    if ok:
        try:
            while True:
                time.sleep(1)
                print(engine.status())
        except KeyboardInterrupt:
            pass
        finally:
            engine.stop()
            print("Camera released.")