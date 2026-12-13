from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QButtonGroup, QFrame, QHBoxLayout, QLabel, QMessageBox, QPushButton, QStackedWidget, QVBoxLayout, QWidget,
)

from .. import APP_NAME, BRAND, TAGLINE, __version__
from ..core.installed_apps import list_installed_apps
from ..i18n import t
from .context import AppContext
from .icon import make_icon
from .pages.applications import ApplicationsPage
from .pages.custom_scan import CustomScanPage
from .pages.dashboard import DashboardPage
from .pages.history_page import HistoryPage
from .pages.scan_results import ScanResultsPage
from .pages.settings_page import SettingsPage

NAV = ["Dashboard", "Applications", "Scan Results", "Custom Scan", "Cleaning History", "Settings"]  # translated when shown


class MainWindow(QWidget):
    def __init__(self, ctx: AppContext, startup_tasks: bool = True) -> None:
        super().__init__()
        self.ctx = ctx
        self.setObjectName("Root")
        self.setWindowTitle(f"{APP_NAME} - {t(TAGLINE)}")
        self.setWindowIcon(make_icon())
        self.resize(1120, 720)
        self.setMinimumSize(980, 620)

        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        side = QFrame()
        side.setObjectName("Sidebar")
        side.setFixedWidth(230)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(14, 22, 14, 16)
        sl.setSpacing(4)
        brand = QLabel(BRAND)
        brand.setObjectName("Brand")
        tag = QLabel(t(TAGLINE))
        tag.setObjectName("Tagline")
        sl.addWidget(brand)
        sl.addWidget(tag)
        sl.addSpacing(22)

        self.pages = QStackedWidget()
        self.dashboard = DashboardPage(ctx)
        self.applications = ApplicationsPage(ctx)
        self.results = ScanResultsPage(ctx)
        self.custom = CustomScanPage(ctx)
        self.history = HistoryPage(ctx)
        self.settings = SettingsPage(ctx)
        for page in (self.dashboard, self.applications, self.results, self.custom, self.history, self.settings):
            self.pages.addWidget(page)

        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.nav_buttons: list[QPushButton] = []
        for i, name in enumerate(NAV):
            b = QPushButton(t(name))
            b.setObjectName("Nav")
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            self.group.addButton(b, i)
            self.nav_buttons.append(b)
            sl.addWidget(b)
        sl.addStretch(1)
        self.footer = QLabel(t("Version {v}", v=__version__))
        self.footer.setObjectName("Tagline")
        self.footer.setWordWrap(True)
        sl.addWidget(self.footer)

        outer.addWidget(side)
        outer.addWidget(self.pages, 1)

        self.group.idClicked.connect(self.go)
        self.dashboard.navigate.connect(self.go)
        self.results.request_scan.connect(self._rescan)
        ctx.update_checked.connect(self._on_update_checked)
        self.go(0)

        if startup_tasks:
            QTimer.singleShot(250, self._startup)

    def go(self, index: int) -> None:
        self.pages.setCurrentIndex(index)
        self.nav_buttons[index].setChecked(True)

    def _rescan(self) -> None:
        self.go(0)
        self.dashboard.start_scan()

    # -------------------------------------------------------------- startup
    def _startup(self) -> None:
        self.ctx.start_worker(
            lambda progress, cancel: list_installed_apps(), self.ctx.set_apps, lambda msg: None
        )
        if self.ctx.db.get_bool("check_updates_on_start"):
            self._announce = True
            self.ctx.check_updates()

    def _on_update_checked(self, info, error: str) -> None:
        if info is not None and info.is_newer:
            self.footer.setText(t("Version {v}", v=__version__) + "\n" + t("Update available: {latest}", latest=info.latest))
            if getattr(self, "_announce", False):
                self._announce = False
                box = QMessageBox(self)
                box.setWindowTitle(t("Update available"))
                box.setText(t("Clear Cash {latest} is available (you have {current}).", latest=info.latest, current=info.current))
                box.setInformativeText(t("Open Settings to download the new version."))
                open_btn = box.addButton(t("Open Settings"), QMessageBox.ButtonRole.AcceptRole)
                box.addButton(t("Later"), QMessageBox.ButtonRole.RejectRole)
                box.exec()
                if box.clickedButton() is open_btn:
                    self.go(5)
        elif info is not None:
            self.footer.setText(t("Version {v}", v=__version__) + "\n" + t("Up to date"))
        self._announce = False

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - Qt API
        self.ctx.wait_all()
        super().closeEvent(event)
