"""Bounded private stdin/stdout PDF session. The renderer cannot supply paths or bytes."""
import base64
import contextlib
import io
import json
import sys
from brain_session import validate, ROOT, MAX_FRAME

MAX_INITIAL_FRAME = 14 * 1024 * 1024

def main():
    sys.path.insert(0, str(ROOT / "brain"))
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            from pdf_teacher import PDFTeacher, MAX_PDF_BYTES
    except (Exception, SystemExit):
        return 1
    tutor = None
    while True:
        limit = MAX_INITIAL_FRAME if tutor is None else MAX_FRAME
        raw = sys.stdin.buffer.readline(limit + 1)
        if not raw:
            return 0
        if len(raw) > limit or not raw.endswith(b"\n"):
            return 1
        try:
            request = json.loads(raw.decode("utf-8"))
            if not isinstance(request, dict):
                return 1
            if tutor is None:
                encoded = request.pop("pdf", None)
                if not isinstance(encoded, str) or len(encoded) > ((MAX_PDF_BYTES + 2) // 3) * 4:
                    return 1
            if not validate(request) or request["mode"] != "teacher":
                return 1
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                if tutor is None:
                    tutor = PDFTeacher(base64.b64decode(encoded, validate=True))
                    del encoded
                result = tutor.ask(request["text"], request["mood"])
            sys.stdout.write(json.dumps({"id": request["id"], **result}, ensure_ascii=True) + "\n")
            sys.stdout.flush()
            del raw, request
        except (Exception, SystemExit):
            return 1

if __name__ == "__main__":
    sys.exit(main())
