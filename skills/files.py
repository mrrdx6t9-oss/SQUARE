"""Find filenames, never contents, in chosen folders and Drive metadata."""
from .core import Skill, SkillInputError, SkillUnavailableError
from .google_session import DRIVE_FIELDS, DRIVE_URL
from .http import plain_text

CAPABILITY = "drive-metadata"


def _drive(ctx, query):
    # Escape Drive query syntax in a single name-prefix literal. No fullText
    # query, file download, content scopes, or hidden app-data search.
    escaped = query.replace("\\", "\\\\").replace("'", "\\'")
    data = ctx.request(CAPABILITY, DRIVE_URL, {
        "q": f"trashed = false and name contains '{escaped}'",
        "spaces": "drive", "corpora": "user", "pageSize": 20, "fields": DRIVE_FIELDS,
    })
    files = data.get("files", [])
    if not isinstance(files, list):
        raise SkillUnavailableError("Drive returned an unexpected file list.")
    lines = ["Google Drive — filename prefix search (up to 20)"]
    for item in files[:20]:
        if not isinstance(item, dict):
            continue
        name = plain_text(item.get("name"), 250)
        if not name:
            continue
        mime = plain_text(item.get("mimeType"), 100)
        kind = "folder" if mime == "application/vnd.google-apps.folder" else mime or "file"
        modified = plain_text(item.get("modifiedTime"), 50)
        size = item.get("size")
        details = [kind]
        if modified:
            details.append("modified " + modified)
        if isinstance(size, str) and size.isascii() and size.isdecimal() and len(size) <= 18:
            details.append(f"{int(size):,} bytes")
        lines.append(f"  • {name}\n    {' | '.join(details)}")
    if len(lines) == 1:
        lines.append("  No matching file names returned. Try the beginning of a name.")
    if data.get("nextPageToken") or data.get("incompleteSearch"):
        lines.append("  Partial results; use a more specific filename prefix.")
    lines.append("Metadata only — nothing was downloaded or opened.")
    return "\n".join(lines)


def run(arguments, ctx):
    action, _, value = arguments.partition(" ")
    action, value = action.lower(), value.strip()
    if action == "connect" and value.lower() == "drive":
        return ctx.connect(CAPABILITY)
    if action == "disconnect" and value.lower() == "drive":
        return "Drive metadata disconnected." if ctx.disconnect(CAPABILITY) else "Drive metadata was not connected."
    if action == "status" and not value:
        return "Drive metadata: " + ctx.status(CAPABILITY) + "\n" + ctx.local_files.folders()
    if action == "add" and value:
        return ctx.local_files.add(value)
    if action == "folders" and not value:
        return ctx.local_files.folders()
    if action == "remove" and len(value) == 1 and value in "12345678":
        return ctx.local_files.remove(int(value))
    if action in ("local", "drive") and value and len(value) <= 200 and value.isprintable():
        if action == "local":
            return ctx.local_files.search(value)
        return _drive(ctx, value)
    raise SkillInputError("Unknown file finder command.")


SKILL = Skill(
    name="files",
    description="Find names in selected local folders or Google Drive metadata; no file content.",
    usage="files connect drive|disconnect drive|status|add <absolute folder>|folders|remove <number>|local <name>|drive <prefix>",
    handler=run, requires_vault=True,
)
