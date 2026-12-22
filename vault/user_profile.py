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
DEFAULT_AUTOLOCK = 10  # minutes; 0 means off

_hasher = PasswordHasher()


def _path_for(email):
    key = hashlib.sha256(email.strip().lower().encode("utf-8")).hexdigest()[:24]
    return PROFILES_DIR / f"{key}.json"


def load(email):
    """Returns (profile, note). profile is None if there isn't one. note is '' or 'damaged'."""
    p = _path_for(email)
    if not p.exists():
        return None, "damaged" if p.with_suffix(".bad").exists() else ""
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


def delete(email):
    """Deletes the profile file (and its backups). Returns True if something was removed."""
    p = _path_for(email)
    removed = False
    for f in (p, p.with_suffix(".bad"), p.with_suffix(".tmp")):
        try:
            f.unlink()
            removed = True
        except FileNotFoundError:
            pass
    return removed


def new_profile(name):
    return {"name": name, "protect": False, "passkey_hash": None,
            "failed_attempts": 0, "locked_until": 0, "settings": {}}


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


def set_passkey(profile, new_passkey):
    """Sets a new passkey (stored only as a hash) and clears the wrong-try counter."""
    profile["protect"] = True
    profile["passkey_hash"] = hash_passkey(new_passkey)
    profile["failed_attempts"] = 0
    profile["locked_until"] = 0


def is_protected(profile):
    return bool(profile and profile.get("protect") and profile.get("passkey_hash"))


def get_autolock(profile):
    """Idle minutes before auto-lock (0 = off)."""
    settings = profile.get("settings")
    if not isinstance(settings, dict):
        settings = {}
    try:
        n = int(settings.get("autolock_minutes", DEFAULT_AUTOLOCK))
    except (TypeError, ValueError):
        n = DEFAULT_AUTOLOCK
    return max(0, min(n, 240))


def set_autolock(profile, minutes):
    settings = profile.get("settings")
    if not isinstance(settings, dict):
        settings = {}
    settings["autolock_minutes"] = int(minutes)
    profile["settings"] = settings


def summary(profile):
    on = is_protected(profile)
    text = (f"Name: {profile.get('name')}\n"
            f"Protection: {'ON (passkey set)' if on else 'OFF'}")
    if on:
        n = get_autolock(profile)
        text += f"\nAuto-lock: {'off' if n == 0 else str(n) + ' minutes idle'}"
    return text