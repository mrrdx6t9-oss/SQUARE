"""Shared model contract and evaluation; real ONNX smoke test runs in CI."""
import contextlib
import importlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import threading
import time
import types
import unittest
from unittest.mock import patch, Mock

from eyes import check_dataset as dataset
from eyes import emotion
from eyes import test_model as evaluation

try:
    import numpy as np
except ImportError:
    np = None


class FakeNet:
    def __init__(self, logits=None):
        self.tensor = None
        self.logits = logits
        self.calls = 0

    def setInput(self, tensor):
        self.tensor = tensor.copy()

    def forward(self):
        self.calls += 1
        if self.logits is not None:
            return self.logits
        return np.array([[0, 0, 0, 8, 0, 0, 0]], dtype=np.float32)


@unittest.skipUnless(np is not None, "NumPy missing")
class ClassifierTests(unittest.TestCase):
    def test_tensor_matches_training_contract_and_rejects_invalid(self):
        img = np.zeros((48, 48), dtype=np.uint8)
        img[0, 0] = 255
        img[0, 1] = 128
        tensor = emotion.prepare_tensor(img)
        self.assertEqual(tensor.shape, (1, 1, 48, 48))
        self.assertEqual(tensor.dtype, np.float32)
        self.assertTrue(tensor.flags.c_contiguous)
        self.assertEqual(tensor[0, 0, 0, 0], 1.0)
        self.assertAlmostEqual(float(tensor[0, 0, 0, 1]), 128/255*2-1, places=6)
        self.assertEqual(tensor[0, 0, 1, 0], -1.0)
        self.assertEqual(img[0, 0], 255)
        for bad in (np.zeros((32, 32), np.uint8), img.astype(np.float32),
                    np.zeros((48, 48, 3), np.uint8), None, [[0]]):
            with self.assertRaises(emotion.ModelError):
                emotion.prepare_tensor(bad)

    def test_softmax_is_stable_and_preserves_original_unsure_threshold(self):
        scores = emotion.score_logits(np.array([[1000, -1000, 0, 0, 0, 0, 0]], np.float32))
        self.assertEqual(scores["top"], "angry")
        self.assertEqual(scores["label"], "angry")
        self.assertEqual(list(scores["probs"]), list(dataset.CLASSES))
        self.assertAlmostEqual(sum(scores["probs"].values()), 1.0)
        uncertain = emotion.score_logits(np.zeros((1, 7), np.float32))
        self.assertEqual(uncertain["label"], "unsure")
        self.assertAlmostEqual(uncertain["confidence"], 1/7)
        for bad in (np.zeros((1, 8), np.float32), np.zeros((7,), np.float32),
                    np.full((1, 7), np.nan), np.full((1, 7), np.inf),
                    np.zeros((1, 7), np.int32), [[1], [1, 2]]):
            with self.assertRaises(emotion.ModelError):
                emotion.score_logits(bad)

    def test_predict_uses_shared_tensor_and_compatible_result(self):
        net = FakeNet()
        c = emotion.ExpressionClassifier(net)
        result = c.predict(np.full((48, 48), 255, np.uint8))
        self.assertEqual(net.calls, 1)
        self.assertTrue(np.all(net.tensor == 1))
        self.assertEqual(result["label"], "happy")
        self.assertEqual(set(result), {"label", "top", "confidence", "probs"})

    def test_inference_failure_is_sanitized(self):
        net = FakeNet()
        net.forward = Mock(side_effect=RuntimeError("PRIVATE_LOCAL_PATH"))
        with self.assertRaises(emotion.ModelError) as exc:
            emotion.ExpressionClassifier(net).predict(np.zeros((48, 48), np.uint8))
        self.assertNotIn("PRIVATE_LOCAL_PATH", str(exc.exception))

    def test_net_input_forward_pair_serialized_across_threads(self):
        class ConcurrentNet(FakeNet):
            def forward(self):
                time.sleep(.01)
                value = int(self.tensor[0,0,0,0] > 0)
                logits = np.zeros((1, 7), np.float32)
                logits[0, value] = 8
                return logits
        c = emotion.ExpressionClassifier(ConcurrentNet())
        outputs = {}
        def run(name, value):
            outputs[name] = c.predict(np.full((48, 48), value, np.uint8))["top"]
        ts = [threading.Thread(target=run, args=("black", 0)),
              threading.Thread(target=run, args=("white", 255))]
        for t in ts: t.start()
        for t in ts: t.join()
        self.assertEqual(outputs, {"black":"angry", "white":"disgust"})

    def test_invalid_outside_crop_does_not_invoke_cv(self):
        frame = np.zeros((20, 30, 3), dtype=np.uint8)
        with patch.object(emotion, "opencv_module") as opencv:
            for box in ((-20, 0, 5, 5), (40, 0, 5, 5), (0, -20, 5, 5),
                        (0, 0, -3, 10), (1.5, 0, 6, 6), (True, 0, 6, 6), None):
                self.assertIsNone(emotion.crop_face(frame, box))
            self.assertIsNone(emotion.crop_face(np.zeros((20,30), np.uint8), (0,0,10,10)))
            opencv.assert_not_called()

    def test_lazy_loading_metadata_validation_and_missing_model(self):
        with tempfile.TemporaryDirectory() as t:
            missing = Path(t) / "missing.onnx"
            bad_meta = Path(t) / "labels.json"
            bad_meta.write_text('{"classes":["wrong"]}')
            with patch.object(emotion, "opencv_module") as cv:
                with self.assertRaisesRegex(emotion.ModelError, "metadata|labels"):
                    emotion.load_classifier(missing, bad_meta)
                with self.assertRaisesRegex(emotion.ModelError, "model is missing"):
                    emotion.load_classifier(missing, emotion.LABELS_PATH)
                cv.assert_not_called()
            c = emotion.ExpressionClassifier(FakeNet())
            with patch.object(emotion, "_cached", None), patch.object(emotion, "load_classifier", return_value=c) as load:
                self.assertIs(emotion.get_classifier(), c)
                self.assertEqual(emotion.predict_emotion(np.zeros((48,48), np.uint8))["top"], "happy")
                self.assertIs(emotion.ensure_ready(), c)
                load.assert_called_once()

    def test_model_loader_selects_cpu_and_handles_invalid_model(self):
        net = Mock()
        net.empty.return_value = False
        cv = Mock()
        cv.dnn.readNetFromONNX.return_value = net
        cv.dnn.DNN_BACKEND_OPENCV = 3
        cv.dnn.DNN_TARGET_CPU = 0
        with tempfile.TemporaryDirectory() as t:
            path = Path(t) / "model.onnx"
            path.write_bytes(b"synthetic placeholder")
            with patch.object(emotion, "opencv_module", return_value=cv):
                c = emotion.load_classifier(path, emotion.LABELS_PATH)
                self.assertIsInstance(c, emotion.ExpressionClassifier)
                cv.dnn.readNetFromONNX.assert_called_once_with(str(path))
                net.setPreferableBackend.assert_called_once_with(3)
                net.setPreferableTarget.assert_called_once_with(0)
                cv.dnn.readNetFromONNX.side_effect = RuntimeError("PRIVATE_FILE")
                with self.assertRaises(emotion.ModelError) as exc:
                    emotion.load_classifier(path, emotion.LABELS_PATH)
                self.assertNotIn("PRIVATE_FILE", str(exc.exception))

    def test_synthetic_smoke_does_not_claim_accuracy(self):
        c = emotion.ExpressionClassifier(FakeNet())
        report = evaluation.self_test(c)
        self.assertEqual(report["inputs"], 3)
        self.assertEqual(report["scope"], "synthetic_model_smoke_test")
        self.assertNotIn("top1_accuracy", report)

    def test_legacy_camera_preflight_refuses_to_open_when_model_unavailable(self):
        face = types.ModuleType("eyes.face_detect")
        face.detect_faces = Mock()
        face.open_camera = Mock()
        with patch.dict(sys.modules, {"eyes.face_detect":face,"cv2":types.ModuleType("cv2")}):
            # Reload only inside the isolated mock so the audit never opens a webcam.
            sys.modules.pop("eyes.mood_engine",None)
            sys.modules.pop("eyes.live_mood",None)
            mood = importlib.import_module("eyes.mood_engine")
            live = importlib.import_module("eyes.live_mood")
            try:
                with patch.object(mood, "ensure_ready", side_effect=emotion.ModelError("Model missing")):
                    ok, msg = mood.MoodEngine().start()
                    self.assertFalse(ok); self.assertIn("Model missing",msg)
                with patch.object(live, "ensure_ready", side_effect=emotion.ModelError("Model missing")):
                    with contextlib.redirect_stdout(io.StringIO()) as output:
                        live.main()
                    self.assertIn("Model missing",output.getvalue())
                face.open_camera.assert_not_called()
            finally:
                sys.modules.pop("eyes.mood_engine",None)
                sys.modules.pop("eyes.live_mood",None)


