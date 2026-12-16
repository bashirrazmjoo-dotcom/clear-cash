# PyInstaller build: pyinstaller clear-cash.spec --noconfirm
# Produces dist/ClearCash.exe (single file, windowed, no admin rights required).

a = Analysis(
    ["run.py"],
    pathex=["."],
    binaries=[],
    datas=[],
    hiddenimports=["win32timezone", "certifi"],
    excludes=["tkinter", "PySide6.QtWebEngineCore", "PySide6.QtQuick", "PySide6.Qt3DCore", "PySide6.QtQml"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="ClearCash",
    debug=False,
    strip=False,
    upx=False,
    console=False,
    uac_admin=False,
)
