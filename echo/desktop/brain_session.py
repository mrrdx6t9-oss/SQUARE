"""Private, bounded JSON-lines session using the original Brain (no Vault/skills).
Only the trusted native host can supply requests over this child's stdin.
"""
import contextlib
import io
import json
import sys
from pathlib import Path

MAX_FRAME = 16_384
MAX_TEXT = 2_000
MAX_REPLY = 12_000
MAX_TURNS = 12
MAX_CONTEXT_CHARS = 24_000
MODES = {"friendly", "teacher", "pa", "opponent"}
MOODS = {"chill", "caring", "playful", "sleepy", "hyper"}
ROOT = Path.cwd().resolve()


def validate(request):
    if not isinstance(request, dict) or set(request) != {"id", "text", "mode", "mood"}:
        return False
    return (
        isinstance(request["id"], str) and 1 <= len(request["id"]) <= 64
        and isinstance(request["text"], str) and bool(request["text"].strip())
        and len(request["text"]) <= MAX_TEXT and "\x00" not in request["text"]
        and isinstance(request["mode"], str) and request["mode"] in MODES
        and isinstance(request["mood"], str) and request["mood"] in MOODS
    )


def bounded_history(history, reserve=0):
    """Keep complete recent pairs, with no partial or undisplayed replies."""
    pairs = []
    for n in range(0, len(history) - 1, 2):
        a, b = history[n:n+2]
        if a["role"] == "user" and b["role"] == "model":
            pairs.append([dict(a), dict(b, text=b["text"][:MAX_REPLY])])
    result = []
    remaining = max(0, MAX_CONTEXT_CHARS - reserve)
    for pair in reversed(pairs[-MAX_TURNS:]):
        size = sum(len(row["text"]) for row in pair)
        if size > remaining:
            break
        result[0:0] = pair
        remaining -= size
    return result


def process(brain, request):
    if not brain.set_mode(request["mode"]) or not brain.set_mood(request["mood"]):
        return {"id": request["id"], "ok": False, "text": "The selected mode or mood is not supported by the local Brain."}
    brain.import_history(bounded_history(brain.export_history(), len(request["text"])))
    result = brain.get_reply_result(request["text"].strip())
    if not isinstance(result, dict) or not isinstance(result.get("ok"), bool) or not isinstance(result.get("text"), str):
        raise ValueError("invalid Brain response")
    if result["ok"]:
        brain.import_history(bounded_history(brain.export_history()))
    return {"id": request["id"], "ok": result["ok"], "text": result["text"][:MAX_REPLY]}


def main():
    if not (ROOT / "brain" / "providers.py").is_file():
        return 1
    sys.path.insert(0, str(ROOT / "brain"))
    # Keep SDK prints away from the protocol and do not forward raw errors.
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            import llm
            from groq_provider import create_groq_provider
            llm.create_provider = create_groq_provider
            llm.clear_conversation()
    except (Exception, SystemExit):
        return 1
    while True:
        raw = sys.stdin.buffer.readline(MAX_FRAME + 1)
        if not raw:
            return 0
        if len(raw) > MAX_FRAME or not raw.endswith(b"\n"):
            return 1
        try:
            request = json.loads(raw.decode("utf-8"))
            if not validate(request):
                return 1
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                result = process(llm, request)
            # ASCII JSON avoids console code-page issues on Windows.
            sys.stdout.write(json.dumps(result, ensure_ascii=True) + "\n")
            sys.stdout.flush()
        except (Exception, SystemExit):
            return 1


if __name__ == "__main__":
    sys.exit(main())
