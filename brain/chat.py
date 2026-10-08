import sys
import time
from pathlib import Path

from llm import (get_reply, set_mode, get_mode, set_mood, get_mood,
                 load_pdf, clear_pdf, get_pdf_name, set_face_source, follow_face,
                 set_user_name, clear_conversation, export_history, import_history)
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

try:
    import memory as mem
    MEM_ERROR = None
except Exception as e:
    mem, MEM_ERROR = None, e

HELP = (
    "Modes: /friendly  /teacher  /pa  /opponent\n"
    "Moods: /mood playful | chill | sleepy | hyper | caring | auto | off\n"
    "Eyes:  /eyes on | off | status    /mood face (follow the camera)\n"
    "PDF:   /pdf <path>   /pdf off   /summary   /terms   /quiz\n"
    "You:   /login   /logout   /whoami   /setup   /profile\n"
    "Lock:  /lock   /autolock <minutes | off>\n"
    "Memory: /memory on | off | status | view | forget\n"
    "Type quit to exit."
)

engine = None
session = {"user": None, "profile": None}
unsynced = 0  # replies saved locally since the last upload to Drive


def pname():
    return (session["profile"] or {}).get("name") or "friend"


def yes_no(question):
    while True:
        try:
            a = input(question + " (yes/no): ").strip().lower()
        except (KeyboardInterrupt, EOFError):
            print()
            return False
        if a in ("y", "yes"):
            return True
        if a in ("n", "no"):
            return False
        print("Please type yes or no.")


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


# ---------- availability checks ----------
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


def have_mem():
    if mem is None:
        print(f"Memory isn't available: {MEM_ERROR}")
        print("Did you run: pip install cryptography ?\n")
        return False
    return True


def mem_ready():
    return bool(mem is not None and mem.is_ready())


def is_protected():
    return bool(up is not None and session["profile"] and up.is_protected(session["profile"]))


# ---------- sessions ----------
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


# ---------- memory ----------
def unlock_memory(passkey):
    """Opens the memory key with the passkey that was just typed, then loads the saved chat."""
    prof, user = session["profile"], session["user"]
    if mem is None or not user or not prof or not passkey or not mem.is_enabled(prof):
        return
    if not mem.open_key(prof, passkey):
        print("I couldn't open your saved memory with that passkey.")
        return
    msgs, notes = mem.load(user["email"])
    for n in notes:
        print("Memory note: " + n)
    if msgs:
        import_history(msgs)
        print(f"Loaded {len(msgs)} saved messages from memory.")
    else:
        print("Memory is on (nothing saved yet).")


def save_memory_now():
    """Saves the chat (encrypted) and sends it to Drive."""
    user = session["user"]
    if not (mem_ready() and user):
        return
    try:
        mem.save_local(user["email"], export_history())
    except OSError as e:
        print(f"Memory note: couldn't save on this PC: {e}")
        return
    ok, note = mem.upload(user["email"])
    if note:
        print("Memory note: " + note)


def autosave():
    """After each reply: save on this PC, and send to Drive every 5 replies."""
    global unsynced
    user = session["user"]
    if not (mem_ready() and user):
        return
    try:
        mem.save_local(user["email"], export_history())
    except OSError as e:
        print(f"Memory note: couldn't save on this PC: {e}")
        return
    unsynced += 1
    if unsynced >= 5:
        unsynced = 0
        ok, note = mem.upload(user["email"])
        if note:
            print("Memory note: " + note)


def memory_on(user, prof):
    email = user["email"]
    if mem_ready():
        print("Memory is already on.\n")
        return
    if not up.is_protected(prof):
        print("Memory needs protection ON, because your passkey makes the key.")
        print("Type /setup and choose yes first.\n")
        return

    if mem.has_setup(prof):  # turning an existing memory back on
        print("Enter your passkey to open your saved memory.")
        ok, pk = lk.ask_key(email, prof, block=False)
        if not ok or not pk:
            print("Couldn't confirm the passkey, so memory stays off.\n")
            return
        if not mem.open_key(prof, pk):
            print("I couldn't open the saved memory with that passkey.\n")
            return
        pk = None
        prof["memory"]["enabled"] = True
        try:
            up.save(email, prof)
        except OSError as e:
            print(f"Couldn't save that setting: {e}\n")
            mem.lock()
            return
        saved, notes = mem.load(email)
        for n in notes:
            print("Memory note: " + n)
        merged = mem.merge(saved, export_history())
        import_history(merged)
        save_memory_now()
        print(f"Memory is ON. {len(merged)} messages in memory.\n")
        return

    print("\nMemory lets me remember our chats next time.")
    print("- I save your chat text (the last 60 messages). PDFs, camera data and passwords are never saved.")
    print("- It's encrypted on this PC with a key made from your passkey, then stored in a hidden")
    print("  app folder in YOUR Google Drive. Only this app can see that folder.")
    print("- If you forget your passkey, the memory can't be opened. (A recovery key comes in the next step.)")
    print("- While memory is on, saved messages are sent to Gemini as part of the chat.\n")
    if not yes_no("Turn memory on?"):
        print("OK, memory stays off.\n")
        return
    print("Confirm your passkey to create the memory key.")
    ok, pk = lk.ask_key(email, prof, block=False)
    if not ok or not pk:
        print("Couldn't confirm the passkey, so memory stays off.\n")
        return
    try:
        mem.create(email, prof, pk)
    except OSError as e:
        print(f"Couldn't save the memory setup: {e}\n")
        return
    pk = None
    save_memory_now()
    print("Memory is ON. Your chat is now saved, encrypted. Type /memory status to check.\n")


