"""Pure CLI adapter: skills can be used by the terminal without Gemini."""
from .core import SkillRegistry


def handle_skill_command(registry: SkillRegistry, command: str, arguments: str = "") -> str | None:
    """Return None for commands that do not belong to the skill system."""
    if command == "skills":
        if arguments.strip():
            return "Usage: /skills"
        lines = ["Available skills:"]
        for skill in registry.available():
            lines.append(f"  /skill {skill.usage} — {skill.description}")
        if not registry.available():
            lines.append("  No skills are currently available.")
        if registry.failed_modules:
            lines.append("Some skill modules could not load. Other skills and chat still work.")
        return "\n".join(lines)
    if command != "skill":
        return None
    parts = arguments.strip().split(maxsplit=1)
    if not parts:
        return "Usage: /skill <name> [arguments]. Type /skills to see the options."
    name = parts[0]
    raw_arguments = parts[1] if len(parts) == 2 else ""
    return registry.execute(name, raw_arguments).message
