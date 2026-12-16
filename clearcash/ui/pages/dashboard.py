from __future__ import annotations

import time

from PySide6.QtCore import QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QLabel, QMessageBox, QProgressBar, QPushButton, QVBoxLayout, QWidget,
)

from ... import BRAND, TAGLINE, __version__
from ... import crashlog
from ...core.cleaner import fmt_size
from ...i18n import t
from ..context import AppContext
from ..widgets import Card, StatCard

NAV_SETTINGS = 5
NAV_RESULTS = 2


class DashboardPage(QWidget):
    navigate = Signal(int)

    def __init__(self, ctx: AppContext) -> None:
        super().__init__()
        self.setObjectName("Page")
        self.ctx = ctx
        self._worker = None

        root = QVBoxLayout(self)
        root.setContentsMargins(32, 28, 32, 28)
        root.setSpacing(18)

        title = QLabel(t("Dashboard"))
        title.setObjectName("PageTitle")
        sub = QLabel(f"{BRAND} - {t(TAGLINE)}")
        sub.setObjectName("Muted")
        root.addWidget(title)
        root.addWidget(sub)

        # update banner (hidden until a newer release is found)
        self.banner = QFrame()
        self.banner.setObjectName("Banner")
        brow = QHBoxLayout(self.banner)
        brow.setContentsMargins(16, 12, 16, 12)
        self.banner_text = QLabel()
        brow.addWidget(self.banner_text, 1)
        self.btn_release = QPushButton(t("View release"))
        self.btn_update = QPushButton(t("Update..."))
        self.btn_update.setObjectName("Primary")
        brow.addWidget(self.btn_release)
        brow.addWidget(self.btn_update)
        self.banner.hide()
        root.addWidget(self.banner)
        self.btn_release.clicked.connect(self._open_release)
        self.btn_update.clicked.connect(lambda: self.navigate.emit(NAV_SETTINGS))

        grid = QGridLayout()
        grid.setSpacing(14)
        self.card_apps = StatCard(t("Installed applications"))
        self.card_size = StatCard(t("Reclaimable space"))
        self.card_files = StatCard(t("Cache files found"))
        self.card_freed = StatCard(t("Total freed so far"))
        for i, c in enumerate((self.card_apps, self.card_size, self.card_files, self.card_freed)):
            grid.addWidget(c, 0, i)
        root.addLayout(grid)

        scan_card = Card()
        sl = QVBoxLayout(scan_card)
        sl.setContentsMargins(22, 20, 22, 20)
        sl.setSpacing(12)
        head = QLabel(t("Smart scan"))
        head.setStyleSheet("font-size: 16px; font-weight: 700;")
        self.status = QLabel(t("Ready. Nothing is removed until you review and confirm."))
        self.status.setObjectName("Muted")
        self.status.setWordWrap(True)
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setValue(0)
        row = QHBoxLayout()
        self.btn_scan = QPushButton(t("Start scan"))
        self.btn_scan.setObjectName("Primary")
        self.btn_cancel = QPushButton(t("Cancel"))
        self.btn_cancel.setEnabled(False)
        self.btn_review = QPushButton(t("Review results"))
        self.btn_review.setEnabled(False)
        row.addWidget(self.btn_scan)
        row.addWidget(self.btn_cancel)
        row.addStretch(1)
        row.addWidget(self.btn_review)
        sl.addWidget(head)
        sl.addWidget(self.status)
        sl.addWidget(self.bar)
        sl.addLayout(row)
        root.addWidget(scan_card)

        self.last = QLabel("")
        self.last.setObjectName("Muted")
        root.addWidget(self.last)
        root.addStretch(1)

        self.btn_scan.clicked.connect(self.start_scan)
        self.btn_cancel.clicked.connect(self._cancel)
        self.btn_review.clicked.connect(lambda: self.navigate.emit(NAV_RESULTS))
        ctx.scan_changed.connect(self.refresh)
        ctx.data_changed.connect(self.refresh)
        ctx.apps_changed.connect(self.refresh)
        ctx.update_checked.connect(self._on_update_checked)
        self.refresh()

    # ----------------------------------------------------------------- scan
    def start_scan(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        self.btn_scan.setEnabled(False)
        self.btn_cancel.setEnabled(True)
        self.btn_review.setEnabled(False)
        self.bar.setValue(0)
        self.status.setText(t("Starting..."))
        extra = self.ctx.extra_min_age()

        def work(progress, cancel):
            return self.ctx.scanner.scan(progress, cancel, extra_min_age_minutes=extra)

        self._worker = self.ctx.start_worker(work, self._done, self._failed, self._progress)

    def _progress(self, pct: int, msg: str) -> None:
        self.bar.setValue(pct)
        self.status.setText(msg)

    def _cancel(self) -> None:
        if self._worker is not None:
            self._worker.cancel()
            self.status.setText(t("Cancelling..."))

    def _reset_buttons(self) -> None:
        self.btn_scan.setEnabled(True)
        self.btn_cancel.setEnabled(False)

    def _done(self, result) -> None:
        crashlog.log(f"scan finished: {len(result.targets)} folders, {result.total_files} files, cancelled={result.cancelled}")
        self._reset_buttons()
        if result.cancelled:
            self.status.setText(t("Scan cancelled."))
            self.bar.setValue(0)
            return
        self.ctx.set_scan(result)
        crashlog.log("scan stored; pages refreshed")
        n = len(result.targets)
        if n:
            self.status.setText(t(
                "Scan complete: {size} in {files} files across {n} folders.",
                size=fmt_size(result.total_size), files=result.total_files, n=n,
            ))
        else:
            self.status.setText(t("Scan complete: no supported cache folders with files were found."))
        self.btn_review.setEnabled(bool(n))

    def _failed(self, msg: str) -> None:
        self._reset_buttons()
        self.status.setText(t("Scan failed."))
        QMessageBox.critical(self, "Clear Cash", t("The scan failed:\n{msg}", msg=msg))

    # --------------------------------------------------------------- display
    def refresh(self) -> None:
        res = self.ctx.scan_result
        self.card_apps.set_value(str(len(self.ctx.apps)) if self.ctx.apps else "-")
        self.card_size.set_value(fmt_size(res.total_size) if res else "-")
        self.card_files.set_value(f"{res.total_files:,}" if res else "-")
        self.card_freed.set_value(fmt_size(self.ctx.db.total_freed()))
        self.btn_review.setEnabled(bool(res and res.targets))
        last = self.ctx.db.last_scan()
        if last:
            when = time.strftime("%Y-%m-%d %H:%M", time.localtime(last["ts"]))
            self.last.setText(t("Last scan: {when}   |   Version {v}", when=when, v=__version__))
        else:
            self.last.setText(t("No scan yet   |   Version {v}", v=__version__))

    def _on_update_checked(self, info, error: str) -> None:
        if info is not None and info.is_newer:
            self.banner_text.setText(t(
                "<b>New version available:</b> {latest} &nbsp; (you have {current})",
                latest=info.latest, current=info.current,
            ))
            self.banner.show()
        else:
            self.banner.hide()

    def _open_release(self) -> None:
        info = self.ctx.update_info
        if info is not None:
            QDesktopServices.openUrl(QUrl(info.release_url))
