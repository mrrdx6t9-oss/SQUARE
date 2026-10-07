import hashlib
import json
import os
import time
from pathlib import Path

from argon2 import PasswordHasher

# kept in the Windows user folder: not on the pendrive, not in Git
DATA_DIR = Path(os.getenv("LOCALAPPDATA") or Path.home()) / "SQUARE"
PROFILES_DIR = DATA_DIR / "profiles"
MIN_PASSKEY_LEN = 6

_hasher = PasswordHasher()


def _path_for(email):
    key = hashlib.sha256(email.strip().lower().encode("utf-8")).hexdigest()[:24]
    return PROFILES_DIR / f"{key}.json"


def load(email):
    """Returns (profile, note). profile is None if there isn't one. note is '' or 'damaged'."""
    p = _path_for(email)
    if not p.exists():
        return None, ""
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("not a profile")
        return data, ""
    except Exception:
        try:
            os.replace(p, p.with_suffix(".bad"))  # keep the broken file as a backup
        except OSError:
            pass
        return None, "damaged"


def save(email, profile):
    PROFILES_DIR.mkdir(parents=True, exist_ok=True)
    p = _path_for(email)
    tmp = p.with_suffix(".tmp")
    data = dict(profile)
    data["email"] = email
    data["updated"] = time.strftime("%Y-%m-%d %H:%M:%S")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    os.replace(tmp, p)  # safe save: the old file is only replaced when the new one is complete


def new_profile(name):
    return {"name": name, "protect": False, "passkey_hash": None, "settings": {}}


def clean_name(text, fallback="friend"):
    text = "".join(ch for ch in (text or "") if ch.isprintable()).strip()
    return text[:40] or fallback


def hash_passkey(passkey):
    """One-way hash. The passkey itself is never stored."""
    return _hasher.hash(passkey)


def verify_passkey(stored_hash, passkey):
    if not stored_hash:
        return False
    try:
        return bool(_hasher.verify(stored_hash, passkey))
    except Exception:
        return False  # wrong passkey or a broken hash: both mean "no"


def summary(profile):
    on = bool(profile.get("protect") and profile.get("passkey_hash"))
    return (f"Name: {profile.get('name')}\n"
            f"Protection: {'ON (passkey set)' if on else 'OFF'}")