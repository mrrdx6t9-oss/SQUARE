"""Session-only Google OAuth for private skills.

Never uses or changes the Vault's stored Drive/login credentials. The existing
Desktop OAuth client configuration is reused, but new grants are explicit
and tied to the currently unlocked Vault account.
"""
import inspect
import json
from pathlib import Path
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, build_opener

from .core import SkillUnavailableError
from .http import _NoRedirect, plain_text

CLIENT_FILE = Path(__file__).resolve().parents[1] / "vault" / "client_secret.json"
IDENTITY_SCOPE = "https://www.googleapis.com/auth/userinfo.email"
IDENTITY_URL = "https://www.googleapis.com/oauth2/v3/userinfo"
SCOPES = {
    "calendar": "https://www.googleapis.com/auth/calendar.events.owned",
    "gmail-read": "https://www.googleapis.com/auth/gmail.readonly",
    "gmail-send": "https://www.googleapis.com/auth/gmail.send",
    "drive-metadata": "https://www.googleapis.com/auth/drive.metadata.readonly",
}
CONNECT = {
    "calendar": "/skill calendar connect",
    "gmail-read": "/skill gmail connect read",
    "gmail-send": "/skill gmail connect send",
    "drive-metadata": "/skill files connect drive",
}
CALENDAR_URL = "https://www.googleapis.com/calendar/v3/calendars/primary/events"
GMAIL_URL = "https://gmail.googleapis.com/gmail/v1/users/me/messages"
DRIVE_URL = "https://www.googleapis.com/drive/v3/files"
DRIVE_FIELDS = "nextPageToken,incompleteSearch,files(name,mimeType,modifiedTime,size)"
MAX_RESPONSE = 1024 * 1024
TIMEOUT = 10
CONFIRM_SECONDS = 60


def _drive_name_query(query):
    """Accept exactly one escaped name-prefix literal, not arbitrary queries."""
    prefix = "trashed = false and name contains '"
    if not isinstance(query, str) or not query.startswith(prefix) or not query.endswith("'"):
        return False
    value = query[len(prefix):-1]
    if not value or len(value) > 400 or not value.isprintable():
        return False
    index = 0
    while index < len(value):
        if value[index] == "'":
            return False
        if value[index] == chr(92):
            index += 1
            if index >= len(value) or value[index] not in (chr(92), "'"):
                return False
        index += 1
    return True


class GoogleRequestError(SkillUnavailableError):
    def __init__(self, message, code=None):
        super().__init__(message)
        self.code = code


def _request_json(url, token, params=None, payload=None):
    """Bounded direct request. Never follow redirects or retry writes."""
    if params:
        url += "?" + urlencode(params, doseq=True)
    headers = {"Authorization": "Bearer " + token, "Accept": "application/json"}
    body = None
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = Request(url, data=body, headers=headers, method="POST" if body is not None else "GET")
    unsure = "Google did not confirm the write. Check Calendar or Sent mail before trying again."
    try:
        with build_opener(_NoRedirect()).open(request, timeout=TIMEOUT) as response:
            raw = response.read(MAX_RESPONSE + 1)
        if len(raw) > MAX_RESPONSE:
            raise ValueError("response too large")
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError("unexpected response")
        return data
    except HTTPError as exc:
        code = exc.code
        exc.close()
        if code == 401:
            message = "Google authorization expired or was revoked. Reconnect the skill."
        elif code == 403:
            message = "Google denied access. Check enabled APIs, granted scopes and account restrictions."
        elif code == 429:
            message = "Google rate limit reached. Wait before trying again."
        elif code == 400:
            message = "Google rejected the request. Check the entered values."
        elif code == 404:
            message = "Google could not find that item."
        elif payload is not None:
            message = unsure
        else:
            message = "Google is unavailable right now. Try again later."
        raise GoogleRequestError(message, code) from None
    except (URLError, TimeoutError, OSError, ValueError, RecursionError):
        raise GoogleRequestError(unsure if payload is not None else
                                 "Could not read Google data. Check your connection and try again.") from None


def _browser_consent(capability, email):
    """Return access credentials from a one-time browser flow, or fail safely."""
    if not CLIENT_FILE.is_file():
        raise SkillUnavailableError("Missing vault/client_secret.json. Complete the Desktop OAuth setup from Part 3.")
    try:
        from google_auth_oauthlib.flow import InstalledAppFlow
        flow = InstalledAppFlow.from_client_secrets_file(
            str(CLIENT_FILE), scopes=["openid", IDENTITY_SCOPE, SCOPES[capability]],
            autogenerate_code_verifier=True,
        )
        # Older OAuth libraries do not have a bounded local callback wait.
        if "timeout_seconds" not in inspect.signature(flow.run_local_server).parameters:
            raise SkillUnavailableError("Update the Google OAuth library from requirements.txt before connecting.")
        print(f"Opening Google consent for {capability}. Choose the same account: {plain_text(email, 254)}.")
        return flow.run_local_server(
            host="127.0.0.1", port=0, open_browser=True, timeout_seconds=120,
            access_type="online", prompt="select_account consent", login_hint=email,
            authorization_prompt_message="Open this Google consent URL if the browser doesn't open:\n{url}",
            success_message="Consent received. Return to SQUARE to finish checking the account.",
        )
    except SkillUnavailableError:
        raise
    except Exception:
        raise SkillUnavailableError("Google consent did not finish. Check the Desktop client, consent screen and test user.") from None


