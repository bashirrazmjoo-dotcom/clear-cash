"""Verified cache rules.

Only folders listed here can ever be cleaned automatically. An installed program
without a rule is *identified only* - Clear Cash never guesses that an unknown
folder is a cache.

Patterns use ``%ENV%`` variables and ``*`` wildcards (glob). Forward slashes are
fine; they are normalised for the current OS.
"""

from __future__ import annotations

import glob
import os
import re
from dataclasses import dataclass
from typing import Iterator

from .models import InstalledApp
from .security import is_reparse_point, norm


@dataclass(frozen=True)
class Location:
    label: str
    pattern: str
    default_selected: bool = True
    requires_admin: bool = False


@dataclass(frozen=True)
class CacheRule:
    rule_id: str
    app_name: str
    keywords: tuple[str, ...]          # matched against installed-program names
    locations: tuple[Location, ...]
    category: str = "cache"
    description: str = ""
    system: bool = False               # not tied to an installed program
    min_age_minutes: int = 0           # files newer than this are left alone


@dataclass(frozen=True)
class RuleHit:
    rule: CacheRule
    location: Location
    path: str


def _chromium(base: str) -> tuple[Location, ...]:
    return (
        Location("HTTP cache", f"{base}/*/Cache"),
        Location("Code cache", f"{base}/*/Code Cache"),
        Location("GPU cache", f"{base}/*/GPUCache"),
        Location("Service worker cache", f"{base}/*/Service Worker/CacheStorage"),
        Location("Shader cache", f"{base}/ShaderCache"),
        Location("GR shader cache", f"{base}/GrShaderCache"),
        Location("Graphite/Dawn cache", f"{base}/GraphiteDawnCache"),
    )


RULES: tuple[CacheRule, ...] = (
    CacheRule(
        "chrome", "Google Chrome", ("google chrome",),
        _chromium("%LOCALAPPDATA%/Google/Chrome/User Data"),
        description="Browser cache only. Passwords, cookies, history and settings are never touched.",
    ),
    CacheRule(
        "edge", "Microsoft Edge", ("microsoft edge",),
        _chromium("%LOCALAPPDATA%/Microsoft/Edge/User Data"),
        description="Browser cache only. Passwords, cookies, history and settings are never touched.",
    ),
    CacheRule(
        "firefox", "Mozilla Firefox", ("mozilla firefox", "firefox"),
        (
            Location("Cache (cache2)", "%LOCALAPPDATA%/Mozilla/Firefox/Profiles/*/cache2"),
            Location("Startup cache", "%LOCALAPPDATA%/Mozilla/Firefox/Profiles/*/startupCache"),
        ),
        description="Browser cache only. Profiles, logins and bookmarks are never touched.",
    ),
    CacheRule(
        "telegram", "Telegram Desktop", ("telegram",),
        (
            Location("Cache", "%APPDATA%/Telegram Desktop/tdata/user_data/cache"),
            Location("Media cache", "%APPDATA%/Telegram Desktop/tdata/user_data/media_cache"),
        ),
        description="Downloaded media can be re-downloaded from Telegram. Account data is never touched.",
    ),
    CacheRule(
        "discord", "Discord", ("discord",),
        (
            Location("Cache", "%APPDATA%/discord*/Cache"),
            Location("Code cache", "%APPDATA%/discord*/Code Cache"),
            Location("GPU cache", "%APPDATA%/discord*/GPUCache"),
        ),
        description="Cache only. Login tokens and settings are never touched.",
    ),
    CacheRule(
        "spotify", "Spotify", ("spotify",),
        (
            Location("Cache (Data)", "%LOCALAPPDATA%/Spotify/Data", default_selected=False),
            Location("Cache (Storage)", "%LOCALAPPDATA%/Spotify/Storage", default_selected=False),
            Location(
                "Cache (Store app)",
                "%LOCALAPPDATA%/Packages/SpotifyAB.SpotifyMusic_*/LocalCache/Spotify/Data",
                default_selected=False,
            ),
        ),
        description="Also contains offline downloads - they will be downloaded again. Not selected by default.",
    ),
    CacheRule(
        "adobe", "Adobe (media cache)", ("adobe",),
        (
            Location("Media cache files", "%APPDATA%/Adobe/Common/Media Cache Files"),
            Location("Media cache database", "%APPDATA%/Adobe/Common/Media Cache"),
            Location("Peak files", "%APPDATA%/Adobe/Common/Peak Files"),
        ),
        description="Premiere / After Effects / Audition media cache. Regenerated automatically; projects are never touched.",
    ),
    CacheRule(
        "windows_temp", "Windows Temporary Files", (),
        (
            Location("User temp folder", "%TEMP%"),
            Location("Local temp folder", "%LOCALAPPDATA%/Temp"),
            Location("Internet cache", "%LOCALAPPDATA%/Microsoft/Windows/INetCache"),
            Location("Windows temp folder", "%WINDIR%/Temp", requires_admin=True),
        ),
        category="temp",
        description="Temporary files. Files modified in the last hour and files in use are skipped.",
        system=True,
        min_age_minutes=60,
    ),
)

RULES_BY_ID = {r.rule_id: r for r in RULES}

_ENV = re.compile(r"%([^%]+)%")


class _MissingVar(Exception):
    pass


def expand_pattern(pattern: str) -> str | None:
    """Expand ``%VAR%`` placeholders. Returns ``None`` if a variable is not defined."""

    def sub(m: re.Match[str]) -> str:
        value = os.environ.get(m.group(1))
        if not value:
            raise _MissingVar(m.group(1))
        return glob.escape(value)

    try:
        return os.path.normpath(_ENV.sub(sub, pattern))
    except _MissingVar:
        return None


def resolve_hits(rules: tuple[CacheRule, ...] = RULES) -> Iterator[RuleHit]:
    """Yield every existing, non-link folder matched by the rules."""
    seen: set[str] = set()
    for rule in rules:
        for loc in rule.locations:
            pattern = expand_pattern(loc.pattern)
            if pattern is None:
                continue
            for path in sorted(glob.glob(pattern)):
                key = norm(path)
                if key in seen:
                    continue
                if os.path.isdir(path) and not is_reparse_point(path):
                    seen.add(key)
                    yield RuleHit(rule, loc, path)


def approved_roots(rules: tuple[CacheRule, ...] = RULES) -> set[str]:
    """Freshly resolved set of approved cache roots (used again right before cleaning)."""
    return {norm(h.path) for h in resolve_hits(rules)}


def match_rule(app: InstalledApp, rules: tuple[CacheRule, ...] = RULES) -> CacheRule | None:
    name = app.name.lower()
    for rule in rules:
        if rule.keywords and any(k in name for k in rule.keywords):
            return rule
    return None
