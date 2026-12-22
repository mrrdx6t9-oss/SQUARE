import sys
import time
from pathlib import Path

from llm import (get_reply, set_mode, get_mode, set_mood, get_mood,
                 load_pdf, clear_pdf, get_pdf_name, set_face_source, follow_face,
                 set_user_name, clear_conversation, export_history, import_history)
from teacher_prompts import PROMPTS

# lets the brain find the eyes, vault and skills folders
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.append(str(ROOT / "eyes"))
sys.path.append(str(ROOT / "vault"))

import echo_voice
from skills import SkillUnavailableError, build_registry, handle_skill_command
from skills.private_session import PrivateSkillSession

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
    "Echo:  /echo boy | girl | open    /voice preview | on | off\n"
    "Modes: /friendly  /teacher  /pa  /opponent\n"
    "Moods: /mood playful | chill | sleepy | hyper | caring | auto | off\n"
    "Eyes:  /eyes on | off | status    /mood face (follow the camera)\n"
    "PDF:   /pdf <path>   /pdf off   /summary   /terms   /quiz\n"
    "You:   /login   /logout   /whoami   /setup   /profile\n"
    "Lock:  /lock   /autolock <minutes | off>   /passkey change\n"
    "Memory: /memory on | off | status | view | forget\n"
    "Safety: /recovery   /recovery new   /forget everything\n"
    "Skills: /skills   /skill <name> [arguments]\n"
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
        print("Your saved profile is damaged. Restore it before running setup.")
    return prof


def start_session(user, profile):
    private_skills.clear()
    session["user"], session["profile"] = user, profile
    set_user_name(profile.get("name") if profile else None)


def end_session():
    private_skills.clear()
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


# ---------- memory: saving and loading ----------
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


# ---------- recovery key ----------
def show_recovery_key(rk):
    """Shows the key once, clears the screen, then makes the user type it back. True if confirmed."""
    def show():
        lk.clear_screen()
        print("YOUR RECOVERY KEY (shown only once):\n")
        print("    " + rk + "\n")
        print("Write it on paper or save it in a password manager.")
        print("Do NOT take a screenshot, and do NOT keep it in the same Google Drive.")
        print("It lets you open your memory if you forget your passkey.\n")
        try:
            input("Press Enter when you've saved it...")
        except (KeyboardInterrupt, EOFError):
            return False
        finally:
            lk.clear_screen()
        return True

    if not show():
        return False
    tries = 0
    while tries < 3:
        text = lk.ask_hidden("Type the recovery key back to confirm (or type SHOW to see it again): ")
        if text is None:
            return False
        if text.strip().lower() == "show":
            if not show():
                return False
            continue
        if mem.same_recovery(text, rk):
            lk.clear_screen()
            return True
        tries += 1
        print("That doesn't match.")
    return False


def recovery_account_matches(user):
    current, note = gl.check()
    saved, problem = up.load(user["email"])
    active = session["profile"]
    return bool(saved and active and not problem
                and all(saved.get(k) == active.get(k) for k in ("protect", "passkey_hash", "memory"))
                and current and note in ("", "offline") and session["user"]
                and current["email"] == user["email"] == session["user"]["email"])


def make_recovery(user, prof):
    """Needs the memory key to be open. Returns True if a recovery key was made and confirmed."""
    rk = mem.new_recovery()
    if not show_recovery_key(rk):
        print("The recovery key wasn't confirmed, so nothing was changed.")
        return False
    if not recovery_account_matches(user):
        print("Account changed or unavailable. Recovery key not saved.")
        return False
    try:
        mem.add_recovery(user["email"], prof, rk)
    except (OSError, RuntimeError) as e:
        print(f"Couldn't save the recovery key: {e}")
        return False
    print("Recovery key saved. Keep it safe, because it's shown only once.\n")
    return True


