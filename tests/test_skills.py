"""No API credentials, camera, or internet required."""
import unittest
from unittest.mock import patch

from skills import Skill, SkillInputError, SkillRegistry, build_registry, handle_skill_command


def identity(text):
    return text or "empty"


def fault(text):
    raise RuntimeError("private-error-detail")


class RegistryTests(unittest.TestCase):
    def setUp(self):
        self.registry = build_registry()

    def test_clock_and_list(self):
        self.assertEqual([s.name for s in self.registry.available()], ["calendar", "files", "gmail", "news", "spotify", "time", "weather"])
        result = self.registry.execute("TIME", "utc")
        self.assertTrue(result.ok)
        self.assertIn("(UTC)", result.message)
        self.assertIn("Computer time:", self.registry.execute("time", "local").message)
        self.assertIn("/skill time [local|utc]", handle_skill_command(self.registry, "skills"))

    def test_registration_validation(self):
        self.registry.register(Skill("echo", "Echo arguments", "echo <text>", identity))
        self.assertEqual(self.registry.execute("echo", "Hello SQUARE").message, "Hello SQUARE")
        with self.assertRaises(ValueError):
            self.registry.register(Skill("echo", "Duplicate", "echo", identity))
        with self.assertRaises(ValueError):
            self.registry.register(Skill("Bad Name", "Invalid", "invalid", identity))
        with self.assertRaises(TypeError):
            self.registry.register(Skill("bad", "Invalid", "bad", None))

    def test_invalid_and_unknown_input(self):
        self.assertEqual(self.registry.execute("unknown").status, "unknown_skill")
        self.assertEqual(self.registry.execute("time", "nonsense").status, "invalid_input")
        self.assertEqual(self.registry.execute("time", "x" * 4001).status, "invalid_input")
        self.assertIn("Usage:", handle_skill_command(self.registry, "skill", ""))
        self.assertIn("Usage:", handle_skill_command(self.registry, "skills", "invalid"))
        self.assertIsNone(handle_skill_command(self.registry, "mood", "chill"))

    def test_handler_failure_does_not_break_registry(self):
        self.registry.register(Skill("broken", "Broken demo", "broken", fault))
        with self.assertLogs("skills.core", level="WARNING") as logs:
            result = self.registry.execute("broken")
        self.assertEqual(result.status, "failed")
        self.assertNotIn("private-error-detail", result.message)
        self.assertNotIn("private-error-detail", " ".join(logs.output))
        self.assertTrue(self.registry.execute("time", "utc").ok)

    def test_bad_return_is_isolated(self):
        self.registry.register(Skill("bad", "Invalid result", "bad", lambda _: None))
        with self.assertLogs("skills.core"):
            self.assertEqual(self.registry.execute("bad").status, "failed")
        self.assertTrue(self.registry.execute("time").ok)

    def test_systemexit_is_isolated_but_keyboard_interrupt_is_not(self):
        def exit_skill(_):
            raise SystemExit(1)
        def interrupt(_):
            raise KeyboardInterrupt()
        self.registry.register(Skill("exit", "Exit demo", "exit", exit_skill))
        self.registry.register(Skill("interrupt", "Interrupt demo", "interrupt", interrupt))
        with self.assertLogs("skills.core"):
            self.assertEqual(self.registry.execute("exit").status, "failed")
        with self.assertRaises(KeyboardInterrupt):
            self.registry.execute("interrupt")

    def test_module_load_failure_is_isolated(self):
        with patch("skills.core.import_module", side_effect=ImportError("test private detail")):
            with self.assertLogs("skills.core") as logs:
                self.assertFalse(self.registry.load_module("skills.optional_test"))
        self.assertIn("skills.optional_test", self.registry.failed_modules)
        self.assertNotIn("test private detail", " ".join(logs.output))
        self.assertTrue(self.registry.execute("time").ok)
        self.assertIn("could not load", handle_skill_command(self.registry, "skills"))

    def test_cli_preserves_case_and_spaces(self):
        self.registry.register(Skill("echo", "Echo arguments", "echo <text>", identity))
        self.assertEqual(handle_skill_command(self.registry, "skill", "ECHO New Delhi  C:\\MyFile"), "New Delhi  C:\\MyFile")
        self.assertIn("Unknown skill", handle_skill_command(self.registry, "skill", "not-installed"))


if __name__ == "__main__":
    unittest.main()

