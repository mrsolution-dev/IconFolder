"""Open any image, fit it into a square and write it as a multi-size ICO file."""
from __future__ import annotations

import ctypes
import io
import os
import re
import struct
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFile, ImageOps
from PySide6.QtCore import QByteArray, QRectF, QSize, Qt
from PySide6.QtGui import QImage, QImageReader, QPainter
from PySide6.QtSvg import QSvgRenderer

ICO_SIZES = (16, 20, 24, 32, 40, 48, 64, 96, 128, 256)
WORK_SIZE = 1024  # longest side we need: four times the largest icon size

ImageFile.LOAD_TRUNCATED_IMAGES = True
Image.MAX_IMAGE_PIXELS = 400_000_000


class UnreadableImage(Exception):
    pass


# ---------------------------------------------------------------- Qt <-> Pillow

def to_qimage(img: Image.Image) -> QImage:
    img = img.convert("RGBA")
    data = img.tobytes()
    return QImage(data, img.width, img.height, img.width * 4,
                  QImage.Format.Format_RGBA8888).copy()


def from_qimage(q: QImage) -> Image.Image:
    q = q.convertToFormat(QImage.Format.Format_RGBA8888)
    return Image.frombuffer("RGBA", (q.width(), q.height()), bytes(q.constBits()),
                            "raw", "RGBA", q.bytesPerLine(), 1).copy()


# ---------------------------------------------------------------- opening

def _open_svg(path: Path) -> Image.Image:
    data = path.read_bytes()
    if data[:2] == b"\x1f\x8b":  # svgz
        import gzip
        data = gzip.decompress(data)
    renderer = QSvgRenderer(QByteArray(data))
    if not renderer.isValid():
        raise UnreadableImage
    size = renderer.defaultSize()
    if size.isEmpty():
        size = QSize(WORK_SIZE, WORK_SIZE)
    size.scale(WORK_SIZE, WORK_SIZE, Qt.AspectRatioMode.KeepAspectRatio)
    q = QImage(size, QImage.Format.Format_ARGB32_Premultiplied)
    q.fill(Qt.GlobalColor.transparent)
    p = QPainter(q)
    renderer.render(p, QRectF(0, 0, size.width(), size.height()))
    p.end()
    return from_qimage(q)


def _open_pdf(path: Path) -> Image.Image:
    """PDF, and modern Illustrator files (.ai) that carry a PDF copy inside."""
    from PySide6.QtPdf import QPdfDocument
    doc = QPdfDocument()
    if doc.load(str(path)) != QPdfDocument.Error.None_ or doc.pageCount() < 1:
        raise UnreadableImage
    size = doc.pagePointSize(0).toSize()
    size.scale(WORK_SIZE, WORK_SIZE, Qt.AspectRatioMode.KeepAspectRatio)
    return from_qimage(doc.render(0, size))


def _open_pillow(path: Path) -> Image.Image:
    img = Image.open(path)
    if img.format == "ICO":
        img.size = max(img.info.get("sizes", {img.size}))
    # Reads large camera images faster without a visible loss
    img.draft("RGB", (WORK_SIZE, WORK_SIZE))
    img.load()
    img = ImageOps.exif_transpose(img)
    if img.mode in ("I", "F") or img.mode.startswith("I;16"):
        img = _to_8bit(img)
    return img.convert("RGBA")


def _to_8bit(img: Image.Image) -> Image.Image:
    img = img.convert("F")
    lo, hi = img.getextrema()
    scale = 255.0 / (hi - lo) if hi > lo else 1.0
    return img.point(lambda v: v * scale - lo * scale).convert("L")


def _open_qt(path: Path) -> Image.Image:
    reader = QImageReader(str(path))
    reader.setDecideFormatFromContent(True)
    reader.setAutoTransform(True)
    q = reader.read()
    if q.isNull():
        raise UnreadableImage
    return from_qimage(q)


class _GUID(ctypes.Structure):
    _fields_ = [("a", ctypes.c_uint32), ("b", ctypes.c_uint16),
                ("c", ctypes.c_uint16), ("d", ctypes.c_ubyte * 8)]


class _SIZE(ctypes.Structure):
    _fields_ = [("cx", ctypes.c_long), ("cy", ctypes.c_long)]


def _open_shell(path: Path) -> Image.Image:
    """Last resort: the preview Windows Explorer itself shows (HEIC, RAW, ...)."""
    if os.name != "nt":
        raise UnreadableImage
    # IShellItemImageFactory
    iid = _GUID(0xBCC18B79, 0xBA16, 0x442F,
                (ctypes.c_ubyte * 8)(0x80, 0xC4, 0x8A, 0x59, 0xC3, 0x0C, 0x46, 0x3B))
    shell32, ole32, gdi32 = (ctypes.WinDLL("shell32"), ctypes.WinDLL("ole32"),
                             ctypes.WinDLL("gdi32"))
    create = shell32.SHCreateItemFromParsingName
    create.argtypes = [ctypes.c_wchar_p, ctypes.c_void_p, ctypes.POINTER(_GUID),
                       ctypes.POINTER(ctypes.c_void_p)]
    create.restype = ctypes.c_long
    gdi32.DeleteObject.argtypes = [ctypes.c_void_p]
    ole32.CoInitialize(None)
    item = ctypes.c_void_p()
    if create(str(path), None, ctypes.byref(iid), ctypes.byref(item)) != 0 or not item:
        raise UnreadableImage
    vtbl = ctypes.cast(item, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    get_image = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, _SIZE, ctypes.c_int,
                                   ctypes.POINTER(ctypes.c_void_p))(vtbl[3])
    release = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtbl[2])
    try:
        bitmap = ctypes.c_void_p()
        thumbnail_only = 0x8  # never accept the generic program icon instead of the picture
        if get_image(item, _SIZE(512, 512), thumbnail_only, ctypes.byref(bitmap)) != 0:
            raise UnreadableImage
        try:
            q = QImage.fromHBITMAP(bitmap.value)
        finally:
            gdi32.DeleteObject(bitmap)
    finally:
        release(item)
    if q.isNull():
        raise UnreadableImage
    return from_qimage(q)