class GoogleSkillSession:
    def __init__(self, authorize):
        self._authorize = authorize
        self._grants = {}  # capability -> (verified email, access credentials); RAM only

    def clear(self):
        self._grants.clear()

    def _user(self):
        try:
            email = self._authorize()
            if not isinstance(email, str) or not email.strip():
                raise SkillUnavailableError("Sign in and unlock the Vault first.")
            email = email.strip().lower()
        except BaseException:
            self.clear()
            raise
        # Never use credentials for a different account even if a caller
        # changes the active Vault session without invoking clear().
        if any(owner != email for owner, _ in self._grants.values()):
            self.clear()
        return email

    def connect(self, capability):
        email = self._user()
        self._grants.pop(capability, None)
        credentials = _browser_consent(capability, email)
        granted = getattr(credentials, "granted_scopes", None)
        if granted is None:
            granted = credentials.scopes  # OAuth may omit scopes if unchanged
        if isinstance(granted, str):
            granted = granted.split()
        if not credentials.valid or SCOPES[capability] not in (granted or ()):
            raise SkillUnavailableError("The required Google permission was not granted. No skill was connected.")
        identity = _request_json(IDENTITY_URL, credentials.token)
        owner = identity.get("email")
        if (not isinstance(owner, str) or owner.strip().lower() != email
                or identity.get("email_verified") is not True or self._user() != email):
            raise SkillUnavailableError("Google account did not match the unlocked Vault (or email was unverified). No skill connected.")
        self._grants[capability] = (email, credentials)
        return f"{capability} connected for this unlocked session only."

    def disconnect(self, capability):
        self._user()
        return self._grants.pop(capability, None) is not None

    def status(self, capability):
        try:
            self._require(capability)
            return "connected"
        except SkillUnavailableError:
            return "not connected"

    def _require(self, capability):
        email = self._user()
        entry = self._grants.get(capability)
        if not entry or entry[0] != email or not entry[1].valid:
            self._grants.pop(capability, None)
            raise SkillUnavailableError(f"Connect this permission first: {CONNECT[capability]}")
        return email, entry[1].token

    def account(self, capability):
        return self._require(capability)[0]

    def _confirm(self, capability, preview, keyword):
        email, _ = self._require(capability)
        print(f"Account: {plain_text(email, 254)}\n{preview}")
        start = time.monotonic()
        try:
            answer = input(f"Type {keyword} to confirm (within {CONFIRM_SECONDS}s); anything else cancels: ")
        except (EOFError, KeyboardInterrupt):
            print()
            return False
        if time.monotonic() - start >= CONFIRM_SECONDS:
            self.clear()
            return False
        if answer.strip() != keyword:
            return False
        current, _ = self._require(capability)
        return current == email

    def request(self, capability, url, params=None):
        return self._request(capability, url, params)

    def confirmed_write(self, capability, url, payload, preview, keyword, params=None):
        if not self._confirm(capability, preview, keyword):
            return None
        return self._request(capability, url, params, payload)

    def _request(self, capability, url, params=None, payload=None):
        # Defense in depth: a grant cannot be reused outside its supported
        # methods/endpoints. Never accept a user-supplied URL.
        allowed = (
            (capability == "calendar" and url == CALENDAR_URL)
            or (capability == "gmail-read" and payload is None and
                (url == GMAIL_URL or
                 (url != GMAIL_URL + "/send" and re.fullmatch(re.escape(GMAIL_URL) + r"/[A-Za-z0-9_-]{1,128}", url))))
            or (capability == "gmail-send" and url == GMAIL_URL + "/send" and payload is not None)
            or (capability == "drive-metadata" and url == DRIVE_URL and payload is None
                and isinstance(params, dict)
                and set(params) == {"q", "fields", "spaces", "corpora", "pageSize"}
                and params["fields"] == DRIVE_FIELDS and params["spaces"] == "drive"
                and params["corpora"] == "user" and params["pageSize"] == 20
                and _drive_name_query(params["q"]))
        )
        if not allowed:
            raise ValueError("Unexpected Google skill endpoint or method")
        _, token = self._require(capability)
        try:
            return _request_json(url, token, params, payload)
        except GoogleRequestError as exc:
            if exc.code == 401:
                self._grants.pop(capability, None)
            raise
