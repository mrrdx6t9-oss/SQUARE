"""Run original setup and terminal against isolated, disposable profiles."""
import contextlib
import io
import runpy
import sys
import tempfile
import unittest
from pathlib import Path
from types import ModuleType
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
USER = {"name": "Alex Example", "email": "alex@example.test"}


class SetupTests(unittest.TestCase):
    def setUp(self):
        contexts = contextlib.ExitStack()
        self.addCleanup(contexts.close)
        stack = contexts.enter_context
        self.folder = Path(stack(tempfile.TemporaryDirectory()))
        stack(patch.object(sys, "path", [str(ROOT), str(ROOT / "vault"), str(ROOT / "brain"), *sys.path]))
        self.login, self.lock, self.memory, llm = Mock(), Mock(), Mock(), Mock()
        self.login.check.return_value = (USER, "")
        self.lock.ask.return_value = True
        self.lock.ask_key_or_forgot.return_value = ("ok", "dummy")
        self.memory.is_ready.return_value = self.memory.is_enabled.return_value = False
        llm.get_mode.return_value = "friendly"
        llm.get_mood.return_value = llm.get_pdf_name.return_value = None
        hasher = Mock()
        hasher.hash.return_value = "placeholder"
        stack(patch.dict(sys.modules, llm=llm, lock=self.lock, memory=self.memory,
                         google_login=self.login, argon2=Mock(PasswordHasher=lambda: hasher)))
        self.up = ModuleType("user_profile")
        self.up.__dict__.update(runpy.run_path(str(ROOT / "vault/user_profile.py")))
        self.up.load.__globals__["PROFILES_DIR"] = self.folder
        sys.modules["user_profile"] = self.up
        sys.modules.pop("onboarding", None)
        self.out = stack(contextlib.redirect_stdout(io.StringIO()))

    def launch(self, answers=(), keys=(), args=("--vault-setup",)):
        with patch.object(sys, "argv", ["chat.py", *args]), \
                patch("builtins.input", side_effect=[*answers, "quit"]), \
                patch("getpass.getpass", side_effect=keys):
            runpy.run_path(str(ROOT / "brain/chat.py"), run_name="__main__")

    def test_first_profile_and_protected_edit(self):
        self.launch(["2", "yes", "Lex", "yes"], ["dummy-key"] * 2)
        profile, _ = self.up.load(USER["email"])
        self.assertEqual(profile["name"], "Lex")
        self.assertEqual(profile["settings"], {"echo":"girl", "echo_aloud":True})
        self.assertTrue(self.up.is_protected(profile))
        self.assertNotIn("dummy-key", self.out.getvalue() + self.up._path_for(USER["email"]).read_text())
        self.launch(["", "no", "", "no", "no"])
        self.assertEqual(self.up.load(USER["email"])[0], profile)
        self.lock.ask.assert_called_once()
        self.launch(["", "no", "Alex", "no", "yes"])
        self.assertFalse(self.up.load(USER["email"])[0]["protect"])

    def test_failed_passkey_and_cancel_do_not_replace_profile(self):
        self.up.save(USER["email"], dict(self.up.new_profile("Lex"), protect=True, passkey_hash="old"))
        before = self.up.load(USER["email"])
        self.launch(["1", "yes", "Changed", "yes"], ["a"] * 3)
        self.launch([EOFError()])
        self.lock.ask.return_value = False
        self.launch()
        self.assertEqual(self.up.load(USER["email"]), before)
        self.lock.ask_key_or_forgot.return_value = ("cancel", None)
        with self.assertRaises(SystemExit):
            self.launch()
        self.assertEqual(self.up.load(USER["email"]), before)

    def test_signed_out_wrong_flag_and_changed_account(self):
        self.launch(args=["--vault-setup", "extra"])
        self.login.check.return_value = (None, "none")
        self.launch()
        self.login.login.assert_not_called()
        self.login.check.side_effect = [(USER, ""), (dict(USER, email="new@example.test"), "")]
        self.launch(["1", "no", "", "no"])
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_memory_and_damaged_profile_block_setup(self):
        self.up.save(USER["email"], dict(self.up.new_profile("Lex"), memory={"enabled":True}))
        self.launch()
        self.assertIn("setup is paused", self.out.getvalue())
        path = self.up._path_for(USER["email"])
        path.write_text("{")
        self.launch()
        self.assertFalse(path.exists())
        self.assertEqual(path.with_suffix(".bad").read_text(), "{")
