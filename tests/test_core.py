import os
import sys
import threading
import time

import pytest

from clearcash.core import cleaner, rules
from clearcash.core.history import HistoryDB
from clearcash.core.installed_apps import list_installed_apps, parse_entry
from clearcash.core.models import InstalledApp
from clearcash.core.scanner import Scanner
from tests.conftest import make_files


# ----------------------------------------------------------------- installed apps
def test_parse_and_filter_installed_apps():
    raw = [
        {"DisplayName": "Google Chrome", "DisplayVersion": "130.0", "Publisher": "Google LLC", "_source": "machine"},
        {"DisplayName": "Google Chrome", "DisplayVersion": "130.0"},                 # duplicate
        {"DisplayName": "Hotfix for Something"},
        {"DisplayName": "KB5001234"},
        {"DisplayName": "Hidden component", "SystemComponent": 1},
        {"DisplayName": "Child", "ParentKeyName": "Parent"},
        {"Publisher": "No name"},
        {"DisplayName": "7-Zip", "DisplayVersion": "24.01"},
    ]
    apps = list_installed_apps(lambda: raw)
    assert [a.name for a in apps] == ["7-Zip", "Google Chrome"]
    assert parse_entry({"DisplayName": ""}) is None


def test_match_rule():
    assert rules.match_rule(InstalledApp("Google Chrome")).rule_id == "chrome"
    assert rules.match_rule(InstalledApp("Telegram Desktop")).rule_id == "telegram"
    assert rules.match_rule(InstalledApp("Notepad++")) is None   # identified only, never cleaned


# ------------------------------------------------------------------------ rules
def test_scan_finds_only_verified_locations(fake_windows):
    result = Scanner(apps_provider=lambda: [InstalledApp("Google Chrome")]).scan()
    paths = {t.path for t in result.targets}
    assert any(p.endswith(os.path.join("Default", "Cache")) for p in paths)
    assert any(p.endswith(os.path.join("Profile 1", "Cache")) for p in paths)
    assert any(p.endswith("cache") for p in paths)               # telegram
    chrome_files = [f.path for t in result.targets for f in t.files]
    assert not any(os.path.basename(p) in ("Cookies", "Login Data", "Preferences", "key_datas") for p in chrome_files)


def test_temp_skips_recent_files(fake_windows):
    result = Scanner(apps_provider=list).scan()
    temp_targets = [t for t in result.targets if t.rule_id == "windows_temp"]
    assert len(temp_targets) == 1                                  # %TEMP% and Local\Temp deduplicated
    names = {os.path.basename(f.path) for f in temp_targets[0].files}
    assert names == {"old.tmp", "old2.tmp"}
    assert temp_targets[0].skipped_recent == 1


def test_scan_progress_and_cancel(fake_windows):
    seen = []
    Scanner(apps_provider=list).scan(progress=lambda p, m: seen.append(p))
    assert seen[0] == 0 and seen[-1] == 100 and seen == sorted(seen)
    ev = threading.Event()
    ev.set()
    res = Scanner(apps_provider=list).scan(cancel=ev)
    assert res.cancelled


def test_custom_scan_not_selected_and_validated(tmp_path, isolated_home):
    folder = tmp_path / "work" / "mycache"
    make_files(folder, ["a", "b", "Cookies"], 10)
    t = Scanner(apps_provider=list).scan_custom(str(folder))
    assert t.custom and t.selected is False and t.file_count == 2 and t.skipped_protected == 1
    with pytest.raises(ValueError):
        Scanner(apps_provider=list).scan_custom(str(isolated_home))


# --------------------------------------------------------------------- cleaner
def fake_trash(bucket):
    def _trash(path):
        os.makedirs(bucket, exist_ok=True)
        os.replace(path, os.path.join(bucket, f"{len(os.listdir(bucket))}_{os.path.basename(path)}"))
    return _trash


def test_clean_requires_confirmation(fake_windows):
    result = Scanner(apps_provider=list).scan()
    with pytest.raises(cleaner.ConfirmationRequired):
        cleaner.clean(result.targets, confirmed=False)
    with pytest.raises(cleaner.ConfirmationRequired):
        cleaner.clean(result.targets, confirmed=1)          # truthy is not enough
    assert result.total_files > 0
    assert all(os.path.exists(f.path) for t in result.targets for f in t.files)


