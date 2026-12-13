from __future__ import annotations

import json
import time

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QHBoxLayout, QHeaderView, QLabel, QMessageBox, QPushButton, QTableWidget,
    QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget,
)

from ...core.cleaner import fmt_size
from ...i18n import t
from ..context import AppContext


def _stamp(ts: float) -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ts))


def _table(headers: list[str]) -> QTableWidget:
    t = QTableWidget(0, len(headers))
    t.setHorizontalHeaderLabels(headers)
    t.setAlternatingRowColors(True)
    t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    t.verticalHeader().setVisible(False)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    return t


class HistoryPage(QWidget):
    def __init__(self, ctx: AppContext) -> None:
        super().__init__()
        self.setObjectName("Page")
        self.ctx = ctx
        self._cleanings: list[dict] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(32, 28, 32, 28)
        root.setSpacing(14)
        title = QLabel(t("Cleaning History"))
        title.setObjectName("PageTitle")
        self.total = QLabel("")
        self.total.setObjectName("Muted")
        root.addWidget(title)
        root.addWidget(self.total)

        self.tabs = QTabWidget()
        self.clean_table = _table([t("Date"), t("Space freed"), t("Files moved"), t("Skipped (in use)"), t("Skipped (other)")])
        self.scan_table = _table([t("Date"), t("Duration"), t("Applications"), t("Folders"), t("Files"), t("Reclaimable")])
        self.tabs.addTab(self.clean_table, t("Cleanings"))
        self.tabs.addTab(self.scan_table, t("Scans"))
        root.addWidget(self.tabs, 1)
        hint = QLabel(t("Double-click a cleaning to see the folders it touched."))
        hint.setObjectName("Muted")
        root.addWidget(hint)

        row = QHBoxLayout()
        row.addStretch(1)
        self.btn_clear = QPushButton(t("Clear history"))
        row.addWidget(self.btn_clear)
        root.addLayout(row)

        self.btn_clear.clicked.connect(self._clear)
        self.clean_table.cellDoubleClicked.connect(self._details)
        ctx.data_changed.connect(self.reload)
        self.reload()

    def reload(self) -> None:
        self._cleanings = self.ctx.db.list_cleanings()
        self.clean_table.setRowCount(0)
        for c in self._cleanings:
            r = self.clean_table.rowCount()
            self.clean_table.insertRow(r)
            for i, text in enumerate(
                [_stamp(c["ts"]), fmt_size(c["freed"]), f'{c["deleted"]:,}', str(c["skipped_in_use"]), str(c["skipped_invalid"])]
            ):
                self.clean_table.setItem(r, i, QTableWidgetItem(text))
        scans = self.ctx.db.list_scans()
        self.scan_table.setRowCount(0)
        for s in scans:
            r = self.scan_table.rowCount()
            self.scan_table.insertRow(r)
            for i, text in enumerate(
                [_stamp(s["ts"]), t("{x} s", x=f'{s["duration"]:.1f}'), str(s["apps"]), str(s["folders"]), f'{s["files"]:,}', fmt_size(s["bytes"])]
            ):
                self.scan_table.setItem(r, i, QTableWidgetItem(text))
        self.total.setText(t("Total freed so far: {size}", size=fmt_size(self.ctx.db.total_freed())))

    def _details(self, row: int, _col: int) -> None:
        if not 0 <= row < len(self._cleanings):
            return
        c = self._cleanings[row]
        lines = [t("Cleaning on {when}", when=_stamp(c["ts"])), ""]
        for d in json.loads(c["details"]):
            lines.append(t(
                "{app} - {label}: {deleted} moved, {freed} freed, {in_use} in use, {invalid} skipped",
                app=t(d["app"]), label=t(d["label"]), deleted=d["deleted"], freed=fmt_size(d["freed"]),
                in_use=d["in_use"], invalid=d["invalid"],
            ))
            lines.append(f"    {d['path']}")
        QMessageBox.information(self, t("Cleaning details"), "\n".join(lines))

    def _clear(self) -> None:
        ans = QMessageBox.question(
            self, t("Clear history"), t("Delete all scan and cleaning history? Your files are not affected.")
        )
        if ans == QMessageBox.StandardButton.Yes:
            self.ctx.db.clear_history()
            self.ctx.data_changed.emit()
