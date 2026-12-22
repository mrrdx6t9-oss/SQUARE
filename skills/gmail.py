"""Gmail inbox/search and bounded previews; explicitly confirmed plain-text send."""
import base64
from email.message import EmailMessage
from email.headerregistry import Address
from email.errors import HeaderParseError
from email.policy import SMTP
import re

from .core import Skill, SkillInputError, SkillUnavailableError
from .google_session import GMAIL_URL
from .http import plain_text

READ = "gmail-read"
SEND = "gmail-send"
MAX_MESSAGES = 5
_ID = re.compile(r"[A-Za-z0-9_-]{1,128}\Z")
_EMAIL = re.compile(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+\Z")


def _headers(data):
    payload = data.get("payload")
    headers = payload.get("headers", []) if isinstance(payload, dict) else []
    result = {}
    if isinstance(headers, list):
        for item in headers:
            if isinstance(item, dict) and isinstance(item.get("name"), str):
                name = item["name"].lower()
                if name in ("from", "to", "subject", "date"):
                    result[name] = plain_text(item.get("value"), 300)
    return result


def _preview(ctx, message_id, listing=False):
    if message_id == "send" or not _ID.fullmatch(message_id):
        raise SkillInputError("Use the message ID printed by inbox or search.")
    # Explicit response field mask excludes body payload and attachment data.
    params = {
        "format": "metadata" if listing else "full",
        "fields": "id,payload(headers),snippet" if not listing else "id,payload(headers)",
    }
    if listing:
        params["metadataHeaders"] = ["From", "Subject", "Date"]
    data = ctx.request(READ, GMAIL_URL + "/" + message_id, params)
    if data.get("id") != message_id:
        raise SkillUnavailableError("Gmail returned an unexpected message.")
    headers = _headers(data)
    lines = [f"ID: {message_id}",
             f"  From: {headers.get('from') or '(not supplied)'}",
             f"  Subject: {headers.get('subject') or '(no subject)'}",
             f"  Date: {headers.get('date') or '(not supplied)'}"]
    if not listing:
        lines.append("  To: " + (headers.get("to") or "(not supplied)"))
        lines.append("  Preview: " + (plain_text(data.get("snippet"), 800) or "(no snippet supplied)"))
        lines.append("  Open Gmail to read the complete message. Attachments are not downloaded.")
    return "\n".join(lines)


def _list(ctx, query=None):
    params = {"maxResults": MAX_MESSAGES, "fields": "messages(id),nextPageToken"}
    if query is None:
        params["labelIds"] = "INBOX"
    else:
        params["q"] = query
    data = ctx.request(READ, GMAIL_URL, params)
    messages = data.get("messages", [])
    if not isinstance(messages, list):
        raise SkillUnavailableError("Gmail returned an unexpected message list.")
    lines = ["Gmail — " + ("Inbox" if query is None else "Search results") + f" (up to {MAX_MESSAGES})"]
    for entry in messages[:MAX_MESSAGES]:
        message_id = entry.get("id") if isinstance(entry, dict) else None
        if isinstance(message_id, str) and _ID.fullmatch(message_id):
            lines.append(_preview(ctx, message_id, listing=True))
    if len(lines) == 1:
        lines.append("  No matching messages returned.")
    if data.get("nextPageToken"):
        lines.append("  More matches exist; this is the first page.")
    return "\n\n".join(lines)


def _send(ctx, value):
    parts = [part.strip() for part in value.split("|", 2)]
    if len(parts) != 3:
        raise SkillInputError("Enter recipient | subject | body.")
    recipient, subject, body = parts
    if (len(recipient) > 254 or not _EMAIL.fullmatch(recipient)
            or not subject or len(subject) > 200 or not subject.isprintable()
            or not body or len(body) > 3000 or not body.isprintable()):
        raise SkillInputError("Use one email address and nonempty, single-line subject and body.")
    try:
        address = Address(addr_spec=recipient)
    except (ValueError, HeaderParseError):
        raise SkillInputError("Invalid recipient address.") from None
    sender = ctx.account(SEND)
    message = EmailMessage(policy=SMTP)
    message["From"] = sender
    message["To"] = address
    message["Subject"] = subject
    message.set_content(body)
    raw = base64.urlsafe_b64encode(message.as_bytes()).decode("ascii")
    preview = f"Send one plain-text email:\n  From: {sender}\n  To: {address.addr_spec}\n  Subject: {subject}\n  Body: {body}"
    result = ctx.confirmed_write(SEND, GMAIL_URL + "/send", {"raw": raw}, preview, "SEND",
                                 params={"fields": "id,threadId"})
    if result is None:
        return "Cancelled. No email was sent."
    if not isinstance(result.get("id"), str) or not result["id"]:
        raise SkillUnavailableError("Google did not confirm sending. Check Sent mail before retrying.")
    return f"Email sent to {address.addr_spec}."


def run(arguments, ctx):
    action, _, value = arguments.partition(" ")
    action, value = action.lower(), value.strip()
    if action in ("connect", "disconnect"):
        kind = {"read": READ, "send": SEND}.get(value.lower())
        if kind is None:
            raise SkillInputError("Choose read or send.")
        if action == "connect":
            return ctx.connect(kind)
        return f"{kind} disconnected." if ctx.disconnect(kind) else f"{kind} was not connected."
    if action == "status" and not value:
        return f"Gmail read: {ctx.status(READ)}\nGmail send: {ctx.status(SEND)}"
    if action in ("", "inbox") and not value:
        return _list(ctx)
    if action == "search" and value and len(value) <= 250 and value.isprintable():
        return _list(ctx, value)
    if action == "preview":
        return _preview(ctx, value)
    if action == "send":
        return _send(ctx, value)
    raise SkillInputError("Unknown Gmail action.")


SKILL = Skill(
    name="gmail",
    description="Gmail: separately connect read/send, inbox, search, preview, confirmed send.",
    usage="gmail connect|disconnect <read|send>; status; inbox; search <query>; preview <id>; send <email> | <subject> | <body>",
    handler=run, requires_vault=True,
)
