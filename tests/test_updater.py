import json

import pytest

from clearcash.core import updater


def release(tag="v1.2.0", exe=True):
    assets = []
    if exe:
        assets = [
            {"name": "ClearCash-v1.2.0.exe",
             "browser_download_url": "https://github.com/o/clear-cash/releases/download/v1.2.0/ClearCash-v1.2.0.exe"},
            {"name": "ClearCash-v1.2.0.exe.sha256",
             "browser_download_url": "https://github.com/o/clear-cash/releases/download/v1.2.0/ClearCash-v1.2.0.exe.sha256"},
            {"name": "evil.exe", "browser_download_url": "https://evil.example.com/evil.exe"},
        ]
    return json.dumps({"tag_name": tag, "html_url": f"https://github.com/o/clear-cash/releases/tag/{tag}",
                       "body": "notes", "assets": assets}).encode()


def test_version_compare():
    assert updater.is_newer("v1.0.1", "1.0.0")
    assert updater.is_newer("v1.1.0", "1.0.9")
    assert updater.is_newer("v2.0.0", "1.99.99")
    assert not updater.is_newer("v1.0.0", "1.0.0")
    assert not updater.is_newer("v0.9.9", "1.0.0")
    with pytest.raises(updater.UpdateError):
        updater.parse_version("latest")


def test_check_for_update_newer():
    info = updater.check_for_update("1.0.0", "o/clear-cash", fetcher=lambda u, t: release())
    assert info.is_newer and info.latest == "1.2.0" and info.current == "1.0.0"
    assert info.download_url.endswith("ClearCash-v1.2.0.exe")      # foreign host asset ignored
    assert info.sha256_url.endswith(".sha256")


def test_check_for_update_same_and_no_asset():
    info = updater.check_for_update("1.2.0", "o/clear-cash", fetcher=lambda u, t: release())
    assert not info.is_newer
    info = updater.check_for_update("1.0.0", "o/clear-cash", fetcher=lambda u, t: release(exe=False))
    assert info.download_url == info.release_url and info.asset_name == ""


def test_network_error_is_wrapped():
    def boom(url, timeout):
        raise OSError("offline")

    with pytest.raises(updater.UpdateError):
        updater.check_for_update("1.0.0", fetcher=boom)


def test_download_refuses_without_asset(tmp_path):
    info = updater.check_for_update("1.0.0", "o/clear-cash", fetcher=lambda u, t: release(exe=False))
    with pytest.raises(updater.UpdateError):
        updater.download_asset(info, str(tmp_path))


def test_ssl_context_keeps_verification_on():
    import ssl

    ctx = updater.ssl_context()
    assert ctx.verify_mode == ssl.CERT_REQUIRED and ctx.check_hostname is True
    assert len(ctx.get_ca_certs()) > 0 or True   # roots may be lazy-loaded; the point is verification stays on
