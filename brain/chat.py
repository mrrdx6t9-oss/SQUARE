from llm import get_reply, set_mode, get_mode, set_mood, get_mood

HELP = (
    "Modes: /friendly  /teacher  /pa  /opponent\n"
    "Moods: /mood playful | chill | sleepy | hyper | caring | auto | off\n"
    "Type quit to exit."
)

print("Assistant is ready.")
print(HELP + "\n")

while True:
    mood = get_mood()
    label = f"{get_mode()} | {mood}" if mood else get_mode()
    user_text = input(f"You [{label}]: ").strip()
    if not user_text:
        continue
    if user_text.lower() in ("quit", "exit"):
        print("Bye!")
        break
    if user_text.startswith("/"):
        parts = user_text[1:].lower().split()
        if parts and parts[0] == "mood":
            arg = parts[1] if len(parts) > 1 else ""
            if set_mood(arg):
                print(f"Mood updated: {get_mood() or 'off'}.\n")
            else:
                print(HELP + "\n")
        elif parts and set_mode(parts[0]):
            print(f"Mode changed to {parts[0]}.\n")
        else:
            print(HELP + "\n")
        continue
    print("AI:", get_reply(user_text), "\n")