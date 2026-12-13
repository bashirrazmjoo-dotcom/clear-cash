"""Safety checks. Every deletion goes through these functions.

Principles:
* never follow symbolic links / junctions / any reparse point
* never leave the approved root folder
* never touch cookies, passwords, settings, sessions or key material
* never delete files that are currently in use
"""

from __future__ import annotations

import fnmatch
import os
import stat
from pathlib import Path

FILE_ATTRIBUTE_REPARSE_POINT = 0x400

# Exact (lower-case) file names that must never be removed.
PROTECTED_FILE_NAMES = frozenset(
    {
        "cookies", "cookies-journal", "login data", "login data for account", "web data",
        "local state", "preferences", "secure preferences", "history", "bookmarks",
        "favicons", "extension cookies", "affiliation database", "shortcuts",
        "top sites", "network action predictor", "trusted vault.pb",
        "key3.db", "key4.db", "cert9.db", "cert8.db", "pkcs11.txt", "logins.json",
        "prefs.js", "user.js", "places.sqlite", "cookies.sqlite", "formhistory.sqlite",
        "permissions.sqlite", "extensions.json", "key_datas", "usertag",
    }
)

# fnmatch patterns (lower-case) for protected file names.
PROTECTED_FILE_PATTERNS = (
    "cookies*", "login data*", "web data*", "logins*.json", "signons*", "sessionstore*",
    "key?.db", "key_datas*", "cookies.sqlite*", "places.sqlite*", "formhistory.sqlite*",
    "*.kdbx", "*.key", "*.pem", "*.pfx", "*.p12", "*.ppk", "*.gpg", "*.wallet",
)

# Folder names (lower-case) that are never entered, relative to an approved root.
PROTECTED_DIR_NAMES = frozenset(
    {
        "local storage", "indexeddb", "session storage", "sessions", "extensions",
        "extension state", "databases", "network", "sync data", "webstorage",
        "sync app settings", "autofill", "passwords",
    }
)


# --------------------------------------------------------------------------- links

def is_reparse_point(path: str | os.PathLike) -> bool:
    """True for symlinks, junctions and any other Windows reparse point.

    Paths that cannot be inspected are treated as unsafe (True).
    """
    try:
        st = os.lstat(path)
    except OSError:
        return True
    if stat.S_ISLNK(st.st_mode):
        return True
    return bool(getattr(st, "st_file_attributes", 0) & FILE_ATTRIBUTE_REPARSE_POINT)


def norm(path: str | os.PathLike) -> str:
    """Normalised absolute path for comparisons (no symlink resolution)."""
    return os.path.normcase(os.path.abspath(path))


def _real(path: str | os.PathLike) -> str:
    return os.path.normcase(os.path.realpath(path))


def is_within(root: str | os.PathLike, path: str | os.PathLike) -> bool:
    """True if the *real* location of ``path`` is strictly inside the real ``root``."""
    r, p = _real(root), _real(path)
    try:
        return p != r and os.path.commonpath([r, p]) == r
    except ValueError:  # different drives
        return False


# ------------------------------------------------------------------ protected names

def is_protected_name(name: str) -> bool:
    low = name.lower()
    if low in PROTECTED_FILE_NAMES:
        return True
    return any(fnmatch.fnmatchcase(low, pat) for pat in PROTECTED_FILE_PATTERNS)


def is_protected_dir(name: str) -> bool:
    return name.lower() in PROTECTED_DIR_NAMES


def is_protected(root: str | os.PathLike, path: str | os.PathLike) -> bool:
    """True if ``path`` (below ``root``) is a sensitive file or sits in a sensitive folder."""
    rel = Path(os.path.relpath(path, root)).parts
    if not rel:
        return False
    if any(is_protected_dir(part) for part in rel[:-1]):
        return True
    return is_protected_name(rel[-1])


# ------------------------------------------------------------------- root validation

def _env_path(var: str) -> str | None:
    value = os.environ.get(var)
    return value if value else None


def blocked_trees() -> list[str]:
    """Folders that can never be cleaned through a user-defined (custom) scan."""
    trees: list[str] = []
    for var in ("WINDIR", "SYSTEMROOT", "PROGRAMFILES", "PROGRAMFILES(X86)", "PROGRAMW6432", "PROGRAMDATA"):
        v = _env_path(var)
        if v:
            trees.append(v)
    home = str(Path.home())
    for sub in ("Documents", "Desktop", "Pictures", "Videos", "Music", "Downloads", "OneDrive"):
        trees.append(os.path.join(home, sub))
    for var in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial"):
        v = _env_path(var)
        if v:
            trees.append(v)
    if os.name != "nt":
        trees += ["/etc", "/usr", "/bin", "/sbin", "/lib", "/boot", "/var/lib", "/proc", "/sys", "/dev"]
    return [norm(t) for t in trees]


def validate_custom_root(path: str | os.PathLike) -> str | None:
    """Return ``None`` if a user-selected folder may be scanned/cleaned, else the reason."""
    p = os.path.abspath(path)
    if not os.path.isdir(p):
        return "folder does not exist"
    if is_reparse_point(p):
        return "folder is a link or junction"
    n = norm(p)
    drive, tail = os.path.splitdrive(n)
    if tail in (os.sep, ""):
        return "drive roots are not allowed"
    home = norm(Path.home())
    if home == n or home.startswith(n.rstrip(os.sep) + os.sep):
        return "your user profile (or a parent of it) is not allowed"
    for tree in blocked_trees():
        if n == tree or n.startswith(tree + os.sep):
            return "this location is protected"
        if tree.startswith(n.rstrip(os.sep) + os.sep):
            return "folder contains protected locations"
    return None


def validate_rule_root(path: str | os.PathLike, allowed_roots: set[str]) -> str | None:
    """A rule-based target is only valid if it is exactly one of the freshly resolved roots."""
    if norm(path) not in allowed_roots:
        return "folder is not an approved cache location"
    if not os.path.isdir(path):
        return "folder no longer exists"
    if is_reparse_point(path):
        return "folder is a link or junction"
    return None


# ------------------------------------------------------------------ file validation

def validate_file(root: str | os.PathLike, file_path: str | os.PathLike) -> str | None:
    """Return ``None`` if ``file_path`` may be deleted, otherwise the reason it may not."""
    if not is_within(root, file_path):
        return "outside approved folder"
    rel_parts = Path(os.path.relpath(file_path, root)).parts
    cur = str(root)
    for part in rel_parts:
        cur = os.path.join(cur, part)
        if is_reparse_point(cur):
            return "link or junction in path"
    if is_protected(root, file_path):
        return "protected file"
    if not os.path.isfile(file_path):
        return "not a regular file"
    return None


def is_in_use(path: str | os.PathLike) -> bool:
    """Best-effort check whether another process holds the file open."""
    try:
        # No O_CREAT: a missing file must never be created by this check.
        fd = os.open(path, os.O_WRONLY | os.O_APPEND | getattr(os, "O_BINARY", 0))
        os.close(fd)
        os.rename(path, path)  # fails on Windows if the file is open without share-delete
    except OSError:
        return True
    return False
