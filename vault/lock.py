import getpass
import math
import os
import time

import user_profile as up

MAX_WAIT = 1800  # never lock anyone out for more than 30 minutes


def _num(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _delay_for(wrong_total):
    """After every 3rd wrong passkey, the wait gets longer."""
    if wrong_total >= 12:
        return 1800
    if wrong_total >= 9:
        return 600
    if wrong_total >= 6:
        return 120
    return 30


def _fmt(seconds):
    s = max(1, math.ceil(seconds))
    m, s = divmod(s, 60)
    return f"{m}m {s:02d}s" if m else f"{s}s"


def _countdown(seconds):
    """Shows a live countdown. Returns False if the user pressed Ctrl+C."""
    end = time.time() + seconds
    try:
        while True:
            left = end - time.time()
            if left <= 0:
                break
            print(f"\rTry again in {_fmt(left)}   ", end="", flush=True)
            time.sleep(0.5)
        print("\r" + " " * 30 + "\r", end="", flush=True)
        return True
    except KeyboardInterrupt:
        print()
        return False


def _safe_save(email, profile):
    try:
        up.save(email, profile)
    except OSError:
        pass


def clear_screen():
    os.system("")  # lets Windows consoles understand the escape code below
    os.system("cls" if os.name == "nt" else "clear")
    print("\x1b[3J\x1b[H", end="", flush=True)  # also asks the terminal to clear its scroll-back


def ask_hidden(prompt):
    """Hidden typing. Returns the text, or None if the user pressed Ctrl+C."""
    try:
        return getpass.getpass(prompt)
    except (KeyboardInterrupt, EOFError):
        print()
        return None


def ask_new_passkey():
    """Asks for a new passkey twice. Returns the text, or None if it didn't work out."""
    print(f"Pick a new passkey ({up.MIN_PASSKEY_LEN}+ characters; a short phrase works best).")
    for _ in range(3):
        p1 = ask_hidden("New passkey (hidden): ")
        if p1 is None:
            return None
        if len(p1.strip()) < up.MIN_PASSKEY_LEN:
            print(f"Too short. Use at least {up.MIN_PASSKEY_LEN} characters.")
            continue
        p2 = ask_hidden("Type it again: ")
        if p2 is None:
            return None
        if p1 != p2:
            print("Those didn't match. Let's try again.")
            continue
        return p1
    return None


def _ask(email, profile, block, allow_forgot):
    """Returns (status, passkey). status is 'ok', 'cancel' or 'forgot'."""
    if not up.is_protected(profile):
        return "ok", None
    while True:
        wait = min(_num(profile.get("locked_until")) - time.time(), MAX_WAIT)
        if wait > 0:
            print(f"Too many wrong tries. Please wait {_fmt(wait)}.")
            if not block:
                return "cancel", None
            if not _countdown(wait):
                return "cancel", None
        prompt = "Passkey (hidden)"
        if allow_forgot:
            prompt += " [Enter alone = I forgot it]"
        attempt = ask_hidden(prompt + ": ")
        if attempt is None:
            return "cancel", None
        if allow_forgot and attempt == "":
            return "forgot", None  # not counted as a wrong try
        if up.verify_passkey(profile["passkey_hash"], attempt):
            if profile.get("failed_attempts") or profile.get("locked_until"):
                profile["failed_attempts"] = 0
                profile["locked_until"] = 0
                _safe_save(email, profile)
            return "ok", attempt
        wrong = int(_num(profile.get("failed_attempts"))) + 1
        profile["failed_attempts"] = wrong
        profile["locked_until"] = (time.time() + _delay_for(wrong)) if wrong % 3 == 0 else 0
        _safe_save(email, profile)  # saved, so restarting the app doesn't reset the counter
        print("That's not the right passkey.")


def ask_key(email, profile, block=True):
    """Returns (ok, passkey). passkey is the verified text, or None if there is no lock.
    block=True waits out any delay with a countdown; block=False refuses instead."""
    status, pk = _ask(email, profile, block, False)
    return status == "ok", (pk if status == "ok" else None)


def ask_key_or_forgot(email, profile, block=True):
    """Like ask_key, but pressing Enter on an empty line returns ('forgot', None)."""
    return _ask(email, profile, block, True)


def ask(email, profile, block=True):
    """Only says yes or no."""
    return _ask(email, profile, block, False)[0] == "ok"

def read_command(prompt, seconds):
    """Return None on idle expiry. Never leave a background reader at unlock."""
    import sys
    if not seconds or sys.platform != "win32" or not sys.stdin.isatty():
        start = time.monotonic()
        line = input(prompt)
        return None if seconds and time.monotonic() - start >= seconds else line

    import msvcrt
    print(prompt, end="", flush=True)
    deadline = time.monotonic() + seconds
    chars = []
    extended = False
    while time.monotonic() < deadline:
        if not msvcrt.kbhit():
            time.sleep(0.05)
            continue
        key = msvcrt.getwch()
        deadline = time.monotonic() + seconds
        if extended:
            extended = False
        elif key in ("\x00", "\xe0"):
            extended = True
        elif key in ("\r", "\n"):
            print()
            return "".join(chars)
        elif key == "\x03":
            raise KeyboardInterrupt
        elif key == "\x1a":
            raise EOFError
        elif key == "\b":
            if chars:
                chars.pop()
                print("\b \b", end="", flush=True)
        elif key.isprintable():
            chars.append(key)
            print(key, end="", flush=True)
    return None
