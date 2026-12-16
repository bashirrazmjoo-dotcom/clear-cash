"""End-to-end UI tests (offscreen). They drive the real widgets and real core code."""

import os
import sys
import time

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QCoreApplication, Qt  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox  # noqa: E402

from clearcash.core.models import InstalledApp  # noqa: E402
from clearcash.core.scanner import Scanner  # noqa: E402
from clearcash.ui import clean_flow  # noqa: E402
from clearcash.ui.context import AppContext  # noqa: E402
from clearcash.ui.main_window import MainWindow  # noqa: E402
from clearcash.ui.theme import STYLESHEET  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    app.setStyleSheet(STYLESHEET)
    return app


def wait_until(cond, timeout=10.0):
    end = time.time() + timeout
    while time.time() < end:
        QCoreApplication.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    return False


@pytest.fixture
def window(qapp, fake_windows):
    ctx = AppContext(scanner=Scanner(apps_provider=lambda: [InstalledApp("Google Chrome", "1"), InstalledApp("Notepad++")]))
    win = MainWindow(ctx, startup_tasks=False)
    win.show()
    yield win
    ctx.wait_all()
    win.close()


def test_navigation_has_six_pages(window):
    labels = [b.text() for b in window.nav_buttons]
    assert labels == ["Dashboard", "Applications", "Scan Results", "Custom Scan", "Cleaning History", "Settings"]
    for i in range(6):
        window.nav_buttons[i].click()
        assert window.pages.currentIndex() == i


def test_scan_updates_dashboard_results_and_history(window):
    dash = window.dashboard
    dash.btn_scan.click()
    assert wait_until(lambda: window.ctx.scan_result is not None)
    assert dash.bar.value() == 100
    assert dash.card_size.findChild(type(dash.status), "StatValue").text() != "-"
    assert window.results.tree.topLevelItemCount() >= 2         # chrome + telegram + temp
    assert len(window.ctx.db.list_scans()) == 1
    assert window.applications.table.rowCount() == 2
    chrome_row = [window.applications.table.item(r, 3).text() for r in range(2)]
    assert sorted(chrome_row) == ["Identified only", "Supported"]


def test_selection_and_clean_flow(window, monkeypatch, tmp_path):
    window.dashboard.btn_scan.click()
    assert wait_until(lambda: window.ctx.scan_result is not None)
    res, ctx = window.results, window.ctx
    total = ctx.scan_result.total_files

    res.btn_none.click()
    assert not res.btn_clean.isEnabled()
    res.btn_all.click()
    assert res.btn_clean.isEnabled()

    # uncheck the Telegram group -> it must survive the cleaning
    tree = res.tree
    for i in range(tree.topLevelItemCount()):
        top = tree.topLevelItem(i)
        if top.text(0) == "Telegram Desktop":
            top.setCheckState(0, Qt.CheckState.Unchecked)
    chosen = tree.selected_targets()
    assert chosen and all(t.app_name != "Telegram Desktop" for t in chosen)

    # declining the report must not touch any file
    monkeypatch.setattr(clean_flow.ReportDialog, "exec", lambda self: QDialog.DialogCode.Rejected)
    res.btn_clean.click()
    assert all(os.path.exists(f.path) for t in chosen for f in t.files)
    assert ctx.db.list_cleanings() == []

    # accepting runs the real cleaner (Recycle Bin replaced by a folder)
    bucket = tmp_path / "bin"
    bucket.mkdir()

    def fake_trash(path):
        os.replace(path, bucket / f"{len(os.listdir(bucket))}_{os.path.basename(path)}")

    monkeypatch.setattr("clearcash.core.cleaner.send2trash", fake_trash)
    monkeypatch.setattr(clean_flow.ReportDialog, "exec", lambda self: QDialog.DialogCode.Accepted)
    shown = []
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: shown.append(a[2]))
    res.btn_clean.click()
    assert wait_until(lambda: bool(ctx.db.list_cleanings()))
    assert wait_until(lambda: ctx.scan_result is None)
    c = ctx.db.list_cleanings()[0]
    assert c["deleted"] == sum(t.file_count for t in chosen)
    assert all(not os.path.exists(f.path) for t in chosen for f in t.files)
    tg = [t for t in Scanner(apps_provider=list).scan().targets if t.app_name == "Telegram Desktop"]
    assert tg and all(os.path.exists(f.path) for f in tg[0].files)           # untouched
    assert shown and "Freed" in shown[0]
    window.history.reload()
    assert window.history.clean_table.rowCount() == 1
    assert total > c["deleted"]


def test_custom_scan_page(window, tmp_path, monkeypatch):
    folder = tmp_path / "work" / "mycache"
    folder.mkdir(parents=True)
    for n in ("a.bin", "b.bin"):
        (folder / n).write_bytes(b"x" * 10)
    page = window.custom
    page.path.setText(str(folder))
    page.btn_scan.click()
    assert wait_until(lambda: page.tree.topLevelItemCount() == 1)
    assert page.tree.selected_targets() == []            # never selected by default
    assert not page.btn_clean.isEnabled()


