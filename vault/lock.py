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


def ask(email, profile, block=True):
    """Asks for the passkey. Returns True if there is no lock or the passkey is right.
    block=True waits out any delay with a countdown; block=False refuses instead."""
    if not up.is_protected(profile):
        return True
    while True:
        wait = min(_num(profile.get("locked_until")) - time.time(), MAX_WAIT)
        if wait > 0:
            print(f"Too many wrong tries. Please wait {_fmt(wait)}.")
            if not block:
                return False
            if not _countdown(wait):
                return False
        try:
            attempt = getpass.getpass("Passkey (hidden): ")
        except (KeyboardInterrupt, EOFError):
            print()
            return False
        if up.verify_passkey(profile["passkey_hash"], attempt):
            if profile.get("failed_attempts") or profile.get("locked_until"):
                profile["failed_attempts"] = 0
                profile["locked_until"] = 0
                _safe_save(email, profile)
            return True
        wrong = int(_num(profile.get("failed_attempts"))) + 1
        profile["failed_attempts"] = wrong
        profile["locked_until"] = (time.time() + _delay_for(wrong)) if wrong % 3 == 0 else 0
        _safe_save(email, profile)  # saved, so restarting the app doesn't reset the counter
        print("That's not the right passkey.")