import sys
import time
from pathlib import Path

from llm import (get_reply, set_mode, get_mode, set_mood, get_mood,
                 load_pdf, clear_pdf, get_pdf_name, set_face_source, follow_face,
                 set_user_name, clear_conversation)
from teacher_prompts import PROMPTS

# lets the brain find the eyes and vault folders
ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT / "eyes"))
sys.path.append(str(ROOT / "vault"))

try:
    import google_login as gl
    GL_ERROR = None
except Exception as e:
    gl, GL_ERROR = None, e

try:
    import user_profile as up
    import onboarding as ob
    import lock as lk
    VAULT_ERROR = None
except Exception as e:
    up = ob = lk = None
    VAULT_ERROR = e

HELP = (
    "Modes: /friendly  /teacher  /pa  /opponent\n"
    "Moods: /mood playful | chill | sleepy | hyper | caring | auto | off\n"
    "Eyes:  /eyes on | off | status    /mood face (follow the camera)\n"
    "PDF:   /pdf <path>   /pdf off   /summary   /terms   /quiz\n"
    "You:   /login   /logout   /whoami   /setup   /profile\n"
    "Lock:  /lock   /autolock <minutes | off>\n"
    "Type quit to exit."
)

engine = None
session = {"user": None, "profile": None}


def pname():
    return (session["profile"] or {}).get("name") or "friend"


# ---------- eyes ----------
def eyes_on():
    global engine
    if engine is not None and engine.is_running():
        return "Eyes are already on."
    try:
        if engine is None:
            from mood_engine import MoodEngine
            engine = MoodEngine()
    except (Exception, SystemExit) as e:
        return f"Couldn't start the eyes: {e}"
    ok, msg = engine.start()
    if ok:
        set_face_source(engine.get_mood)
        follow_face(True)
        msg += ("\nPrivacy: I only keep a mood label. No photos or video are saved. "
                "Type /eyes off to stop.")
    return msg


def eyes_off():
    follow_face(False)
    if engine is not None and engine.is_running():
        engine.stop()
        return "Eyes off. Camera released."
    return "Eyes were not on."


# ---------- login, profile, lock ----------
def have_login():
    if gl is None:
        print(f"Login isn't available: {GL_ERROR}")
        print("Did you run: pip install google-auth-oauthlib requests ?\n")
        return False
    return True


def have_vault():
    if up is None:
        print(f"Profiles aren't available: {VAULT_ERROR}")
        print("Did you run: pip install argon2-cffi ?\n")
        return False
    return True


def is_protected():
    return bool(up is not None and session["profile"] and up.is_protected(session["profile"]))


def load_profile(email):
    prof, note = up.load(email)
    if note == "damaged":
        print("Your saved profile file was damaged, so I backed it up and started fresh.")
    return prof


def start_session(user, profile):
    session["user"], session["profile"] = user, profile
    set_user_name(profile.get("name") if profile else None)


def end_session():
    session["user"], session["profile"] = None, None
    set_user_name(None)


def need_user():
    """Returns the logged-in user (dict with name and email), or None after telling the user."""
    if not have_login():
        return None
    user, note = gl.check()
    if user:
        return user
    if note == "expired":
        print("Your login expired (about once a week in testing). Type /login again.\n")
    else:
        print("Please type /login first.\n")
    return None


def do_lock(reason=""):
    eyes_off()   # camera off
    clear_pdf()  # deletes the uploaded PDF copy from Google's side
    lk.clear_screen()
    print("LOCKED. " + reason)
    print("Enter your passkey to continue (Ctrl+C to quit).")
    if not lk.ask(session["user"]["email"], session["profile"], block=True):
        print("Still locked. Bye!")
        sys.exit(0)
    lk.clear_screen()
    print(f"Unlocked. Welcome back, {pname()}!")
    print("The camera is off (/eyes on) and any PDF was removed (/pdf <path> to load it again).\n")


