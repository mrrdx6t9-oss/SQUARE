"""No account, network, user files or real chat content."""
import runpy
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
EMAIL = "demo@example.test"
CHAT = [{"role": "user", "text": "synthetic fixture"}]


class MemoryTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.profile = Mock(DATA_DIR=Path(folder.name))
        self.login = Mock()
        self.drive = Mock(DriveError=type("DriveError", (Exception,), {}))
        self.drive.download.return_value = None
        self.box = Mock()
        # Stand-in storage for dependency-free routing tests. Real AES tested separately.
        store = {}
        def put(key, value):
            data = str(len(store)).encode()
            store[key, data] = value
            return data
        self.box.encrypt_json.side_effect = put
        self.box.decrypt_json.side_effect = lambda k, b: store[k, b]
        modules = patch.dict(sys.modules, user_profile=self.profile, google_login=self.login,
                             drive_store=self.drive, crypto_box=self.box)
        modules.start()
        self.addCleanup(modules.stop)
        self.m = runpy.run_path(str(ROOT / "vault/memory.py"))["load"].__globals__
        self.m["_key"] = b"fixture"
        self.path = self.m["_local_path"](EMAIL)

    def test_local_only_and_lock(self):
        self.login.get_access_token.return_value = None
        self.m["save_local"](EMAIL, CHAT * 65)
        self.assertEqual(self.m["load"](EMAIL)[0], CHAT * 60)
        self.assertFalse(self.m["upload"](EMAIL)[0])
        self.login.get_access_token.assert_called_with(EMAIL)
        self.m["lock"]()
        self.assertFalse(self.m["save_local"](EMAIL, []))
        self.assertFalse(self.m["upload"](EMAIL)[0])
        self.assertFalse(self.drive.mock_calls)

    def test_restore_and_sync_then_conflict(self):
        def copy(stamp):
            return self.box.encrypt_json(b"fixture", {"saved":stamp, "messages":CHAT})
        self.drive.download.return_value = copy(1)
        self.assertEqual(self.m["load"](EMAIL)[0], CHAT)
        self.m["save_local"](EMAIL, CHAT * 2)
        self.assertTrue(self.m["upload"](EMAIL)[0])
        self.assertEqual(self.drive.upload.call_args.args[1], self.path.read_bytes())
        for remote in (copy(2), b"unreadable", None):
            self.drive.download.return_value = remote
            self.assertFalse(self.m["upload"](EMAIL)[0])
        self.drive.upload.assert_called_once()

    def test_invalid_local_and_failed_setup(self):
        self.path.parent.mkdir()
        self.path.write_bytes(b"invalid")
        with self.assertRaises(OSError):
            self.m["save_local"](EMAIL, CHAT)
        self.assertEqual(self.path.read_bytes(), b"invalid")
        profile = {}
        self.profile.save.side_effect = OSError()
        with self.assertRaises(OSError):
            self.m["create"](EMAIL, profile, "fixture")
        self.assertEqual(profile, {})
        self.assertFalse(self.m["is_ready"]())

    def test_original_encrypted_file_round_trip(self):
        try:
            import cryptography
        except ImportError:
            self.skipTest("cryptography not installed")
        with patch.dict(sys.modules, {"argon2.low_level":Mock()}):
            box = SimpleNamespace(**runpy.run_path(str(ROOT / "vault/crypto_box.py")))
        self.m.update(cb=box, _key=box.new_data_key())
        self.m["save_local"](EMAIL, CHAT)
        data = self.path.read_bytes()
        self.assertTrue(data.startswith(b"SQM1"))
        self.assertNotIn(b"synthetic fixture", data)
        self.assertTrue(self.m["upload"](EMAIL)[0])
        self.assertEqual(self.drive.upload.call_args.args[1], data)
        self.assertEqual(self.m["load"](EMAIL)[0], CHAT)

    def test_recovery_failed_commit_preserves_profile(self):
        import copy
        profile = {"memory":{"wrapped":{}, "recovery":{}}, "protect":True, "passkey_hash":"fixture"}
        before = copy.deepcopy(profile)
        self.profile.save.side_effect = OSError()
        with self.assertRaises(OSError):
            self.m["reset_with_recovery"](EMAIL, profile, "old", "pass", "new")
        self.assertEqual(profile, before)

    def test_recovery_file_round_trip(self):
        try:
            from cryptography.hazmat.primitives.kdf.argon2 import Argon2id
        except ImportError:
            self.skipTest("Argon2id provider unavailable")
        def derive(secret, salt, time_cost, memory_cost, parallelism, hash_len, type):
            return Argon2id(salt=salt, length=hash_len, iterations=time_cost,
                            lanes=parallelism, memory_cost=memory_cost).derive(secret)
        adapter = SimpleNamespace(Type=SimpleNamespace(ID=2), hash_secret_raw=derive)
        with patch.dict(sys.modules, {"argon2.low_level":adapter}):
            box = SimpleNamespace(**runpy.run_path(str(ROOT / "vault/crypto_box.py")))
        self.m["cb"] = box
        profile = {}
        self.m["create"](EMAIL, profile, "first fixture")
        old, new = self.m["new_recovery"](), self.m["new_recovery"]()
        self.m["add_recovery"](EMAIL, profile, old)
        self.m["save_local"](EMAIL, CHAT)
        original = self.path.read_bytes()
        self.m["lock"]()
        self.assertTrue(self.m["reset_with_recovery"](EMAIL, profile, old, "second fixture", new))
        self.assertTrue(self.m["check_recovery"](profile, new))
        self.assertTrue(self.m["open_key"](profile, "second fixture"))
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(self.m["load"](EMAIL)[0], CHAT)