def do_recovery(arg):
    user = need_user()
    if user is None or not have_vault() or not have_mem():
        return
    prof = session["profile"]
    if prof is None:
        print("Please /login and finish /setup first.\n")
        return
    if not recovery_account_matches(user) or not up.is_protected(prof):
        print("Reopen the terminal with your protected account.")
        return
    if not mem.has_setup(prof):
        print("There's no saved memory yet, so there's nothing for a recovery key to protect.")
        print("Type /memory on first.\n")
        return
    if arg == "":
        if mem.has_recovery(prof):
            print("Recovery key: YES. Type /recovery new if you want to replace it.\n")
        else:
            print("Recovery key: NO. Without one, a forgotten passkey means the memory is lost.")
            print("Type /recovery new to make one.\n")
        return
    if arg != "new":
        print("Use: /recovery   or   /recovery new\n")
        return
    if mem.has_recovery(prof):
        print("This replaces your old recovery key, which will stop working.")
        if not yes_no("Make a new recovery key?"):
            print("OK, nothing was changed.\n")
            return
    was_ready = mem_ready()
    print("Confirm your passkey first.")
    ok, pk = lk.ask_key(user["email"], prof, block=False)
    if not ok or not pk:
        print("Couldn't confirm the passkey, so nothing was changed.\n")
        return
    if not was_ready and not mem.open_key(prof, pk):
        print("I couldn't open your saved memory with that passkey.\n")
        return
    pk = None
    try:
        make_recovery(user, prof)
    finally:
        if not was_ready:
            mem.lock()
    print()


# ---------- forgot-passkey menu ----------
def recover_with_key(user, prof):
    """Returns (status, new_passkey). status is 'ok' or 'back'."""
    email = user["email"]
    print("\nEnter your recovery key (letters and numbers, dashes optional).")
    print("Press Enter on an empty line to go back.")
    good = None
    for _ in range(3):
        text = lk.ask_hidden("Recovery key (hidden): ")
        if text is None or not text.strip():
            return "back", None
        if mem.check_recovery(prof, text):
            good = text
            break
        print("That recovery key didn't work.")
    if good is None:
        print("Too many wrong tries. Going back.")
        return "back", None
    print("Recovery key accepted. Now pick a NEW passkey.")
    new_pk = lk.ask_new_passkey()
    if new_pk is None:
        print("No new passkey was set, so nothing was changed.")
        return "back", None
    print("Next, you'll get a NEW recovery key. The old one will stop working.")
    new_rk = mem.new_recovery()
    if not show_recovery_key(new_rk):
        print("The new recovery key wasn't confirmed, so nothing was changed.")
        return "back", None
    if not recovery_account_matches(user):
        print("Account changed or unavailable. Reset cancelled.")
        return "back", None
    try:
        ok = mem.reset_with_recovery(email, prof, good, new_pk, new_rk)
    except OSError as e:
        print(f"Couldn't save the change: {e}")
        return "back", None
    good = new_rk = None
    if not ok:
        print("Something went wrong with the recovery key. Nothing was changed.")
        return "back", None
    print("Passkey reset. Your memory is kept, and your new recovery key is the only one that works now.\n")
    return "ok", new_pk


def wipe_and_restart(user, prof):
    """Returns (status, None). status is 'ok' or 'back'."""
    email = user["email"]
    if mem is None or gl is None:
        print("The memory or login tools aren't available, so I can't wipe safely.")
        print("Did you run: pip install cryptography google-auth-oauthlib requests ?\n")
        return "back", None
    print("\nThis permanently deletes your saved memory (this PC and Google Drive) and replaces your passkey.")
    print("Even if file cleanup fails, the old keys will be removed. There is no undo.")
    if not yes_no("Wipe your memory and start fresh?"):
        return "back", None
    ok, msg, token = gl.reauthenticate(email)
    print(msg + "\n")
    if not ok or not token or not recovery_account_matches(user):
        return "back", None
    print("Choose a replacement passkey before erasing the old memory.")
    new_pk = lk.ask_new_passkey()
    if not new_pk:
        print("Wipe cancelled. Nothing was deleted.")
        return "back", None
    try:
        confirm = input("Type WIPE to permanently erase saved memory: ")
    except (EOFError, KeyboardInterrupt):
        return "back", None
    if confirm != "WIPE" or not recovery_account_matches(user):
        print("Wipe cancelled. Nothing was deleted.")
        return "back", None
    # Commit the new protected profile first. A failed save must leave the
    # old profile and its encrypted files intact.
    replacement = dict(prof)
    replacement.pop("memory", None)
    up.set_passkey(replacement, new_pk)
    try:
        up.save(email, replacement)
    except OSError:
        print("Could not save the protected profile. Nothing was deleted.")
        return "back", None
    prof.clear()
    prof.update(replacement)
    mem.lock()
    clear_conversation()
    try:
        notes = mem.delete_everywhere(email, token)
    except OSError:
        notes = ["File cleanup incomplete. Encrypted copies may remain."]
    for note in notes:
        print("Memory note: " + note)
    print("New passkey saved. Previous memory keys removed.")
    return "ok", None


