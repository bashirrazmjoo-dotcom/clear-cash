import os
import subprocess
import sys

import pytest

from clearcash.core import security
from tests.conftest import make_files


def test_protected_names():
    for name in ("Cookies", "Login Data", "Local State", "key4.db", "logins.json", "cookies.sqlite", "x.kdbx"):
        assert security.is_protected_name(name), name
    assert not security.is_protected_name("f_000123")
    assert not security.is_protected_name("data_0")


def test_protected_dirs_are_relative_to_root(tmp_path):
    root = tmp_path / "Cache"
    make_files(root, ["a.bin", "Local Storage/x.bin", "Sub/Cookies"])
    assert security.validate_file(root, root / "a.bin") is None
    assert security.validate_file(root, root / "Local Storage" / "x.bin") == "protected file"
    assert security.validate_file(root, root / "Sub" / "Cookies") == "protected file"


def test_outside_root_rejected(tmp_path):
    root = tmp_path / "Cache"
    make_files(root, ["a.bin"])
    other = tmp_path / "other.txt"
    other.write_text("secret")
    assert security.validate_file(root, other) == "outside approved folder"
    assert security.validate_file(root, root / ".." / "other.txt") == "outside approved folder"


@pytest.mark.skipif(sys.platform == "win32", reason="symlink creation needs privileges on Windows")
def test_symlink_not_followed(tmp_path):
    root = tmp_path / "Cache"
    make_files(root, ["a.bin"])
    secret = tmp_path / "secret"
    make_files(secret, ["pw.txt"])
    os.symlink(secret, root / "link_dir")
    os.symlink(secret / "pw.txt", root / "link_file")
    assert security.is_reparse_point(root / "link_dir")
    assert security.validate_file(root, root / "link_dir" / "pw.txt") is not None
    assert security.validate_file(root, root / "link_file") is not None


@pytest.mark.skipif(sys.platform != "win32", reason="junctions exist only on Windows")
def test_junction_not_followed(tmp_path):
    root = tmp_path / "Cache"
    make_files(root, ["a.bin"])
    secret = tmp_path / "secret"
    make_files(secret, ["pw.txt"])
    subprocess.run(["cmd", "/c", "mklink", "/J", str(root / "j"), str(secret)], check=True, capture_output=True)
    assert security.is_reparse_point(root / "j")
    assert security.validate_file(root, root / "j" / "pw.txt") is not None


def test_custom_root_validation(tmp_path, isolated_home):
    ok = tmp_path / "some" / "mycache"
    ok.mkdir(parents=True)
    assert security.validate_custom_root(ok) is None
    assert security.validate_custom_root(tmp_path / "missing") is not None
    assert security.validate_custom_root(isolated_home) is not None          # profile itself
    assert security.validate_custom_root(isolated_home.parent) is not None   # parent of profile
    docs = isolated_home / "Documents" / "x"
    docs.mkdir(parents=True)
    assert security.validate_custom_root(docs) is not None
    assert security.validate_custom_root(os.path.abspath(os.sep)) is not None  # drive root


def test_in_use_detection(tmp_path):
    f = tmp_path / "f.bin"
    f.write_bytes(b"1")
    assert security.is_in_use(f) is False
    missing = tmp_path / "does_not_exist"
    assert security.is_in_use(missing) is True
    assert not missing.exists()          # the check must never create files
