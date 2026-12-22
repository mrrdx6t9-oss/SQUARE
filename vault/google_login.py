import json
import os
import sys
import tempfile
from pathlib import Path

import requests
from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

# avoids false "scope changed" errors when scopes are added
os.environ.setdefault("OAUTHLIB_RELAX_TOKEN_SCOPE", "1")

CLIENT_FILE = Path(__file__).resolve().parent / "client_secret.json"
# kept in the Windows user folder: not on the pendrive, not in Git
DATA_DIR = Path(os.getenv("LOCALAPPDATA") or Path.home()) / "SQUARE"
TOKEN_FILE = DATA_DIR / "google_token.json"
USER_FILE = DATA_DIR / "user.json"

SCOPES = [
    "openid",
    "https://www.googleapis.com/auth/userinfo.email",
    "https://www.googleapis.com/auth/userinfo.profile",
    "https://www.googleapis.com/auth/drive.appdata",  # our own hidden folder in your Drive
]
LOGIN_TIMEOUT = 120  # seconds to wait for the browser sign-in


def _replace(path, text):
    # Keep credentials out of partially written files.
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=DATA_DIR,
                                     delete=False) as tmp:
        try:
            tmp.write(text)
        except BaseException:
            tmp.close()
            Path(tmp.name).unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp.name, path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def _save(creds, user=None):
    DATA_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    token = creds.to_json()
    if user is not None:
        # An interrupted account change must never pair a new token with an old profile.
        TOKEN_FILE.unlink(missing_ok=True)
        _replace(USER_FILE, json.dumps(user))
    _replace(TOKEN_FILE, token)


def _load_creds():
    if not TOKEN_FILE.exists():
        return None
    try:
        # no scopes passed: an older login (without Drive) keeps working until you log in again
        return Credentials.from_authorized_user_file(str(TOKEN_FILE))
    except Exception:
        return None


def _fetch_user(creds):
    r = requests.get(
        "https://www.googleapis.com/oauth2/v3/userinfo",
        headers={"Authorization": f"Bearer {creds.token}"},
        timeout=10,
    )
    r.raise_for_status()
    info = r.json()
    email = info.get("email")
    if (info.get("email_verified") is not True or not isinstance(email, str)
            or not email.strip() or not email.isprintable()):
        raise ValueError("Verified Google email required")
    email = email.strip()
    # we keep only the name and email, nothing else from the account
    name = info.get("name")
    if not isinstance(name, str) or not name.strip() or not name.isprintable():
        name = email
    return {"name": name, "email": email}


def _browser_signin(prompt):
    """Opens the browser for Google sign-in. Returns (creds, error_text)."""
    if not CLIENT_FILE.exists():
        return None, "Missing vault\\client_secret.json. Ask your lead for it (see the Part 3 setup)."
    try:
        flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_FILE), SCOPES)
    except Exception:
        return None, "Check your local Google Desktop OAuth client configuration."

    print(f"Opening your browser for Google sign-in (waiting up to {LOGIN_TIMEOUT // 60} minutes)...")
    kwargs = dict(
        host="127.0.0.1", port=0,
        open_browser=True,
        access_type="offline",
        prompt=prompt,
        authorization_prompt_message="If the browser didn't open, paste this link into it:\n{url}",
        success_message="Return to the private SQUARE terminal to check sign-in.",
    )
    kwargs["timeout_seconds"] = LOGIN_TIMEOUT
    try:
        return flow.run_local_server(**kwargs), ""
    except Exception as e:
        return None, f"Sign-in didn't finish ({type(e).__name__}). Please try again."


def login():
    """Opens the browser for Google sign-in. Returns (ok, message)."""
    creds, err = _browser_signin("consent")
    if creds is None:
        return False, err
    try:
        user = _fetch_user(creds)
        _save(creds, user)
    except Exception as e:
        return False, f"Login didn't finish ({type(e).__name__}). Try /login again."
    return True, f"Logged in as {user['name']} ({user['email']})."


def reauthenticate(expected_email):
    """A fresh browser sign-in to prove it's you. It must be the SAME Google account.
    Returns (ok, message, access_token)."""
    creds, err = _browser_signin("select_account consent")
    if creds is None:
        return False, err, None
    try:
        user = _fetch_user(creds)
    except Exception as e:
        return False, f"Sign-in didn't finish ({type(e).__name__}). Please try again.", None
    if user["email"].strip().lower() != (expected_email or "").strip().lower():
        return False, (f"That was a different Google account ({user['email']}). "
                       f"Please sign in with {expected_email}."), None
    try:
        _save(creds, user)  # same account, so the fresh login replaces the old one
    except OSError:
        pass
    return True, f"Verified as {user['name']} ({user['email']}).", creds.token


def check():
    """Returns (user, note). user is None if not logged in.
    note is 'none', 'expired', 'offline' or ''."""
    creds = _load_creds()
    if creds is None or not USER_FILE.exists():
        return None, "none"
    try:
        saved = json.loads(USER_FILE.read_text(encoding="utf-8"))
        if not isinstance(saved, dict) or not all(
            isinstance(saved.get(key), str) and saved[key].strip() and saved[key].isprintable()
            for key in ("name", "email")
        ):
            return None, "none"
    except Exception:
        return None, "none"
    try:
        if not creds.valid:
            if not creds.refresh_token:
                return None, "expired"
            creds.refresh(Request())
            _save(creds)
        return saved, ""
    except RefreshError:
        return None, "expired"
    except Exception:
        return saved, "offline"  # couldn't reach Google, keep the saved login


def get_access_token(expected_email):
    """Verify the actual Drive credential against the unlocked account."""
    creds = _load_creds()
    if creds is None:
        return None
    try:
        if not creds.valid:
            if not creds.refresh_token:
                return None
            creds.refresh(Request())
            _save(creds)
        identity = _fetch_user(creds)
        if identity["email"].casefold() != expected_email.strip().casefold():
            return None
        return creds.token
    except Exception:
        return None


def logout():
    """Deletes the saved login from this PC. Returns True if something was removed."""
    removed = False
    for f in (TOKEN_FILE, USER_FILE):
        if f.exists():
            f.unlink()
            removed = True
    return removed


if __name__ == "__main__":
    # quick test without the chat:  python vault\google_login.py login | whoami | logout
    action = sys.argv[1] if len(sys.argv) > 1 else "whoami"
    if action == "login":
        print(login()[1])
    elif action == "logout":
        print("Logged out." if logout() else "You weren't logged in.")
    else:
        user, note = check()
        print(f"Logged in as {user['name']} ({user['email']})" if user else f"Not logged in ({note}).")