"""Detect programs installed on Windows (Uninstall registry keys)."""

from __future__ import annotations

import re
import sys
from typing import Callable, Iterable, Iterator

from .models import InstalledApp

UNINSTALL_PATH = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
UNINSTALL_PATH_32 = r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"

_UPDATE_RE = re.compile(r"^(update for|security update|hotfix for|service pack)\b|^kb\d{6,}", re.I)


def read_registry() -> Iterator[dict]:
    """Yield raw uninstall entries from the Windows registry (empty on other systems)."""
    if sys.platform != "win32":
        return
    import winreg

    sources = (
        (winreg.HKEY_LOCAL_MACHINE, UNINSTALL_PATH, "machine"),
        (winreg.HKEY_LOCAL_MACHINE, UNINSTALL_PATH_32, "machine-32"),
        (winreg.HKEY_CURRENT_USER, UNINSTALL_PATH, "user"),
    )
    for hive, path, source in sources:
        try:
            root = winreg.OpenKey(hive, path)
        except OSError:
            continue
        with root:
            index = 0
            while True:
                try:
                    sub = winreg.EnumKey(root, index)
                except OSError:
                    break
                index += 1
                try:
                    with winreg.OpenKey(root, sub) as key:
                        entry: dict = {"_source": source}
                        for field in (
                            "DisplayName", "DisplayVersion", "Publisher",
                            "InstallLocation", "SystemComponent", "ParentKeyName",
                        ):
                            try:
                                entry[field] = winreg.QueryValueEx(key, field)[0]
                            except OSError:
                                pass
                        yield entry
                except OSError:
                    continue


def parse_entry(raw: dict) -> InstalledApp | None:
    name = str(raw.get("DisplayName") or "").strip()
    if not name:
        return None
    if raw.get("SystemComponent") in (1, "1"):
        return None
    if raw.get("ParentKeyName"):
        return None
    if _UPDATE_RE.search(name):
        return None
    return InstalledApp(
        name=name,
        version=str(raw.get("DisplayVersion") or "").strip(),
        publisher=str(raw.get("Publisher") or "").strip(),
        install_location=str(raw.get("InstallLocation") or "").strip().strip('"'),
        source=str(raw.get("_source") or ""),
    )


def list_installed_apps(reader: Callable[[], Iterable[dict]] = read_registry) -> list[InstalledApp]:
    """Return installed programs, de-duplicated and sorted by name."""
    found: dict[tuple[str, str], InstalledApp] = {}
    for raw in reader():
        app = parse_entry(raw)
        if app is None:
            continue
        found.setdefault((app.name.lower(), app.version), app)
    return sorted(found.values(), key=lambda a: a.name.lower())
