"""Extract brand colours from a logo, and colour maths (in OKLab)."""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass

from PIL import Image, ImageDraw


# ---------------------------------------------------------------- OKLab

def hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def rgb_to_hex(rgb) -> str:
    return "#%02X%02X%02X" % tuple(max(0, min(255, round(c))) for c in rgb)


def _lin(c: float) -> float:
    c /= 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _unlin(c: float) -> float:
    return 255 * (12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055)


def rgb_to_lab(rgb) -> tuple[float, float, float]:
    r, g, b = (_lin(c) for c in rgb)
    l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    return (0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
            1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
            0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s)


def _lab_to_linear(lab):
    L, a, b = lab
    l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3
    return (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
            -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
            -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)


def lab_to_hex(lab) -> str:
    """Lower the chroma when needed to stay inside sRGB without shifting the hue."""
    L, a, b = max(0.0, min(1.0, lab[0])), lab[1], lab[2]
    for _ in range(24):
        rgb = _lab_to_linear((L, a, b))
        if all(-0.002 <= c <= 1.002 for c in rgb):
            break
        a, b = a * 0.92, b * 0.92
    return rgb_to_hex([_unlin(max(0.0, min(1.0, c))) for c in rgb])


def lab(h: str):
    return rgb_to_lab(hex_to_rgb(h))


def chroma(l) -> float:
    return math.hypot(l[1], l[2])


def dist(p, q) -> float:
    return math.dist(p, q)


def shift(h: str, dl: float, chroma_mul: float = 1.0) -> str:
    L, a, b = lab(h)
    return lab_to_hex((L + dl, a * chroma_mul, b * chroma_mul))


def mix(h1: str, h2: str, t: float) -> str:
    p, q = lab(h1), lab(h2)
    return lab_to_hex([x + (y - x) * t for x, y in zip(p, q)])


def contrast(h1: str, h2: str) -> float:
    def lum(h):
        r, g, b = (_lin(c) for c in hex_to_rgb(h))
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    a, b = sorted((lum(h1), lum(h2)), reverse=True)
    return (a + 0.05) / (b + 0.05)


# ---------------------------------------------------------------- extraction

@dataclass
class Roles:
    primary: str
    secondary: str
    accent: str


def split_background(img: Image.Image) -> tuple[Image.Image, str | None]:
    """Separate a flat background (white paper, say) so it does not count as a brand colour."""
    if img.getchannel("A").getextrema()[0] < 16:
        return img, None  # the image already has transparency
    w, h = img.size
    corners = [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)]
    ref = img.getpixel((0, 0))[:3]
    if any(max(abs(img.getpixel(c)[i] - ref[i]) for i in range(3)) > 28 for c in corners):
        return img, None
    out = img.copy()
    for c in corners:
        if out.getpixel(c)[3]:
            ImageDraw.floodfill(out, c, (0, 0, 0, 0), thresh=60)
    kept = sum(out.getchannel("A").histogram()[128:])
    # If the fill swallowed almost everything, the background is part of the logo
    return (out, rgb_to_hex(ref)) if kept > 0.01 * w * h else (img, None)


def _flat_pixels(img: Image.Image) -> list[tuple]:
    """Pixels of flat areas only: antialiased edges blend two colours into false ones."""
    w, h = img.size
    data = list(img.get_flattened_data())
    solid = [p for p in data if p[3] >= 160]
    flat = []
    for y in range(h - 1):
        for x in range(w - 1):
            i = y * w + x
            p, q, r = data[i], data[i + 1], data[i + w]
            if p[3] >= 250 and all(abs(p[k] - n[k]) < 14 for n in (q, r) for k in range(4)):
                flat.append(p)
    return flat if len(flat) > 0.15 * len(solid) else solid


