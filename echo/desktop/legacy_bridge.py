"""One-shot, bounded adapter to SQUARE's original Python Brain and public Skills.

The native host chooses and validates the project directory. It passes one JSON
request through stdin. Never imports private skills, Vault, camera, file upload,
or account actions, and never writes conversation/skill data to any chat store.
"""
import contextlib
import importlib
import io
import json
import sys
from pathlib import Path

MAX_TEXT = 2000
MAX_REQUEST = 16384
MAX_REPLY = 12000
MODES = frozenset(("friendly", "teacher", "pa", "opponent"))
MOODS = frozenset(("chill", "caring", "playful", "sleepy", "hyper"))
PUBLIC_MODULES = {"time": "skills.clock", "weather": "skills.weather", "news": "skills.news"}


def reply(ok, text):
    return {"ok": bool(ok), "text": str(text)[:MAX_REPLY]}


def validate(request):
    if not isinstance(request, dict) or set(request) - {"kind", "text", "mode", "mood", "name"}:
        return None
    kind = request.get("kind")
    text = request.get("text", "")
    if not isinstance(text, str) or len(text) > MAX_TEXT or "\x00" in text:
        return None
    text = text.strip()
    if kind == "brain":
        if not text or request.get("mode") not in MODES or request.get("mood") not in MOODS:
            return None
        return {"kind": kind, "text": text, "mode": request["mode"], "mood": request["mood"]}
    if kind == "skill" and request.get("name") in PUBLIC_MODULES:
        return {"kind": kind, "name": request["name"], "text": text}
    return None


def perform(request, root):
    clean = validate(request)
    if clean is None:
        return reply(False, "That workspace request is not supported.")
    root = Path(root).resolve()
    if not (root / "brain" / "llm.py").is_file() or not (root / "skills" / "core.py").is_file():
        return reply(False, "Connect a verified SQUARE project folder first.")
    sys.path.insert(0, str(root))
    sys.path.insert(0, str(root / "brain"))
    try:
        # Library prints and provider error bodies are never forwarded.
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            if clean["kind"] == "skill":
                from skills.core import SkillRegistry
                registry = SkillRegistry()
                if not registry.load_module(PUBLIC_MODULES[clean["name"]]):
                    return reply(False, "The selected public skill is unavailable. Check the original SQUARE Python environment.")
                result = registry.execute(clean["name"], clean["text"])
                return reply(result.ok, result.message)
            try:
                llm = importlib.import_module("llm")
            except SystemExit:
                return reply(False, "Gemini is not configured. Set the existing SQUARE GEMINI_API_KEY privately on this device.")
            except ImportError:
                return reply(False, "The original Brain dependencies are missing. Install the project's requirements in its trusted Python environment.")
            llm.clear_conversation()
            if not llm.set_mode(clean["mode"]) or not llm.set_mood(clean["mood"]):
                return reply(False, "The selected Brain mode or mood is not supported.")
            # Step 1 Brain exposes structured, sanitized results. Keep compatibility
            # with the original checked-out Brain (including 5.6/5.7 fixtures).
            structured = getattr(llm, "get_reply_result", None)
            if callable(structured):
                result = structured(clean["text"])
                if isinstance(result, dict) and isinstance(result.get("ok"), bool) and isinstance(result.get("text"), str):
                    return reply(result["ok"], result["text"])
                return reply(False, "The Brain returned an invalid response.")
            result = llm.get_reply(clean["text"])
            # Older Brain returns raw provider exceptions as text; never display them.
            if not isinstance(result, str) or not result.strip() or result.startswith("Sorry, something went wrong:") or result == "(no reply, please try again)":
                return reply(False, "The Brain could not answer. Check your local Gemini setup and try again.")
            return reply(True, result)
    except (Exception, SystemExit):
        return reply(False, "The original SQUARE workspace could not complete this request.")
    finally:
        for path in (str(root / "brain"), str(root)):
            try:
                sys.path.remove(path)
            except ValueError:
                pass


def main():
    try:
        raw = sys.stdin.buffer.read(MAX_REQUEST + 1)
        if len(raw) > MAX_REQUEST:
            output = reply(False, "Workspace request was too large.")
        else:
            output = perform(json.loads(raw.decode("utf-8")), Path.cwd())
    except (Exception, SystemExit):
        output = reply(False, "Invalid workspace request.")
    print(json.dumps(output, ensure_ascii=True))


if __name__ == "__main__":
    main()
