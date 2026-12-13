"""Cache scan engine. Never modifies anything - it only measures."""

from __future__ import annotations

import os
import stat as _stat
import threading
import time
from typing import Callable

from . import security
from ..i18n import t
from .installed_apps import list_installed_apps
from .models import FileEntry, InstalledApp, ScanResult, ScanTarget
from .rules import RULES, CacheRule, RuleHit, resolve_hits

ProgressCb = Callable[[int, str], None]


def walk_target(
    root: str,
    *,
    min_age_minutes: int = 0,
    cancel: threading.Event | None = None,
    tick: Callable[[str, int], None] | None = None,
) -> dict:
    """Collect every deletable-looking file below ``root``.

    Links / junctions are not followed (and not counted), protected files and
    folders are skipped, and recently modified files are left out.
    """
    files: list[FileEntry] = []
    skipped_protected = skipped_links = skipped_recent = 0
    cutoff = time.time() - min_age_minutes * 60 if min_age_minutes > 0 else None
    stack = [root]
    while stack:
        if cancel is not None and cancel.is_set():
            break
        current = stack.pop()
        try:
            it = os.scandir(current)
        except OSError:
            continue
        with it:
            for entry in it:
                try:
                    st = entry.stat(follow_symlinks=False)
                except OSError:
                    continue
                if _stat.S_ISLNK(st.st_mode) or (
                    getattr(st, "st_file_attributes", 0) & security.FILE_ATTRIBUTE_REPARSE_POINT
                ):
                    skipped_links += 1
                    continue
                if _stat.S_ISDIR(st.st_mode):
                    if security.is_protected_dir(entry.name):
                        skipped_protected += 1
                    else:
                        stack.append(entry.path)
                elif _stat.S_ISREG(st.st_mode):
                    if security.is_protected_name(entry.name):
                        skipped_protected += 1
                    elif cutoff is not None and st.st_mtime > cutoff:
                        skipped_recent += 1
                    else:
                        files.append(FileEntry(entry.path, st.st_size))
                        if tick is not None and len(files) % 500 == 0:
                            tick(entry.path, len(files))
    return {
        "files": files,
        "skipped_protected": skipped_protected,
        "skipped_links": skipped_links,
        "skipped_recent": skipped_recent,
    }


def _fill_target(target: ScanTarget, data: dict) -> ScanTarget:
    target.files = data["files"]
    target.file_count = len(target.files)
    target.size_bytes = sum(f.size for f in target.files)
    target.skipped_protected = data["skipped_protected"]
    target.skipped_links = data["skipped_links"]
    target.skipped_recent = data["skipped_recent"]
    return target


class Scanner:
    def __init__(
        self,
        apps_provider: Callable[[], list[InstalledApp]] = list_installed_apps,
        hits_provider: Callable[[], list[RuleHit]] | None = None,
        rules: tuple[CacheRule, ...] = RULES,
    ) -> None:
        self._apps_provider = apps_provider
        self._rules = rules
        self._hits_provider = hits_provider or (lambda: list(resolve_hits(rules)))

    def scan(
        self,
        progress: ProgressCb | None = None,
        cancel: threading.Event | None = None,
        extra_min_age_minutes: int = 0,
    ) -> ScanResult:
        def emit(pct: int, msg: str) -> None:
            if progress is not None:
                progress(max(0, min(100, pct)), msg)

        started = time.time()
        emit(0, t("Detecting installed applications..."))
        apps = self._apps_provider()
        emit(5, t("{n} applications detected. Looking for cache folders...", n=len(apps)))
        hits = self._hits_provider()
        total = max(len(hits), 1)
        targets: list[ScanTarget] = []
        cancelled = False

        for i, hit in enumerate(hits):
            if cancel is not None and cancel.is_set():
                cancelled = True
                break
            base = 10 + int(90 * i / total)
            emit(base, t("Scanning {app} - {label}", app=t(hit.rule.app_name), label=t(hit.location.label)))
            min_age = max(hit.rule.min_age_minutes, extra_min_age_minutes)
            target = ScanTarget(
                target_id=f"{hit.rule.rule_id}:{i}",
                rule_id=hit.rule.rule_id,
                app_name=hit.rule.app_name,
                label=hit.location.label,
                path=hit.path,
                category=hit.rule.category,
                requires_admin=hit.location.requires_admin,
                min_age_minutes=min_age,
                selected=hit.location.default_selected,
            )
            data = walk_target(
                hit.path,
                min_age_minutes=min_age,
                cancel=cancel,
                tick=lambda p, n, b=base, h=hit: emit(b, t("Scanning {app} - {n} files found", app=t(h.rule.app_name), n=n)),
            )
            _fill_target(target, data)
            if cancel is not None and cancel.is_set():
                cancelled = True
                break
            if target.file_count:
                targets.append(target)

        if not cancelled:
            emit(100, t("Scan complete"))
        return ScanResult(started, time.time(), apps, targets, cancelled)

    def scan_custom(self, path: str, cancel: threading.Event | None = None,
                    progress: ProgressCb | None = None) -> ScanTarget:
        """Scan a user-selected folder. Result is never selected by default."""
        reason = security.validate_custom_root(path)
        if reason is not None:
            raise ValueError(reason)
        abs_path = os.path.abspath(path)
        target = ScanTarget(
            target_id=f"custom:{security.norm(abs_path)}",
            rule_id="custom",
            app_name="Custom folder",
            label=os.path.basename(abs_path) or abs_path,
            path=abs_path,
            category="custom",
            custom=True,
            selected=False,
            note="User-defined folder - not a verified cache",
        )
        data = walk_target(
            abs_path,
            cancel=cancel,
            tick=(lambda p, n: progress(0, t("{n} files found...", n=n))) if progress else None,
        )
        return _fill_target(target, data)
