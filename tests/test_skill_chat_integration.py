"""Exercise the actual terminal loop with all external services replaced by stubs."""
import contextlib
import io
import os
from pathlib import Path
import runpy
import sys
from types import ModuleType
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
            "/skill news technology", "/skill missing", "hello", "quit",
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
        self.assertIn("Unknown skill.", transcript)
        self.assertIn("AI: stub reply", transcript)
        self.assertEqual(sent, ["hello"])


if __name__ == "__main__":
    unittest.main()