def test_clean_moves_files_and_reports(fake_windows, tmp_path):
    result = Scanner(apps_provider=list).scan()
    bucket = tmp_path / "bin"
    res = cleaner.clean(result.targets, confirmed=True, trasher=fake_trash(str(bucket)))
    assert res.deleted_files == result.total_files
    assert res.freed_bytes == result.total_size
    assert not any(os.path.exists(f.path) for t in result.targets for f in t.files)
    chrome = fake_windows / "Local" / "Google" / "Chrome" / "User Data" / "Default"
    assert (chrome / "Cookies").exists() and (chrome / "Login Data").exists()
    assert (fake_windows / "Temp" / "fresh.tmp").exists()


def test_clean_skips_tampered_and_outside_paths(fake_windows, tmp_path):
    result = Scanner(apps_provider=list).scan()
    victim = tmp_path / "victim.txt"
    victim.write_text("keep me")
    target = result.targets[0]
    from clearcash.core.models import FileEntry
    target.files.append(FileEntry(str(victim), 7))
    target.files.append(FileEntry(os.path.join(target.path, "..", "victim.txt"), 7))
    res = cleaner.clean([target], confirmed=True, trasher=fake_trash(str(tmp_path / "bin")))
    assert victim.exists()
    assert res.skipped_invalid >= 2


def test_clean_rejects_root_not_in_rules(fake_windows, tmp_path):
    result = Scanner(apps_provider=list).scan()
    target = result.targets[0]
    target.path = str(tmp_path / "Roaming")          # not an approved cache root
    res = cleaner.clean([target], confirmed=True, trasher=fake_trash(str(tmp_path / "bin")))
    assert res.deleted_files == 0 and res.skipped_invalid == target.file_count


@pytest.mark.skipif(sys.platform == "win32", reason="symlink creation needs privileges on Windows")
def test_clean_never_follows_symlink_swapped_in_after_scan(fake_windows, tmp_path):
    result = Scanner(apps_provider=list).scan()
    target = next(t for t in result.targets if t.rule_id == "telegram")
    secret = tmp_path / "secret"
    make_files(secret, ["pw.txt"])
    victim_entry = target.files[0]
    os.remove(victim_entry.path)
    os.symlink(secret / "pw.txt", victim_entry.path)   # attacker swaps the file for a link
    res = cleaner.clean([target], confirmed=True, trasher=fake_trash(str(tmp_path / "bin")))
    assert (secret / "pw.txt").exists()
    assert res.deleted_files == 0


def test_in_use_files_skipped(fake_windows, tmp_path, monkeypatch):
    result = Scanner(apps_provider=list).scan()
    monkeypatch.setattr(cleaner.security, "is_in_use", lambda p: True)
    res = cleaner.clean(result.targets, confirmed=True, trasher=fake_trash(str(tmp_path / "bin")))
    assert res.deleted_files == 0 and res.skipped_in_use == result.total_files


def test_report_text(fake_windows):
    result = Scanner(apps_provider=list).scan()
    text = cleaner.build_report(result.targets)
    assert "TOTAL" in text and "Recycle Bin" in text and "Google Chrome" in text


# --------------------------------------------------------------------- history
def test_history_roundtrip(fake_windows, tmp_path):
    db = HistoryDB(tmp_path / "t.db")
    result = Scanner(apps_provider=lambda: [InstalledApp("x")]).scan()
    db.add_scan(result)
    res = cleaner.clean(result.targets, confirmed=True, trasher=fake_trash(str(tmp_path / "bin")))
    db.add_cleaning(res)
    assert db.list_scans()[0]["bytes"] == result.total_size
    assert db.total_freed() == res.freed_bytes
    assert db.list_cleanings()[0]["deleted"] == res.deleted_files
    assert db.get_bool("check_updates_on_start") is True
    db.set_setting("extra_min_age_minutes", "15")
    assert db.get_int("extra_min_age_minutes") == 15
    db.clear_history()
    assert db.list_scans() == [] and db.total_freed() == 0


# -------------------------------------------------------------------- crash log
def test_crashlog_records_exceptions_and_markers(isolated_home):
    import sys
    import threading

    from clearcash import crashlog

    path = crashlog.install()
    assert path is not None and path.exists()
    crashlog.log("marker one")
    try:
        raise ValueError("boom")
    except ValueError:
        sys.excepthook(*sys.exc_info())

    def work():
        raise RuntimeError("worker boom")

    t = threading.Thread(target=work)
    t.start()
    t.join()
    text = path.read_text(encoding="utf-8")
    assert "started" in text and "marker one" in text
    assert "UNHANDLED EXCEPTION" in text and "ValueError: boom" in text
    assert "RuntimeError: worker boom" in text
    crashlog._file.close()
    crashlog._file = None
    sys.excepthook = sys.__excepthook__
    threading.excepthook = threading.__excepthook__