def test_settings_persist(window):
    window.settings.age.setValue(15)
    assert window.ctx.db.get_int("extra_min_age_minutes") == 15
    window.settings.auto.setChecked(False)
    assert window.ctx.db.get_bool("check_updates_on_start") is False


def test_update_banner(window):
    from clearcash.core.updater import UpdateInfo

    info = UpdateInfo("1.0.0", "1.1.0", True, "https://github.com/o/r/releases/tag/v1.1.0", "", "", "", "")
    window.ctx.update_info = info
    window.ctx.update_checked.emit(info, "")
    assert not window.dashboard.banner.isHidden()
    assert "1.1.0" in window.dashboard.banner_text.text()
    assert "1.1.0" in window.settings.latest.text()
    assert "Update available" in window.footer.text()


# ------------------------------------------------------------------ Persian / RTL
def test_switch_to_persian_and_back(qapp, fake_windows):
    from PySide6.QtCore import Qt as _Qt

    from clearcash import i18n
    from clearcash.app import Shell, apply_language, detect_language

    apply_language(qapp, "en")
    ctx = AppContext(scanner=Scanner(apps_provider=lambda: [InstalledApp("Google Chrome", "1")]))
    shell = Shell(qapp, ctx, startup=False)
    try:
        win = shell.window
        assert win.nav_buttons[0].text() == "Dashboard"
        assert qapp.layoutDirection() == _Qt.LayoutDirection.LeftToRight

        win.go(5)
        combo = win.settings.language
        assert combo.count() == 2 and combo.currentData() == "en"
        combo.setCurrentIndex(combo.findData("fa"))

        new = shell.window
        assert new is not win
        assert i18n.language() == "fa"
        assert ctx.db.get_setting("language") == "fa"
        assert qapp.layoutDirection() == _Qt.LayoutDirection.RightToLeft
        assert [b.text() for b in new.nav_buttons] == [
            "داشبورد", "برنامه‌ها", "نتایج اسکن", "اسکن سفارشی", "تاریخچه پاک‌سازی", "تنظیمات"]
        assert new.pages.currentIndex() == 5                     # stays on Settings
        assert new.settings.language.currentData() == "fa"
        assert new.dashboard.btn_scan.text() == "شروع اسکن"
        assert "border-right: 3px" in qapp.styleSheet()          # nav accent mirrored

        # a scan in Persian shows Persian progress text, sizes and tree labels
        new.dashboard.btn_scan.click()
        assert wait_until(lambda: ctx.scan_result is not None)
        assert "اسکن کامل شد" in new.dashboard.status.text()
        tree = new.results.tree
        assert tree.headerItem().text(0) == "برنامه / پوشه"
        assert tree.topLevelItem(0).child(0).text(0) in ("کش HTTP", "کش کد", "کش")
        assert "مگابایت" in new.dashboard.card_size._value.text() or "کیلوبایت" in new.dashboard.card_size._value.text()
        # the report dialog is Persian too and the destructive button stays the only way to approve
        dlg = clean_flow.ReportDialog(tree.selected_targets())
        assert "گزارش پاک‌سازی" in dlg.text.toPlainText() and dlg.go.text() == "انتقال به سطل بازیافت"
        dlg.close()

        # back to English
        new.settings.language.setCurrentIndex(new.settings.language.findData("en"))
        assert i18n.language() == "en" and qapp.layoutDirection() == _Qt.LayoutDirection.LeftToRight
        assert shell.window.nav_buttons[5].text() == "Settings"
    finally:
        ctx.wait_all()
        apply_language(qapp, "en")


def test_language_detection(qapp):
    from clearcash.app import detect_language

    assert detect_language("fa") == "fa"
    assert detect_language("en") == "en"
    assert detect_language("") in ("en", "fa")      # follows the system when nothing is saved
    assert detect_language("zz") in ("en", "fa")


# --------------------------------------------------------------- regressions from real crash.log
def test_selection_above_2gb_does_not_overflow(qapp, fake_windows):
    """Real crash: Signal(int, int) overflowed above 2 GB and killed the app on Windows."""
    from clearcash.core.models import FileEntry, ScanTarget
    from clearcash.ui.widgets import ResultsTree

    big = 5 * 1024 ** 3
    targets = [ScanTarget("a:0", "a", "App A", "Cache", "/x/a", files=[FileEntry("/x/a/f", big)], file_count=1, size_bytes=big),
               ScanTarget("b:0", "b", "App B", "Cache", "/x/b", files=[FileEntry("/x/b/f", big)], file_count=1, size_bytes=big)]
    tree = ResultsTree()
    seen = []
    tree.selection_changed.connect(lambda files, size: seen.append((files, size)))
    tree.set_targets(targets)
    assert seen[-1] == (2, 2 * big)
    tree.set_all_checked(False)
    assert seen[-1] == (0, 0)
    tree.set_all_checked(True)
    assert seen[-1] == (2, 2 * big)
