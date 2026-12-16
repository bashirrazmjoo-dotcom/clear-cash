from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QStackedLayout, QVBoxLayout, QWidget

from ... import crashlog
from ...core.cleaner import fmt_size
from ...i18n import t
from ..clean_flow import run_clean_flow
from ..context import AppContext
from ..widgets import ResultsTree


class ScanResultsPage(QWidget):
    request_scan = Signal()

    def __init__(self, ctx: AppContext) -> None:
        super().__init__()
        self.setObjectName("Page")
        self.ctx = ctx

        root = QVBoxLayout(self)
        root.setContentsMargins(32, 28, 32, 28)
        root.setSpacing(14)
        title = QLabel(t("Scan Results"))
        title.setObjectName("PageTitle")
        self.summary = QLabel()
        self.summary.setObjectName("Muted")
        root.addWidget(title)
        root.addWidget(self.summary)

        holder = QWidget()
        self.stack = QStackedLayout(holder)
        self.empty = QLabel(t("No scan results yet.\nRun a scan from the Dashboard to find cache and temporary files."))
        self.empty.setObjectName("Muted")
        self.empty.setStyleSheet("font-size: 15px;")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.tree = ResultsTree()
        self.stack.addWidget(self.empty)
        self.stack.addWidget(self.tree)
        root.addWidget(holder, 1)

        row = QHBoxLayout()
        self.btn_all = QPushButton(t("Select all"))
        self.btn_none = QPushButton(t("Select none"))
        self.btn_rescan = QPushButton(t("Scan again"))
        self.selected = QLabel("")
        self.selected.setObjectName("Muted")
        self.btn_clean = QPushButton(t("Clean selected..."))
        self.btn_clean.setObjectName("Primary")
        row.addWidget(self.btn_all)
        row.addWidget(self.btn_none)
        row.addWidget(self.btn_rescan)
        row.addStretch(1)
        row.addWidget(self.selected)
        row.addWidget(self.btn_clean)
        root.addLayout(row)

        self.btn_all.clicked.connect(lambda: self.tree.set_all_checked(True))
        self.btn_none.clicked.connect(lambda: self.tree.set_all_checked(False))
        self.btn_rescan.clicked.connect(self.request_scan.emit)
        self.btn_clean.clicked.connect(self._clean)
        self.tree.selection_changed.connect(self._on_selection)
        ctx.scan_changed.connect(self.reload)
        self.reload()

    def reload(self) -> None:
        res = self.ctx.scan_result
        if res is None or not res.targets:
            self.stack.setCurrentWidget(self.empty)
            self.tree.set_targets([])
            self.summary.setText("")
            for b in (self.btn_all, self.btn_none, self.btn_clean):
                b.setEnabled(False)
            self.selected.setText("")
            return
        self.stack.setCurrentWidget(self.tree)
        crashlog.log(f"results page: filling tree with {len(res.targets)} folders")
        self.tree.set_targets(res.targets)
        self.summary.setText(t(
            "{size} in {files} files across {n} folders. "
            "Tick what you want to clean - nothing is removed until you confirm.",
            size=fmt_size(res.total_size), files=f"{res.total_files:,}", n=len(res.targets),
        ))
        for b in (self.btn_all, self.btn_none):
            b.setEnabled(True)

    def _on_selection(self, files: int, size: int) -> None:
        self.selected.setText(t("Selected: {files} files, {size}", files=f"{files:,}", size=fmt_size(size)))
        self.btn_clean.setEnabled(files > 0)

    def _clean(self) -> None:
        targets = self.tree.selected_targets()
        run_clean_flow(self, self.ctx, targets, on_finished=lambda r: self.ctx.set_scan(None))
