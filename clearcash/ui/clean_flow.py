"""Report -> explicit confirmation -> cleaning (in a worker thread)."""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QHBoxLayout, QLabel, QMessageBox, QPlainTextEdit, QProgressDialog,
    QPushButton, QVBoxLayout, QWidget,
)

from ..core import cleaner
from ..core.models import CleanResult, ScanTarget
from ..i18n import t
from .context import AppContext


class ReportDialog(QDialog):
    """Shows the full report. Only the 'Move to Recycle Bin' button can approve cleaning."""

    def __init__(self, targets: list[ScanTarget], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("Review before cleaning"))
        self.resize(780, 560)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(12)

        title = QLabel(t("Review before cleaning"))
        title.setObjectName("PageTitle")
        lay.addWidget(title)
        info = QLabel(t("Nothing has been removed yet. Files are moved to the Recycle Bin, not deleted permanently."))
        info.setObjectName("Muted")
        info.setWordWrap(True)
        lay.addWidget(info)

        self.text = QPlainTextEdit(cleaner.build_report(targets))
        self.text.setReadOnly(True)
        self.text.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.text.setStyleSheet("font-family: Consolas, 'DejaVu Sans Mono', monospace; font-size: 12px;")
        lay.addWidget(self.text, 1)

        self.ack: QCheckBox | None = None
        if any(t.custom for t in targets):
            self.ack = QCheckBox(t(
                "I understand this folder was chosen by me and is not a verified cache. "
                "Its files will be moved to the Recycle Bin."
            ))
            self.ack.toggled.connect(self._update_enabled)
            lay.addWidget(self.ack)

        row = QHBoxLayout()
        row.addStretch(1)
        cancel = QPushButton(t("Cancel"))
        cancel.clicked.connect(self.reject)
        self.go = QPushButton(t("Move to Recycle Bin"))
        self.go.setObjectName("Danger")
        self.go.clicked.connect(self.accept)
        row.addWidget(cancel)
        row.addWidget(self.go)
        lay.addLayout(row)
        self._update_enabled()

    def _update_enabled(self) -> None:
        self.go.setEnabled(self.ack is None or self.ack.isChecked())


def run_clean_flow(
    parent: QWidget,
    ctx: AppContext,
    targets: list[ScanTarget],
    on_finished: Callable[[CleanResult], None] | None = None,
) -> None:
    """Entry point used by the Scan Results and Custom Scan pages."""
    targets = [t for t in targets if t.file_count > 0]
    if not targets:
        QMessageBox.information(parent, "Clear Cash", t("Nothing is selected."))
        return
    dlg = ReportDialog(targets, parent)
    if dlg.exec() != QDialog.DialogCode.Accepted:
        return  # user declined: nothing happens

    progress = QProgressDialog(t("Preparing..."), t("Stop"), 0, 100, parent)
    progress.setWindowTitle(t("Cleaning"))
    progress.setWindowModality(Qt.WindowModality.WindowModal)
    progress.setMinimumDuration(0)
    progress.setAutoClose(False)
    progress.setAutoReset(False)
    progress.setValue(0)

    def work(report, cancel):
        return cleaner.clean(targets, confirmed=True, progress=report, cancel=cancel)

    def on_progress(pct: int, msg: str) -> None:
        progress.setValue(pct)
        progress.setLabelText(msg)

    def done(result: CleanResult) -> None:
        progress.close()
        ctx.db.add_cleaning(result)
        ctx.data_changed.emit()
        lines = [
            t("Freed: {size}  ({n} files moved to the Recycle Bin)", size=cleaner.fmt_size(result.freed_bytes), n=result.deleted_files),
        ]
        if result.skipped_in_use:
            lines.append(t("Skipped (in use): {n}", n=result.skipped_in_use))
        if result.skipped_invalid:
            lines.append(t("Skipped (failed safety checks or already gone): {n}", n=result.skipped_invalid))
        if result.cancelled:
            lines.append(t("Cleaning was stopped before it finished."))
        lines.append("\n" + t("Empty the Recycle Bin to give the space back to Windows."))
        QMessageBox.information(parent, t("Cleaning finished"), "\n".join(lines))
        if on_finished:
            on_finished(result)

    def failed(msg: str) -> None:
        progress.close()
        QMessageBox.critical(parent, "Clear Cash", t("Cleaning failed:\n{msg}", msg=msg))

    worker = ctx.start_worker(work, done, failed, on_progress)
    progress.canceled.connect(worker.cancel)
