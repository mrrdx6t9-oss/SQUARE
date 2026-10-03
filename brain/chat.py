from llm import get_reply, set_mode, get_mode

HELP = "Commands: /friendly  /teacher  /pa  /opponent   (type quit to exit)"

print("Assistant is ready.")
print(HELP + "\n")

while True:
    user_text = input(f"You [{get_mode()}]: ").strip()
    if not user_text:
        continue
    if user_text.lower() in ("quit", "exit"):
        print("Bye!")
        break
    if user_text.startswith("/"):
        name = user_text[1:].lower()
        if set_mode(name):
            print(f"Mode changed to {name}.\n")
        else:
            print(HELP + "\n")
        continue
    print("AI:", get_reply(user_text), "\n")