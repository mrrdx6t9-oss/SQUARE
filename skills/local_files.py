"""Names-only search of explicitly selected folders. Never opens file contents."""
from dataclasses import dataclass
import os
from pathlib import Path
import stat
import time

from .core import SkillInputError, SkillUnavailableError

MAX_ROOTS = 8
MAX_RESULTS = 20
MAX_ENTRIES = 10000
MAX_DEPTH = 25
SEARCH_SECONDS = 3
CONFIRM_SECONDS = 60


def _display(value):
    # Preserve spaces/case in paths; neutralize terminal controls.
    return "".join(c if c.isprintable() else "?" for c in str(value))


def _excluded(info, name):
    attrs = getattr(info, "st_file_attributes", 0)
    return (name.startswith(".") or stat.S_ISLNK(info.st_mode)
            or bool(attrs & (stat.FILE_ATTRIBUTE_REPARSE_POINT | stat.FILE_ATTRIBUTE_HIDDEN)))


@dataclass(frozen=True)
class Root:
    path: Path
    device: int
    inode: int


def _selected_path(value):
    if len(value) > 1000 or not value or not value.isprintable():
        raise SkillInputError("Enter an absolute folder path.")
    if len(value) >= 2 and value[0] == value[-1] == '"':
        value = value[1:-1].strip()
    try:
        path = Path(value).expanduser()
        if not path.is_absolute() or str(path).startswith(("\\\\", "//")):
            raise SkillInputError("Choose an absolute local folder, not a network share.")
        resolved = path.resolve(strict=True)
        if resolved == Path(resolved.anchor) or str(resolved).startswith(("\\\\", "//")):
            raise SkillUnavailableError("Choose a specific local folder, not a filesystem root or network share.")
        info = resolved.lstat()
        if not stat.S_ISDIR(info.st_mode) or _excluded(info, resolved.name):
            raise SkillUnavailableError("Choose an existing visible local directory, not a link or reparse point.")
        return Root(resolved, info.st_dev, info.st_ino)
    except (OSError, RuntimeError, ValueError) as exc:
        if isinstance(exc, (SkillInputError, SkillUnavailableError)):
            raise
        raise SkillUnavailableError("Could not access that folder. Check its path and permissions.") from None


def _valid_dir(path, root, *, is_root=False):
    try:
        info = path.lstat()
        if (_excluded(info, path.name) or not stat.S_ISDIR(info.st_mode)
                or info.st_dev != root.device or path.resolve(strict=True) != path):
            return False
        return not is_root or info.st_ino == root.inode
    except (OSError, RuntimeError):
        return False


def _search(roots, query):
    """Return bounded matches and completeness notes using only directory metadata."""
    needle = query.casefold()
    deadline = time.monotonic() + SEARCH_SECONDS
    matches = []
    visited = 0
    skipped = 0
    limited = False
    # Stack of explicitly chosen roots and their subdirectories, no link traversal.
    pending = [(index, root, root.path, 0) for index, root in reversed(list(enumerate(roots, 1)))]
    while pending:
        if visited >= MAX_ENTRIES or len(matches) >= MAX_RESULTS or time.monotonic() >= deadline:
            limited = True
            break
        index, root, directory, depth = pending.pop()
        if not _valid_dir(directory, root, is_root=directory == root.path):
            skipped += 1
            continue
        try:
            with os.scandir(directory) as entries:
                for entry in entries:
                    if visited >= MAX_ENTRIES or len(matches) >= MAX_RESULTS or time.monotonic() >= deadline:
                        limited = True
                        break
                    visited += 1
                    try:
                        info = entry.stat(follow_symlinks=False)
                        if _excluded(info, entry.name) or info.st_dev != root.device:
                            continue
                        sub = Path(entry.path)
                        if stat.S_ISDIR(info.st_mode):
                            kind = "folder"
                            if depth < MAX_DEPTH:
                                pending.append((index, root, sub, depth + 1))
                            else:
                                limited = True
                        elif stat.S_ISREG(info.st_mode):
                            kind = "file"
                        else:
                            continue
                        if needle in entry.name.casefold():
                            matches.append((index, _display(sub.relative_to(root.path)), kind))
                    except (OSError, ValueError):
                        skipped += 1
                if len(matches) >= MAX_RESULTS or visited >= MAX_ENTRIES or time.monotonic() >= deadline:
                    limited = True
                    break
        except OSError:
            skipped += 1
    lines = [f"Local filename search — {len(matches)} match(es)"]
    for index, relative, kind in matches:
        lines.append(f"  [{index}] {relative} ({kind})")
    if not matches:
        lines.append("  No matching visible names found in the scanned folders.")
    if limited:
        lines.append("  Partial results: search hit its time, depth, entry or result limit. Pick a narrower folder.")
    if skipped:
        lines.append(f"  {skipped} inaccessible or changed location(s) skipped.")
    lines.append("Only selected folder metadata was inspected; no file contents were opened.")
    return "\n".join(lines)


class LocalFileSession:
    def __init__(self, authorize):
        self._authorize = authorize
        self._owner = None
        self._roots = []

    def clear(self):
        self._owner = None
        self._roots.clear()

    def _user(self):
        try:
            email = self._authorize()
            if not isinstance(email, str) or not email.strip():
                raise SkillUnavailableError("Sign in and unlock the Vault first.")
            email = email.strip().lower()
        except BaseException:
            self.clear()
            raise
        if email != self._owner:
            self.clear()
            self._owner = email
        return email

    def add(self, value):
        owner = self._user()
        root = _selected_path(value)
        if len(self._roots) >= MAX_ROOTS:
            raise SkillUnavailableError("At most 8 folders can be selected. Remove one first.")
        if any(root.path == r.path or root.path in r.path.parents or r.path in root.path.parents for r in self._roots):
            raise SkillUnavailableError("This folder overlaps a folder already selected.")
        print(f"Allow names-only search in this folder and visible subfolders?\n  {_display(root.path)}")
        start = time.monotonic()
        try:
            answer = input("Type ADD to confirm (within 60s); anything else cancels: ")
        except (EOFError, KeyboardInterrupt):
            print()
            return "Cancelled. No folder selected."
        if time.monotonic() - start >= CONFIRM_SECONDS:
            self.clear()
            return "Cancelled. Confirmation expired; select folders again."
        if answer.strip() != "ADD":
            return "Cancelled. No folder selected."
        if self._user() != owner or not _valid_dir(root.path, root, is_root=True):
            raise SkillUnavailableError("The Vault account or folder changed. Nothing selected.")
        self._roots.append(root)
        return f"Folder {len(self._roots)} selected for this unlocked session only."

    def folders(self):
        self._user()
        if not self._roots:
            return "No folders selected. Use /skill files add <absolute folder>."
        return "Selected folders:\n" + "\n".join(
            f"  [{index}] {_display(root.path)}" for index, root in enumerate(self._roots, 1)
        )

    def remove(self, number):
        self._user()
        if not 1 <= number <= len(self._roots):
            raise SkillInputError("Use a folder number from /skill files folders.")
        self._roots.pop(number - 1)
        return "Folder removed from search selection. No files were modified."

    def search(self, query):
        owner = self._user()
        if not self._roots:
            raise SkillUnavailableError("Select a folder first: /skill files add <absolute folder>")
        result = _search(tuple(self._roots), query)
        if self._user() != owner:
            raise SkillUnavailableError("Vault account changed during search.")
        return result
