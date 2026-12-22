import sys
import json
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "brain"))
from groq_provider import GroqProvider, MODEL
from providers import ProviderError


class GroqProviderTests(unittest.TestCase):
    def test_fixed_model_and_role_mapping(self):
        class Response:
            def __enter__(self):
                return self
            def __exit__(self, *args):
                pass
            def read(self, limit):
                return b'{"choices":[{"message":{"content":"example answer"}}]}'
        with patch("groq_provider.urlopen", return_value=Response()) as get:
            reply = GroqProvider("fixture").generate([{"role":"user","text":"first"},{"role":"model","text":"reply"},{"role":"user","text":"next"}], "Friendly")
            self.assertEqual(reply, "example answer")
            request = get.call_args.args[0]
            sent = json.loads(request.data)
            self.assertEqual(sent["model"], MODEL)
            self.assertEqual(sent["messages"][2]["role"], "assistant")
            self.assertEqual(sent["messages"][-1]["content"], "next")
            self.assertEqual(request.full_url, "https://api.groq.com/openai/v1/chat/completions")
    def test_quota_no_fallback(self):
        with patch("groq_provider.urlopen", side_effect=HTTPError("fixture",429,"secret detail",{},None)):
            with self.assertRaisesRegex(ProviderError,"quota"):
                GroqProvider("fixture").generate([{"role":"user","text":"hello"}],"Friendly")


if __name__ == "__main__":
    unittest.main()
