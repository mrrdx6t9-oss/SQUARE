import io
import runpy
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch, Mock
import echo_voice as voice

ROOT = Path(__file__).resolve().parents[1]


class EchoTests(unittest.TestCase):
    def setup_profile(self, answers, existing=None):
        up = SimpleNamespace(clean_name=lambda name, *args: name, new_profile=lambda name: {})
        with patch.dict(sys.modules, lock=Mock(), user_profile=up), patch("sys.stdout", io.StringIO()), \
                patch("builtins.input", side_effect=answers):
            return runpy.run_path(str(ROOT / "vault/onboarding.py"))["run"]("Alex", existing)

    def test_signup(self):
        with patch.object(voice, "speak") as play:
            p = self.setup_profile(["bad", "preview 2", "2", "yes", "", "no"])
            self.assertEqual(play.call_args.args[0], "girl")
        self.assertEqual(p["settings"], {"echo": "girl", "echo_aloud": True})
        self.assertEqual(voice.variant(None), "boy")
        self.assertIsNone(self.setup_profile([EOFError()]))

    def test_settings(self):
        old = {"settings": {"echo": "girl", "autolock_minutes": 7}}
        p = self.setup_profile(["", "no", "", "no"], old)
        self.assertEqual(voice.variant(p), "girl")
        self.assertEqual(p["settings"]["autolock_minutes"], 7)
        self.assertNotIn("echo_aloud", old["settings"])

    def test_local_commands(self):
        with patch.object(sys, "platform", "win32"), patch("subprocess.run") as run:
            for style, gender in (("boy", "Male"), ("girl", "Female")):
                voice.speak(style, "<test> $private")
                call = run.call_args
                self.assertIn("Gender=" + gender, call.args[0][-1])
                self.assertNotIn("$private", call.args[0][-1])
                self.assertEqual(call.kwargs["input"], b"<test> $private")

    def test_change_and_mute(self):
        src = (ROOT / "brain/chat.py").read_text(encoding="utf-8")
        profile = {"settings": {"autolock_minutes": 7}}
        env = dict(session={"profile": profile, "user": {"email": "a@example.org"}},
                   echo_voice=voice, up=Mock(), get_reply=lambda text: "reply", ROOT=ROOT)
        exec(src[src.index("def echo_command"):src.index("def do_profile")], env)
        with patch.object(voice, "speak") as play, patch("sys.stdout", io.StringIO()), patch("webbrowser.open") as show:
            env["echo_command"]("echo", "girl")
            env["echo_command"]("echo", "open")
            self.assertTrue(show.call_args.args[0].endswith("?echo=girl"))
            env["answer"]("hi")
            play.assert_not_called()
            env["echo_command"]("voice", "on")
            env["answer"]("hi")
            play.assert_called_once_with("girl", "reply")
            env["up"].save.side_effect = OSError()
            env["echo_command"]("echo", "boy")
            self.assertEqual(voice.variant(profile), "girl")
            self.assertEqual(profile["settings"]["autolock_minutes"], 7)
