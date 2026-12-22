"""Primary Google Calendar: list upcoming events and create one personal event."""
from datetime import datetime, timedelta, timezone
import re
import uuid

from .core import Skill, SkillInputError, SkillUnavailableError
from .google_session import CALENDAR_URL
from .http import plain_text

CAPABILITY = "calendar"
MAX_EVENTS = 10
_DATE_TIME = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?(?:Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)\Z")


def _parse_time(value):
    if not _DATE_TIME.fullmatch(value):
        raise SkillInputError("Use a date and time with a UTC offset.")
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise SkillInputError("Invalid date or time.") from None


def _event_time(item, key):
    data = item.get(key)
    if not isinstance(data, dict):
        return "time not supplied"
    timed = plain_text(data.get("dateTime"), 50)
    date = plain_text(data.get("date"), 20)
    return timed or (date + " (all-day date)" if date else "time not supplied")


def _upcoming(ctx, days):
    now = datetime.now(timezone.utc)
    data = ctx.request(CAPABILITY, CALENDAR_URL, {
        "timeMin": now.isoformat(timespec="seconds"),
        "timeMax": (now + timedelta(days=days)).isoformat(timespec="seconds"),
        "singleEvents": "true", "orderBy": "startTime", "showDeleted": "false",
        "maxResults": MAX_EVENTS, "fields": "nextPageToken,items(summary,start,end,status)",
    })
    events = data.get("items", [])
    if not isinstance(events, list):
        raise SkillUnavailableError("Google Calendar returned an unexpected event list.")
    lines = [f"Primary calendar — next {days} day(s), up to {MAX_EVENTS} events"]
    for event in events[:MAX_EVENTS]:
        if not isinstance(event, dict) or event.get("status") == "cancelled":
            continue
        title = plain_text(event.get("summary"), 250) or "(Untitled event)"
        lines.append(f"  • {title}\n    {_event_time(event, 'start')} → {_event_time(event, 'end')}")
    if len(lines) == 1:
        lines.append("  No events returned in this period.")
    if data.get("nextPageToken"):
        lines.append("  More events exist; this is the first page.")
    return "\n".join(lines)


def _add(ctx, value):
    parts = [p.strip() for p in value.split("|", 2)]
    if len(parts) != 3:
        raise SkillInputError("Enter start | end | title.")
    start, end = _parse_time(parts[0]), _parse_time(parts[1])
    title = parts[2]
    if end <= start or not title or len(title) > 200 or not title.isprintable():
        raise SkillInputError("End must be after start; title must be nonempty (max 200 characters).")
    start_text, end_text = start.isoformat(timespec="seconds"), end.isoformat(timespec="seconds")
    payload = {
        "id": uuid.uuid4().hex, "summary": title,
        "start": {"dateTime": start_text}, "end": {"dateTime": end_text},
    }
    preview = (f"Create a personal calendar event (no guests):\n  Title: {title}"
               f"\n  Start: {start_text}\n  End: {end_text}")
    result = ctx.confirmed_write(CAPABILITY, CALENDAR_URL, payload, preview, "CREATE",
                                 params={"fields": "id,status,summary"})
    if result is None:
        return "Cancelled. No calendar event was created."
    if not isinstance(result.get("id"), str) or not result["id"] or result.get("status") == "cancelled":
        raise SkillUnavailableError("Google did not confirm creation. Check your calendar before retrying.")
    return f"Event created: {title}\nhttps://calendar.google.com/"


def run(arguments, ctx):
    action, _, value = arguments.partition(" ")
    action, value = action.lower(), value.strip()
    if action == "connect" and not value:
        return ctx.connect(CAPABILITY)
    if action == "disconnect" and not value:
        return "Calendar session disconnected." if ctx.disconnect(CAPABILITY) else "Calendar was not connected."
    if action == "status" and not value:
        return "Calendar: " + ctx.status(CAPABILITY)
    if action in ("", "list", "upcoming"):
        if value and (len(value) > 2 or not value.isascii() or not value.isdecimal() or not 1 <= int(value) <= 30):
            raise SkillInputError("Choose between 1 and 30 days.")
        return _upcoming(ctx, int(value) if value else 7)
    if action == "add":
        return _add(ctx, value)
    raise SkillInputError("Unknown calendar action.")


SKILL = Skill(
    name="calendar",
    description="Personal Google Calendar: connect, upcoming events, and confirmed creation.",
    usage="calendar connect|disconnect|status|list [1-30 days]|add <start ISO+offset> | <end ISO+offset> | <title>",
    handler=run, requires_vault=True,
)