def forgot_menu(user, prof):
    """Returns (status, new_passkey). status is 'ok', 'back' or 'fail'."""
    has_rec = bool(mem is not None and mem.has_recovery(prof))
    print("\nForgot your passkey? Choose:")
    if has_rec:
        print("  R      Reset it with your recovery key (your memory is kept)")
    print("  W      Wipe your saved memory and start fresh (needs a fresh Google sign-in)")
    print("  Enter  Go back")
    try:
        choice = input("Your choice: ").strip().lower()
    except (KeyboardInterrupt, EOFError):
        print()
        return "fail", None
    if choice == "r":
        if has_rec:
            return recover_with_key(user, prof)
        print("You don't have a recovery key. The only option is W (wipe).")
        return "back", None
    if choice == "w":
        return wipe_and_restart(user, prof)
    return "back", None


def unlock_flow(user, prof, block=True):
    """The passkey prompt, with the forgot-passkey menu. Returns (ok, passkey)."""
    while True:
        status, pk = lk.ask_key_or_forgot(user["email"], prof, block)
        if status == "ok":
            return True, pk
        if status == "cancel":
            return False, None
        res, pk = forgot_menu(user, prof)
        if res == "ok":
            return True, pk
        if res == "fail":
            return False, None
        # 'back': ask for the passkey again


# ---------- passkey change ----------
def do_passkey(arg):
    if arg != "change":
        print("Use: /passkey change\n")
        return
    user = need_user()
    if user is None or not have_vault():
        return
    if not session["user"] or session["user"]["email"] != user["email"]:
        print("Account changed. Reopen the private terminal.")
        return
    prof = session["profile"]
    if prof is None or not up.is_protected(prof):
        print("Protection is OFF, so there's no passkey to change. Type /setup.\n")
        return
    has_memory = bool(mem is not None and mem.has_setup(prof))
    if mem is None and isinstance(prof.get("memory"), dict):
        print(f"Memory tools aren't available: {MEM_ERROR}")
        print("Did you run: pip install cryptography ?\n")
        return
    print("Enter your CURRENT passkey.")
    ok, old = lk.ask_key(user["email"], prof, block=False)
    if not ok or not old:
        print("Couldn't confirm the passkey, so nothing was changed.\n")
        return
    new = lk.ask_new_passkey()
    if new is None:
        print("The passkey was not changed.\n")
        return
    if new == old:
        print("That's the same passkey, so nothing changed.\n")
        return
    current, note = gl.check()
    if note or not current or current["email"] != user["email"]:
        print("Cannot confirm the same account. Passkey unchanged.")
        return
    try:
        if has_memory:
            was_ready = mem.is_ready()
            if not was_ready and not mem.open_key(prof, old):
                print("I couldn't open your saved memory with the current passkey, so nothing was changed.\n")
                return
            try:
                mem.rewrap(user["email"], prof, new)
            finally:
                if not was_ready:
                    mem.lock()
        else:
            snap = (prof.get("passkey_hash"), prof.get("failed_attempts"), prof.get("locked_until"))
            up.set_passkey(prof, new)
            try:
                up.save(user["email"], prof)
            except OSError:
                prof["passkey_hash"], prof["failed_attempts"], prof["locked_until"] = snap
                raise
    except OSError as e:
        print(f"Couldn't save the change: {e}\n")
        return
    old = new = None
    print("Passkey changed. The old one no longer works." +
          (" Your memory was kept." if has_memory else "") + "\n")


# ---------- memory commands ----------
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
            prof["memory"]["enabled"] = False
            print("Could not enable memory. Check local storage.")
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
    print("- I save your chat text (the last 60 messages). Avoid typing secrets into chat.")
    print("- It's encrypted on this PC with a key made from your passkey, then stored in a hidden")
    print("  app folder in YOUR Google Drive. Only this app can see that folder.")
    print("- You'll get a recovery key right after, in case you forget your passkey.")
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
    print("Memory is ON. Your chat is now saved, encrypted.")
    print("\nNow let's make your recovery key, so a forgotten passkey doesn't destroy your memory.")
    if not make_recovery(user, prof):
        print("No recovery key yet. Type /recovery new to make one.")
        print("Without it, a forgotten passkey means the memory is lost.")
    print("Type /memory status to check.\n")


