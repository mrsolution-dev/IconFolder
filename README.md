# IconFolder

Turn any image into a Windows icon, or build a full set of folder icons in the colours of your logo.
Everything runs on your computer: IconFolder has no account, no telemetry and never uploads your images.

![IconFolder showing folder icons coloured from a sample logo](docs/brand-icons.png)

> The interface is in Arabic (right to left).

## What it does

- **Image to ICO.** Drop images, paste one, or pick files. Each ICO holds ten sizes from 16 to 256 pixels.
  Reads PNG, JPG, WEBP, AVIF, GIF, BMP, TIFF, SVG, PSD, PDF and more. HEIC and camera RAW files work when
  Windows Explorer can show a thumbnail for them.
- **Brand icons.** Drop your logo. IconFolder takes its main colours and draws 36 icons for video, sound,
  design and project folders, in five shapes: folder, tile, light, dark and circle.
- **Your own text.** Type `S01, S02, EP5` to get one icon for each.

## Install

You need Windows 10 or 11, 64-bit.

1. Download `IconFolder-<version>-windows-x64.zip` from the [latest release](https://github.com/mrsolution-dev/IconFolder/releases/latest).
2. Extract it anywhere and run `IconFolder.exe`. There is no installer.

The program is not code-signed, so Windows SmartScreen may warn you on the first run. To check that your
download is the published file, compare this value with `SHA256SUMS` in the same release:

```powershell
Get-FileHash .\IconFolder-*-windows-x64.zip -Algorithm SHA256
```

With the [GitHub CLI](https://cli.github.com/) you can also check that GitHub built it from this repository:

```powershell
gh attestation verify (Get-Item .\IconFolder-*-windows-x64.zip) --repo mrsolution-dev/IconFolder
```

## Use

| Tab | Steps |
|---|---|
| **تحويل صورة إلى ICO** (Image to ICO) | Add images, choose fit and corner shape, then press **تحويل وحفظ** (Convert and save) |
| **أيقونات الهوية** (Brand icons) | Add your logo, adjust the colours and shape, select icons or none for all, then press the save button |

Icons are saved in `C:\ICONS`. To use another folder, set the `ICONFOLDER_OUT` environment variable
before you start the program.

To put an icon on a folder in Windows: right-click the folder, then **Properties → Customize → Change
Icon → Browse**.

IconFolder remembers your last logo path, colours and folder in the registry, under
`HKEY_CURRENT_USER\Software\IconFolder`.

![The convert page with one image](docs/convert.png)

## Build from source

You need Windows x64, [Git](https://git-scm.com/) and [Python 3.12](https://www.python.org/downloads/).

```powershell
git clone https://github.com/mrsolution-dev/IconFolder.git
cd IconFolder
py -3.12 -m venv .venv
Set-ExecutionPolicy -Scope Process Bypass
.\.venv\Scripts\Activate.ps1
python -m pip install --require-hashes --only-binary=:all: -r requirements.txt -r requirements-build.txt
```

| Command | Result |
|---|---|
| `python main.py` | Runs the program |
| `python -m unittest discover tests` | Runs the tests |
| `.\build.ps1` | Creates `dist\IconFolder.exe` |
| `python make_app_icon.py` | Redraws `assets\app.ico` |

## License

[MIT](LICENSE) © 2026 Mr Solution. The executable includes Qt, Pillow and Python under their own
licenses: see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Product names in the templates belong to
their owners, who are not affiliated with this project.

Found a security problem? See [SECURITY.md](SECURITY.md).
