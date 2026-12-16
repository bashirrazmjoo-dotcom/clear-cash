"""Update checks against the GitHub Releases API, plus a safe asset download."""

from __future__ import annotations

import hashlib
import json
import re
import ssl
import urllib.request
from dataclasses import dataclass
from typing import Callable
from urllib.parse import urlparse

from .. import GITHUB_REPO, __version__

ALLOWED_DOWNLOAD_HOSTS = (
    "github.com",
    "objects.githubusercontent.com",
    "github-releases.githubusercontent.com",
    "release-assets.githubusercontent.com",
)
_VERSION_RE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)(?:[-+].*)?$")


class UpdateError(RuntimeError):
    pass


@dataclass
class UpdateInfo:
    current: str
    latest: str
    is_newer: bool
    release_url: str
    download_url: str
    asset_name: str
    sha256_url: str
    notes: str


def parse_version(text: str) -> tuple[int, int, int]:
    m = _VERSION_RE.match(text.strip())
    if not m:
        raise UpdateError(f"Unrecognised version: {text!r}")
    return int(m.group(1)), int(m.group(2)), int(m.group(3))


def is_newer(latest: str, current: str) -> bool:
    return parse_version(latest) > parse_version(current)


def _is_github_url(url: str, hosts: tuple[str, ...] = ALLOWED_DOWNLOAD_HOSTS) -> bool:
    p = urlparse(url)
    return p.scheme == "https" and (p.hostname or "") in hosts


def ssl_context() -> ssl.SSLContext:
    """Verifying context: the system trust store plus the certifi bundle.

    Windows only knows some root certificates after it has downloaded them on demand, so Python can fail with
    "unable to get issuer certificate". Adding certifi's roots fixes that without ever turning verification off.
    """
    ctx = ssl.create_default_context()
    try:
        import certifi

        ctx.load_verify_locations(cafile=certifi.where())
    except Exception:  # noqa: BLE001 - certifi is optional; system roots still apply
        pass
    return ctx


def _http_get(url: str, timeout: float) -> bytes:
    req = urllib.request.Request(
        url, headers={"User-Agent": f"ClearCash/{__version__}", "Accept": "application/vnd.github+json"}
    )
    with urllib.request.urlopen(req, timeout=timeout, context=ssl_context()) as resp:  # noqa: S310 - https only
        return resp.read()


def check_for_update(
    current: str = __version__,
    repo: str = GITHUB_REPO,
    timeout: float = 10.0,
    fetcher: Callable[[str, float], bytes] = _http_get,
) -> UpdateInfo:
    api = f"https://api.github.com/repos/{repo}/releases/latest"
    try:
        data = json.loads(fetcher(api, timeout))
    except Exception as exc:  # noqa: BLE001
        raise UpdateError(f"Could not reach GitHub: {exc}") from exc
    tag = str(data.get("tag_name") or "")
    parse_version(tag)  # validates
    release_url = str(data.get("html_url") or f"https://github.com/{repo}/releases")
    if not _is_github_url(release_url, ("github.com",)):
        release_url = f"https://github.com/{repo}/releases"
    exe_url = exe_name = sha_url = ""
    for asset in data.get("assets", []):
        name = str(asset.get("name") or "")
        url = str(asset.get("browser_download_url") or "")
        if not _is_github_url(url):
            continue
        if name.lower().endswith(".exe") and not exe_url:
            exe_url, exe_name = url, name
        elif name.lower().endswith(".exe.sha256"):
            sha_url = url
    return UpdateInfo(
        current=current,
        latest=tag.lstrip("v"),
        is_newer=is_newer(tag, current),
        release_url=release_url,
        download_url=exe_url or release_url,
        asset_name=exe_name,
        sha256_url=sha_url,
        notes=str(data.get("body") or ""),
    )


def download_asset(
    info: UpdateInfo,
    dest_dir: str,
    progress: Callable[[int], None] | None = None,
    fetcher: Callable[[str, float], bytes] = _http_get,
) -> str:
    """Download the release EXE into ``dest_dir`` and verify its SHA-256 when published."""
    import os

    if not info.asset_name or not _is_github_url(info.download_url):
        raise UpdateError("This release has no downloadable EXE.")
    safe_name = os.path.basename(info.asset_name)
    dest = os.path.join(dest_dir, safe_name)
    req = urllib.request.Request(info.download_url, headers={"User-Agent": f"ClearCash/{__version__}"})
    digest = hashlib.sha256()
    try:
        with urllib.request.urlopen(req, timeout=30, context=ssl_context()) as resp, open(dest, "wb") as out:  # noqa: S310
            total = int(resp.headers.get("Content-Length") or 0)
            done = 0
            while True:
                chunk = resp.read(1024 * 256)
                if not chunk:
                    break
                out.write(chunk)
                digest.update(chunk)
                done += len(chunk)
                if progress is not None and total:
                    progress(int(100 * done / total))
    except Exception as exc:  # noqa: BLE001
        raise UpdateError(f"Download failed: {exc}") from exc
    if info.sha256_url:
        expected = fetcher(info.sha256_url, 15.0).decode("utf-8", "replace").split()[0].lower()
        if expected != digest.hexdigest():
            os.remove(dest)
            raise UpdateError("Checksum mismatch - the downloaded file was deleted.")
    return dest
