import copy
import hashlib
import math
import os
import time

import crypto_box as cb
import drive_store as ds
import user_profile as up

MEMORY_DIR = up.DATA_DIR / "memory"
MAX_MESSAGES = 60

_remote_version = None
_key = None  # the data key. It only ever lives in RAM, and only while you're unlocked.


# ---------- small helpers ----------
def _local_path(email):
    h = hashlib.sha256(email.strip().lower().encode("utf-8")).hexdigest()[:24]
    return MEMORY_DIR / f"{h}.bin"


def _token(email):
    try:
        import google_login
        return google_login.get_access_token(email)
    except Exception:
        return None


def note_for(err):
    k = err.kind
    if k == "offline":
        return "Couldn't reach Google Drive (offline?). It will sync next time."
    if k == "auth":
        return "Google didn't accept the login. Type /logout, then /login."
    if k == "permission":
        return ("Drive permission is missing. Type /logout, then /login, "
                "and accept the Drive screen.")
    if k == "api":
        return ("The Google Drive API isn't turned on in your Cloud project "
                "(APIs & Services > Library > Google Drive API > Enable).")
    if k == "limit":
        return "Google Drive is busy right now. Try again later."
    return f"Drive problem: {str(err.detail)[:150]}"


def trim(messages):
    clean = [{"role": m["role"], "text": m["text"]} for m in messages
             if isinstance(m, dict) and m.get("role") in ("user", "model")
             and isinstance(m.get("text"), str)]
    clean = clean[-MAX_MESSAGES:]
    while clean and clean[0]["role"] != "user":
        clean.pop(0)
    return clean


def merge(saved, current):
    """Combines saved messages with the chat that's already open, without duplicating."""
    if not current:
        return trim(saved)
    if current[:len(saved)] == saved:
        return trim(current)
    return trim(saved + current)


# ---------- the key ----------
def is_ready():
    return _key is not None


def lock():
    global _key, _remote_version
    _remote_version = None
    _key = None


def has_setup(profile):
    m = profile.get("memory") if profile else None
    return isinstance(m, dict) and isinstance(m.get("wrapped"), dict)


def is_enabled(profile):
    return has_setup(profile) and bool(profile["memory"].get("enabled"))


