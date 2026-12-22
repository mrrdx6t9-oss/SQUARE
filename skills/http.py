"""Small, bounded HTTPS/JSON helper for public-data skills.

Never return raw HTTP errors, provider bodies or credential-bearing URLs.
User arguments belong in parameters, not hostnames or URL paths.
"""
import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .core import SkillUnavailableError

ROOT = Path(__file__).resolve().parents[1]
TIMEOUT_SECONDS = 8
MAX_BYTES = 1024 * 1024


def get_api_key(name: str) -> str:
    """Prefer the environment, then the project's existing private .env."""
    value = os.environ.get(name)
    if value is None and (ROOT / ".env").is_file():
        # Already in SQUARE's requirements; import only when necessary.
        from dotenv import dotenv_values
        value = dotenv_values(ROOT / ".env").get(name)
    key = (value or "").strip()
    if not key or key.startswith("YOUR_"):
        raise SkillUnavailableError(f"Add {name} to SQUARE's private .env file first.")
    return key


class _NoRedirect(HTTPRedirectHandler):
    """Do not forward provider credentials to any redirected destination."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def get_json(url: str, params: dict, *, provider: str, headers: dict | None = None):
    if not url.startswith("https://"):
        raise ValueError("Skill endpoints must use HTTPS.")
    request = Request(
        url + "?" + urlencode(params),
        headers={"Accept": "application/json", "User-Agent": "SQUARE/1.0", **(headers or {})},
    )
    try:
        with build_opener(_NoRedirect()).open(request, timeout=TIMEOUT_SECONDS) as response:
            body = response.read(MAX_BYTES + 1)
        if len(body) > MAX_BYTES:
            raise SkillUnavailableError(f"{provider} returned too much data. Try again later.")
        return json.loads(body)
    except HTTPError as exc:
        code = exc.code
        exc.close()
        if code == 401:
            message = "rejected the API key. Check the key and its activation."
        elif code == 403:
            message = "denied access. Check your account verification, permissions or quota."
        elif code == 429:
            message = "rate limit reached. Wait before trying again."
        elif code == 400:
            message = "rejected the request. Check your search and API key."
        elif 300 <= code < 400:
            message = "returned an unexpected redirect; the request was stopped."
        else:
            message = "is unavailable right now. Try again later."
        raise SkillUnavailableError(f"{provider}: {message}") from None
    except (URLError, TimeoutError, OSError):
        raise SkillUnavailableError(f"Could not reach {provider}. Check your connection and try again.") from None
    except (ValueError, UnicodeError, RecursionError):
        raise SkillUnavailableError(f"{provider} returned an unreadable response.") from None


def plain_text(value, limit: int = 300) -> str:
    """Render provider text on a single terminal-safe line."""
    if not isinstance(value, str):
        return ""
    return " ".join("".join(c if c.isprintable() else " " for c in value).split())[:limit]
