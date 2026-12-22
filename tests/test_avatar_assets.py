"""Guard the approved 5.1 artwork and the mapping shared with Eyes."""
import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
AVATAR = ROOT / "avatar"


class AvatarAssets(unittest.TestCase):
    def test_release_integrity(self):
        files = {}
        for line in (AVATAR / "SHA256SUMS").read_text().splitlines():
            digest, name = line.split("  ", 1)
            files[name] = digest
        self.assertEqual(set(files), {"index.html", "README.md", "ASSET-RIGHTS.md", "art/seasons.png",
                                      "art/festivals.png", "art/celebrations.png"} |
                         {f"art/{m}.png" for m in ("chill", "caring", "hyper", "sleepy", "playful")})
        for name, digest in files.items():
            with self.subTest(name=name):
                self.assertEqual(hashlib.sha256((AVATAR / name).read_bytes()).hexdigest(), digest)

    def test_mood_mapping(self):
        page = (AVATAR / "index.html").read_text(encoding="utf-8")
        reader = json.JSONDecoder()
        backgrounds, _ = reader.raw_decode(page.split("const photos=", 1)[1])
        self.assertEqual(backgrounds, [f"art/{m}.png" for m in
                         ("chill", "caring", "playful", "sleepy", "hyper")])
        mappings, _ = reader.raw_decode(page.split("const settings=", 1)[1])
        config = json.loads((ROOT / "eyes" / "mood_settings.json").read_text())
        for key in ("groups", "group_to_mood"):
            self.assertEqual(mappings[key], config[key])
