import os
import sys
import time

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture(autouse=True)
def isolated_home(tmp_path, monkeypatch):
    """Keep every test away from the real profile and database."""
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("CLEARCASH_HOME", str(tmp_path / "cc_data"))
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    from clearcash import i18n

    i18n.set_language("en")
    yield home
    i18n.set_language("en")


def make_files(folder, names, size=100):
    folder.mkdir(parents=True, exist_ok=True)
    for name in names:
        p = folder / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"x" * size)


@pytest.fixture
def fake_windows(tmp_path, monkeypatch):
    local, roaming, temp = tmp_path / "Local", tmp_path / "Roaming", tmp_path / "Temp"
    for p in (local, roaming, temp):
        p.mkdir()
    monkeypatch.setenv("LOCALAPPDATA", str(local))
    monkeypatch.setenv("APPDATA", str(roaming))
    monkeypatch.setenv("TEMP", str(temp))
    monkeypatch.delenv("WINDIR", raising=False)
    monkeypatch.delenv("SYSTEMROOT", raising=False)
    chrome = local / "Google" / "Chrome" / "User Data"
    make_files(chrome / "Default" / "Cache", ["f_1", "f_2", "data_0"], 1000)
    make_files(chrome / "Default" / "Code Cache", ["js_1"], 500)
    make_files(chrome / "Profile 1" / "Cache", ["f_9"], 200)
    make_files(chrome / "Default", ["Cookies", "Login Data", "Preferences"], 50)   # must never be listed
    make_files(roaming / "Telegram Desktop" / "tdata" / "user_data" / "cache", ["t1"], 300)
    make_files(roaming / "Telegram Desktop" / "tdata", ["key_datas"], 10)
    old = time.time() - 7200
    make_files(temp, ["old.tmp", "sub/old2.tmp"], 400)
    for p in (temp / "old.tmp", temp / "sub" / "old2.tmp"):
        os.utime(p, (old, old))
    make_files(temp, ["fresh.tmp"], 400)
    return tmp_path
