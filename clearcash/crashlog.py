"""Crash / error log.

The Windows EXE has no console, so an unhandled error would make the program vanish without a trace.
This module writes everything useful to ``crash.log`` next to the database:
Python exceptions (main and worker threads), native crashes (with the Python stack via faulthandler),
Qt warnings, and a few progress markers.
"""

from __future__ import annotations

import faulthandler
import sys
import threading
import time
import traceback
from pathlib import Path

from . import __version__, config

_file = None


def log_path() -> Path:
    return config.data_dir() / "crash.log"


def log(message: str) -> None:
    """Append one timestamped line (never raises)."""
    if _file is None:
        return
    try:
        _file.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {message}\n")
        _file.flush()
    except Exception:  # noqa: BLE001
        pass


def _log_exception(prefix: str, exc_type, exc, tb) -> None:
    log(prefix)
    for line in traceback.format_exception(exc_type, exc, tb):
        for part in line.rstrip().splitlines():
            log("    " + part)


def install() -> Path | None:
    """Start logging. Safe to call more than once; failures are ignored (logging must never block the app)."""
    global _file
    if _file is not None:
        return log_path()
    try:
        path = log_path()
        if path.exists() and path.stat().st_size > 512 * 1024:
            path.replace(path.with_suffix(".old.log"))
        _file = open(path, "a", buffering=1, encoding="utf-8")
    except Exception:  # noqa: BLE001
        return None

    log(f"=== Clear Cash {__version__} started (Python {sys.version.split()[0]}, {sys.platform}) ===")
    try:
        faulthandler.enable(file=_file, all_threads=True)
    except Exception:  # noqa: BLE001
        pass

    previous = sys.excepthook

    def excepthook(exc_type, exc, tb):
        _log_exception("UNHANDLED EXCEPTION", exc_type, exc, tb)
        try:
            previous(exc_type, exc, tb)
        except Exception:  # noqa: BLE001
            pass

    sys.excepthook = excepthook

    def thread_hook(args):
        _log_exception(f"UNHANDLED EXCEPTION in thread {args.thread.name if args.thread else '?'}",
                       args.exc_type, args.exc_value, args.exc_traceback)

    threading.excepthook = thread_hook

    try:
        from PySide6.QtCore import QtMsgType, qInstallMessageHandler

        names = {QtMsgType.QtWarningMsg: "Qt warning", QtMsgType.QtCriticalMsg: "Qt critical",
                 QtMsgType.QtFatalMsg: "Qt FATAL"}

        def qt_handler(kind, _context, message):
            if kind in names:
                log(f"{names[kind]}: {message}")

        qInstallMessageHandler(qt_handler)
    except Exception:  # noqa: BLE001
        pass
    return log_path()