@unittest.skipUnless(np is not None, "NumPy missing")
class EvalTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "wrapper" / "fer"
        for split_num, split in enumerate(dataset.SPLITS):
            for i, label in enumerate(dataset.CLASSES):
                folder = self.root / split / label
                folder.mkdir(parents=True)
                (folder / "synthetic.png").write_bytes(bytes([split_num * 20 + i]))

    @staticmethod
    def decode(raw):
        return dataset.Decoded((48,48), raw[:1] * 2304) if len(raw)==1 else None

    def test_full_audit_then_evaluate_confusion_and_unsure_metrics(self):
        class Classifier:
            def predict(self, image):
                i = int(image[0,0])-20
                return {"top":dataset.CLASSES[i], "label": "unsure" if i==0 else dataset.CLASSES[i]}
        r = evaluation.evaluate(self.root.parent, Classifier(), self.decode, sample_per_class=None)
        self.assertEqual(r["status"], "pass")
        self.assertEqual(r["scope"], "full_test")
        self.assertEqual(r["evaluated"], 7)
        self.assertEqual(r["top1_accuracy"], 1)
        self.assertEqual(r["macro_class_accuracy"], 1)
        self.assertEqual(r["accepted"], 6)
        self.assertEqual(r["unsure"], 1)
        self.assertEqual(r["accepted_top1_accuracy"], 1)
        self.assertEqual(r["confusion_matrix"], [[int(i==j) for j in range(7)] for i in range(7)])
        self.assertNotIn(str(self.root),json.dumps(r))

    def test_audit_failure_does_not_compute_accuracy(self):
        (self.root / "test" / "angry" / "duplicate.png").write_bytes(b"\x00")
        c = Mock()
        r = evaluation.evaluate(self.root, c, self.decode)
        self.assertEqual(r["status"], "audit_failed")
        self.assertNotIn("top1_accuracy", r)
        c.predict.assert_not_called()

    def test_sampled_and_all_unsure_handled_without_fake_accuracy(self):
        class Classifier:
            def predict(self, _):
                return {"top":"happy", "label":"unsure"}
        r = evaluation.evaluate(self.root, Classifier(), self.decode, sample_per_class=1)
        self.assertEqual(r["scope"], "sampled_test")
        self.assertAlmostEqual(r["top1_accuracy"], 1/7)
        self.assertIsNone(r["accepted_top1_accuracy"])
        self.assertEqual(r["accepted"], 0)

    def test_cli_json_exit_codes(self):
        c = emotion.ExpressionClassifier(FakeNet())
        with patch.object(emotion, "get_classifier", return_value=c):
            with contextlib.redirect_stdout(io.StringIO()) as out:
                rc = evaluation.main(["--self-test","--json"])
            self.assertEqual(rc,0)
            self.assertEqual(json.loads(out.getvalue())["scope"],"synthetic_model_smoke_test")
        with patch.object(emotion, "get_classifier", side_effect=emotion.ModelError("Model missing")):
            with contextlib.redirect_stdout(io.StringIO()) as out:
                rc = evaluation.main(["--self-test","--json"])
            self.assertEqual(rc,2)
            self.assertEqual(json.loads(out.getvalue())["status"],"unavailable")


@unittest.skipUnless(np is not None and importlib.util.find_spec("cv2") and emotion.MODEL_PATH.is_file(),
                     "Actual OpenCV/ONNX binary unavailable in local snapshot")
class ActualModelTests(unittest.TestCase):
    def test_original_model_loads_and_runs_three_synthetic_inputs(self):
        classifier = emotion.load_classifier()
        report = evaluation.self_test(classifier)
        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["output_shape"],[1,7])
        gray = np.full((48,48),127,np.uint8)
        a,b = classifier.predict(gray),classifier.predict(gray)
        self.assertEqual(a["top"],b["top"])
        self.assertAlmostEqual(a["confidence"],b["confidence"],places=6)
        self.assertAlmostEqual(sum(a["probs"].values()),1.0,places=6)

    def test_opencv_crop_clamps_face_bbox_and_preserves_size(self):
        frame=np.full((20,30,3), 128, np.uint8)
        crop=emotion.crop_face(frame,(-3,-4,10,12))
        self.assertEqual(crop.shape,(48,48))
        self.assertEqual(crop.dtype,np.uint8)
        self.assertTrue(np.all(crop==128))


if __name__ == "__main__":
    unittest.main()
