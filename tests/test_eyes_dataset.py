"""No real faces or dataset required. Actual decoder tests run when OpenCV is installed."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
import zlib

from eyes import check_dataset as checker


def fake_decoder(raw):
    if raw.startswith(b"valid:"):
        # Distinct deterministic grayscale byte patterns.
        value = int(raw[6:])
        return checker.Decoded((48, 48), bytes([value]) * 2304)
    if raw == b"small":
        return checker.Decoded((24, 24), b"\0" * 576)
    return None


def png(width, height, pixel):
    """A real synthetic grayscale PNG, containing no facial imagery."""
    def chunk(tag, payload):
        return (struct.pack(">I", len(payload)) + tag + payload
                + struct.pack(">I", zlib.crc32(tag + payload) & 0xffffffff))
    header = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    rows = (b"\0" + bytes([pixel]) * width) * height
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")


class DatasetAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name) / "dataset"
        self.root = self.base / "wrapper"
        for index, split in enumerate(checker.SPLITS):
            for n, label in enumerate(checker.CLASSES):
                self.put(split, label, "one.PNG", f"valid:{index * 20 + n}".encode())

    def put(self, split, label, name, raw):
        path = self.root / split / label / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        return path

    def scan(self, **kwargs):
        return checker.audit(self.base, fake_decoder, **kwargs)

    def test_full_valid_counts_and_matching_class_order(self):
        report, tiles = self.scan()
        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["expected_classes"], list(checker.CLASSES))
        self.assertEqual(report["scope"], "full")
        self.assertEqual(report["splits"]["train"]["total"]["valid"], 7)
        self.assertEqual(report["splits"]["test"]["total"]["checked"], 7)
        self.assertEqual(report["splits"]["test"]["largest_to_smallest_class_ratio"], 1)
        self.assertEqual(report["duplicates"]["cross_split_groups"], 0)
        self.assertFalse(any(tiles.values()))
        self.assertNotIn(str(self.root), json.dumps(report))
        self.assertNotIn("one.PNG", json.dumps(report))

    def test_missing_empty_unexpected_class_and_missing_split(self):
        sad = self.root / "train" / "sad" / "one.PNG"
        sad.unlink()
        (sad.parent).rmdir()
        (self.root / "train" / "fear" / "one.PNG").unlink()
        (self.root / "train" / "extra").mkdir()
        report, _ = self.scan()
        self.assertEqual(report["status"], "fail")
        self.assertIn("sad", report["splits"]["train"]["missing_classes"])
        self.assertEqual(report["splits"]["train"]["classes"]["fear"]["found"], 0)
        self.assertTrue(report["splits"]["train"]["unexpected_classes"])
        self.assertNotIn("extra", report["splits"]["train"]["unexpected_classes"])
        (self.root / "test").rename(self.root / "held-out")
        report, _ = self.scan()
        self.assertFalse(report["splits"]["test"]["present"])
        self.assertEqual(len(report["splits"]["test"]["missing_classes"]), 7)

    def test_corrupt_wrong_shape_and_oversized_images_reported(self):
        self.put("train", "happy", "bad.png", b"garbage")
        self.put("train", "happy", "nested/wrong.jpg", b"small")
        self.put("train", "happy", "large.png", b"x" * (checker.MAX_IMAGE_BYTES + 1))
        self.put("train", "happy", "unsupported.bmp", b"valid:99")
        report, _ = self.scan(details=True)
        c = report["splits"]["train"]["classes"]["happy"]
        self.assertEqual((c["found"], c["valid"], c["unreadable"], c["wrong_size"], c["oversized"], c["unsupported"]), (4, 1, 1, 1, 1, 1))
        self.assertEqual(c["observed_shapes"], {"24x24": 1, "48x48": 1})
        self.assertIn("train/happy/nested/wrong.jpg", report["examples"]["wrong_size"])
        self.assertEqual(report["status"], "fail")

    def test_exact_duplicate_cross_split_label_conflict_and_within_split(self):
        self.put("test", "angry", "cross.jpeg", b"valid:0")
        self.put("train", "happy", "conflict.png", b"valid:0")
        self.put("train", "neutral", "duplicate.png", b"valid:4")
        report, _ = self.scan()
        self.assertEqual(report["duplicates"], {"cross_split_groups": 1, "conflicting_label_groups": 1, "within_split_groups": 2})
        self.assertEqual(report["status"], "fail")
        self.assertNotIn("duplicate_examples", report)
        private, _ = self.scan(details=True)
        examples = private["duplicate_examples"]
        self.assertTrue(examples["cross_split"][0][0].startswith("train/"))
        self.assertEqual(examples["cross_split"][0][1], "test/angry/cross.jpeg")
        self.assertEqual(len(examples["conflicting_label"][0]), 2)
        self.assertEqual(len(examples["within_split"]), 2)

    def test_within_class_duplicate_is_warning_not_false_leak(self):
        self.put("train", "happy", "same.png", b"valid:3")
        report, _ = self.scan()
        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["duplicates"]["within_split_groups"], 1)
        self.assertTrue(report["warnings"])

    def test_sampling_is_deterministic_and_not_full_certification(self):
        for i in range(8):
            self.put("train", "happy", f"sample-{i}.png", f"valid:{50+i}".encode())
        a, tiles_a = self.scan(sample_per_class=3, seed=42, grid=True)
        b, tiles_b = self.scan(sample_per_class=3, seed=42, grid=True)
        self.assertEqual(a, b)
        self.assertEqual(tiles_a, tiles_b)
        self.assertEqual(a["status"], "sampled_pass")
        self.assertEqual(a["scope"], "sampled")
        c = a["splits"]["train"]["classes"]["happy"]
        self.assertEqual((c["found"], c["checked"]), (9, 3))
        self.assertEqual(len(tiles_a["happy"]), 3)
        self.assertTrue(a["warnings"])

    def test_layout_and_metadata_errors_are_clear(self):
        self.assertIsNone(checker.find_root(self.base / "missing"))
        self.assertEqual(checker.find_root(self.root), self.root)
        (self.base / "other" / "train").mkdir(parents=True)
        with self.assertRaises(checker.DatasetError):
            checker.find_root(self.base)
        contract = self.base / "wrong.json"
        contract.write_text('{"classes":["happy"],"input_size":48}', encoding="utf-8")
        with self.assertRaises(checker.DatasetError):
            checker.verify_contract(contract)
        self.assertEqual(checker.verify_contract()["input_size"], 48)

    def test_linked_inputs_never_decoded(self):
        outside = Path(self.temp.name) / "private.png"
        outside.write_bytes(b"valid:99")
        link = self.root / "train" / "happy" / "linked.png"
        try:
            link.symlink_to(outside)
        except OSError:
            self.skipTest("Symbolic links unavailable to this test account")
        report, _ = self.scan()
        self.assertEqual(report["splits"]["train"]["classes"]["happy"]["links"], 1)
        self.assertEqual(report["splits"]["train"]["classes"]["happy"]["found"], 1)
        self.assertEqual(report["status"], "fail")
        self.assertEqual(outside.read_bytes(), b"valid:99")

    def test_cli_reports_json_exit_codes_and_grid_opt_in(self):
        output = io.StringIO()
        with patch.object(checker, "opencv_decoder", return_value=fake_decoder), patch.object(checker, "save_grid") as grid:
            with contextlib.redirect_stdout(output):
                rc = checker.main(["--root", str(self.base), "--json"])
            self.assertEqual(rc, 0)
            self.assertEqual(json.loads(output.getvalue())["status"], "pass")
            grid.assert_not_called()
            output = io.StringIO()
            self.put("train", "happy", "broken.png", b"bad")
            with contextlib.redirect_stdout(output):
                rc = checker.main(["--root", str(self.base), "--json"])
            self.assertEqual(rc, 1)
            self.assertEqual(json.loads(output.getvalue())["status"], "fail")
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                rc = checker.main(["--root", str(self.base / "missing"), "--json"])
            self.assertEqual(rc, 2)
            self.assertEqual(json.loads(output.getvalue())["status"], "unavailable")
            output = io.StringIO()
            grid.return_value = True
            with contextlib.redirect_stdout(output):
                checker.main(["--root", str(self.base), "--json", "--grid"])
            grid.assert_called_once()
            self.assertTrue(json.loads(output.getvalue())["grid_saved"])

    @unittest.skipUnless(importlib.util.find_spec("cv2") and importlib.util.find_spec("numpy"), "OpenCV/NumPy not installed locally")
    def test_actual_opencv_decoding_and_local_grid(self):
        for index, split in enumerate(checker.SPLITS):
            for n, label in enumerate(checker.CLASSES):
                self.put(split, label, "one.PNG", png(48, 48, index * 20 + n))
        self.put("test", "happy", "same.png", png(48, 48, 3))
        self.put("test", "sad", "wrong.png", png(32, 32, 70))
        self.put("test", "fear", "corrupt.png", b"broken")
        report, tiles = checker.audit(self.root, checker.opencv_decoder(), grid=True)
        self.assertEqual(report["duplicates"]["cross_split_groups"], 1)
        self.assertEqual(report["splits"]["test"]["classes"]["sad"]["wrong_size"], 1)
        self.assertEqual(report["splits"]["test"]["classes"]["fear"]["unreadable"], 1)
        self.assertEqual(report["status"], "fail")
        out = self.base / "preview"
        self.assertTrue(checker.save_grid(tiles, out))
        self.assertTrue((out / "sample_grid.png").read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertFalse(any(out.glob(".sample-grid-*")))


if __name__ == "__main__":
    unittest.main()
