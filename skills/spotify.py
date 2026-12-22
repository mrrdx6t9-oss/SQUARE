"""Explicit, terminal-only Spotify controls; no audio or AI ingestion."""
from .core import Skill, SkillInputError, SkillUnavailableError
from .http import plain_text
from .spotify_session import TRACK_ID


def _track_title(item):
    if not isinstance(item, dict):
        return ""
    title = plain_text(item.get("name"), 200)
    artists = item.get("artists")
    if isinstance(artists, list):
        names = [plain_text(a.get("name"), 100) for a in artists[:5] if isinstance(a, dict)]
        names = [name for name in names if name]
        if names:
            title += " — " + ", ".join(names)
    return title


def _id(value):
    if value.startswith("spotify:track:"):
        value = value.removeprefix("spotify:track:")
    # Accept only Spotify track IDs or their canonical track URI, not URLs.
    return value if TRACK_ID.fullmatch(value) else None


def run(arguments, ctx):
    spotify = ctx.spotify
    action, _, value = arguments.partition(" ")
    action, value = action.lower(), value.strip()
    if action == "connect" and not value:
        return spotify.connect()
    if action == "disconnect" and not value:
        return "Spotify disconnected." if spotify.disconnect() else "Spotify was not connected."
    if action == "status" and not value:
        return "Spotify: " + spotify.status()
    if action == "search" and value and len(value) <= 200 and value.isprintable():
        data = spotify.request("search", value)
        tracks = data.get("tracks") if isinstance(data, dict) else None
        if not isinstance(tracks, dict) or not isinstance(tracks.get("items"), list):
            raise SkillUnavailableError("Spotify returned an unexpected search result.")
        lines = ["Spotify search — up to 5 tracks"]
        for track in tracks["items"][:5]:
            if not isinstance(track, dict):
                continue
            track_id = track.get("id")
            title = _track_title(track)
            if not title or not isinstance(track_id, str) or not TRACK_ID.fullmatch(track_id):
                continue
            lines.append(f"  • {title}\n    spotify:track:{track_id}\n    https://open.spotify.com/track/{track_id}")
        if len(lines) == 1:
            lines.append("  No matching tracks returned.")
        return "\n".join(lines)
    if action == "now" and not value:
        data = spotify.request("now")
        if data is None:
            return "No active Spotify playback. Open Spotify and start a track."
        item = data.get("item")
        state = "Playing" if data.get("is_playing") is True else "Paused" if data.get("is_playing") is False else "Playback state unavailable"
        device = data.get("device")
        name = plain_text(device.get("name"), 100) if isinstance(device, dict) else ""
        lines = [f"Spotify — {state}: {_track_title(item) or '(track details unavailable)'}"]
        kind = data.get("currently_playing_type")
        if isinstance(item, dict) and isinstance(item.get("id"), str) and TRACK_ID.fullmatch(item["id"]) and kind in ("track", "episode"):
            lines.append(f"https://open.spotify.com/{kind}/" + item["id"])
        if name:
            lines.append("Device: " + name)
        return "\n".join(lines)
    if action == "play":
        track_id = _id(value) if value else None
        if value and not track_id:
            raise SkillInputError("Use the track URI from Spotify search.")
        result = spotify.request("play", track_id)
        if result is not None:
            raise SkillUnavailableError("Spotify did not confirm playback. Check your active device.")
        return "Playback request accepted by Spotify."
    if action in ("pause", "next", "previous") and not value:
        result = spotify.request(action)
        if result is not None:
            raise SkillUnavailableError("Spotify did not confirm the command. Check the player.")
        return f"Spotify accepted the {action} command."
    raise SkillInputError("Unknown Spotify command.")


SKILL = Skill(
    name="spotify",
    description="Connect to Spotify, search tracks, see playback, and control your active device.",
    usage="spotify connect|disconnect|status|now|search <song>|play [track URI]|pause|next|previous",
    handler=run, requires_vault=True,
)
