"""Private, lazy AI provider boundary for SQUARE's shared Python Brain.

No SDK is imported and no client is created until an AI operation is requested.
The provider receives ordinary conversation records, not Vault or skill objects.
"""
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol
import os

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODEL = "gemini-3.5-flash"
REQUEST_TIMEOUT_MS = 30_000


class ProviderError(RuntimeError):
    """A user-facing error containing only a fixed, safe explanation."""


@dataclass(frozen=True)
class ProviderConfig:
    provider: str
    model: str
    api_key: str = field(repr=False)


@dataclass(frozen=True)
class Document:
    name: str
    state: str
    uri: str
    mime_type: str


@dataclass(frozen=True)
class InlinePDF:
    """Native Teacher's session-scoped bytes; no Files API resource is created."""
    data: bytes = field(repr=False)
    mime_type: str = "application/pdf"


class AIProvider(Protocol):
    """Implement this interface to add another explicitly selected provider."""
    def generate(self, messages: list[dict], instruction: str,
                 document: Document | InlinePDF | None = None) -> str: ...
    def upload_pdf(self, path: Path) -> Document: ...
    def refresh_document(self, document: Document) -> Document: ...
    def delete_document(self, document: Document) -> None: ...


def read_config(root: Path = ROOT) -> ProviderConfig:
    """Process environment takes precedence over the private root .env file."""
    values = {}
    env_file = root / ".env"
    if env_file.is_file():
        try:
            from dotenv import dotenv_values
            values = dotenv_values(env_file)
        except ImportError:
            raise ProviderError("Install SQUARE's Python requirements to read the local .env file.") from None
        except Exception:
            raise ProviderError("Could not read SQUARE's local .env configuration.") from None

    def setting(name, default=""):
        return (os.environ.get(name, values.get(name, default)) or "").strip()

    provider = setting("SQUARE_AI_PROVIDER", "gemini").lower()
    if provider != "gemini":
        raise ProviderError("Selected AI provider is not supported. Use SQUARE_AI_PROVIDER=gemini.")
    key = setting("GEMINI_API_KEY")
    if not key:
        raise ProviderError("Gemini is not configured. Set GEMINI_API_KEY in SQUARE's private .env file.")
    model = setting("GEMINI_MODEL", DEFAULT_MODEL) or DEFAULT_MODEL
    return ProviderConfig(provider, model, key)


def provider_status() -> dict:
    """Configuration-only check; never constructs a client or contacts a provider."""
    try:
        config = read_config()
        return {"configured": True, "provider": config.provider,
                "message": "Gemini configuration found. Live model and API access are not verified."}
    except ProviderError as exc:
        return {"configured": False, "message": str(exc)}


def _safe_failure(exc: Exception) -> ProviderError:
    # Never include exception strings, response bodies, paths, API keys, or prompts.
    code = getattr(exc, "code", None)
    if code in (401, 403):
        message = "Gemini access was denied. Check your local API key and project permissions."
    elif code == 404:
        message = "Gemini model or resource was not found. Check GEMINI_MODEL and provider access."
    elif code == 429:
        message = "Gemini is rate-limited or out of quota. Try again later."
    elif code == 400:
        message = "Gemini rejected the request. Check the model and supported input."
    elif isinstance(exc, TimeoutError) or "timeout" in type(exc).__name__.lower():
        message = "Gemini timed out. Try again."
    elif isinstance(code, int) and code >= 500:
        message = "Gemini is temporarily unavailable. Try again later."
    else:
        message = "Gemini could not complete the request. Check your connection and local setup."
    return ProviderError(message)


class GeminiProvider:
    def __init__(self, config: ProviderConfig):
        try:
            from google import genai
            from google.genai import types
        except ImportError:
            raise ProviderError("Gemini dependencies are missing. Install SQUARE's Python requirements.") from None
        self._types = types
        self._model = config.model
        try:
            self._client = genai.Client(
                api_key=config.api_key, vertexai=False,
                http_options=types.HttpOptions(timeout=REQUEST_TIMEOUT_MS),
            )
        except Exception as exc:
            raise _safe_failure(exc) from None

    def generate(self, messages, instruction, document=None):
        try:
            types = self._types
            contents = [
                types.Content(role=m["role"], parts=[types.Part(text=m["text"])])
                for m in messages
            ]
            if document:
                latest = contents[-1]
                pdf_part = (types.Part.from_bytes(data=document.data, mime_type=document.mime_type)
                            if isinstance(document, InlinePDF) else
                            types.Part.from_uri(file_uri=document.uri, mime_type=document.mime_type))
                contents[-1] = types.Content(role="user", parts=[pdf_part, *latest.parts])
            result = self._client.models.generate_content(
                model=self._model, contents=contents,
                config=types.GenerateContentConfig(system_instruction=instruction),
            )
            return result.text or ""
        except Exception as exc:
            raise _safe_failure(exc) from None

    @staticmethod
    def _document(remote):
        state = getattr(remote, "state", None)
        return Document(remote.name, getattr(state, "name", "") or "",
                        remote.uri or "", remote.mime_type or "application/pdf")

    def upload_pdf(self, path):
        try:
            return self._document(self._client.files.upload(file=str(path)))
        except Exception as exc:
            raise _safe_failure(exc) from None

    def refresh_document(self, document):
        try:
            return self._document(self._client.files.get(name=document.name))
        except Exception as exc:
            raise _safe_failure(exc) from None

    def delete_document(self, document):
        try:
            self._client.files.delete(name=document.name)
        except Exception as exc:
            # A confirmed 404 means the remote document is already gone.
            if getattr(exc, "code", None) != 404:
                raise _safe_failure(exc) from None


PROVIDERS = {"gemini": GeminiProvider}


def create_provider() -> AIProvider:
    config = read_config()
    return PROVIDERS[config.provider](config)
