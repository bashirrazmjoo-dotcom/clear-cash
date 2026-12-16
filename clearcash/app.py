"""Application bootstrap."""

from __future__ import annotations

import sys


def detect_language(saved: str) -> str:
    """Saved choice wins; otherwise follow the system language (Persian -> fa, anything else -> en)."""
    from PySide6.QtCore import QLocale

    from . import i18n

    if saved in i18n.LANGUAGES:
        return saved
    return "fa" if QLocale.system().language() == QLocale.Language.Persian else "en"


def apply_language(app, code: str) -> None:
    """Set translations, layout direction and stylesheet for ``code``."""
    from PySide6.QtCore import Qt

    from . import i18n
    from .ui.theme import build_stylesheet

    i18n.set_language(code)
    app.setLayoutDirection(Qt.LayoutDirection.RightToLeft if i18n.is_rtl() else Qt.LayoutDirection.LeftToRight)
    app.setStyleSheet(build_stylesheet(i18n.is_rtl()))


class Shell:
    """Owns the main window and rebuilds it when the language changes."""

    def __init__(self, app, ctx, startup: bool = True) -> None:
        self.app = app
        self.ctx = ctx
        self.window = None
        ctx.language_changed.connect(self.switch_language)
        self._show(startup)

    def _show(self, startup: bool) -> None:
        from .ui.main_window import MainWindow

        self.window = MainWindow(self.ctx, startup_tasks=startup)
        self.window.show()

    def switch_language(self, code: str) -> None:
        old = self.window
        geometry = old.geometry() if old is not None else None
        apply_language(self.app, code)
        self._show(startup=False)
        if geometry is not None:
            self.window.setGeometry(geometry)
        self.window.go(5)  # stay on Settings
        if old is not None:
            old.hide()
            old.deleteLater()


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv if argv is None else argv)
    selftest = "--selftest" in argv

    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    from . import APP_NAME
    from .ui.context import AppContext
    from .ui.icon import make_icon

    app = QApplication(argv)
    app.setApplicationName(APP_NAME)
    app.setStyle("Fusion")
    app.setWindowIcon(make_icon())

    from . import crashlog

    crashlog.install()
    ctx = AppContext()
    apply_language(app, detect_language(ctx.db.get_setting("language")))
    shell = Shell(app, ctx, startup=not selftest)

    if selftest:
        QTimer.singleShot(400, app.quit)
    code = app.exec()
    ctx.wait_all()
    del shell
    return code
