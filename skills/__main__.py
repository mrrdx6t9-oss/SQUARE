"""Test skills directly, without starting Gemini, camera or Vault."""
import sys

from . import build_registry, handle_skill_command


def main() -> int:
    registry = build_registry()
    if len(sys.argv) == 1 or sys.argv[1] in ("-h", "--help"):
        print(handle_skill_command(registry, "skills"))
        print("Run: python -m skills <name> [arguments]")
        return 0
    result = registry.execute(sys.argv[1], " ".join(sys.argv[2:]))
    print(result.message)
    return 0 if result.ok else 1


if __name__ == "__main__":
    sys.exit(main())