def do_lock_command():
    if not session["user"] or not session["profile"]:
        print("Nothing to lock: you're not logged in with a profile.\n")
    elif not is_protected():
        print("Nothing to lock: protection is OFF. Type /setup to turn it on.\n")
    else:
        do_lock()


def do_autolock(arg):
    if not have_vault():
        return
    if not session["user"] or not session["profile"]:
        print("Log in and finish /setup first.\n")
        return
    prof = session["profile"]
    note = "" if is_protected() else " (only used when protection is ON)"
    if not arg:
        n = up.get_autolock(prof)
        print(f"Auto-lock: {'off' if n == 0 else str(n) + ' minutes idle'}{note}\n")
        return
    if arg == "off":
        n = 0
    else:
        try:
            n = int(arg)
        except ValueError:
            n = -1
        if not 1 <= n <= 240:
            print("Use /autolock 5 (1 to 240 minutes) or /autolock off.\n")
            return
    up.set_autolock(prof, n)
    try:
        up.save(session["user"]["email"], prof)
    except OSError as e:
        print(f"Couldn't save that: {e}\n")
        return
    print(("Auto-lock is now off." if n == 0 else f"Auto-lock is now {n} minutes idle.") + note + "\n")


def do_setup(user):
    if not have_vault():
        return
    existing = load_profile(user["email"])
    if existing and not ob.confirm_passkey(user["email"], existing):
        print("I couldn't confirm your passkey, so nothing was changed.\n")
        return
    prof = ob.run(user["name"], existing)
    if prof is None:
        print()
        return
    try:
        up.save(user["email"], prof)
    except OSError as e:
        print(f"Couldn't save your profile: {e}\n")
        return
    start_session(user, prof)
    print(f"\nAll set, {prof['name']}! Protection is {'ON' if prof['protect'] else 'OFF'}.")
    if prof["protect"]:
        n = up.get_autolock(prof)
        print("Your passkey is saved as a one-way hash. I'll ask for it when you open me "
              f"and after /lock. Auto-lock is {'off' if n == 0 else str(n) + ' minutes idle'} "
              "(change it with /autolock).")
    print()


def do_login():
    if not have_login():
        return
    user, _ = gl.check()
    if user:
        print(f"Already logged in as {user['name']} ({user['email']}). Use /logout first to switch.\n")
        return
    ok, msg = gl.login()
    print(msg + "\n")
    if not ok:
        return
    user, _ = gl.check()
    if not user:
        return
    if up is None:
        start_session(user, None)
        return
    prof = load_profile(user["email"])
    start_session(user, prof)
    if prof is None:
        do_setup(user)  # first time: friendly setup
        return
    if up.is_protected(prof):
        print("This profile is protected.")
        if not lk.ask(user["email"], prof, block=True):
            gl.logout()
            end_session()
            print("Not unlocked, so I logged you out.\n")
            return
    print(f"Welcome back, {pname()}!\n")


def do_whoami():
    if not have_login():
        return
    user, note = gl.check()
    if user:
        extra = " (couldn't reach Google to double-check)" if note == "offline" else ""
        print(f"Logged in as {user['name']} ({user['email']}).{extra}\n")
    elif note == "expired":
        print("Your login expired (this happens about once a week in testing). Type /login again.\n")
    else:
        print("Not logged in. Type /login.\n")


def do_logout():
    if not have_login():
        return
    eyes_off()
    clear_pdf()
    clear_conversation()  # the next person in this session starts with a clean chat
    removed = gl.logout()
    end_session()
    print("Logged out. The saved login was removed from this PC and the chat was cleared.\n"
          if removed else "You weren't logged in.\n")


def do_profile():
    user = need_user()
    if user is None or not have_vault():
        return
    prof = load_profile(user["email"])
    if prof is None:
        print("No profile yet. Type /setup.\n")
        return
    print(up.summary(prof))
    print(f"Google account: {user['email']}\n")