def open_image(path: str | os.PathLike) -> Image.Image:
    """Open any image as RGBA, no side longer than WORK_SIZE. Raises UnreadableImage."""
    path = Path(path)
    if not path.is_file():
        raise UnreadableImage
    ext = path.suffix.lower()
    openers = [_open_pillow, _open_qt, _open_shell]
    if ext in (".svg", ".svgz"):
        openers = [_open_svg]
    elif ext in (".pdf", ".ai"):
        openers = [_open_pdf, _open_shell]
    for opener in openers:
        try:
            img = opener(path)
        except Exception:  # each library raises its own types; try the next one
            continue
        if img.width and img.height:
            img.info["original_size"] = _original_size(path, img)
            info = img.info
            if max(img.size) > WORK_SIZE:
                img.thumbnail((WORK_SIZE, WORK_SIZE), Image.Resampling.LANCZOS)
            img.info = info
            return img
    raise UnreadableImage


def _original_size(path: Path, img: Image.Image) -> tuple[int, int]:
    try:
        with Image.open(path) as probe:
            w, h = probe.size
            return (h, w) if (w > h) != (img.width > img.height) else (w, h)
    except Exception:
        return img.size


# ---------------------------------------------------------------- fitting into a square

def trim_transparent(img: Image.Image) -> Image.Image:
    box = img.getchannel("A").point(lambda a: 255 if a > 8 else 0).getbbox()
    return img.crop(box) if box else img


def make_square(img: Image.Image, fit: str = "contain", shape: str = "square") -> Image.Image:
    """fit: contain | crop   shape: square | rounded | circle"""
    img = trim_transparent(img.convert("RGBA"))
    if fit == "crop":
        side = min(img.size)
        left, top = (img.width - side) // 2, (img.height - side) // 2
        sq = img.crop((left, top, left + side, top + side))
    else:
        side = max(img.size)
        sq = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        sq.paste(img, ((side - img.width) // 2, (side - img.height) // 2))
    if side < 256:
        sq = sq.resize((256, 256), Image.Resampling.LANCZOS)
    if shape != "square":
        n = sq.width
        big = Image.new("L", (n * 2, n * 2), 0)
        d = ImageDraw.Draw(big)
        box = (0, 0, n * 2 - 1, n * 2 - 1)
        if shape == "circle":
            d.ellipse(box, fill=255)
        else:
            d.rounded_rectangle(box, radius=int(n * 2 * 0.22), fill=255)
        mask = big.resize((n, n), Image.Resampling.LANCZOS)
        sq.putalpha(ImageChops.multiply(sq.getchannel("A"), mask))
    return sq


def frames_from_square(sq: Image.Image) -> list[Image.Image]:
    return [sq.resize((s, s), Image.Resampling.LANCZOS) for s in ICO_SIZES]


# ---------------------------------------------------------------- writing ICO

def _bmp_entry(img: Image.Image) -> bytes:
    w, h = img.size
    header = struct.pack("<IiiHHIIiiII", 40, w, h * 2, 1, 32, 0, 0, 0, 0, 0, 0)
    flipped = img.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    pixels = flipped.tobytes("raw", "BGRA")
    # 1-bit mask for old programs: 1 = transparent, rows aligned to 4 bytes
    mask = flipped.getchannel("A").point(lambda a: 255 if a < 128 else 0).convert("1")
    row, stride = (w + 7) // 8, ((w + 31) // 32) * 4
    raw = mask.tobytes()
    padded = b"".join(raw[y * row:(y + 1) * row].ljust(stride, b"\0") for y in range(h))
    return header + pixels + padded


def _png_entry(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    return buf.getvalue()


def write_ico(frames: list[Image.Image], path: Path) -> None:
    blobs = [_png_entry(f) if f.width >= 256 else _bmp_entry(f) for f in frames]
    out = struct.pack("<HHH", 0, 1, len(frames))
    offset = 6 + 16 * len(frames)
    for f, blob in zip(frames, blobs):
        out += struct.pack("<BBBBHHII", f.width % 256, f.height % 256, 0, 0, 1, 32,
                           len(blob), offset)
        offset += len(blob)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    try:
        tmp.write_bytes(out + b"".join(blobs))
        os.replace(tmp, path)  # an interrupted save never leaves a partial file
    finally:
        tmp.unlink(missing_ok=True)


# ---------------------------------------------------------------- names

_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)),
             *(f"LPT{i}" for i in range(1, 10))}


def safe_name(name: str) -> str:
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f\u200e\u200f\u202a-\u202e\u2066-\u2069]', "", name)
    name = name.strip().rstrip(". ")[:120]
    return f"{name}_" if name.split(".")[0].upper() in _RESERVED else name


def free_path(folder: Path, name: str) -> Path:
    """First unused path: name.ico, then name (2).ico ..."""
    path, n = folder / f"{name}.ico", 2
    while path.exists():
        path, n = folder / f"{name} ({n}).ico", n + 1
    return path


def refresh_explorer() -> None:
    if os.name == "nt":  # SHCNE_ASSOCCHANGED: refreshes cached icons
        ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)
