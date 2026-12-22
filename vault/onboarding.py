import echo_voice
import getpass

import lock as lk
import user_profile as up


def _ask_yes_no(question):
    while True:
        a = input(question + " (yes/no): ").strip().lower()
        if a in ("y", "yes"):
            return True
        if a in ("n", "no"):
            return False
        print("Please type yes or no.")


def _ask_new_passkey():
    """Returns the hash of a new passkey, or None if the user didn't manage to set one."""
    print(f"\nPick a passkey ({up.MIN_PASSKEY_LEN}+ characters; a short phrase works best).")
    print("I can't see it and I can't recover it for you yet, so remember it.")
    for _ in range(3):
        p1 = getpass.getpass("Passkey (hidden): ")
        if len(p1.strip()) < up.MIN_PASSKEY_LEN:
            print(f"Too short. Use at least {up.MIN_PASSKEY_LEN} characters.")
            continue
        p2 = getpass.getpass("Type it again: ")
        if p1 != p2:
            print("Those didn't match. Let's try again.")
            continue
        return up.hash_passkey(p1)  # hashed right here, the plain passkey is never saved
    return None


def confirm_passkey(email, profile):
    """True if there's no lock, or the current passkey is right (same wrong-try delays as the lock)."""
    return lk.ask(email, profile, block=False)


def run(google_name, existing=None):
    """The friendly setup chat. Returns a profile dict, or None if cancelled."""
    default = up.clean_name((existing or {}).get("name") or (google_name or "").split(" ")[0])
    try:
        print("\nHey! I'm your new assistant. Let's get to know each other.")
        style = echo_voice.choose(existing)
        aloud = _ask_yes_no("Read AI replies aloud on this PC? Change anytime with /voice")
        ans = input(f"What should I call you? (Press Enter to keep '{default}'): ")
        name = up.clean_name(ans, default) if ans.strip() else default
        print(f"\nNice to meet you, {name}!")
        print("I can protect your chats with a passkey, so only you can open "
              "your dashboard and saved chats.")
        protect = _ask_yes_no("Want me to protect your chats?")
        passkey_hash = None
        if protect:
            passkey_hash = _ask_new_passkey()
            if passkey_hash is None:
                print("Setup cancelled. No changes saved. Type /setup to try again.")
                return None
        elif (existing or {}).get("protect"):
            if not _ask_yes_no("Turn OFF existing passkey protection for this profile?"):
                print("Setup cancelled. No changes saved.")
                return None
    except (KeyboardInterrupt, EOFError):
        print("\nSetup cancelled. Nothing was saved.")
        return None

    profile = dict(existing) if existing else up.new_profile(name)
    profile["name"] = name
    profile["protect"] = protect
    profile["passkey_hash"] = passkey_hash
    profile["failed_attempts"] = 0
    profile["locked_until"] = 0
    profile["settings"] = dict(echo_voice.settings(existing), echo=style, echo_aloud=aloud)
    return profile