def memory_off(prof, user):
    if not mem_ready():
        print("Memory isn't on.\n")
        return
    save_memory_now()
    mem.lock()
    clear_conversation()
    prof["memory"]["enabled"] = False
    try:
        up.save(user["email"], prof)
    except OSError as e:
        print("Memory stopped for this session only. Could not save the preference.")
        return
    print("Memory is OFF. What was saved is kept, and /memory on opens it again.\n")


def memory_status(user, prof):
    if not mem.has_setup(prof):
        print("Memory: not set up. Type /memory on.\n")
        return
    print(f"Memory: {'ON' if mem_ready() else 'OFF'}")
    print("Recovery key: " + ("yes" if mem.has_recovery(prof) else "NO (type /recovery new)"))
    size = mem.local_size(user["email"])
    print("On this PC: " + (f"encrypted file, {size} bytes" if size else "nothing saved yet"))
    if mem_ready():
        print(f"Messages in this chat that will be saved: {len(export_history())}")
    print("In Google Drive: " + mem.drive_status(user["email"]) + "\n")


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
    if session["user"]["email"] != user["email"]:
        print("Account changed. Reopen the terminal before using memory.")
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


# ---------- forget everything ----------
def do_forget_everything():
    user = need_user()
    if user is None or not have_vault():
        return
    email = user["email"]
    prof = session["profile"] or load_profile(email)
    print("\nThis permanently deletes, on this PC and in Google Drive:")
    print("  - your saved memory   - your profile and passkey   - your saved login")
    print("There is no undo.")
    if not yes_no("Delete everything?"):
        print("OK, nothing was deleted.\n")
        return
    token = None
    if prof and up.is_protected(prof):
        print("Enter your passkey. If you forgot it, press Enter on an empty line "
              "to use a fresh Google sign-in instead.")
        status, pk = lk.ask_key_or_forgot(email, prof, block=False)
        pk = None
        if status == "cancel":
            print("Couldn't confirm the passkey, so nothing was deleted.\n")
            return
        if status == "forgot":
            ok, msg, token = gl.reauthenticate(email)
            print(msg)
            if not ok:
                print("Nothing was deleted.\n")
                return
    eyes_off()
    clear_pdf()
    notes = []
    if mem is not None:
        try:
            notes = mem.delete_everywhere(email, token)
        except Exception as e:
            notes = [f"Couldn't delete the memory: {e}"]
        mem.lock()
    else:
        notes = ["Memory tools aren't available, so any memory in Drive was not deleted."]
    try:
        up.delete(email)
    except OSError as e:
        print(f"Couldn't delete your profile file: {e}")
    clear_conversation()
    gl.logout()
    end_session()
    if lk is not None:
        lk.clear_screen()
    token = None
    for n in notes:
        print("Memory note: " + n)
    print("Everything was deleted from this PC, and your memory was removed from Drive.")
    print("One more click only you can do: in your Google Account, open Security > Third-party apps")
    print("and services, choose SQUARE and remove its access (myaccount.google.com/connections).\n")


# ---------- lock ----------
def do_lock(reason=""):
    lk.clear_screen()  # Hide the chat before PDF cleanup or memory sync can block.
    private_skills.clear()
    eyes_off()   # camera off
    clear_pdf()  # deletes the uploaded PDF copy from Google's side
    if mem_ready():
        save_memory_now()
        mem.lock()
        clear_conversation()  # the chat is saved, so it's wiped from RAM until you unlock
    lk.clear_screen()
    print("LOCKED. " + reason)
    print("Enter your passkey to continue (Ctrl+C to quit).")
    ok, pk = unlock_flow(session["user"], session["profile"], block=True)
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
    updated = dict(prof, settings=dict(echo_voice.settings(prof)))
    up.set_autolock(updated, n)
    try:
        up.save(session["user"]["email"], updated)
    except OSError as e:
        print(f"Couldn't save that: {e}\n")
        return
    prof["settings"] = updated["settings"]
    print(("Auto-lock is now off." if n == 0 else f"Auto-lock is now {n} minutes idle.") + note + "\n")


