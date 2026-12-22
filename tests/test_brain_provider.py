"""Offline regression tests for Brain Step 1; no real keys or network."""
import contextlib
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import ModuleType, SimpleNamespace as NS
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "brain"))
import providers
import llm
from modes import MODES
from moods import MOODS


class FakeProvider:
    def __init__(self):
        self.calls = []
        self.error = None
        self.response = "synthetic answer"
        self.deleted = []
        self.state = "ACTIVE"
        self.delete_error = False
        self.issued = 0

    def generate(self, messages, instruction, document=None):
        self.calls.append((messages, instruction, document))
        if self.error:
            raise self.error
        return self.response

    def upload_pdf(self, path):
        self.issued += 1
        return providers.Document(f"fake-{self.issued}", self.state, "https://invalid.example/", "application/pdf")

    def refresh_document(self, document):
        return document

    def delete_document(self, document):
        if self.delete_error:
            raise providers.ProviderError("Simulated deletion failure.")
        self.deleted.append(document.name)


class BrainProviderTests(unittest.TestCase):
    def setUp(self):
        llm.clear_conversation()
        llm._pdf_file = llm._pdf_name = None
        llm.set_mode("friendly")
        llm.set_mood("off")
        llm.set_user_name(None)
        llm._provider = None
        self.fake = FakeProvider()
        self.addCleanup(self.reset)

    def reset(self):
        llm._pdf_file = llm._pdf_name = llm._provider = None
        llm.clear_conversation()
        llm.set_mode("friendly")
        llm.set_mood("off")

    def test_import_and_clock_work_without_key_or_sdk(self):
        # The actual Brain imports without google, dotenv or a configured key.
        code = """
import sys
sys.modules['google'] = None
sys.modules['google.genai'] = None
sys.modules['dotenv'] = None
import llm
assert llm.set_mode('teacher')
assert llm.set_mood('caring')
llm.import_history([{'role':'user','text':'hello'},{'role':'model','text':'hi'}])
assert len(llm.export_history()) == 2
from skills import build_registry
result=build_registry().execute('time','utc')
assert result.ok
print(result.message)
"""
        env = dict(os.environ, PYTHONPATH=os.pathsep.join([str(ROOT / "brain"), str(ROOT)]), PYTHONUTF8="1")
        env.pop("GEMINI_API_KEY", None)
        result = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env,
                                capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Computer time:", result.stdout)

    def test_configuration_precedence_and_secret_repr(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".env").write_text("GEMINI_API_KEY=file-secret\n", encoding="utf-8")
            dotenv = ModuleType("dotenv")
            dotenv.dotenv_values = lambda _path: {"GEMINI_API_KEY": "file-secret", "GEMINI_MODEL": "file-model"}
            with patch.dict(sys.modules, {"dotenv": dotenv}), patch.dict(os.environ, {"GEMINI_API_KEY": "env-secret"}, clear=True):
                cfg = providers.read_config(root)
                self.assertEqual(cfg.api_key, "env-secret")
                self.assertEqual(cfg.model, "file-model")
                self.assertNotIn("env-secret", repr(cfg))
                self.assertNotIn("GEMINI_MODEL", os.environ)

    def test_missing_or_unknown_provider_is_actionable_and_no_client(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(providers.ProviderError, "GEMINI_API_KEY"):
                providers.read_config(Path(directory))
            with patch.dict(os.environ, {"SQUARE_AI_PROVIDER": "other-secret"}, clear=True):
                with self.assertRaises(providers.ProviderError) as caught:
                    providers.read_config(Path(directory))
                self.assertNotIn("other-secret", str(caught.exception))

    def test_status_does_not_open_client(self):
        cfg = providers.ProviderConfig("gemini", "fake-model", "private-key")
        with patch.object(providers, "read_config", return_value=cfg), patch.dict(providers.PROVIDERS, {"gemini": lambda _config: self.fail("client construction")}):
            status = providers.provider_status()
        self.assertTrue(status["configured"])
        self.assertIn("not verified", status["message"])
        self.assertNotIn("private-key", str(status))

    def test_lazy_provider_creation_and_recovery(self):
        with patch.object(llm, "create_provider", side_effect=[providers.ProviderError("Gemini is not configured."), self.fake]) as factory:
            self.assertEqual(factory.call_count, 0)
            self.assertTrue(llm.set_mode("teacher"))
            self.assertFalse(llm.get_reply_result("first")["ok"])
            self.assertEqual(llm.export_history(), [])
            self.assertEqual(llm.get_reply_result("second"), {"ok": True, "text": "synthetic answer"})
            self.assertEqual(llm.get_reply("third"), "synthetic answer")
            self.assertEqual(factory.call_count, 2)
        self.assertEqual(len(llm.export_history()), 4)

    def test_all_modes_and_moods_with_deferred_provider(self):
        llm._provider = self.fake
        for mode, instruction in MODES.items():
            for mood, tone in MOODS.items():
                self.assertTrue(llm.set_mode(mode))
                self.assertTrue(llm.set_mood(mood))
                self.assertTrue(llm.get_reply_result("hello")["ok"])
                prompt = self.fake.calls[-1][1]
                self.assertIn(instruction, prompt)
                self.assertIn(tone, prompt)

    def test_history_and_compatibility_after_failure(self):
        llm._provider = self.fake
        self.assertEqual(llm.get_reply("one"), "synthetic answer")
        self.fake.error = RuntimeError("PRIVATE_PROVIDER_BODY")
        result = llm.get_reply_result("two")
        self.assertFalse(result["ok"])
        self.assertNotIn("PRIVATE_PROVIDER_BODY", result["text"])
        self.assertEqual(len(llm.export_history()), 2)
        self.fake.error = None
        self.fake.response = ""
        self.assertFalse(llm.get_reply_result("blank")["ok"])
        self.assertEqual(len(llm.export_history()), 2)
        self.fake.response = "next"
        self.assertEqual(llm.get_reply("three"), "next")
        self.assertEqual([m["text"] for m in self.fake.calls[-1][0]], ["one", "synthetic answer", "three"])

    def test_pdf_adapter_drops_documents_and_tagged_turns(self):
        llm._provider = self.fake
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.pdf"
            path.write_bytes(b"%PDF-1.4\n% synthetic fixture")
            llm.get_reply("ordinary question")
            self.assertIn("Loaded", llm.load_pdf(str(path)))
            self.assertEqual(llm.get_mode(), "teacher")
            llm.get_reply("PDF private marker")
            self.assertIsNotNone(self.fake.calls[-1][2])
            self.assertNotIn("ordinary question", str(self.fake.calls[-1][0]))
            self.assertEqual(len(llm.export_history()), 2)
            self.assertTrue(llm.clear_pdf())
            self.assertEqual(self.fake.deleted, ["fake-1"])
            llm.get_reply("new normal message")
            self.assertNotIn("PDF private marker", str(self.fake.calls[-1][0]))
            self.assertNotIn("PDF private marker", str(llm.export_history()))

    def test_failed_pdf_cleanup_and_warning(self):
        llm._provider = self.fake
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.pdf"
            path.write_bytes(b"%PDF-1.4")
            self.fake.state = "FAILED"
            self.assertIn("Upload failed", llm.load_pdf(str(path)))
            self.assertEqual(self.fake.deleted, ["fake-1"])
            self.fake.state = "ACTIVE"
            llm.load_pdf(str(path))
            self.fake.delete_error = True
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertTrue(llm.clear_pdf())
            self.assertIn("remote deletion could not be verified", out.getvalue())
            self.assertIsNone(llm.get_pdf_name())

    def test_missing_sdk_reports_actionable_error(self):
        config = providers.ProviderConfig("gemini", "fake-model", "private-key")
        with patch.dict(sys.modules, {"google": None, "google.genai": None}):
            with self.assertRaisesRegex(providers.ProviderError, "dependencies are missing"):
                providers.GeminiProvider(config)

    def test_actual_workspace_bridge_returns_structured_results(self):
        from echo.desktop.legacy_bridge import perform
        request = {"kind": "brain", "text": "hello", "mode": "teacher", "mood": "caring"}
        with patch.dict(sys.modules, {"llm": llm}), patch.object(llm, "create_provider", return_value=self.fake):
            result = perform(request, ROOT)
            self.assertEqual(result, {"ok": True, "text": "synthetic answer"})
            self.assertIn(MODES["teacher"], self.fake.calls[-1][1])
            self.assertIn(MOODS["caring"], self.fake.calls[-1][1])
            self.fake.error = RuntimeError("PRIVATE_PROVIDER_BODY")
            result = perform(request, ROOT)
            self.assertFalse(result["ok"])
            self.assertNotIn("PRIVATE_PROVIDER_BODY", result["text"])

    def test_sdk_mapping_uses_explicit_key_and_sanitizes_errors(self):
        class Part:
            def __init__(self, **kwargs):
                self.__dict__.update(kwargs)

            @classmethod
            def from_bytes(cls, **kwargs):
                return cls(**kwargs)

            @classmethod
            def from_uri(cls, **kwargs):
                return cls(**kwargs)

        class APIError(Exception):
            code = 429

        calls = []
        def generate_content(**kwargs):
            calls.append(kwargs)
            if len(calls) == 2:
                raise APIError("SYNTHETIC_PRIVATE_KEY")
            return NS(text="sdk reply")

        google, sdk = ModuleType("google"), ModuleType("google.genai")
        sdk.types = NS(Content=lambda **kwargs: NS(**kwargs), Part=Part,
                       GenerateContentConfig=lambda **kwargs: NS(**kwargs),
                       HttpOptions=lambda **kwargs: NS(**kwargs))
        client_args = []
        def client(**kwargs):
            client_args.append(kwargs)
            return NS(models=NS(generate_content=generate_content))
        sdk.Client = client
        google.genai = sdk

        with patch.dict(sys.modules, {"google": google, "google.genai": sdk}):
            adapter = providers.GeminiProvider(providers.ProviderConfig("gemini", "selected-model", "SYNTHETIC_PRIVATE_KEY"))
            messages = [{"role": "user", "text": "question"}]
            self.assertEqual(adapter.generate(messages, "instructions"), "sdk reply")
            self.assertEqual(client_args[0]["api_key"], "SYNTHETIC_PRIVATE_KEY")
            self.assertFalse(client_args[0]["vertexai"])
            self.assertEqual(client_args[0]["http_options"].timeout, 30_000)
            self.assertEqual(calls[0]["model"], "selected-model")
            self.assertEqual(calls[0]["contents"][0].parts[0].text, "question")
            with self.assertRaisesRegex(providers.ProviderError, "rate-limited") as caught:
                adapter.generate(messages, "instructions")
            self.assertNotIn("SYNTHETIC_PRIVATE_KEY", str(caught.exception))
            doc = providers.InlinePDF(b"%PDF-1.4 synthetic")
            self.assertNotIn("synthetic", repr(doc))
            self.assertEqual(adapter.generate(messages, "instructions", doc), "sdk reply")
            part = calls[-1]["contents"][-1].parts[0]
            self.assertEqual(part.data, doc.data)
            self.assertEqual(part.mime_type, "application/pdf")
            self.assertEqual(calls[-1]["contents"][-1].parts[1].text, "question")


if __name__ == "__main__":
    unittest.main()
