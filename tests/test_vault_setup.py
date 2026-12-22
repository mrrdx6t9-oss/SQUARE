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
        self.lock.read_command.side_effect = lambda prompt, seconds: input(prompt)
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

    def protected(self):
        self.up.save(USER["email"], dict(self.up.new_profile("Lex"), protect=True, passkey_hash="old"))

    def test_security_entry_and_idle_relock(self):
        self.protected()
        self.lock.read_command.side_effect = ["/autolock 241", "/autolock 1", None, "quit"]
        self.launch(args=["--vault-security"])
        self.assertEqual(self.lock.ask_key_or_forgot.call_count, 2)
        self.assertEqual(self.lock.clear_screen.call_count, 3)
        self.assertEqual(self.lock.read_command.call_args.args[1], 60)
        self.assertIn("Pending input discarded", self.out.getvalue())
        self.assertEqual(self.up.get_autolock(self.up.load(USER["email"])[0]), 1)

    def test_failed_timeout_save_keeps_protection(self):
        self.protected()
        with patch.object(self.up, "save", side_effect=OSError()):
            self.launch(["/autolock off", "/autolock"], args=["--vault-security"])
        self.assertNotIn("Auto-lock: off", self.out.getvalue())
        self.assertEqual(self.lock.read_command.call_count, 3)

    def test_change_passkey_and_account_mismatch(self):
        self.protected()
        self.memory.has_setup.return_value = False
        self.lock.ask_key.return_value = (True, "dummy-old")
        self.lock.ask_new_passkey.return_value = "dummy-new"
        self.login.check.side_effect = [(USER, ""), (USER, ""), (dict(USER,email="other@example.test"), "")]
        self.launch(["/passkey change"], args=["--vault-security"])
        self.assertEqual(self.up.load(USER["email"])[0]["passkey_hash"], "old")
        self.login.check.side_effect = None
        self.launch(["/passkey change"], args=["--vault-security"])
        self.assertEqual(self.up.load(USER["email"])[0]["passkey_hash"], "placeholder")
        self.assertNotIn("dummy-new", self.out.getvalue())

    def test_idle_reader_partial_input_expires_and_typing_resets_timer(self):
        read = runpy.run_path(str(ROOT / "vault/lock.py"))["read_command"]
        keyboard = Mock()
        with patch.dict(sys.modules, msvcrt=keyboard), patch.object(sys, "platform", "win32"), \
                patch.object(sys, "stdin", Mock(isatty=lambda: True)), patch("time.sleep"):
            keyboard.kbhit.side_effect = [True, False]
            keyboard.getwch.return_value = "x"
            with patch("time.monotonic", side_effect=[0, 1, 1, 2, 11]):
                self.assertIsNone(read(">", 10))
            keyboard.kbhit.side_effect = None
            keyboard.kbhit.return_value = True
            keyboard.getwch.side_effect = ["a", "\b", "b", "\r"]
            with patch("time.monotonic", side_effect=[0, 8, 8, 12, 12, 16, 16, 20, 20]):
                self.assertEqual(read(">", 10), "b")

    def test_retry_delay_persists_across_reloads(self):
        self.protected()
        ask = runpy.run_path(str(ROOT / "vault/lock.py"))["ask"]
        self.up.load.__globals__["_hasher"].verify.return_value = False
        with patch("getpass.getpass", return_value="dummy") as hidden, patch("time.time", return_value=100):
            for _ in range(2):
                self.assertFalse(ask(USER["email"], self.up.load(USER["email"])[0], block=False))
            self.assertEqual(hidden.call_count, 3)
            self.assertEqual(self.up.load(USER["email"])[0]["locked_until"], 130)

    def test_memory_entry_requires_protection_and_never_enables(self):
        self.launch(args=["--vault-memory"])
        self.memory.has_setup.assert_not_called()
        self.protected()
        self.memory.has_setup.return_value = False
        self.launch(args=["--vault-memory"])
        self.assertIn("Memory: not set up", self.out.getvalue())
        self.memory.create.assert_not_called()
        self.memory.forget.assert_not_called()

    def forgot(self):
        self.protected()
        self.lock.ask_key_or_forgot.side_effect = [("forgot", None), ("cancel", None)]
        self.lock.ask_new_passkey.return_value = "fixture-pass"
        self.lock.ask_hidden.return_value = "fixture"
        self.memory.has_recovery.return_value = True
        self.memory.new_recovery.return_value = "fixture-new"
        self.memory.check_recovery.return_value = True
        self.memory.same_recovery.return_value = True
        self.login.reauthenticate.return_value = (True, "Verified", "fixture-token")

    def test_recovery_entry_is_status_only(self):
        self.protected()
        self.launch(args=["--vault-recovery"])
        self.assertIn("Recovery key: YES", self.out.getvalue())
        self.memory.new_recovery.assert_not_called()
        self.memory.delete_everywhere.assert_not_called()

    def test_recovery_confirm_and_reset(self):
        self.forgot()
        self.launch(["r", ""], args=["--vault-recovery"])
        self.memory.reset_with_recovery.assert_called_once()
        self.memory.delete_everywhere.assert_not_called()
        self.assertIn("Passkey reset", self.out.getvalue())

    def test_unconfirmed_recovery_clears_display_and_cancels(self):
        self.forgot()
        with self.assertRaises(SystemExit):
            self.launch(["r", EOFError()], args=["--vault-recovery"])
        self.assertGreaterEqual(self.lock.clear_screen.call_count, 2)
        self.memory.reset_with_recovery.assert_not_called()

    def test_recovery_changed_account(self):
        self.forgot()
        self.login.check.side_effect = [(USER, ""), (dict(USER,email="other@example.test"), "")]
        with self.assertRaises(SystemExit):
            self.launch(["r", ""], args=["--vault-recovery"])
        self.memory.reset_with_recovery.assert_not_called()

    def test_wipe_cancellation_and_save_failure_never_delete(self):
        for confirm in ["cancel", "WIPE"]:
            self.forgot()
            with patch.object(self.up, "save", side_effect=OSError()) as save, self.assertRaises(SystemExit):
                self.launch(["w", "yes", confirm], args=["--vault-recovery"])
            self.assertEqual(save.call_count, int(confirm == "WIPE"))
            self.memory.delete_everywhere.assert_not_called()
            self.assertEqual(self.up.load(USER["email"])[0]["passkey_hash"], "old")

    def test_wipe_requires_same_account_and_new_passkey(self):
        for auth, key in [(False, "fixture"), (True, None)]:
            self.forgot()
            self.login.reauthenticate.return_value = (auth, "mock", "fixture" if auth else None)
            self.lock.ask_new_passkey.return_value = key
            with self.assertRaises(SystemExit):
                self.launch(["w", "yes"], args=["--vault-recovery"])
            self.memory.delete_everywhere.assert_not_called()

    def test_wipe_keeps_profile_protected_even_if_cleanup_fails(self):
        self.forgot()
        self.memory.delete_everywhere.side_effect = OSError()
        self.launch(["w", "yes", "WIPE"], args=["--vault-recovery"])
        self.memory.delete_everywhere.assert_called_once_with(USER["email"], "fixture-token")
        saved, _ = self.up.load(USER["email"])
        self.assertTrue(self.up.is_protected(saved))
        self.assertEqual(saved["passkey_hash"], "placeholder")
        self.assertIn("cleanup incomplete", self.out.getvalue())
