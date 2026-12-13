"""Plain data classes shared by the scanner, cleaner, history and UI layers."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class InstalledApp:
    name: str
    version: str = ""
    publisher: str = ""
    install_location: str = ""
    source: str = ""


@dataclass(frozen=True, slots=True)
class FileEntry:
    path: str
    size: int


@dataclass
class ScanTarget:
    """One folder that may be cleaned (a cache / temp directory of one application)."""

    target_id: str
    rule_id: str
    app_name: str
    label: str
    path: str
    category: str = "cache"
    custom: bool = False
    requires_admin: bool = False
    min_age_minutes: int = 0
    files: list[FileEntry] = field(default_factory=list)
    file_count: int = 0
    size_bytes: int = 0
    skipped_protected: int = 0
    skipped_links: int = 0
    skipped_recent: int = 0
    selected: bool = True
    note: str = ""


@dataclass
class ScanResult:
    started_at: float
    finished_at: float
    apps: list[InstalledApp] = field(default_factory=list)
    targets: list[ScanTarget] = field(default_factory=list)
    cancelled: bool = False

    @property
    def total_size(self) -> int:
        return sum(t.size_bytes for t in self.targets)

    @property
    def total_files(self) -> int:
        return sum(t.file_count for t in self.targets)


@dataclass
class CleanResult:
    freed_bytes: int = 0
    deleted_files: int = 0
    skipped_in_use: int = 0
    skipped_invalid: int = 0
    errors: list[str] = field(default_factory=list)
    per_target: list[dict] = field(default_factory=list)
    cancelled: bool = False
