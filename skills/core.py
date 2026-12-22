"""Explicit, isolated skill registration and execution for SQUARE.

Only application-approved modules are loaded; user text is never an import path.
Network or account authorization belongs in each future integration.
"""
from dataclasses import dataclass
from importlib import import_module
import logging
import re
from typing import Callable

_LOG = logging.getLogger(__name__)
_NAME = re.compile(r"[a-z][a-z0-9_-]{0,39}\Z")
MAX_ARGUMENTS = 4000


class SkillInputError(ValueError):
    """A handler rejected its arguments; the registry displays its usage."""


class SkillUnavailableError(RuntimeError):
    """An expected failure with a safe, developer-written message only."""


@dataclass(frozen=True)
class Skill:
    name: str
    description: str
    usage: str
    handler: Callable[..., str]
    requires_vault: bool = False


@dataclass(frozen=True)
class SkillResult:
    status: str
    message: str

    @property
    def ok(self) -> bool:
        return self.status == "ok"


class SkillRegistry:
    """Stores the small set of developer-approved plug-ins."""

    def __init__(self, private_context=None):
        self._private_context = private_context
        self._skills: dict[str, Skill] = {}
        self._failed_modules: list[str] = []

    def register(self, skill: Skill) -> None:
        if not isinstance(skill, Skill):
            raise TypeError("Expected a Skill definition.")
        if not isinstance(skill.name, str) or not _NAME.fullmatch(skill.name):
            raise ValueError("Skill names must be lowercase and contain only letters, numbers, _ or -.")
        if skill.name in self._skills:
            raise ValueError("Duplicate skill name: " + skill.name)
        if not isinstance(skill.description, str) or not skill.description.strip():
            raise ValueError("A skill must have a description.")
        if not isinstance(skill.usage, str) or not skill.usage.strip():
            raise ValueError("A skill must have usage instructions.")
        if not callable(skill.handler):
            raise TypeError("A skill must have a callable handler.")
        self._skills[skill.name] = skill

    def load_module(self, module_name: str) -> bool:
        """Load an explicitly approved module exporting a SKILL definition.

        Import errors and broken registrations do not stop startup. The
        module name is supplied by the application, never by the CLI user.
        """
        try:
            self.register(import_module(module_name).SKILL)
        except (Exception, SystemExit) as exc:
            self._failed_modules.append(module_name)
            _LOG.warning("Skill module %s unavailable (%s)", module_name, type(exc).__name__)
            return False
        return True

    def available(self) -> tuple[Skill, ...]:
        return tuple(self._skills[name] for name in sorted(self._skills))

    @property
    def failed_modules(self) -> tuple[str, ...]:
        return tuple(self._failed_modules)

    def execute(self, name: str, arguments: str = "") -> SkillResult:
        """Run a registered handler and return a safe, consistent result."""
        if not isinstance(name, str):
            return SkillResult("invalid_input", "Invalid skill name. Type /skills for options.")
        skill = self._skills.get(name.strip().lower())
        if skill is None:
            return SkillResult("unknown_skill", "Unknown skill. Type /skills for available skills.")
        if not isinstance(arguments, str) or len(arguments) > MAX_ARGUMENTS:
            return SkillResult("invalid_input", "Invalid or excessively long skill arguments.")
        try:
            if skill.requires_vault:
                if self._private_context is None:
                    raise SkillUnavailableError("This skill requires SQUARE's unlocked Vault. Start python brain/chat.py.")
                result = skill.handler(arguments.strip(), self._private_context)
            else:
                result = skill.handler(arguments.strip())
            if not isinstance(result, str) or not result.strip():
                raise TypeError("Skill handlers must return nonempty text.")
            return SkillResult("ok", result)
        except SkillInputError:
            return SkillResult("invalid_input", "Usage: /skill " + skill.usage)
        except SkillUnavailableError as exc:
            # Only fixed, developer-written messages may use this exception.
            return SkillResult("failed", str(exc))
        except (Exception, SystemExit) as exc:
            # Never print raw exception details: future API failures could
            # contain personal data, credentials, or complete response bodies.
            _LOG.warning("Skill %s failed (%s)", skill.name, type(exc).__name__)
            return SkillResult("failed", "That skill couldn't finish. Please try again later.")
        # KeyboardInterrupt deliberately remains interruptible.