def extract(img: Image.Image, count: int = 7) -> list[str]:
    """The logo's main colours, most important first."""
    img = img.convert("RGBA")
    # Nearest pixel, not an average: smoothing washes out thin lines
    img.thumbnail((220, 220), Image.Resampling.NEAREST)
    img, background = split_background(img)

    bins: dict[tuple, list] = defaultdict(lambda: [0, 0, 0, 0])
    for r, g, b, _a in _flat_pixels(img):
        cell = bins[(r >> 3, g >> 3, b >> 3)]
        cell[0] += 1
        cell[1] += r
        cell[2] += g
        cell[3] += b
    if not bins:
        return []
    total = sum(c[0] for c in bins.values())
    points = [(rgb_to_lab((c[1] / c[0], c[2] / c[0], c[3] / c[0])), c[0])
              for c in bins.values()]

    # Spread-out seeds (most frequent, farthest from those chosen), then weighted k-means
    centers = [max(points, key=lambda p: p[1])[0]]
    while len(centers) < min(12, len(points)):
        best = max(points, key=lambda p: math.sqrt(p[1]) * min(dist(p[0], c) for c in centers) ** 2)
        if min(dist(best[0], c) for c in centers) < 0.03:
            break
        centers.append(best[0])
    weights = [0] * len(centers)
    for _ in range(12):
        sums = [[0.0, 0.0, 0.0, 0] for _ in centers]
        for p, w in points:
            i = min(range(len(centers)), key=lambda k: dist(p, centers[k]))
            s = sums[i]
            s[0] += p[0] * w
            s[1] += p[1] * w
            s[2] += p[2] * w
            s[3] += w
        centers = [tuple(v / s[3] for v in s[:3]) if s[3] else c for s, c in zip(sums, centers)]
        weights = [s[3] for s in sums]

    # Saturated colours matter more than greys, and tiny spots are noise
    clusters = sorted(((math.sqrt(w / total) * (0.35 + 6 * min(chroma(c), 0.2)), c, w)
                       for c, w in zip(centers, weights) if w / total > 0.004), reverse=True)
    picked = []
    for _, c, _w in clusters:
        if all(dist(c, p) > 0.09 for p in picked):
            picked.append(c)
    # Antialiased edges create colours between two real ones: drop the rare ones
    share = {c: w / total for _, c, w in clusters}
    result = [c for c in picked if not (share[c] < 0.03 and _between(c, picked))]
    colors = [lab_to_hex(c) for c in result]
    # A coloured or black background belongs to the brand; white is just paper
    if background and lab(background)[0] < 0.95:
        if all(dist(lab(background), lab(c)) > 0.09 for c in colors):
            colors.insert(min(1, len(colors)), background)
    return colors[:count]


def _between(c, others) -> bool:
    for i, p in enumerate(others):
        for q in others[i + 1:]:
            if c in (p, q):
                continue
            span = dist(p, q)
            if span > 0.15 and dist(p, c) + dist(c, q) < span * 1.06:
                return True
    return False


def assign_roles(colors: list[str]) -> Roles:
    """First guess: primary for bodies, secondary for backs, accent for details."""
    if not colors:
        colors = ["#5A5A5A"]
    # A near-white colour does not work as an icon body on Explorer's background.
    # If the whole logo is white, use it as the accent on a dark body
    primary = next((h for h in colors if lab(h)[0] < 0.93), "#2E2E2E")
    rest = [h for h in colors if h != primary]
    p = lab(primary)

    def pop(h):
        """How well a colour stands out on the primary: hue difference times contrast."""
        q = lab(h)
        gap = 0.3
        if chroma(q) >= 0.04 and chroma(p) >= 0.04:
            d = abs(math.atan2(p[2], p[1]) - math.atan2(q[2], q[1]))
            gap += min(d, 2 * math.pi - d) / math.pi
        return gap * min(contrast(h, primary), 5)

    vivid = [h for h in rest if chroma(lab(h)) >= 0.04]
    if vivid:
        accent = max(vivid, key=pop)
    elif rest:
        accent = max(rest, key=pop)
    else:
        accent = shift(primary, 0.28 if p[0] < 0.6 else -0.3)
    left = [h for h in rest if h != accent and 0.12 < lab(h)[0] < 0.95]
    secondary = left[0] if left else shift(primary, -0.14 if p[0] > 0.35 else 0.14)
    return Roles(primary, secondary, accent)
