# Third-party notices

IconFolder's own code is under the [MIT License](LICENSE). The Windows executable also contains the
components below, each under its own license. The full texts are in [`licenses/`](licenses/).

| Component | License | Source code |
|---|---|---|
| Qt 6.12.1 and Qt for Python (PySide6, Shiboken6) 6.12.1 | LGPL-3.0 | [Qt](https://download.qt.io/official_releases/qt/6.12/6.12.1/), [Qt for Python](https://download.qt.io/official_releases/QtForPython/pyside6/) |
| Qt PDF 6.12.1, which includes PDFium | LGPL-3.0; PDFium: BSD-3-Clause and Apache-2.0 | [Qt](https://download.qt.io/official_releases/qt/6.12/6.12.1/), [PDFium](https://pdfium.googlesource.com/pdfium/) |
| Pillow 13.0.0 and the image libraries it includes | MIT-CMU and others, see `licenses/Pillow.txt` | [Pillow](https://github.com/python-pillow/Pillow) |
| Python 3.12 | PSF-2.0 | [CPython](https://github.com/python/cpython) |
| PyInstaller 6.22.3 bootloader | GPL-2.0-or-later with an exception that allows any license for the packed program | [PyInstaller](https://github.com/pyinstaller/pyinstaller) |

Qt also contains third-party code, listed at <https://doc.qt.io/qt-6/licenses-used-in-qt.html>.

**Using your own version of Qt.** Qt is not modified. To run IconFolder with another build of Qt or
PySide6, install that build in your Python environment and follow "Build from source" in the
[README](README.md#build-from-source). All files needed for that are in this repository.

**Trademarks.** Adobe, Premiere Pro, After Effects, Photoshop, Illustrator and Audition are trademarks
of Adobe Inc. DaVinci Resolve is a trademark of Blackmagic Design Pty Ltd. Windows is a trademark of
Microsoft. The program folder templates use these names only to say which program a folder is for.
IconFolder is not affiliated with or endorsed by these companies.
