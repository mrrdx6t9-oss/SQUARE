from llm import get_reply

print("Assistant is ready. Type 'quit' to exit.\n")

while True:
    user_text = input("You: ").strip()
    if not user_text:
        continue
    if user_text.lower() in ("quit", "exit"):
        print("Bye!")
        break
    print("AI:", get_reply(user_text), "\n")