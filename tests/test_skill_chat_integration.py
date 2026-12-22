"""Exercise the actual terminal loop with all external services replaced by stubs."""
import contextlib
import io
import os
from pathlib import Path
import runpy
import sys
import tempfile
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class TerminalIntegrationTests(unittest.TestCase):
    def test_skill_commands_do_not_call_gemini(self):
        sent = []
        llm = ModuleType("llm")
        for name in (
            "set_mode", "set_mood", "clear_pdf", "set_face_source", "follow_face",
            "set_user_name", "clear_conversation", "export_history", "import_history",
        ):
            setattr(llm, name, lambda *args, **kwargs: None)
        llm.get_mode = lambda: "friendly"
        llm.get_mood = lambda: None
        llm.get_pdf_name = lambda: None
        llm.load_pdf = lambda _: "stub PDF"
        def reply(text):
            sent.append(text)
            return "stub reply"
        llm.get_reply = reply
        login = ModuleType("google_login")
        login.check = lambda: (None, "none")
        memory = ModuleType("memory")
        memory.is_ready = lambda: False
        fake_modules = {
            "llm": llm, "google_login": login, "memory": memory,
            "user_profile": ModuleType("user_profile"), "onboarding": ModuleType("onboarding"),
            "lock": ModuleType("lock"),
        }
        output = io.StringIO()
        commands = [
            "/skills", "/skill time utc", "/skill weather Kolkata,IN",
            "/skill news technology", "/skill calendar connect", "/skill gmail inbox", "/skill missing", "hello", "quit",
        ]
        location = [{"name": "Kolkata", "country": "IN", "lat": 22.57, "lon": 88.36}]
        weather = {"main": {"temp": 22.5}, "weather": [{"description": "clear sky"}]}
        news = {"articles": [{"title": "Sample tech headline", "url": "https://example.org/news",
                             "source": {"name": "Example"}, "publishedAt": "2025-01-02T12:00:00Z"}]}
        with patch.dict(sys.modules, fake_modules), \
             patch.object(sys, "path", [str(ROOT / "brain"), *sys.path]), \
             patch.dict(os.environ, {"OPENWEATHER_API_KEY": "fake-key", "GNEWS_API_KEY": "fake-key"}), \
             patch("skills.weather.get_json", side_effect=[location, weather]), \
             patch("skills.news.get_json", return_value=news), \
             patch("builtins.input", side_effect=commands), \
             contextlib.redirect_stdout(output):
            runpy.run_path(str(ROOT / "brain" / "chat.py"), run_name="__main__")
        transcript = output.getvalue()
        self.assertIn("Available skills:", transcript)
        self.assertIn("Computer time:", transcript)
        self.assertIn("(UTC)", transcript)
        self.assertIn("Current weather — Kolkata, IN", transcript)
        self.assertIn("22.5 °C", transcript)
        self.assertIn("Sample tech headline", transcript)
        self.assertIn("Use /login and finish /setup", transcript)
        self.assertIn("Unknown skill.", transcript)
        self.assertIn("AI: stub reply", transcript)
        self.assertEqual(sent, ["hello"])

    def test_protected_terminal_private_skill_lock_and_logout(self):
        from skills import google_session as gs, spotify_session as ss
        sent = []
        user = {"email": "owner@example.com", "name": "Owner"}
        profile = {"name": "Owner", "protect": True, "passkey_hash": "fake-hash"}
        login_state = {"user": user}
        llm = ModuleType("llm")
        for name in (
            "set_mode", "set_mood", "clear_pdf", "set_face_source", "follow_face",
            "set_user_name", "clear_conversation", "export_history", "import_history",
        ):
            setattr(llm, name, lambda *args, **kwargs: None)
        llm.get_mode = lambda: "friendly"
        llm.get_mood = lambda: None
        llm.get_pdf_name = lambda: None
        llm.load_pdf = lambda _: "stub PDF"
        def reply(value):
            sent.append(value)
            return "stub reply"
        llm.get_reply = reply
        login = ModuleType("google_login")
        login.check = lambda: (login_state["user"], "")
        def logout():
            login_state["user"] = None
            return True
        login.logout = logout
        profiles = ModuleType("user_profile")
        profiles.load = lambda email: (profile, "")
        profiles.is_protected = lambda p: bool(p.get("protect") and p.get("passkey_hash"))
        profiles.get_autolock = lambda p: 10
        locks = ModuleType("lock")
        locks.ask_key_or_forgot = lambda *a, **k: ("ok", "mocked-passkey")
        locks.read_command = lambda prompt, seconds: input(prompt)
        locks.clear_screen = lambda: None
        memory = ModuleType("memory")
        memory.is_ready = lambda: False
        memory.is_enabled = lambda p: False
        memory.lock = lambda: None
        modules = {"llm": llm, "google_login": login, "user_profile": profiles, "lock": locks,
                   "onboarding": ModuleType("onboarding"), "memory": memory}
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        (Path(folder.name) / "SampleFile.txt").touch()
        commands = [
            "/skill calendar connect", "/skill calendar list",
            "/skill gmail connect read", "/skill gmail inbox",
            "/skill files connect drive", "/skill files drive Sample",
            "/skill files add " + folder.name, "ADD", "/skill files local sample",
            "/skill spotify connect", "/skill spotify now",
            "/lock", "/skill calendar list", "/skill gmail inbox", "/skill files drive Sample",
            "/skill files folders", "/skill spotify now",
            "/skill calendar connect", "/logout", "/skill calendar list",
            "hello", "quit",
        ]
        def consent(capability, email):
            self.assertEqual(email, user["email"])
            return SimpleNamespace(valid=True, token="fake-token",
                                   granted_scopes=[gs.SCOPES[capability]])
        def api(url, token, params=None, payload=None):
            if url == gs.IDENTITY_URL:
                return {"email": user["email"], "email_verified": True}
            if url == gs.CALENDAR_URL:
                return {"items": [{"summary": "Private calendar example", "start": {"date": "2030-01-01"}}]}
            if url == gs.GMAIL_URL:
                return {"messages": [{"id": "123abc"}]}
            if url == gs.GMAIL_URL + "/123abc":
                return {"id": "123abc", "payload": {"headers": [{"name": "Subject", "value": "Private email example"}]}}
            if url == gs.DRIVE_URL:
                return {"files": [{"name": "Drive sample", "mimeType": "application/pdf"}]}
            self.fail("Unexpected API call")
        output = io.StringIO()
        with patch.dict(sys.modules, modules), \
             patch.object(sys, "path", [str(ROOT / "brain"), *sys.path]), \
             patch("skills.google_session._browser_consent", side_effect=consent), \
             patch("skills.google_session._request_json", side_effect=api) as requests, \
             patch("skills.spotify_session.get_api_key", return_value="a" * 32), \
             patch("skills.spotify_session._browser_consent", return_value={
                 "access_token": "fake-music-token", "expires_in": 3600,
                 "scope": " ".join(ss.SCOPES), "token_type": "Bearer",
             }), \
             patch("skills.spotify_session._http", return_value={"item": {"name": "Sample music"}, "is_playing": True}) as music, \
             patch("builtins.input", side_effect=commands), contextlib.redirect_stdout(output):
            runpy.run_path(str(ROOT / "brain" / "chat.py"), run_name="__main__")
        transcript = output.getvalue()
        self.assertIn("Private calendar example", transcript)
        self.assertIn("Private email example", transcript)
        self.assertIn("LOCKED.", transcript)
        self.assertIn("Drive sample", transcript)
        self.assertIn("SampleFile.txt", transcript)
        self.assertIn("Sample music", transcript)
        self.assertIn("Connect this permission first: /skill files connect drive", transcript)
        self.assertIn("No folders selected", transcript)
        self.assertIn("Connect Spotify first", transcript)
        music.assert_called_once()
        self.assertIn("Connect this permission first: /skill calendar connect", transcript)
        self.assertIn("Connect this permission first: /skill gmail connect read", transcript)
        self.assertIn("Use /login and finish /setup", transcript)
        self.assertEqual(sent, ["hello"])
        self.assertEqual([call.args[0] for call in requests.call_args_list],
                         [gs.IDENTITY_URL, gs.CALENDAR_URL, gs.IDENTITY_URL, gs.GMAIL_URL,
                          gs.GMAIL_URL + "/123abc", gs.IDENTITY_URL, gs.DRIVE_URL, gs.IDENTITY_URL])


if __name__ == "__main__":
    unittest.main()

