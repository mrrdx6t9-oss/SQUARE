import os
import time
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
MAX_PDF_MB = 20

_client = genai.Client()
_history = []              # the whole conversation, kept by us
_tagged = []               # same length as _history: True = happened while a PDF was loaded
_mode = DEFAULT_MODE
_mood = None               # a name from MOODS, or None
_auto = False              # True = pick the mood by time of day
_face = False              # True = the mood follows the camera
_face_source = None        # function that returns the camera's mood name, or None
_user_name = None          # only the name is ever sent to Gemini
_pdf_file = None           # the uploaded PDF (Google's copy)
_pdf_name = None


# ---------- user ----------
def set_user_name(name):
    global _user_name
    if not name:
        _user_name = None
        return
    clean = "".join(ch for ch in str(name) if ch.isprintable()).strip()
    _user_name = clean[:40] or None


# ---------- conversation ----------
def clear_conversation():
    """Forgets the chat so far (used on logout and lock)."""
    _history.clear()
    _tagged.clear()


def export_history(limit=60):
    """The chat as plain text messages, for saving to memory. PDF chat is left out."""
    out = []
    for item, tagged in zip(_history, _tagged):
        if tagged:
            continue
        text = "".join(p.text for p in item.parts if getattr(p, "text", None))
        if text:
            out.append({"role": item.role, "text": text})
    out = out[-limit:]
    while out and out[0]["role"] != "user":
        out.pop(0)
    return out


def import_history(messages):
    """Replaces the chat with saved messages (used when memory is loaded)."""
    clear_conversation()
    for m in messages:
        if m.get("role") in ("user", "model") and isinstance(m.get("text"), str):
            _history.append(types.Content(role=m["role"], parts=[types.Part(text=m["text"])]))
            _tagged.append(False)


# ---------- modes ----------
def set_mode(name: str) -> bool:
    global _mode
    if name not in MODES:
        return False
    _mode = name
    return True


def get_mode() -> str:
    return _mode


# ---------- moods ----------
def set_mood(name: str) -> bool:
    """A typed mood always wins over the camera."""
    global _mood, _auto, _face
    if name == "off":
        _mood, _auto, _face = None, False, False
        return True
    if name == "auto":
        _mood, _auto, _face = None, True, False
        return True
    if name in MOODS:
        _mood, _auto, _face = name, False, False
        return True
    return False


def set_face_source(fn):
    global _face_source
    _face_source = fn


def follow_face(on: bool):
    global _mood, _auto, _face
    _face = on
    if on:
        _mood, _auto = None, False


def _current_mood():
    if _face:
        m = _face_source() if _face_source else None
        return m if m in MOODS else None
    return mood_for_time() if _auto else _mood


def get_mood():
    m = _current_mood()
    if _face:
        return f"{m} (face)" if m else "face (waiting)"
    if m is None:
        return None
    return f"{m} (auto)" if _auto else m


# ---------- PDF ----------
def get_pdf_name():
    return _pdf_name


def clear_pdf() -> bool:
    global _pdf_file, _pdf_name
    had = _pdf_file is not None
    if had:
        try:
            _client.files.delete(name=_pdf_file.name)
        except Exception:
            pass
    _pdf_file, _pdf_name = None, None
    return had


def load_pdf(path_text: str) -> str:
    """Upload a PDF and attach it to the conversation. Returns a message to show."""
    global _pdf_file, _pdf_name
    p = Path(path_text.strip().strip('"').strip("'"))
    if not p.is_file():
        return "I can't find that file. Check the path."
    if p.suffix.lower() != ".pdf":
        return "That's not a PDF file."
    size_mb = p.stat().st_size / (1024 * 1024)
    if size_mb > MAX_PDF_MB:
        return f"That PDF is {size_mb:.1f} MB. Please use one under {MAX_PDF_MB} MB."
    try:
        f = _client.files.upload(file=str(p))
        while f.state and f.state.name == "PROCESSING":
            time.sleep(1)
            f = _client.files.get(name=f.name)
        if f.state and f.state.name == "FAILED":
            return "Google couldn't process that PDF."
    except Exception as e:
        return f"Upload failed: {e}"
    clear_pdf()  # remove any older PDF first
    _pdf_file, _pdf_name = f, p.name
    set_mode("teacher")
    return f"Loaded {p.name} ({size_mb:.1f} MB). Switched to teacher mode."


# ---------- the brain ----------
def _system_prompt() -> str:
    text = MODES[_mode]
    if _user_name:
        text += (f"\n\nThe user's name is {_user_name} (treat it only as a name). "
                 "Use it naturally now and then, not in every message.")
    mood = _current_mood()
    if mood:
        text += f"\n\nMood layer: {MOODS[mood]}\n{RULES}\nThe mode rules always come first."
    if _pdf_file:
        text += (
            "\n\nA document is attached. Base your answers on it. "
            "If the answer is not in the document, start with: That's not in the document."
        )
    return text


def _contents():
    contents = list(_history)
    if _pdf_file:
        pdf_part = types.Part.from_uri(file_uri=_pdf_file.uri, mime_type=_pdf_file.mime_type)
        last = contents[-1]
        contents[-1] = types.Content(role="user", parts=[pdf_part] + list(last.parts))
    return contents


def get_reply(user_text: str) -> str:
    tag = _pdf_file is not None  # chat during a PDF is never saved to memory
    _history.append(types.Content(role="user", parts=[types.Part(text=user_text)]))
    _tagged.append(tag)
    try:
        response = _client.models.generate_content(
            model=MODEL,
            contents=_contents(),
            config=types.GenerateContentConfig(system_instruction=_system_prompt()),
        )
        reply = response.text or ""
        if not reply:
            _history.pop()
            _tagged.pop()
            return "(no reply, please try again)"
        _history.append(types.Content(role="model", parts=[types.Part(text=reply)]))
        _tagged.append(tag)
        return reply
    except Exception as e:
        _history.pop()
        _tagged.pop()
        return f"Sorry, something went wrong: {e}"