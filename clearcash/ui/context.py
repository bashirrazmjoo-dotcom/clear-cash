"""Shared application state, workers and signals used by all pages."""

from __future__ import annotations

import threading
import traceback
from typing import Any, Callable

from PySide6.QtCore import QObject, QThread, Signal

from .. import __version__, i18n
from ..core import updater
from ..core.history import HistoryDB
from ..core.models import InstalledApp, ScanResult
from ..core.scanner import Scanner


class FuncWorker(QThread):
    """Runs ``fn(progress, cancel)`` in a background thread."""

    progress = Signal(int, str)
    done = Signal(object)
    failed = Signal(str)

    def __init__(self, fn: Callable[[Callable[[int, str], None], threading.Event], Any], parent=None) -> None:
        super().__init__(parent)
        self._fn = fn
        self.cancel_event = threading.Event()

    def cancel(self) -> None:
        self.cancel_event.set()

    def run(self) -> None:  # noqa: D401 - Qt entry point
        try:
            result = self._fn(lambda pct, msg: self.progress.emit(int(pct), str(msg)), self.cancel_event)
        except Exception as exc:  # noqa: BLE001
            from .. import crashlog

            crashlog.log("worker failed: " + "".join(traceback.format_exception(type(exc), exc, exc.__traceback__)))
            self.failed.emit(str(exc))
        else:
            self.done.emit(result)


class AppContext(QObject):
    scan_changed = Signal()
    data_changed = Signal()
    apps_changed = Signal()
    update_checked = Signal(object, str)   # (UpdateInfo | None, error message)
    language_changed = Signal(str)

    def __init__(self, db: HistoryDB | None = None, scanner: Scanner | None = None) -> None:
        super().__init__()
        self.db = db or HistoryDB()
        self.scanner = scanner or Scanner()
        self.scan_result: ScanResult | None = None
        self.apps: list[InstalledApp] = []
        self.update_info: updater.UpdateInfo | None = None
        self._workers: set[FuncWorker] = set()

    # -------------------------------------------------------------- workers
    def start_worker(self, fn, on_done=None, on_fail=None, on_progress=None) -> FuncWorker:
        worker = FuncWorker(fn)
        self._workers.add(worker)
        if on_progress:
            worker.progress.connect(on_progress)
        if on_done:
            worker.done.connect(on_done)
        if on_fail:
            worker.failed.connect(on_fail)
        worker.finished.connect(lambda w=worker: self._workers.discard(w))
        worker.start()
        return worker

    def wait_all(self) -> None:
        for w in list(self._workers):
            w.cancel()
            w.wait(5000)

    # ----------------------------------------------------------------- state
    def set_scan(self, result: ScanResult | None) -> None:
        self.scan_result = result
        if result is not None:
            self.apps = result.apps or self.apps
            self.db.add_scan(result)
            self.data_changed.emit()
            self.apps_changed.emit()
        self.scan_changed.emit()

    def set_apps(self, apps: list[InstalledApp]) -> None:
        self.apps = apps
        self.apps_changed.emit()

    def set_language(self, code: str) -> None:
        """Persist the language and tell the app to rebuild its window."""
        i18n.set_language(code)
        self.db.set_setting("language", i18n.language())
        self.language_changed.emit(i18n.language())

    def extra_min_age(self) -> int:
        return self.db.get_int("extra_min_age_minutes")

    # --------------------------------------------------------------- updates
    def check_updates(self) -> None:
        def work(progress, cancel):
            return updater.check_for_update(__version__)

        def done(info):
            self.update_info = info if info.is_newer else None
            self.update_checked.emit(info, "")

        def fail(msg):
            self.update_checked.emit(None, msg)

        self.start_worker(work, done, fail)
