"""Spotify desktop OAuth (PKCE) and session-only playback authorization."""
import base64
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import re
import secrets
import time
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import Request, build_opener
import webbrowser

from .core import SkillUnavailableError
from .http import _NoRedirect, get_api_key

AUTH_URL = "https://accounts.spotify.com/authorize"
TOKEN_URL = "https://accounts.spotify.com/api/token"
API_BASE = "https://api.spotify.com/v1"
REDIRECT_URI = "http://127.0.0.1:8765/callback"
SCOPES = frozenset({"user-read-playback-state", "user-modify-playback-state"})
TIMEOUT = 10
CONSENT_SECONDS = 120
MAX_BODY = 1024 * 1024
_CLIENT_ID = re.compile(r"[a-fA-F0-9]{32}\Z")
TRACK_ID = re.compile(r"[A-Za-z0-9]{22}\Z")


class SpotifyError(SkillUnavailableError):
    def __init__(self, message, code=None):
        super().__init__(message)
        self.code = code


def _http(method, url, *, params=None, token=None, payload=None, form=None):
    """Use fixed provider endpoints only; never follow redirects or retry."""
    if params:
        url += "?" + urlencode(params)
    headers = {"Accept": "application/json", "User-Agent": "SQUARE/1.0"}
    if token:
        headers["Authorization"] = "Bearer " + token
    data = None
    if form is not None:
        data = urlencode(form).encode("ascii")
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    elif payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    elif method in ("PUT", "POST"):
        data = b""
    request = Request(url, data=data, headers=headers, method=method)
    try:
        with build_opener(_NoRedirect()).open(request, timeout=TIMEOUT) as response:
            if response.status == 204:
                return None
            raw = response.read(MAX_BODY + 1)
        if len(raw) > MAX_BODY:
            raise ValueError("response too large")
        result = json.loads(raw)
        if not isinstance(result, dict):
            raise ValueError("unexpected response")
        return result
    except HTTPError as exc:
        code = exc.code
        retry = exc.headers.get("Retry-After", "") if exc.headers else ""
        exc.close()
        if code == 401:
            message = "Spotify authorization expired or was rejected. Reconnect the skill."
        elif code == 403:
            message = "Spotify denied access. Check Premium, allowed test users, and granted permissions."
        elif code == 404:
            message = "Spotify item or active device unavailable. Open Spotify on a device and start playback manually."
        elif code == 429:
            delay = f" Wait at least {retry} seconds." if retry.isascii() and retry.isdecimal() and len(retry) <= 8 else ""
            message = "Spotify rate or quota limit reached." + delay
        elif code == 400:
            message = "Spotify rejected the request. Check the app configuration or command."
        else:
            message = "Spotify is unavailable. Check the player before retrying."
        raise SpotifyError(message, code) from None
    except (URLError, TimeoutError, OSError, ValueError, RecursionError):
        raise SpotifyError("Spotify did not confirm the request. Check your connection/player before retrying.") from None


def _challenge(verifier):
    return base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest()).rstrip(b"=").decode("ascii")


def _callback_value(path, state):
    """A callback must use the registered path, exact state, and one code."""
    try:
        parts = urlsplit(path)
        if parts.path != "/callback" or parts.scheme or parts.netloc:
            return None
        values = parse_qs(parts.query, keep_blank_values=True, max_num_fields=8)
        returned = values.get("state", [])
        if len(returned) != 1 or not returned[0].isascii() or not secrets.compare_digest(returned[0], state):
            return None
        errors, codes = values.get("error", []), values.get("code", [])
        if errors:
            return ("denied", None)
        if len(codes) != 1 or not codes[0] or len(codes[0]) > 4096 or not codes[0].isascii() or not codes[0].isprintable():
            return None
        return ("ok", codes[0])
    except (ValueError, TypeError):
        return None


class _LoopbackServer(HTTPServer):
    # Only accept connections from this PC, with a bounded per-socket wait.
    allow_reuse_address = False

    def get_request(self):
        sock, address = super().get_request()
        sock.settimeout(2)
        return sock, address

    def handle_error(self, request, client_address):
        # Do not print a traceback that could contain the authorization code.
        pass


