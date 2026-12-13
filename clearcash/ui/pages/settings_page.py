from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QHBoxLayout, QLabel, QMessageBox, QProgressBar, QPushButton, QSpinBox, QVBoxLayout, QWidget,
)

from ... import GITHUB_REPO, __version__, i18n
from ...core import updater
from ...i18n import LANGUAGES, t
from ..context import AppContext
from ..widgets import Card


class SettingsPage(QWidget):
    def __init__(self, ctx: AppContext) -> None:
        super().__init__()
        self.setObjectName("Page")
        self.ctx = ctx
        self._worker = None

        root = QVBoxLayout(self)
        root.setContentsMargins(32, 28, 32, 28)
        root.setSpacing(16)
        title = QLabel(t("Settings"))
        title.setObjectName("PageTitle")
        root.addWidget(title)

        # ---- language
        lang = Card()
        ll = QVBoxLayout(lang)
        ll.setContentsMargins(20, 16, 20, 16)
        ll.setSpacing(10)
        ll.addWidget(self._heading(t("Language")))
        self.language = QComboBox()
        for code, name in LANGUAGES.items():
            self.language.addItem(name, code)
        self.language.setCurrentIndex(max(0, self.language.findData(i18n.language())))
        self.language.setMinimumWidth(180)
        lrow = QHBoxLayout()
        lrow.addWidget(self.language)
        lrow.addStretch(1)
        ll.addLayout(lrow)
        self.language.currentIndexChanged.connect(self._language_changed)
        root.addWidget(lang)

        # ---- scanning
        scan = Card()
        sl = QVBoxLayout(scan)
        sl.setContentsMargins(20, 16, 20, 16)
        sl.setSpacing(10)
        sl.addWidget(self._heading(t("Scanning")))
        row = QHBoxLayout()
        row.addWidget(QLabel(t("Leave files alone that were modified in the last")))
        self.age = QSpinBox()
        self.age.setRange(0, 10080)
        self.age.setSuffix(" " + t("min"))
        self.age.setValue(ctx.db.get_int("extra_min_age_minutes"))
        self.age.valueChanged.connect(lambda v: ctx.db.set_setting("extra_min_age_minutes", str(v)))
        row.addWidget(self.age)
        row.addStretch(1)
        sl.addLayout(row)
        hint = QLabel(t("Applies to every scan on top of the built-in safety margins (Windows temp files always keep 60 minutes)."))
        hint.setObjectName("Muted")
        hint.setWordWrap(True)
        sl.addWidget(hint)
        root.addWidget(scan)

        # ---- updates
        up = Card()
        ul = QVBoxLayout(up)
        ul.setContentsMargins(20, 16, 20, 16)
        ul.setSpacing(10)
        ul.addWidget(self._heading(t("Updates")))
        self.version = QLabel(t("Current version: <b>{v}</b>", v=__version__))
        self.latest = QLabel(t("Latest version: not checked yet"))
        self.status = QLabel("")
        self.status.setObjectName("Muted")
        self.status.setWordWrap(True)
        self.auto = QCheckBox(t("Check for new versions when Clear Cash starts"))
        self.auto.setChecked(ctx.db.get_bool("check_updates_on_start"))
        self.auto.toggled.connect(lambda on: ctx.db.set_setting("check_updates_on_start", "1" if on else "0"))
        buttons = QHBoxLayout()
        self.btn_check = QPushButton(t("Check for updates"))
        self.btn_release = QPushButton(t("Open release page"))
        self.btn_release.setEnabled(False)
        self.btn_download = QPushButton(t("Download update"))
        self.btn_download.setObjectName("Primary")
        self.btn_download.setEnabled(False)
        buttons.addWidget(self.btn_check)
        buttons.addWidget(self.btn_release)
        buttons.addWidget(self.btn_download)
        buttons.addStretch(1)
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.hide()
        for w in (self.version, self.latest, self.status, self.auto):
            ul.addWidget(w)
        ul.addWidget(self.bar)
        ul.addLayout(buttons)
        root.addWidget(up)

        # ---- about
        about = Card()
        al = QVBoxLayout(about)
        al.setContentsMargins(20, 16, 20, 16)
        al.addWidget(self._heading(t("About")))
        txt = QLabel(t(
            "Clear Cash is free, open-source software (MIT License).<br>"
            "Source code and releases: <a style='color:#14C8C0' href='https://github.com/{repo}'>github.com/{repo}</a><br>"
            "Files are only ever moved to the Recycle Bin, and only after your confirmation.",
            repo=GITHUB_REPO,
        ))
        txt.setOpenExternalLinks(True)
        txt.setWordWrap(True)
        al.addWidget(txt)
        root.addWidget(about)
        root.addStretch(1)

        self.btn_check.clicked.connect(self._check)
        self.btn_release.clicked.connect(self._open_release)
        self.btn_download.clicked.connect(self._download)
        ctx.update_checked.connect(self._on_checked)

    @staticmethod
    def _heading(text: str) -> QLabel:
        lab = QLabel(text)
        lab.setStyleSheet("font-size: 16px; font-weight: 700;")
        return lab

    def _language_changed(self) -> None:
        code = self.language.currentData()
        if code and code != i18n.language():
            self.ctx.set_language(code)

    # -------------------------------------------------------------- updates
    def _check(self) -> None:
        self.btn_check.setEnabled(False)
        self.status.setText(t("Contacting GitHub..."))
        self.ctx.check_updates()

    def _on_checked(self, info, error: str) -> None:
        self.btn_check.setEnabled(True)
        if info is None:
            self.status.setText(t("Update check failed: {error}", error=error))
            return
        self.latest.setText(t("Latest version: <b>{v}</b>", v=info.latest))
        self.btn_release.setEnabled(True)
        if info.is_newer:
            self.status.setText(t("A new version is available: {latest} (you have {current}).", latest=info.latest, current=info.current))
            self.btn_download.setEnabled(bool(info.asset_name))
            if not info.asset_name:
                self.status.setText(self.status.text() + " " + t("Download it from the release page."))
        else:
            self.status.setText(t("You are running the latest version."))
            self.btn_download.setEnabled(False)

    def _open_release(self) -> None:
        info = self.ctx.update_info
        url = info.release_url if info else f"https://github.com/{GITHUB_REPO}/releases"
        QDesktopServices.openUrl(QUrl(url))

    def _download(self) -> None:
        info = self.ctx.update_info
        if info is None:
            return
        dest_dir = Path.home() / "Downloads"
        if not dest_dir.is_dir():
            dest_dir = Path.home()
        self.btn_download.setEnabled(False)
        self.bar.setValue(0)
        self.bar.show()

        def work(progress, cancel):
            return updater.download_asset(info, str(dest_dir), progress=lambda p: progress(p, t("Downloading...")))

        self.ctx.start_worker(work, self._downloaded, self._download_failed, lambda p, m: self.bar.setValue(p))

    def _downloaded(self, path: str) -> None:
        self.bar.hide()
        self.btn_download.setEnabled(True)
        self.status.setText(t("Downloaded and verified: {path}", path=path))
        ans = QMessageBox.question(
            self, t("Update downloaded"),
            t("The new version was saved to:\n{path}\n\nClose Clear Cash and run the new file to finish updating.\nShow it in its folder?", path=path),
        )
        if ans == QMessageBox.StandardButton.Yes:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(path).parent)))

    def _download_failed(self, msg: str) -> None:
        self.bar.hide()
        self.btn_download.setEnabled(True)
        self.status.setText(t("Download failed: {msg}", msg=msg))
