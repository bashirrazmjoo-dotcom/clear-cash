from __future__ import annotations

import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QPushButton, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

from ...core.installed_apps import list_installed_apps
from ...core.rules import match_rule
from ...i18n import t
from ..context import AppContext
from ..theme import GREEN, MUTED


class ApplicationsPage(QWidget):
    def __init__(self, ctx: AppContext) -> None:
        super().__init__()
        self.setObjectName("Page")
        self.ctx = ctx
        self._worker = None

        root = QVBoxLayout(self)
        root.setContentsMargins(32, 28, 32, 28)
        root.setSpacing(14)
        title = QLabel(t("Applications"))
        title.setObjectName("PageTitle")
        self.info = QLabel()
        self.info.setObjectName("Muted")
        self.info.setWordWrap(True)
        root.addWidget(title)
        root.addWidget(self.info)

        row = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText(t("Search installed applications..."))
        self.search.textChanged.connect(self._apply_filter)
        self.btn_refresh = QPushButton(t("Refresh"))
        self.btn_refresh.clicked.connect(self.refresh)
        row.addWidget(self.search, 1)
        row.addWidget(self.btn_refresh)
        root.addLayout(row)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels([t("Name"), t("Version"), t("Publisher"), t("Cache rules"), t("Install location")])
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.verticalHeader().setVisible(False)
        hdr = self.table.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        hdr.setStretchLastSection(True)
        self.table.setColumnWidth(0, 300)
        self.table.setColumnWidth(1, 110)
        self.table.setColumnWidth(2, 200)
        self.table.setColumnWidth(3, 130)
        root.addWidget(self.table, 1)

        ctx.apps_changed.connect(self._fill)
        self._fill()

    def refresh(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        self.btn_refresh.setEnabled(False)
        self.info.setText(t("Reading installed programs..."))
        self._worker = self.ctx.start_worker(
            lambda progress, cancel: list_installed_apps(), self._loaded, self._failed
        )

    def _loaded(self, apps) -> None:
        self.btn_refresh.setEnabled(True)
        self.ctx.set_apps(apps)

    def _failed(self, msg: str) -> None:
        self.btn_refresh.setEnabled(True)
        self.info.setText(t("Could not read installed programs: {msg}", msg=msg))

    def _fill(self) -> None:
        apps = self.ctx.apps
        self.table.setRowCount(0)
        supported = 0
        for app in apps:
            rule = match_rule(app)
            r = self.table.rowCount()
            self.table.insertRow(r)
            cells = [app.name, app.version, app.publisher, t("Supported") if rule else t("Identified only"), app.install_location]
            for c, text in enumerate(cells):
                item = QTableWidgetItem(text)
                if c == 3:
                    item.setForeground(QColor(GREEN if rule else MUTED))
                    item.setToolTip(
                        t(rule.description) if rule else t("No verified cache rules - this program is only identified, never cleaned.")
                    )
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.table.setItem(r, c, item)
            supported += bool(rule)
        if not apps and sys.platform != "win32":
            self.info.setText(t("Installed-program detection is available on Windows only."))
        else:
            self.info.setText(t(
                "{n} installed applications - {s} with verified cache rules. "
                "Applications without rules are only identified; Clear Cash never guesses what is safe to remove.",
                n=len(apps), s=supported,
            ))
        self._apply_filter()

    def _apply_filter(self) -> None:
        needle = self.search.text().strip().lower()
        for r in range(self.table.rowCount()):
            name = self.table.item(r, 0).text().lower()
            pub = self.table.item(r, 2).text().lower()
            self.table.setRowHidden(r, bool(needle) and needle not in name and needle not in pub)
