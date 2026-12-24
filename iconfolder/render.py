"""Compose an icon: template shape + glyph + brand colours, redrawn for every size."""
from __future__ import annotations

from dataclasses import dataclass, field

from PIL import Image
from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

from . import palette as pal
from .glyphs import GROUPS
from .imaging import ICO_SIZES, from_qimage, to_qimage

STYLES = [("folder", "مجلد"), ("tile", "مربع"), ("light", "فاتح"),
          ("dark", "داكن"), ("circle", "دائرة")]


@dataclass
class Look:
    """Everything that defines the look of a set."""
    roles: pal.Roles
    style: str = "folder"
    by_group: bool = False
    extra: list[str] = field(default_factory=list)  # the other logo colours


@dataclass
class Inks:
    surface: str
    back: str
    sheet: str
    fg: str
    accent: str


def _base_for(look: Look, group: str) -> str:
    r = look.roles
    if not look.by_group:
        return r.primary
    pool: list[str] = []
    for h in (r.primary, r.secondary, r.accent, *look.extra):
        L = pal.lab(h)[0]
        if 0.2 < L < 0.93 and all(pal.dist(pal.lab(h), pal.lab(p)) > 0.1 for p in pool):
            pool.append(h)
    pool = pool or [r.primary]
    return pool[GROUPS.index(group) % len(pool)]


def _pick_accent(look: Look, surface: str, fg: str, min_contrast: float) -> str:
    r = look.roles
    for h in (r.accent, r.secondary, r.primary, *look.extra):
        if (pal.contrast(h, surface) >= min_contrast
                and pal.dist(pal.lab(h), pal.lab(surface)) > 0.2
                and pal.dist(pal.lab(h), pal.lab(fg)) > 0.12):
            return h
    # No brand colour is readable on this surface: use a tone between glyph and surface
    return pal.mix(fg, surface, 0.42)


def inks_for(look: Look, group: str) -> Inks:
    base = _base_for(look, group)
    L, a, b = pal.lab(base)
    tint = lambda light, c: pal.lab_to_hex(  # noqa: E731
        (light, a * min(1, c / max(pal.chroma((L, a, b)), 1e-6)),
         b * min(1, c / max(pal.chroma((L, a, b)), 1e-6))))

    if look.style == "light":
        surface = tint(0.965, 0.018)
        fg = base
        while pal.contrast(fg, surface) < 2.4:
            fg = pal.shift(fg, -0.04)
        accent = _pick_accent(look, surface, fg, 1.5)
    elif look.style == "dark":
        surface = tint(0.25, 0.05)
        fg = base
        while pal.contrast(fg, surface) < 4 and pal.lab(fg)[0] < 0.97:
            fg = pal.shift(fg, 0.04)
        accent = _pick_accent(look, surface, fg, 2.2)
        if pal.dist(pal.lab(accent), pal.lab(fg)) < 0.12:
            accent = "#FFFFFF"
    else:
        surface = base
        if pal.contrast("#FFFFFF", surface) >= 2.1:
            fg = "#FFFFFF"
        else:  # light surface: a dark brand colour if there is one, else a dark tone of it
            own = [h for h in (look.roles.secondary, look.roles.accent, *look.extra)
                   if pal.contrast(h, surface) >= 6]
            fg = own[0] if own else tint(0.24, 0.06)
        accent = _pick_accent(look, surface, fg, 1.45)

    # Folder back: the secondary colour if it stands apart from the front, else a darker tone
    back = look.roles.secondary
    if look.by_group or pal.dist(pal.lab(back), pal.lab(surface)) < 0.1 or pal.lab(back)[0] > 0.93:
        back = pal.shift(surface, -0.13 if pal.lab(surface)[0] > 0.32 else 0.13)
    sheet = "#FFFFFF" if pal.lab(surface)[0] < 0.9 else pal.shift(surface, -0.2)
    return Inks(surface, back, sheet, fg, accent)


