import importlib.util
import threading
import unittest
from unittest.mock import Mock
from eyes import live_expression as live


class LiveTests(unittest.TestCase):
    def setUp(self):
        self.stop = threading.Event()
        self.cap = Mock()
        self.cap.read.side_effect = [(True, object()), (False, None)]
        self.messages = []
        self.camera = Mock(return_value=self.cap)
        self.model = Mock()
        self.ready = Mock(return_value=self.model)

    def run_session(self, authorize=lambda: True, detect=lambda frame: []):
        live.session(self.camera, detect, self.ready, authorize,
                     self.messages.append, self.stop, 10, lambda: 1)

    def test_no_camera_before_successful_preflight_and_grant(self):
        self.run_session(lambda: False)
        self.ready.assert_called_once()
        self.ready.side_effect = live.emotion.ModelError("invalid")
        with self.assertRaises(live.emotion.ModelError):
            self.run_session()
        self.camera.assert_not_called()

    def test_cancel_during_preflight(self):
        self.ready.side_effect = self.stop.set
        self.run_session()
        self.camera.assert_not_called()

    def test_label_only_and_no_bystander_inference(self):
        crop = Mock(return_value=object())
        for boxes, expected in [([], "no-face"), ([1, 2], "multiple")]:
            self.assertEqual(live.estimate(None, lambda _: boxes, self.model, crop), expected)
        crop.assert_not_called()
        self.model.predict.return_value = {"label": "happy", "probs": {"private": 1}}
        self.assertEqual(live.estimate(None, lambda _: [1], self.model, crop), "happy")
        self.model.predict.return_value = {"label": "not-a-label"}
        self.assertEqual(live.estimate(None, lambda _: [1], self.model, crop), "unsure")
        crop.return_value = None
        self.assertEqual(live.estimate(None, lambda _: [1], self.model, crop), "unsure")

    def test_disconnect(self):
        self.run_session()
        self.assertEqual(self.messages, ["no-face", "unavailable"])
        self.cap.release.assert_called_once()

    def test_error_releases(self):
        with self.assertRaises(RuntimeError):
            self.run_session(detect=Mock(side_effect=RuntimeError))
        self.cap.release.assert_called_once()

    def test_cancel_drops_frame(self):
        def stop(_):
            self.stop.set()
            return []
        self.run_session(detect=stop)
        self.assertEqual(self.messages, [])
        self.cap.release.assert_called_once()

    @unittest.skipUnless(importlib.util.find_spec('cv2'), 'requires OpenCV')
    def test_real_model_synthetic_bgr_frame(self):
        import numpy as np
        from eyes.face_detect import detect_faces
        frame = np.zeros((200, 200, 3), dtype=np.uint8)
        classifier = live.emotion.ensure_ready()
        self.assertEqual(live.estimate(frame, detect_faces, classifier), 'no-face')
        self.assertIn(live.estimate(frame, lambda _: [(25, 25, 140, 140)], classifier),
                      live.LABELS)