# ---------- setup, login, profile ----------
def do_setup(user):
    if not have_vault():
        return
    existing, problem = up.load(user["email"])
    if problem or (session["profile"] is not None and existing is None):
        print("Profile unavailable. Restore it before editing.")
        return
    if existing and isinstance(existing.get("memory"), dict):
        print("Your saved memory is tied to your passkey, so /setup is paused.")
        print("Use /passkey change to change the passkey. To start over completely,")
        print("use /memory forget first (it deletes the memory).\n")
        return
    if existing and not ob.confirm_passkey(user["email"], existing):
        print("I couldn't confirm your passkey, so nothing was changed.\n")
        return
    prof = ob.run(user["name"], existing)
    if prof is None:
        print()
        return
    try:
        current, note = gl.check()
        if note or not current or current["email"] != user["email"]:
            print("Could not confirm the same Google account. Nothing was saved.")
            return
        up.save(user["email"], prof)
    except OSError:
        print("Couldn't save your profile. Check local storage and try again.")
        return
    start_session(user, prof)
    print(f"\nAll set, {prof['name']}! Protection is {'ON' if prof['protect'] else 'OFF'}.")
    print(f"Echo {echo_voice.variant(prof).title()} is ready. Type /echo open to meet Echo.")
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
        ok, pk = unlock_flow(user, prof, block=True)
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
    private_skills.clear()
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
    if lk is not None:
        lk.clear_screen()  # remove private skill output from the visible terminal
    print("Logged out. The saved login was removed from this PC and the chat was cleared.\n"
          if removed else "You weren't logged in.\n")


def echo_command(cmd, arg):
    prof = session["profile"]
    if not prof or not session["user"]:
        print("Sign in and finish /setup first.")
        return
    style = echo_voice.variant(prof)
    prefs = echo_voice.settings(prof)
    if cmd == "echo" and arg == "open":
        import webbrowser
        if not webbrowser.open((ROOT / "avatar" / "index.html").as_uri() + "?echo=" + style):
            print("Could not launch your browser.")
        return
    if cmd == "voice" and arg == "preview":
        echo_voice.preview(style)
        return
    if cmd == "echo" and arg in ("boy", "girl"):
        change = {"echo": arg}
    elif cmd == "voice" and arg in ("on", "off"):
        change = {"echo_aloud": arg == "on"}
    else:
        print(f"Echo {style.title()} · Speech {'on' if prefs.get('echo_aloud') else 'off'}")
        print("/echo boy | girl | open    /voice preview | on | off")
        return
    updated = dict(prof, settings=dict(prefs, **change))
    try:
        up.save(session["user"]["email"], updated)
    except OSError:
        print("Couldn't save your Echo preference.")
        return
    prof.update(updated)
    echo_command("echo", "")


def answer(prompt):
    reply = get_reply(prompt)
    print("AI:", reply, "\n")
    prof = session["profile"]
    if echo_voice.settings(prof).get("echo_aloud") is True and reply:
        echo_voice.speak(echo_voice.variant(prof), reply)


def do_profile():
    user = need_user()
    if user is None or not have_vault():
        return
    prof = load_profile(user["email"])
    if prof is None:
        print("No profile yet. Type /setup.\n")
        return
    print(up.summary(prof))
    echo_command("echo", "")
    if mem is not None and mem.has_setup(prof):
        print(f"Memory: {'ON' if mem.is_enabled(prof) else 'OFF'}")
        print(f"Recovery key: {'yes' if mem.has_recovery(prof) else 'NO (type /recovery new)'}")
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
        ok, pk = unlock_flow(user, prof, block=True)
        if not ok:
            print("Still locked. Bye!")
            sys.exit(0)
        unlock_memory(pk)
        pk = None
    return f"Welcome back, {pname()}!\n"


def require_vault_skill_user():
    """Private skills run only after the real terminal Vault is unlocked."""
    if gl is None or up is None or lk is None:
        raise SkillUnavailableError("Vault is unavailable. Restore the Part 3 setup first.")
    user, profile = session["user"], session["profile"]
    if not user or not profile:
        raise SkillUnavailableError("Use /login and finish /setup before accessing private skills.")
    if not up.is_protected(profile):
        raise SkillUnavailableError("Turn on passkey protection with /setup before accessing private skills.")
    email = (user.get("email") or "").strip().lower()
    if not email:
        raise SkillUnavailableError("Sign in and unlock the Vault first.")
    return email


