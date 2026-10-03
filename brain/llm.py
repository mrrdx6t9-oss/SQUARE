import os
from pathlib import Path
from dotenv import load_dotenv
from google import genai
from google.genai import types
from modes import MODES, DEFAULT_MODE
from moods import MOODS, RULES, mood_for_time

# Load the key from the .env file in the project root
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

if not os.getenv("GEMINI_API_KEY"):
    raise SystemExit("GEMINI_API_KEY not found. Check your .env file.")

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")

_client = genai.Client()
_history = []              # the whole conversation, kept by us
_mode = DEFAULT_MODE
_mood = None               # a name from MOODS, or None
_auto = False              # True = pick the mood by time of day


def set_mode(name: str) -> bool:
    global _mode
    if name not in MODES:
        return False
    _mode = name
    return True


def get_mode() -> str:
    return _mode


def set_mood(name: str) -> bool:
    global _mood, _auto
    if name == "off":
        _mood, _auto = None, False
        return True
    if name == "auto":
        _mood, _auto = None, True
        return True
    if name in MOODS:
        _mood, _auto = name, False
        return True
    return False


def _current_mood():
    return mood_for_time() if _auto else _mood


def get_mood():
    m = _current_mood()
    if m is None:
        return None
    return f"{m} (auto)" if _auto else m


def _system_prompt() -> str:
    text = MODES[_mode]
    mood = _current_mood()
    if mood:
        text += f"\n\nMood layer: {MOODS[mood]}\n{RULES}\nThe mode rules always come first."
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