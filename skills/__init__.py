"""Part 4: plug-in skill catalog."""
from .core import Skill, SkillInputError, SkillRegistry, SkillResult, SkillUnavailableError
from .cli import handle_skill_command

# Explicit allowlist. Future steps add their own module here.
_BUILTIN_MODULES = ("skills.clock", "skills.weather", "skills.news", "skills.calendar", "skills.gmail", "skills.spotify", "skills.files")


def build_registry(private_context=None) -> SkillRegistry:
    registry = SkillRegistry(private_context)
    for module in _BUILTIN_MODULES:
        registry.load_module(module)
    return registry


__all__ = [
    "Skill", "SkillInputError", "SkillRegistry", "SkillResult", "SkillUnavailableError",
    "build_registry", "handle_skill_command",
]

