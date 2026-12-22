"""Offline Google boundary checks. Never access real account files or providers."""
import os
import runpy
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]


class VaultLoginTests(unittest.TestCase):
    def setUp(self):
        fake = {key: Mock() for key in (
            "requests", "google.auth.exceptions", "google.auth.transport.requests",
            "google.oauth2.credentials", "google_auth_oauthlib.flow")}
        fake["google.auth.exceptions"].RefreshError = type("Expired", (Exception,), {})
        with patch.dict(sys.modules, fake), patch.dict(os.environ):
            self.g = runpy.run_path(str(ROOT / "vault/google_login.py"))["login"].__globals__
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        self.g.update(DATA_DIR=root, TOKEN_FILE=root / "token", USER_FILE=root / "user",
                      CLIENT_FILE=root / "desktop.json")
        self.creds = Mock(valid=True, token="fake")
        self.creds.to_json.return_value = '{"fixture":true}'
        self.flow = self.g["InstalledAppFlow"].from_client_secrets_file.return_value
        self.flow.run_local_server.return_value = self.creds
        self.info = self.g["requests"].get.return_value.json
        self.info.return_value = {"email": "demo@example.test", "email_verified": True}
        self.g["Credentials"].from_authorized_user_file.return_value = self.creds

    def test_login_cache_and_local_logout(self):
        self.g["CLIENT_FILE"].touch()
        self.assertTrue(self.g["login"]()[0])
        args = self.flow.run_local_server.call_args.kwargs
        self.assertEqual((args["host"], args["port"], args["timeout_seconds"]), ("127.0.0.1", 0, 120))
        user, note = self.g["check"]()
        self.assertEqual(user["email"], "demo@example.test")
        self.assertEqual(note, "")
        self.assertTrue(self.g["logout"]())
        self.assertEqual(self.g["check"](), (None, "none"))

    def test_bad_config_and_cancel_are_private(self):
        self.assertFalse(self.g["login"]()[0])
        self.flow.run_local_server.assert_not_called()
        self.g["CLIENT_FILE"].touch()
        self.flow.run_local_server.side_effect = TimeoutError("private-token")
        ok, text = self.g["login"]()
        self.assertFalse(ok)
        self.assertNotIn("private-token", text)
        self.assertFalse(self.g["TOKEN_FILE"].exists())

    def test_verified_identity_required(self):
        self.g["CLIENT_FILE"].touch()
        for item in [{}, {"email":"bad"}, {"email":"x", "email_verified":"false"},
                     {"email":" ", "email_verified":True}]:
            self.info.return_value = item
            self.assertFalse(self.g["login"]()[0])
            self.assertFalse(self.g["TOKEN_FILE"].exists())
        self.info.return_value = {"email":"other@example.test","email_verified":True}
        self.assertFalse(self.g["reauthenticate"]("demo@example.test")[0])
        self.assertFalse(self.g["TOKEN_FILE"].exists())

    def test_refresh_failure_and_interrupted_account_change(self):
        self.g["CLIENT_FILE"].touch()
        self.assertTrue(self.g["login"]()[0])
        self.creds.valid = False
        self.creds.refresh.side_effect = self.g["RefreshError"]()
        self.assertEqual(self.g["check"](), (None, "expired"))
        self.creds.refresh.side_effect = OSError()
        self.assertEqual(self.g["check"]()[1], "offline")
        with patch.object(os, "replace", side_effect=OSError()):
            self.assertFalse(self.g["login"]()[0])
        self.assertIsNone(self.g["check"]()[0])

    def test_terminal_only_starts_login_with_exact_flag(self):
        import contextlib
        import io
        llm, login, memory = Mock(), Mock(), Mock()
        llm.get_mode.return_value = "friendly"
        llm.get_mood.return_value = llm.get_pdf_name.return_value = None
        memory.is_ready.return_value = False
        login.check.return_value = (None, "none")
        login.login.return_value = (False, "Cancelled")
        mods = dict(echo_voice=Mock(), llm=llm, google_login=login, memory=memory,
                    user_profile=Mock(), onboarding=Mock(), lock=Mock())
        for args in [[], ["--vault-login", "extra"], ["--vault-login"]]:
            with patch.dict(sys.modules, mods), patch.object(sys, "path", [str(ROOT / "brain"), *sys.path]), \
                    patch.object(sys, "argv", ["chat.py", *args]), \
                    patch("builtins.input", return_value="quit"), contextlib.redirect_stdout(io.StringIO()):
                runpy.run_path(str(ROOT / "brain/chat.py"), run_name="__main__")
            self.assertEqual(login.login.call_count, int(args == ["--vault-login"]))

    def test_drive_token_requires_verified_matching_account(self):
        self.g["CLIENT_FILE"].touch()
        self.assertTrue(self.g["login"]()[0])
        token = self.g["get_access_token"]
        self.assertEqual(token("Demo@example.test"), "fake")
        self.assertIsNone(token("other@example.test"))
        self.info.side_effect = OSError()
        self.assertIsNone(token("demo@example.test"))
