import sys
from pathlib import Path

from llm import (get_reply, set_mode, get_mode, set_mood, get_mood,
                 load_pdf, clear_pdf, get_pdf_name, set_face_source, follow_face)
from teacher_prompts import PROMPTS

# lets the brain find the eyes and vault folders (only used when you type /eyes on or /login)
ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT / "eyes"))
sys.path.append(str(ROOT / "vault"))

HELP = (
    "Modes: /friendly  /teacher  /pa  /opponent\n"
    "Moods: /mood playful | chill | sleepy | hyper | caring | auto | off\n"
    "Eyes:  /eyes on | off | status    /mood face (follow the camera)\n"
    "PDF:   /pdf <path>   /pdf off   /summary   /terms   /quiz\n"
    "Login: /login   /logout   /whoami\n"
    "Type quit to exit."
)

engine = None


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


def login_module():
    try:
        import google_login
        return google_login
    except Exception as e:
        print(f"Login isn't available: {e}")
        print("Did you run: pip install google-auth-oauthlib requests ?\n")
        return None


def do_login():
    g = login_module()
    if g is None:
        return
    user, _ = g.check()
    if user:
        print(f"Already logged in as {user['name']} ({user['email']}). Use /logout first to switch.\n")
        return
    ok, msg = g.login()
    print(msg + "\n")


def do_whoami():
    g = login_module()
    if g is None:
        return
    user, note = g.check()
    if user:
        extra = " (couldn't reach Google to double-check)" if note == "offline" else ""
        print(f"Logged in as {user['name']} ({user['email']}).{extra}\n")
    elif note == "expired":
        print("Your login expired (this happens about once a week in testing). Type /login again.\n")
    else:
        print("Not logged in. Type /login.\n")


def do_logout():
    g = login_module()
    if g is None:
        return
    print("Logged out. The saved login was removed from this PC.\n" if g.logout()
          else "You weren't logged in.\n")


print("Assistant is ready.")
print(HELP + "\n")

try:
    while True:
        parts = [get_mode()]
        if get_mood():
            parts.append(get_mood())
        if get_pdf_name():
            parts.append("pdf")
        if engine is not None and engine.is_running():
            parts.append("eye")
        user_text = input(f"You [{' | '.join(parts)}]: ").strip()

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