def require_google_skill_user():
    email = require_vault_skill_user()
    checked, note = gl.check()
    if not email or not checked or note or (checked.get("email") or "").strip().lower() != email:
        raise SkillUnavailableError("Google login could not be verified. Check your connection or /logout and /login again.")
    return email


private_skills = PrivateSkillSession(require_google_skill_user, require_vault_skill_user)
skill_registry = build_registry(private_skills)

recovery_entry = sys.argv[1:] == ["--vault-recovery"]
if recovery_entry:
    print("Forgot your passkey? Press Enter at the passkey prompt for recovery options.")
greeting = startup()
print("Assistant is ready.")
print(HELP + "\n")
if greeting:
    print(greeting)

# Fixed Windows launcher entry. Always run startup's existing unlock gate first.
if recovery_entry:
    if is_protected():
        do_recovery("")
    else:
        print("Sign in and set up a protected Vault profile before managing recovery.")
elif sys.argv[1:] == ["--vault-memory"]:
    if is_protected():
        do_memory("status")
        print("Use /memory on, /memory off, /memory status or /memory view.")
    else:
        print("Sign in and enable passkey protection with /setup before using memory.")
elif sys.argv[1:] == ["--vault-security"]:
    if is_protected():
        print("Vault protection is ON for this terminal.")
        do_autolock("")
        print("Use /lock now, /autolock 5 for five minutes, /autolock off, or /passkey change.")
    elif greeting:
        print("Use /setup to enable passkey protection.")
    else:
        print("Use /login and /setup before managing Vault protection.")
elif sys.argv[1:] == ["--vault-setup"]:
    if greeting and session["user"]:
        do_setup(session["user"])
    else:
        print("Sign in with /login first. Then use /setup to edit your profile.")
elif sys.argv[1:] == ["--vault-login"]:
    if greeting:
        do_whoami()
    elif have_vault() and have_login():
        do_login()
    print("Vault commands: /whoami, /logout, /login. Use quit to close this terminal.")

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
        prompt = f"You [{' | '.join(parts)}]: "
        minutes = up.get_autolock(session["profile"]) if is_protected() else 0
        line = lk.read_command(prompt, minutes * 60) if minutes else input(prompt)
        if line is None:
            do_lock("(Auto-locked after inactivity. Pending input discarded.)")
            continue
        user_text = line.strip()

        if not user_text:
            continue
        if user_text.lower() in ("quit", "exit"):
            print("Bye!")
            break

        if user_text.startswith("/"):
            cmd, _, arg = user_text[1:].partition(" ")
            raw_arg = arg.strip()
            cmd, arg = cmd.lower(), raw_arg.lower()

            skill_reply = handle_skill_command(skill_registry, cmd, raw_arg)
            if skill_reply is not None:
                print(skill_reply + "\n")
                continue

            if cmd in ("echo", "voice"):
                echo_command(cmd, arg)
            elif cmd == "mood":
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
                if u and session["user"] and u["email"] == session["user"]["email"]:
                    do_setup(u)
                elif u:
                    print("Account changed. Reopen the private terminal before setup.")
            elif cmd == "profile":
                do_profile()
            elif cmd == "lock":
                do_lock_command()
            elif cmd == "autolock":
                do_autolock(arg)
            elif cmd == "passkey":
                do_passkey(arg)
            elif cmd == "recovery":
                do_recovery(arg)
            elif cmd == "forget":
                if arg == "everything":
                    do_forget_everything()
                else:
                    print("Use: /forget everything   (or /memory forget to delete only the memory)\n")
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
                    answer(PROMPTS[cmd])
                else:
                    print("Load a PDF first with /pdf <path>\n")
            elif set_mode(cmd):
                print(f"Mode changed to {cmd}.\n")
            else:
                print(HELP + "\n")
            continue

        answer(user_text)
        autosave()
except (KeyboardInterrupt, EOFError):
    print("\nBye!")
finally:
    private_skills.clear()
    if engine is not None:
        engine.stop()  # always release the camera
    if mem_ready():
        print("Saving memory...")
        save_memory_now()
    clear_pdf()        # deletes the uploaded PDF copy when you leave
