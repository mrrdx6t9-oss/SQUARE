import os
from pathlib import Path
from dotenv import load_dotenv
from google import genai
from google.genai import types
from modes import MODES, DEFAULT_MODE

# Load the key from the .env file in the project root
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

if not os.getenv("GEMINI_API_KEY"):
    raise SystemExit("GEMINI_API_KEY not found. Check your .env file.")

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")

_client = genai.Client()
_history = []              # the whole conversation, kept by us
_mode = DEFAULT_MODE
_mood_line = ""            # Step 1.4 will fill this in


def set_mode(name: str) -> bool:
    global _mode
    if name not in MODES:
        return False
    _mode = name
    return True


def get_mode() -> str:
    return _mode


def _system_prompt() -> str:
    text = MODES[_mode]
    if _mood_line:
        text += "\n\nCurrent mood: " + _mood_line + "\nThe mode rules always come first."
    return text


def get_reply(user_text: str) -> str:
    _history.append(types.Content(role="user", parts=[types.Part(text=user_text)]))
    try:
        response = _client.models.generate_content(
            model=MODEL,
            contents=_history,
            config=types.GenerateContentConfig(system_instruction=_system_prompt()),
        )
        reply = response.text or ""
        if not reply:
            _history.pop()
            return "(no reply, please try again)"
        _history.append(types.Content(role="model", parts=[types.Part(text=reply)]))
        return reply
    except Exception as e:
        _history.pop()
        return f"Sorry, something went wrong: {e}"