def _svg(size: int, style: str, ink: Inks) -> tuple[str, tuple[float, float, float]]:
    """Return the icon body and the glyph position (x, y, side) on a 256 grid."""
    small = size <= 32
    defs = ""
    if small:
        paint = ink.surface
    else:
        top, bottom = pal.shift(ink.surface, 0.035), pal.shift(ink.surface, -0.03)
        if style in ("light", "dark"):
            top, bottom = pal.shift(ink.surface, 0.012), pal.shift(ink.surface, -0.012)
        defs = (f'<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1">'
                f'<stop offset="0" stop-color="{top}"/><stop offset="1" stop-color="{bottom}"/>'
                '</linearGradient></defs>')
        paint = "url(#g)"

    if style == "folder":
        back = ('M10 54A22 22 0 0 1 32 32H86C94 32 101 35.500 106 41L117 53C119 55 122 56 125 56H224'
                f'A22 22 0 0 1 246 78V150H10Z')
        body = f'<path d="{back}" fill="{ink.back}"/>'
        if not small:
            body += (f'<rect x="26" y="70" width="204" height="80" rx="10" ry="10" fill="{ink.sheet}" '
                     'fill-opacity="0.92"/>')
        front_y = 80 if small else 86
        body += (f'<path d="M10 {front_y + 20}A20 20 0 0 1 30 {front_y}H226A20 20 0 0 1 246 {front_y + 20}'
                 f'V206A22 22 0 0 1 224 228H32A22 22 0 0 1 10 206Z" fill="{paint}"/>')
        side = 130 if small else 114
        return defs + body, (128 - side / 2, (front_y + 228) / 2 - side / 2, side)

    if style == "circle":
        body = f'<circle cx="128" cy="128" r="{124 if small else 120}" fill="{paint}"/>'
        side = 148 if small else 132
    else:
        m, r = (4, 44) if small else (10, 54)
        w = 256 - 2 * m
        body = f'<rect x="{m}" y="{m}" width="{w}" height="{w}" rx="{r}" ry="{r}" fill="{paint}"/>'
        if style == "light":  # faint edge so it does not melt into Explorer's white background
            edge = pal.shift(ink.surface, -0.13, 1.6)
            body += (f'<rect x="{m + 2.5}" y="{m + 2.5}" width="{w - 5}" height="{w - 5}" rx="{r - 2}" '
                     f'ry="{r - 2}" fill="none" stroke="{edge}" stroke-width="{8 if small else 5}"/>')
        side = 176 if small else 148
    return defs + body, (128 - side / 2, 128 - side / 2, side)


@dataclass
class Logo:
    image: Image.Image
    plate: str  # colour of the plate under it


def prepare_logo(img: Image.Image) -> Logo:
    """Trim the logo and pick a plate that keeps it visible on any icon colour."""
    cut, background = pal.split_background(img)
    box = cut.getchannel("A").point(lambda a: 255 if a > 8 else 0).getbbox()
    if box:
        img = img.crop(box)
    if background is None:
        seen = [px for px in img.resize((32, 32)).get_flattened_data() if px[3] > 128]
        light = sum(pal.rgb_to_lab(px[:3])[0] for px in seen) / max(len(seen), 1)
        background = "#1A1A1A" if light > 0.85 else "#FFFFFF"
    return Logo(img, background)


def _paint_logo(p: QPainter, logo: Logo, box: QRectF) -> None:
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(logo.plate))
    p.drawRoundedRect(box, box.width() * 0.2, box.width() * 0.2)
    pad = box.width() * 0.12
    inner = box.adjusted(pad, pad, -pad, -pad)
    img = logo.image
    k = min(inner.width() / img.width, inner.height() / img.height)
    w, h = max(1, round(img.width * k)), max(1, round(img.height * k))
    scaled = to_qimage(img.resize((w, h), Image.Resampling.LANCZOS))
    p.drawImage(QRectF(inner.center().x() - w / 2, inner.center().y() - h / 2, w, h), scaled)


def render(body: str, group: str, look: Look, size: int,
           logo: Logo | None = None, scale: float = 1.0) -> QImage:
    """Draw the icon at logical size `size`; `scale` is the screen density."""
    ink = inks_for(look, group)
    shell, (gx, gy, gs) = _svg(size, look.style, ink)
    glyph = (body.replace('"F"', f'"{ink.fg}"').replace('"A"', f'"{ink.accent}"')
             .replace('"B"', f'"{ink.surface}"'))
    k = gs / 64
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256">{shell}'
           f'<g transform="translate({gx} {gy}) scale({k})">{glyph}</g></svg>')
    px = round(size * scale)
    q = QImage(px, px, QImage.Format.Format_ARGB32_Premultiplied)
    q.fill(Qt.GlobalColor.transparent)
    p = QPainter(q)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
    QSvgRenderer(QByteArray(svg.encode())).render(p, QRectF(0, 0, px, px))
    if logo is not None:
        u = px / 256
        _paint_logo(p, logo, QRectF(gx * u, gy * u, gs * u, gs * u))
    p.end()
    q.setDevicePixelRatio(scale)
    return q


def render_frames(body: str, group: str, look: Look,
                  logo: Logo | None = None) -> list[Image.Image]:
    return [from_qimage(render(body, group, look, s, logo)) for s in ICO_SIZES]
