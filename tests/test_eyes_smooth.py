import importlib
import sys
import unittest
from unittest.mock import Mock, patch

from eyes import live_expression


class SmoothTests(unittest.TestCase):
    def setUp(self):
        with patch.dict(sys.modules, {"eyes.face_detect": Mock()}):
            module = importlib.import_module("eyes.mood_engine")
            self.assertEqual(module.load_settings(), module.DEFAULTS)
            self.engine = module.MoodEngine(native=True)

    def sample(self, label, t):
        probs = {name: float(name == label) for name in live_expression.emotion.CLASSES}
        return self.engine.live_cue({"label": label, "probs": probs}, t)

    def test_hold_and_mapping(self):
        for label, mood in zip(["happy", "neutral", "fear"], ["playful", "chill", "caring"]):
            self.engine.live_cue(None, 0)
            for i in range(11):
                self.assertIsNone(self.sample(label, i / 2))
            self.assertEqual(self.sample(label, 5.5), mood)

    def test_uncertain_and_gaps_restart_hold(self):
        for i in range(11):
            self.sample("happy", i / 2)
        self.assertIsNone(self.sample("unsure", 5.5))
        self.assertIsNone(self.sample("happy", 6))
        self.assertIsNone(self.sample("happy", 11))
        self.assertEqual(len(self.engine._samples), 1)

    def test_no_face_and_multiple_clear_evidence(self):
        for boxes in [[], [1, 2]]:
            self.sample("neutral", 1)
            live_expression.estimate(None, lambda _: boxes, None, engine=self.engine)
            self.assertFalse(self.engine._samples)

    def test_weak_groups_never_apply(self):
        for i in range(30):
            probs = dict.fromkeys(live_expression.emotion.CLASSES, 0.)
            probs.update(happy=.42, neutral=.31, sad=.27)
            self.assertIsNone(self.engine.live_cue({"label": "happy", "probs": probs}, i / 2))
        self.assertLessEqual(len(self.engine._samples), 13)
