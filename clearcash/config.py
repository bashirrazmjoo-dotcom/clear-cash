"""Application paths and configuration helpers."""

from __future__ import annotations

import os
import sys
from pathlib import Path


def data_dir() -> Path:
    """Return (and create) the folder where Clear Cash keeps its database.

    Set the ``CLEARCASH_HOME`` environment variable to override (used by tests).
    """
    override = os.environ.get("CLEARCASH_HOME")
    if override:
        base = Path(override)
    elif sys.platform == "win32":
        appdata = os.environ.get("APPDATA")
        base = (Path(appdata) if appdata else Path.home() / "AppData" / "Roaming") / "ClearCash"
    else:
        base = Path.home() / ".clearcash"
    base.mkdir(parents=True, exist_ok=True)
    return base


def db_path() -> Path:
    return data_dir() / "clearcash.db"