def create(email, profile, passkey):
    """First-time setup: makes a new data key and locks it with the passkey."""
    global _key
    lock()
    data_key = cb.new_data_key()
    setup = {
        "enabled": True,
        "wrapped": cb.wrap_key(data_key, passkey),
        "created": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    up.save(email, dict(profile, memory=setup))
    profile["memory"] = setup
    _key = data_key


def open_key(profile, passkey):
    global _key
    lock()
    if not has_setup(profile):
        return False
    k = cb.unwrap_key(profile["memory"]["wrapped"], passkey)
    if k is None:
        return False
    _key = k
    return True


# ---------- recovery key, passkey change ----------
def has_recovery(profile):
    m = profile.get("memory") if profile else None
    return isinstance(m, dict) and isinstance(m.get("recovery"), dict)


def new_recovery():
    """A new random recovery key, formatted like ABCDE-FGHJK-... (nothing is saved yet)."""
    return cb.format_recovery(cb.new_recovery_key())


def same_recovery(a, b):
    return cb.same_recovery(a, b)


def check_recovery(profile, recovery_text):
    """True if this text really is the recovery key for the saved memory."""
    return has_recovery(profile) and \
        cb.unwrap_recovery(profile["memory"]["recovery"], recovery_text) is not None


def add_recovery(email, profile, recovery_text):
    """Saves a (new) recovery key. The memory key must be open."""
    if _key is None:
        raise RuntimeError("the memory key isn't open")
    m = profile["memory"]
    had, old = "recovery" in m, m.get("recovery")
    m["recovery"] = cb.wrap_recovery(_key, recovery_text)
    try:
        up.save(email, profile)
    except OSError:
        if had:
            m["recovery"] = old
        else:
            m.pop("recovery", None)
        raise


def rewrap(email, profile, new_passkey):
    """Changes the passkey and keeps the memory. The memory key must be open."""
    if _key is None:
        raise RuntimeError("the memory key isn't open")
    snap = copy.deepcopy({k: profile.get(k) for k in
                          ("memory", "protect", "passkey_hash", "failed_attempts", "locked_until")})
    profile["memory"]["wrapped"] = cb.wrap_key(_key, new_passkey)
    up.set_passkey(profile, new_passkey)
    try:
        up.save(email, profile)
    except OSError:
        profile.update(snap)
        raise


def reset_with_recovery(email, profile, old_recovery_text, new_passkey, new_recovery_text):
    """Forgot-passkey reset. Needs the old recovery key. Sets a new passkey and a new
    recovery key (the old one stops working) and keeps the memory. Returns True/False."""
    if not has_recovery(profile):
        return False
    data_key = cb.unwrap_recovery(profile["memory"]["recovery"], old_recovery_text)
    if data_key is None:
        return False
    snap = copy.deepcopy({k: profile.get(k) for k in
                          ("memory", "protect", "passkey_hash", "failed_attempts", "locked_until")})
    profile["memory"]["wrapped"] = cb.wrap_key(data_key, new_passkey)
    profile["memory"]["recovery"] = cb.wrap_recovery(data_key, new_recovery_text)
    up.set_passkey(profile, new_passkey)
    try:
        up.save(email, profile)
    except OSError:
        profile.update(snap)
        raise
    return True


# ---------- saving and loading ----------
def _write_local(email, payload):
    blob = cb.encrypt_json(_key, payload)
    MEMORY_DIR.mkdir(parents=True, exist_ok=True)
    p = _local_path(email)
    tmp = p.with_suffix(".tmp")
    tmp.write_bytes(blob)
    os.replace(tmp, p)  # safe save


def save_local(email, messages):
    if _key is None:
        return False
    if _read_local(email)[1]:
        raise OSError("Unreadable local memory preserved. Restore a valid copy before saving.")
    _write_local(email, {"saved": time.time(), "messages": trim(messages)})
    return True


def _decode(blob):
    payload = cb.decrypt_json(_key, blob)
    if (not isinstance(payload, dict) or not isinstance(payload.get("messages"), list)
            or not isinstance(payload.get("saved"), (int, float))
            or not math.isfinite(payload["saved"])):
        raise ValueError("Invalid memory format")
    return payload


def _read_local(email):
    p = _local_path(email)
    if not p.exists():
        return None, False
    try:
        return _decode(p.read_bytes()), False
    except Exception:
        return None, True


def load(email):
    """Returns (messages, notes). Uses the newest of the local and Drive copies."""
    global _remote_version
    _remote_version = None
    if not is_ready():
        return [], ["Unlock memory first."]
    notes = []
    local, bad = _read_local(email)
    if bad:
        notes.append("Your local memory file couldn't be read.")
    remote = None
    token = _token(email)
    if token:
        try:
            blob = ds.download(token)
            if blob is not None:
                try:
                    remote = _decode(blob)
                    _remote_version = (email, blob)
                except Exception:
                    notes.append("The Drive copy couldn't be read (damaged, or made with a different key).")
        except ds.DriveError as e:
            notes.append(note_for(e))
    else:
        notes.append("Could not verify the Google account. Using local memory only.")
    best = local
    if remote and (not local or float(remote.get("saved", 0)) > float(local.get("saved", 0))):
        best = remote
        try:
            _write_local(email, remote)
        except OSError:
            pass
    return trim((best or {}).get("messages", [])), notes


def upload(email):
    """Sends the encrypted local copy to Drive. Returns (ok, note)."""
    global _remote_version
    p = _local_path(email)
    if not is_ready() or not p.exists():
        return False, "No unlocked local copy to sync."
    token = _token(email)
    if not token:
        return False, "Not logged in to Google, so nothing was synced."
    try:
        blob = p.read_bytes()
        local = _decode(blob)
        remote = ds.download(token)
        if remote is not None:
            saved = _decode(remote)
            if saved == local:
                _remote_version = (email, remote)
                return True, ""
            if _remote_version != (email, remote) or saved["saved"] >= local["saved"]:
                return False, "Drive has a newer or conflicting copy. Upload paused."
        elif _remote_version is not None:
            return False, "Drive copy disappeared. Upload paused." 
        ds.upload(token, blob)
        _remote_version = (email, blob)
        return True, ""
    except ds.DriveError as e:
        return False, note_for(e)
    except (OSError, ValueError, KeyError, TypeError, OverflowError):
        return False, "Could not read both memory copies. Upload paused."


def delete_everywhere(email, token=None):
    """Deletes the memory on this PC and in Drive. Returns a list of notes."""
    notes = []
    token = token or _token(email)
    if token:
        try:
            ds.delete(token)
        except ds.DriveError as e:
            notes.append(note_for(e) + " Once your keys are deleted, any copy left in Drive is unreadable forever.")
    else:
        notes.append("Couldn't reach Drive. Once your keys are deleted, any copy left there is unreadable forever.")
    try:
        _local_path(email).unlink()
    except FileNotFoundError:
        pass
    return notes


def forget(email, profile, token=None):
    """Deletes the memory everywhere and removes its keys. Returns a list of notes."""
    notes = delete_everywhere(email, token)
    profile.pop("memory", None)
    up.save(email, profile)
    lock()
    return notes


def local_size(email):
    p = _local_path(email)
    return p.stat().st_size if p.exists() else None


def drive_status(email):
    token = _token(email)
    if not token:
        return "can't check (not logged in to Google)"
    try:
        f = ds.find(token)
    except ds.DriveError as e:
        return note_for(e)
    if not f:
        return "no copy in Drive yet"
    return f"copy in Drive ({f.get('size', '?')} bytes, updated {f.get('modifiedTime', '?')})"