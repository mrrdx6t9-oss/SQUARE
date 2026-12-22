"""Part 4.1: plug-in skill catalog."""
from .core import Skill, SkillInputError, SkillRegistry, SkillResult
from .cli import handle_skill_command

# Explicit allowlist. Future steps add their own module here.
_BUILTIN_MODULES = ("skills.clock",)


def build_registry() -> SkillRegistry:
    registry = SkillRegistry()
    for module in _BUILTIN_MODULES:
        registry.load_module(module)
    return registry


__all__ = [
    "Skill", "SkillInputError", "SkillRegistry", "SkillResult",
    "build_registry", "handle_skill_command",
]
