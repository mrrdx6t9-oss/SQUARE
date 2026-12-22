"""Groq-only text provider for the desktop Echo conversation.
The legacy Gemini PDF and terminal providers are intentionally unchanged.
"""
import json
import os
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from providers import ProviderError, ROOT

MODEL = "openai/gpt-oss-120b"


def create_groq_provider():
    key = os.environ.get("GROQ_API_KEY", "").strip()
    if not key and (ROOT / ".env").is_file():
        try:
            from dotenv import dotenv_values
            key = (dotenv_values(ROOT / ".env").get("GROQ_API_KEY") or "").strip()
        except Exception:
            raise ProviderError("Could not read SQUARE's private .env. Install the Python requirements.") from None
    if not key:
        raise ProviderError("Groq is not configured. Set GROQ_API_KEY in SQUARE's private root .env file.")
    return GroqProvider(key)


class GroqProvider:
    def __init__(self, key):
        self._key = key

    def generate(self, messages, instruction, document=None):
        if document is not None:
            raise ProviderError("Groq text chat does not accept PDFs. Use the separate PDF Teacher.")
        contents = [{"role": "system", "content": instruction + "\nNever claim to see the user, access private files, browse current information, or perform actions. Mood is a presentation preference, not a diagnosis."}]
        contents.extend({"role": "assistant" if m["role"] == "model" else "user", "content": m["text"]} for m in messages)
        request = Request("https://api.groq.com/openai/v1/chat/completions",
                          data=json.dumps({"model": MODEL, "messages": contents, "max_completion_tokens": 2048,
                                           "reasoning_effort": "low"}).encode("utf-8"),
                          headers={"Authorization": "Bearer " + self._key, "Content-Type": "application/json"}, method="POST")
        try:
            with urlopen(request, timeout=25) as response:
                reply = json.loads(response.read(500000))["choices"][0]["message"]["content"]
            if not isinstance(reply, str) or not reply.strip():
                raise ProviderError("Groq returned no usable answer. Try again.")
            return reply.strip()[:6000]
        except HTTPError as exc:
            if exc.code == 429:
                raise ProviderError("Groq free-tier rate limit or quota reached. Try later.") from None
            if exc.code in (401, 403):
                raise ProviderError("Groq access denied. Check your private API key.") from None
            raise ProviderError("Groq is temporarily unavailable. Try again.") from None
        except ProviderError:
            raise
        except Exception:
            raise ProviderError("Groq could not respond. Check your connection or try again.") from None
