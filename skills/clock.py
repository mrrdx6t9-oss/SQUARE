"""A dependency-free demo skill that reports the computer's clock."""
from datetime import datetime, timezone
from .core import Skill, SkillInputError


def run(arguments: str) -> str:
    choice = arguments.strip().lower()
    if choice not in ("", "local", "utc"):
        raise SkillInputError("Choose local or UTC.")
    now = datetime.now(timezone.utc) if choice == "utc" else datetime.now().astimezone()
    zone = now.tzname() or "local timezone"
    return f"Computer time: {now:%Y-%m-%d %H:%M:%S} ({zone})."


SKILL = Skill(
    name="time",
    description="Read the computer's local clock or UTC.",
    usage="time [local|utc]",
    handler=run,
)
