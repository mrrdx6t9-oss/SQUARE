from llm import (get_reply, set_mode, get_mode, set_mood, get_mood,
                 load_pdf, clear_pdf, get_pdf_name)
from teacher_prompts import PROMPTS

HELP = (
    "Modes: /friendly  /teacher  /pa  /opponent\n"
    "Moods: /mood playful | chill | sleepy | hyper | caring | auto | off\n"
    "PDF:   /pdf <path>   /pdf off   /summary   /terms   /quiz\n"
    "Type quit to exit."
)

print("Assistant is ready.")
print(HELP + "\n")

try:
    while True:
        parts = [get_mode()]
        if get_mood():
            parts.append(get_mood())
        if get_pdf_name():
            parts.append("pdf")
        user_text = input(f"You [{' | '.join(parts)}]: ").strip()

        if not user_text:
            continue
        if user_text.lower() in ("quit", "exit"):
            print("Bye!")
            break

        if user_text.startswith("/"):
            cmd, _, arg = user_text[1:].partition(" ")
            cmd, arg = cmd.lower(), arg.strip()

            if cmd == "mood":
                if set_mood(arg.lower()):
                    print(f"Mood updated: {get_mood() or 'off'}.\n")
                else:
                    print(HELP + "\n")
            elif cmd == "pdf":
                if arg.lower() == "off":
                    print("PDF removed.\n" if clear_pdf() else "No PDF was loaded.\n")
                elif arg:
                    print("Uploading, please wait...")
                    print(load_pdf(arg) + "\n")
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
finally:
    clear_pdf()  # deletes the uploaded copy when you leave