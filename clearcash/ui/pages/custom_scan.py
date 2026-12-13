from __future__ import annotations

from PySide6.QtWidgets import (
    QFileDialog, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QProgressBar, QPushButton, QVBoxLayout, QWidget,
)

from ...core import security
from ...core.cleaner import fmt_size
from ...i18n import t
from ..clean_flow import run_clean_flow
from ..context import AppContext
from ..widgets import ResultsTree


class CustomScanPage(QWidget):
    def __init__(self, ctx: AppContext) -> None:
        super().__init__()
        self.setObjectName("Page")
        self.ctx = ctx
        self._worker = None

        root = QVBoxLayout(self)
        root.setContentsMargins(32, 28, 32, 28)
        root.setSpacing(14)
        title = QLabel(t("Custom Scan"))
        title.setObjectName("PageTitle")
        note = QLabel(t(
            "Pick any folder to measure it. Custom folders are never selected automatically and are not treated "
            "as verified caches; cleaning one needs an extra confirmation. System folders, your profile, "
            "Documents, Desktop, Pictures, Videos, Music and Downloads are blocked."
        ))
        note.setObjectName("Muted")
        note.setWordWrap(True)
        root.addWidget(title)
        root.addWidget(note)

        row = QHBoxLayout()
        self.path = QLineEdit()
        self.path.setPlaceholderText(t("Folder to scan..."))
        self.btn_browse = QPushButton(t("Browse..."))
        self.btn_scan = QPushButton(t("Scan folder"))
        self.btn_scan.setObjectName("Primary")
        row.addWidget(self.path, 1)
        row.addWidget(self.btn_browse)
        row.addWidget(self.btn_scan)
        root.addLayout(row)

        self.bar = QProgressBar()
        self.bar.setRange(0, 0)
        self.bar.setTextVisible(False)
        self.bar.hide()
        self.status = QLabel("")
        self.status.setObjectName("Muted")
        root.addWidget(self.bar)
        root.addWidget(self.status)

        self.tree = ResultsTree()
        root.addWidget(self.tree, 1)

        bottom = QHBoxLayout()
        self.selected = QLabel("")
        self.selected.setObjectName("Muted")
        self.btn_clean = QPushButton(t("Clean selected..."))
        self.btn_clean.setObjectName("Primary")
        self.btn_clean.setEnabled(False)
        bottom.addStretch(1)
        bottom.addWidget(self.selected)
        bottom.addWidget(self.btn_clean)
        root.addLayout(bottom)

        self.btn_browse.clicked.connect(self._browse)
        self.btn_scan.clicked.connect(self._scan)
        self.path.returnPressed.connect(self._scan)
        self.btn_clean.clicked.connect(self._clean)
        self.tree.selection_changed.connect(self._on_selection)

    def _browse(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, t("Choose a folder to scan"))
        if folder:
            self.path.setText(folder)
            self._scan()

    def _scan(self) -> None:
        folder = self.path.text().strip().strip('"')
        if not folder:
            return
        reason = security.validate_custom_root(folder)
        if reason is not None:
            QMessageBox.warning(self, "Clear Cash", t("This folder cannot be scanned: {reason}.", reason=t(reason)))
            return
        if self._worker is not None and self._worker.isRunning():
            return
        self.btn_scan.setEnabled(False)
        self.bar.show()
        self.status.setText(t("Scanning..."))
        self.tree.set_targets([])

        def work(progress, cancel):
            return self.ctx.scanner.scan_custom(folder, cancel=cancel, progress=progress)

        self._worker = self.ctx.start_worker(
            work, self._done, self._failed, lambda pct, msg: self.status.setText(msg)
        )

    def _done(self, target) -> None:
        self.btn_scan.setEnabled(True)
        self.bar.hide()
        self.status.setText(t(
            "{files} files, {size} - {p} protected and {l} linked items are left untouched.",
            files=f"{target.file_count:,}", size=fmt_size(target.size_bytes),
            p=target.skipped_protected, l=target.skipped_links,
        ))
        self.tree.set_targets([target] if target.file_count else [])

    def _failed(self, msg: str) -> None:
        self.btn_scan.setEnabled(True)
        self.bar.hide()
        self.status.setText("")
        QMessageBox.warning(self, "Clear Cash", t("Scan failed: {msg}", msg=t(msg)))

    def _on_selection(self, files: int, size: int) -> None:
        self.selected.setText(t("Selected: {files} files, {size}", files=f"{files:,}", size=fmt_size(size)) if files else "")
        self.btn_clean.setEnabled(files > 0)

    def _clean(self) -> None:
        run_clean_flow(
            self, self.ctx, self.tree.selected_targets(),
            on_finished=lambda r: (self.tree.set_targets([]), self.status.setText(t("Cleaned. Scan again to refresh."))),
        )
