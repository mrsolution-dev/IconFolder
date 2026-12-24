# PyInstaller: one executable, no installation needed
import sys

from PyInstaller.utils.win32.versioninfo import (FixedFileInfo, StringFileInfo, StringStruct,
                                                 StringTable, VarFileInfo, VarStruct, VSVersionInfo)

sys.path.insert(0, SPECPATH)
from iconfolder import __version__

# "virtualkeyboard" must stay here: that Qt plugin is GPL-only, unlike the LGPL parts in use.
DROP = ("opengl32sw", "qt6qml", "qt6quick", "virtualkeyboard", "qt6opengl",
        "libcrypto", "libssl", "_imagingtk")

numbers = tuple(int(n) for n in __version__.split(".")) + (0,)
version = VSVersionInfo(
    ffi=FixedFileInfo(filevers=numbers, prodvers=numbers),
    kids=[StringFileInfo([StringTable("040904B0", [
        StringStruct("CompanyName", "Mr Solution"),
        StringStruct("FileDescription", "IconFolder"),
        StringStruct("FileVersion", __version__),
        StringStruct("LegalCopyright", "Copyright (c) 2026 Mr Solution. MIT License."),
        StringStruct("OriginalFilename", "IconFolder.exe"),
        StringStruct("ProductName", "IconFolder"),
        StringStruct("ProductVersion", __version__)])]),
        VarFileInfo([VarStruct("Translation", [1033, 1200])])])

a = Analysis(
    ["main.py"],
    datas=[("assets/app.ico", "assets")],
    hiddenimports=["PySide6.QtPdf", "PySide6.QtSvg"],
    excludes=["tkinter", "numpy", "PySide6.QtQml", "PySide6.QtQuick",
              "PySide6.QtOpenGL", "unittest", "pydoc", "sqlite3", "PIL.ImageTk"],
)
a.binaries = [b for b in a.binaries if not any(d in b[0].lower() for d in DROP)]
a.datas = [d for d in a.datas if "translations" not in d[0] or d[0].endswith("qtbase_ar.qm")]
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, name="IconFolder", icon="assets/app.ico",
          console=False, upx=False, version=version)
