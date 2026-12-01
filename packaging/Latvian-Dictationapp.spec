# PyInstaller spec (one-folder build). Run via packaging/build_windows.ps1.
# Output: dist/Latvian-Dictationapp/ with Latvian-Dictationapp.exe.
# data/, whisper/ and models/ are placed next to the exe by the installer, not bundled here.
import sys
from pathlib import Path

root = Path(SPECPATH).parent
hidden = ["pynput.keyboard._win32", "pynput.mouse._win32"] if sys.platform == "win32" else \
    ["pynput.keyboard._xorg", "pynput.mouse._xorg"]

a = Analysis(
    [str(root / "packaging" / "launcher.py")],
    pathex=[str(root)],
    hiddenimports=hidden,
    excludes=["tkinter", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtPdf", "PySide6.QtSql",
              "PySide6.QtTest", "PySide6.QtDBus", "PySide6.QtOpenGL"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="Latvian-Dictationapp",
          console=False, icon=str(root / "build" / "icons" / "app.ico") if (root / "build" / "icons" / "app.ico").exists() else None,
          version=None)
coll = COLLECT(exe, a.binaries, a.datas, name="Latvian-Dictationapp")
