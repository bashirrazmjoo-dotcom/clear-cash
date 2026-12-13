"""Cleaning engine. Files are moved to the Recycle Bin, never deleted permanently.

Nothing happens unless the caller passes ``confirmed=True`` - the UI only does
that after the user accepts the full report in the confirmation dialog.
"""

from __future__ import annotations

import os
import threading
import time
from typing import Callable

from send2trash import send2trash

from . import security
from ..i18n import t
from .models import CleanResult, ScanTarget
from .rules import approved_roots

ProgressCb = Callable[[int, str], None]
MAX_ERRORS = 200


class ConfirmationRequired(RuntimeError):
    """Raised when cleaning is attempted without explicit user confirmation."""


def fmt_size(num: float) -> str:
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(num) < 1024 or unit == "TB":
            return f"{num:.0f} {t(unit)}" if unit == "B" else f"{num:.2f} {t(unit)}"
        num /= 1024
    return f"{num:.2f} {t('TB')}"


def build_report(targets: list[ScanTarget]) -> str:
    """Plain-text report shown to the user before anything is cleaned."""
    lines = [t("CLEAR CASH - cleaning report"), "=" * 60, ""]
    total_files = total_size = 0
    by_app: dict[str, list[ScanTarget]] = {}
    for tg in targets:
        by_app.setdefault(tg.app_name, []).append(tg)
    for app, items in by_app.items():
        app_size = sum(x.size_bytes for x in items)
        app_files = sum(x.file_count for x in items)
        lines.append(t("{app}  -  {files} files, {size}", app=t(app), files=app_files, size=fmt_size(app_size)))
        for tg in items:
            lines.append(t("    [{label}]  {files} files, {size}", label=t(tg.label), files=tg.file_count,
                           size=fmt_size(tg.size_bytes)))
            lines.append(f"      {tg.path}")
            if tg.custom:
                lines.append(t("      WARNING: user-defined folder, not a verified cache"))
            if tg.skipped_protected or tg.skipped_links or tg.skipped_recent:
                lines.append(t(
                    "      kept untouched: {p} protected, {l} links, {r} recent",
                    p=tg.skipped_protected, l=tg.skipped_links, r=tg.skipped_recent,
                ))
        lines.append("")
        total_files += app_files
        total_size += app_size
    lines += [
        "-" * 60,
        t("TOTAL: {files} files, {size}", files=total_files, size=fmt_size(total_size)),
        t("Files are moved to the Recycle Bin (not deleted permanently)."),
        t("Files that are in use or fail safety checks are skipped."),
    ]
    return "\n".join(lines)


def clean(
    targets: list[ScanTarget],
    *,
    confirmed: bool,
    progress: ProgressCb | None = None,
    cancel: threading.Event | None = None,
    trasher: Callable[[str], None] | None = None,
    rule_roots_provider: Callable[[], set[str]] = approved_roots,
) -> CleanResult:
    if confirmed is not True:
        raise ConfirmationRequired("Cleaning requires explicit user confirmation.")

    trash = trasher or send2trash
    result = CleanResult()
    allowed = rule_roots_provider()
    total_files = max(sum(t.file_count for t in targets), 1)
    processed = 0

    def emit(msg: str) -> None:
        if progress is not None:
            progress(int(100 * processed / total_files), msg)

    for target in targets:
        stats = {
            "app": target.app_name, "label": target.label, "path": target.path,
            "deleted": 0, "freed": 0, "in_use": 0, "invalid": 0,
        }
        # Re-validate the root right before touching it.
        reason = (
            security.validate_custom_root(target.path)
            if target.custom
            else security.validate_rule_root(target.path, allowed)
        )
        if reason is not None:
            stats["invalid"] = target.file_count
            result.skipped_invalid += target.file_count
            processed += target.file_count
            _err(result, f"{target.path}: skipped ({reason})")
            result.per_target.append(stats)
            continue

        cutoff = time.time() - target.min_age_minutes * 60 if target.min_age_minutes > 0 else None
        for entry in target.files:
            if cancel is not None and cancel.is_set():
                result.cancelled = True
                break
            processed += 1
            if processed % 25 == 0:
                emit(f"Cleaning {target.app_name} - {target.label}")
            problem = security.validate_file(target.path, entry.path)
            if problem is not None:
                stats["invalid"] += 1
                result.skipped_invalid += 1
                continue
            try:
                st = os.lstat(entry.path)
            except OSError:
                stats["invalid"] += 1
                result.skipped_invalid += 1
                continue
            if cutoff is not None and st.st_mtime > cutoff:
                stats["invalid"] += 1
                result.skipped_invalid += 1
                continue
            if security.is_in_use(entry.path):
                stats["in_use"] += 1
                result.skipped_in_use += 1
                continue
            try:
                trash(entry.path)
            except Exception as exc:  # noqa: BLE001 - one failing file must not stop the run
                stats["invalid"] += 1
                result.skipped_invalid += 1
                _err(result, f"{entry.path}: {exc}")
                continue
            stats["deleted"] += 1
            stats["freed"] += st.st_size
            result.deleted_files += 1
            result.freed_bytes += st.st_size
        result.per_target.append(stats)
        if result.cancelled:
            break

    if progress is not None:
        progress(100, "Cleaning finished")
    return result


def _err(result: CleanResult, message: str) -> None:
    if len(result.errors) < MAX_ERRORS:
        result.errors.append(message)
