import os
from pathlib import Path
from dotenv import load_dotenv
from google import genai
from google.genai import types

# Load the key from the .env file in the project root
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

if not os.getenv("GEMINI_API_KEY"):
    raise SystemExit("GEMINI_API_KEY not found. Check your .env file.")

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")
SYSTEM_PROMPT = "You are a friendly personal assistant. Keep replies short and clear."

_client = genai.Client()
_chat = _client.chats.create(
    model=MODEL,
    config=types.GenerateContentConfig(system_instruction=SYSTEM_PROMPT),
)


def get_reply(user_text: str) -> str:
    try:
        response = _chat.send_message(user_text)
        return response.text or "(no reply, please try again)"
    except Exception as e:
        return f"Sorry, something went wrong: {e}"