def memory_off(prof, user):
    if not mem_ready():
        print("Memory isn't on.\n")
        return
    save_memory_now()
    mem.lock()
    prof["memory"]["enabled"] = False
    try:
        up.save(user["email"], prof)
    except OSError as e:
        print(f"Couldn't save that setting: {e}")
    print("Memory is OFF. What was saved is kept, and /memory on opens it again.\n")


def memory_status(user, prof):
    if not mem.has_setup(prof):
        print("Memory: not set up. Type /memory on.\n")
        return
    print(f"Memory: {'ON' if mem_ready() else 'OFF'}")
    size = mem.local_size(user["email"])
    print("On this PC: " + (f"encrypted file, {size} bytes" if size else "nothing saved yet"))
    if mem_ready():
        print(f"Messages in this chat that will be saved: {len(export_history())}")
    print("In Google Drive: " + mem.drive_status() + "\n")


def memory_view():
    if not mem_ready():
        print("Memory is off, so there's nothing to show. Type /memory on.\n")
        return
    msgs = export_history()
    if not msgs:
        print("Nothing saved yet.\n")
        return
    print(f"Last {min(len(msgs), 20)} of {len(msgs)} saved messages:")
    for m in msgs[-20:]:
        who = "You" if m["role"] == "user" else "AI"
        text = m["text"].replace("\n", " ")
        print(f"  {who}: {text[:120]}{'...' if len(text) > 120 else ''}")
    print()


def memory_forget(user, prof):
    if not mem.has_setup(prof):
        print("Nothing is saved.\n")
        return
    print("This permanently deletes your saved memory (this PC and Google Drive) and clears the chat.")
    if not yes_no("Are you sure?"):
        print("OK, nothing was deleted.\n")
        return
    ok, _ = lk.ask_key(user["email"], prof, block=False)
    if not ok:
        print("Couldn't confirm the passkey, so nothing was deleted.\n")
        return
    notes = mem.forget(user["email"], prof)
    clear_conversation()
    for n in notes:
        print("Memory note: " + n)
    print("Memory deleted and the chat cleared.\n")


def do_memory(arg):
    user = need_user()
    if user is None or not have_vault() or not have_mem():
        return
    prof = session["profile"]
    if prof is None or session["user"] is None:
        print("Please /login and finish /setup first.\n")
        return
    if arg == "on":
        memory_on(user, prof)
    elif arg == "off":
        memory_off(prof, user)
    elif arg == "status":
        memory_status(user, prof)
    elif arg == "view":
        memory_view()
    elif arg == "forget":
        memory_forget(user, prof)
    else:
        print("Use: /memory on | off | status | view | forget\n")


# ---------- lock ----------
def do_lock(reason=""):
    eyes_off()   # camera off
    clear_pdf()  # deletes the uploaded PDF copy from Google's side
    if mem_ready():
        save_memory_now()
        mem.lock()
        clear_conversation()  # the chat is saved, so it's wiped from RAM until you unlock
    lk.clear_screen()
    print("LOCKED. " + reason)
    print("Enter your passkey to continue (Ctrl+C to quit).")
    ok, pk = lk.ask_key(session["user"]["email"], session["profile"], block=True)
    if not ok:
        print("Still locked. Bye!")
        sys.exit(0)
    lk.clear_screen()
    unlock_memory(pk)
    pk = None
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


# ---------- setup, login, profile ----------
def do_setup(user):
    if not have_vault():
        return
    existing = load_profile(user["email"])
    if existing and isinstance(existing.get("memory"), dict):
        print("Your saved memory is locked to your current passkey, so /setup is paused.")
        print("Changing the passkey would lock you out of it. Type /memory forget first")
        print("(this deletes the memory), or wait for the recovery key in the next step.\n")
        return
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
              "(change it with /autolock). Type /memory on if you want me to remember our chats.")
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
        ok, pk = lk.ask_key(user["email"], prof, block=True)
        if not ok:
            gl.logout()
            end_session()
            print("Not unlocked, so I logged you out.\n")
            return
        unlock_memory(pk)
        pk = None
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
    if mem_ready():
        save_memory_now()  # saved first, then the key and the chat are wiped
    if mem is not None:
        mem.lock()
    clear_conversation()   # the next person in this session starts with a clean chat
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
    if mem is not None and mem.has_setup(prof):
        print(f"Memory: {'ON' if mem.is_enabled(prof) else 'OFF'}")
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
        ok, pk = lk.ask_key(user["email"], prof, block=True)
        if not ok:
            print("Still locked. Bye!")
            sys.exit(0)
        unlock_memory(pk)
        pk = None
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
        if mem_ready():
            parts.append("mem")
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
            elif cmd == "memory":
                do_memory(arg)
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
        autosave()
except (KeyboardInterrupt, EOFError):
    print("\nBye!")
finally:
    if engine is not None:
        engine.stop()  # always release the camera
    if mem_ready():
        print("Saving memory...")
        save_memory_now()
    clear_pdf()        # deletes the uploaded PDF copy when you leave