def _local_code(auth_url, state):
    result = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            value = _callback_value(self.path, state)
            if value is None:
                self.send_error(400, "Invalid callback")
                return
            result.append(value)
            body = b"Spotify response received. Return to SQUARE to finish connecting."
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    try:
        server = _LoopbackServer(("127.0.0.1", 8765), Handler)
    except OSError:
        raise SkillUnavailableError("Could not open local Spotify callback port 8765. Close the app using it and try again.") from None
    with server:
        server.timeout = 0.5
        print("Choose your own Spotify account in the browser. If needed, open this URL:")
        print(auth_url)
        try:
            webbrowser.open(auth_url)
        except Exception:
            pass
        deadline = time.monotonic() + CONSENT_SECONDS
        while not result and time.monotonic() < deadline:
            server.handle_request()
    if not result or result[0][0] != "ok":
        raise SkillUnavailableError("Spotify consent was cancelled, denied or timed out.")
    return result[0][1]


def _browser_consent(client_id):
    # The verifier is kept in RAM; only its hash is sent in the browser URL.
    verifier = secrets.token_urlsafe(64)
    state = secrets.token_urlsafe(32)
    auth_url = AUTH_URL + "?" + urlencode({
        "client_id": client_id, "response_type": "code", "redirect_uri": REDIRECT_URI,
        "scope": " ".join(sorted(SCOPES)), "state": state,
        "code_challenge_method": "S256", "code_challenge": _challenge(verifier),
        "show_dialog": "true",
    })
    code = _local_code(auth_url, state)
    return _http("POST", TOKEN_URL, form={
        "grant_type": "authorization_code", "client_id": client_id,
        "code": code, "redirect_uri": REDIRECT_URI, "code_verifier": verifier,
    })


class SpotifySkillSession:
    def __init__(self, authorize):
        self._authorize = authorize
        self._grant = None  # (Vault account, access token, expiry); RAM only

    def clear(self):
        self._grant = None

    def _user(self):
        try:
            email = self._authorize()
            if not isinstance(email, str) or not email.strip():
                raise SkillUnavailableError("Sign in and unlock the Vault first.")
            email = email.strip().lower()
        except BaseException:
            self.clear()
            raise
        if self._grant and self._grant[0] != email:
            self.clear()
        return email

    def connect(self):
        owner = self._user()
        self.clear()
        client_id = get_api_key("SPOTIFY_CLIENT_ID")
        if not _CLIENT_ID.fullmatch(client_id):
            raise SkillUnavailableError("SPOTIFY_CLIENT_ID must be your Spotify app's 32-character Client ID.")
        data = _browser_consent(client_id)
        if not isinstance(data, dict):
            raise SkillUnavailableError("Spotify did not issue an access token.")
        token, duration, scopes = data.get("access_token"), data.get("expires_in"), data.get("scope")
        if (not isinstance(token, str) or not token or not token.isascii() or not token.isprintable()
                or not isinstance(duration, int) or isinstance(duration, bool) or not 0 < duration <= 86400
                or not isinstance(scopes, str) or not SCOPES.issubset(scopes.split())
                or str(data.get("token_type", "")).lower() != "bearer"):
            raise SkillUnavailableError("Spotify did not grant the required playback permissions.")
        if self._user() != owner:
            raise SkillUnavailableError("Vault account changed during consent. Spotify was not connected.")
        self._grant = (owner, token, time.monotonic() + duration)
        return "Spotify connected for this unlocked session. Playback uses your active Spotify device."

    def disconnect(self):
        self._user()
        connected = self._grant is not None
        self.clear()
        return connected

    def _require(self):
        self._user()
        if not self._grant or self._grant[2] <= time.monotonic() + 5:
            self.clear()
            raise SkillUnavailableError("Connect Spotify first: /skill spotify connect")
        return self._grant[1]

    def status(self):
        try:
            self._require()
            return "connected"
        except SkillUnavailableError:
            return "not connected"

    def request(self, action, value=None):
        """Only known endpoints and methods, never caller-supplied URLs."""
        token = self._require()
        payload, params = None, None
        if action == "search":
            if not isinstance(value, str) or not value or len(value) > 200 or not value.isprintable():
                raise ValueError("Invalid search")
            method, path = "GET", "/search"
            params = {"q": value, "type": "track", "limit": 5}
        elif action == "now" and value is None:
            method, path = "GET", "/me/player"
        elif action == "play":
            method, path = "PUT", "/me/player/play"
            if value is not None:
                if not isinstance(value, str) or not TRACK_ID.fullmatch(value):
                    raise ValueError("Invalid track ID")
                payload = {"uris": ["spotify:track:" + value]}
        elif action == "pause" and value is None:
            method, path = "PUT", "/me/player/pause"
        elif action in ("next", "previous") and value is None:
            method, path = "POST", "/me/player/" + action
        else:
            raise ValueError("Unexpected Spotify action")
        try:
            return _http(method, API_BASE + path, token=token, params=params, payload=payload)
        except SpotifyError as exc:
            if exc.code == 401:
                self.clear()
            raise