def startup():
    """Greets a returning user. Asks for the passkey first if the profile is protected."""
    if gl is None or up is None:
        return ""
    try:
        user, note = gl.check()
    except Exception:
        return ""
    if not user:
        return ""
    prof = load_profile(user["email"])
    start_session(user, prof)
    if prof is None:
        return f"You're logged in as {user['name']}. Type /setup to finish setting up.\n"
    if up.is_protected(prof):
        print(f"Hi {pname()}! This profile is protected.")
        if not lk.ask(user["email"], prof, block=True):
            print("Still locked. Bye!")
            sys.exit(0)
    return f"Welcome back, {pname()}!\n"


greeting = startup()
print("Assistant is ready.")
print(HELP + "\n")
if greeting:
    print(greeting)

try:
    while True:
        parts = [get_mode()]
        if get_mood():
            parts.append(get_mood())
        if get_pdf_name():
            parts.append("pdf")
        if engine is not None and engine.is_running():
            parts.append("eye")
        if is_protected():
            parts.append("lock")
        shown = time.time()
        user_text = input(f"You [{' | '.join(parts)}]: ").strip()
        idle = time.time() - shown

        # auto-lock: if you were away too long, lock first and don't send what was typed
        if is_protected():
            minutes = up.get_autolock(session["profile"])
            if minutes and idle > minutes * 60:
                do_lock(f"(Auto-locked after {minutes} minutes idle. Your message was not sent.)")
                continue

        if not user_text:
            continue
        if user_text.lower() in ("quit", "exit"):
            print("Bye!")
            break

        if user_text.startswith("/"):
            cmd, _, arg = user_text[1:].partition(" ")
            cmd, arg = cmd.lower(), arg.strip().lower()

            if cmd == "mood":
                if arg == "face":
                    if engine is not None and engine.is_running():
                        follow_face(True)
                        print("Mood now follows the camera.\n")
                    else:
                        print("Turn the eyes on first: /eyes on\n")
                elif set_mood(arg):
                    print(f"Mood updated: {get_mood() or 'off'}.\n")
                else:
                    print(HELP + "\n")
            elif cmd == "eyes":
                if arg == "on":
                    print(eyes_on() + "\n")
                elif arg == "off":
                    print(eyes_off() + "\n")
                elif arg == "status":
                    print((engine.status() if engine else "Eyes are off.") + "\n")
                else:
                    print(HELP + "\n")
            elif cmd == "login":
                do_login()
            elif cmd == "whoami":
                do_whoami()
            elif cmd == "logout":
                do_logout()
            elif cmd == "setup":
                u = need_user()
                if u:
                    do_setup(u)
            elif cmd == "profile":
                do_profile()
            elif cmd == "lock":
                do_lock_command()
            elif cmd == "autolock":
                do_autolock(arg)
            elif cmd == "pdf":
                if arg == "off":
                    print("PDF removed.\n" if clear_pdf() else "No PDF was loaded.\n")
                elif arg:
                    print("Uploading, please wait...")
                    print(load_pdf(user_text[1:].partition(" ")[2].strip()) + "\n")
                else:
                    name = get_pdf_name()
                    print(f"Loaded: {name}\n" if name else "No PDF loaded. Use /pdf <path>\n")
            elif cmd in PROMPTS:
                if get_pdf_name():
                    print("AI:", get_reply(PROMPTS[cmd]), "\n")
                else:
                    print("Load a PDF first with /pdf <path>\n")
            elif set_mode(cmd):
                print(f"Mode changed to {cmd}.\n")
            else:
                print(HELP + "\n")
            continue

        print("AI:", get_reply(user_text), "\n")
except (KeyboardInterrupt, EOFError):
    print("\nBye!")
finally:
    if engine is not None:
        engine.stop()  # always release the camera
    clear_pdf()        # deletes the uploaded PDF copy when you leave