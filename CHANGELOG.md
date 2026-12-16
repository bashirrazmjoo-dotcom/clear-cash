# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [1.0.2] - 2026-12-16

### Fixed
- The program closed itself when a scan finished on large caches (more than 2 GB selected): the selection size was
  passed through a 32-bit integer signal and overflowed (found through `crash.log`).
- Update check failed with `CERTIFICATE_VERIFY_FAILED` on some Windows PCs: the certifi root certificates are now
  used in addition to the system store (verification stays on).

## [1.0.1] - 2026-12-16

### Added
- `crash.log` in `%APPDATA%\ClearCash` records unhandled errors, native crashes (with Python stack) and scan progress markers, to diagnose the program closing by itself after a scan.

## [1.0.0] - 2026-12-12

### Added
- Dark-mode PySide6 interface with Dashboard, Applications, Scan Results, Custom Scan, Cleaning History and Settings.
- Detection of installed Windows programs from the Uninstall registry keys.
- Verified cache rules for Chrome, Edge, Firefox, Telegram, Discord, Spotify, Adobe and Windows Temp.
- Background scanning with progress and cancel; per-application and per-folder selection.
- Full report and explicit confirmation before any cleaning; files go to the Recycle Bin.
- Safety layer: protected files (cookies, passwords, settings), no symlink/junction following,
  path re-validation right before cleaning, in-use files skipped.
- SQLite history of scans and cleanings, plus total freed space.
- Update check through the GitHub Releases API with in-app notification, version display and verified download.
- GitHub Actions for tests and for building/publishing the Windows EXE on tagged releases.
- Persian (فارسی) translation with right-to-left layout and a language switch in Settings; automatic choice from the system language on first start.
