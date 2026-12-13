# CLEAR CASH - Smart Cache Cleaner

A modern, open-source cache cleaner for **Windows 10 and 11**. Clear Cash detects the programs installed on your
PC, finds their cache and temporary folders, shows exactly how much space can be reclaimed, and - only after
your explicit confirmation - moves the selected files to the **Recycle Bin**.

> Safety first: nothing is deleted without your approval, nothing is deleted permanently, and unknown folders
> are never guessed to be a cache.

## Download

| Method | How |
| --- | --- |
| **Windows EXE** | Download `ClearCash-vX.Y.Z.exe` from [Releases](https://github.com/bashirrazmjoo-dotcom/clear-cash/releases/latest). Verify it with the `.sha256` file next to it. |
| **Source code** | `git clone https://github.com/bashirrazmjoo-dotcom/clear-cash.git` or "Source code (zip)" on the release page. |
| **In-app update** | *Settings > Check for updates*. Clear Cash compares its version with the latest GitHub Release, tells you when a new one exists and can download the verified EXE. |

## Features

- Detects installed programs from the Windows Uninstall registry keys.
- Verified cache rules for **Chrome, Edge, Firefox, Telegram, Discord, Spotify, Adobe (media cache)** and **Windows Temp**.
- Shows application, exact path, file count and reclaimable size per folder.
- Tick or untick any application or folder.
- Full report and a final confirmation before every cleaning.
- Files go to the **Recycle Bin**, never deleted permanently.
- Scanning runs in a background thread with a progress bar and a cancel button; the UI never freezes.
- Scan and cleaning history (SQLite) and total freed space.
- Custom Scan for your own folders (never pre-selected, extra confirmation, dangerous locations blocked).
- **English and Persian (فارسی)** interface with full right-to-left layout; switch any time in *Settings > Language* (the system language is used on first start).
- Dark UI, no administrator rights required by default.

## Safety model

| Rule | How it is enforced |
| --- | --- |
| No deletion without consent | `clean()` raises unless the UI passes `confirmed=True` after the report dialog is accepted. |
| Only verified locations | Cache folders come from `clearcash/core/rules.py`. Programs without a rule are only *identified*. |
| Paths re-validated | Right before cleaning, rule folders are re-resolved and every file is re-checked against its root. |
| No links or junctions | Symlinks and every Windows reparse point are skipped and never followed. |
| Sensitive data protected | Cookies, Login Data, Local State, Preferences, key stores, `logins.json`, sessions, Local/Session Storage, IndexedDB, extensions, `.kdbx`, `.pem`, ... are never listed or removed. |
| Files in use | Locked files are skipped. |
| Recent files | Windows temp files modified in the last 60 minutes are skipped (configurable, can only be raised). |
| Reversible | Everything goes to the Recycle Bin. |
| Custom folders | Never selected by default, require an extra acknowledgement; system folders, your profile and Documents/Desktop/Pictures/Videos/Music/Downloads are blocked. |

## Run from source

Requires Python 3.12.

```bash
git clone https://github.com/bashirrazmjoo-dotcom/clear-cash.git
cd clear-cash
python -m venv .venv && .venv\Scripts\activate
pip install -r requirements.txt
python -m clearcash
```

## Run the tests

```bash
pip install -r requirements-dev.txt
python -m pytest -q          # set QT_QPA_PLATFORM=offscreen on headless machines
```

## Build the EXE

```bash
pip install -r requirements-dev.txt
pyinstaller clear-cash.spec --noconfirm
# -> dist/ClearCash.exe
```

## Project layout

```
clearcash/
  core/          installed_apps, rules, scanner, security, cleaner, history, updater (no Qt)
  i18n.py, translations_fa.py   translation layer + Persian strings
  ui/            theme, widgets, clean_flow, main_window, pages/
  app.py         bootstrap
tests/           unit tests and offscreen UI tests
.github/workflows/  tests.yml, release.yml
```

## Releasing a new version

1. Update `__version__` in `clearcash/__init__.py` and add the entry to `CHANGELOG.md`.
2. Commit, then tag using Semantic Versioning and push:
   ```bash
   git tag v1.0.1
   git push origin main --tags
   ```
3. GitHub Actions runs the tests, builds `ClearCash-v1.0.1.exe`, writes its SHA-256 and publishes the Release
   (the source archives are attached automatically). Installed copies will notify their users.

## Translations

English text is the key; Persian lives in `clearcash/translations_fa.py`. A test fails if any UI string, cache label or
rule description has no Persian translation or if a `{placeholder}` differs. To add a language, add a dictionary like
`FA`, register it in `clearcash/i18n.py` and (for right-to-left languages) add it to `RTL_LANGUAGES`.

## Adding support for another program

Add a `CacheRule` to `clearcash/core/rules.py` with the real cache folders (and nothing else), plus a test.
Rules must point only at folders that the program recreates by itself.

## License

[MIT](LICENSE)
