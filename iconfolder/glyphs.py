"""Template glyphs. Each is drawn on a 64x64 grid with three colour roles:
F the glyph, A the accent, B the surface under it (for cut-outs).
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from PySide6.QtCore import QPointF
from PySide6.QtGui import QFont, QPainterPath, QTransform


@dataclass(frozen=True)
class Template:
    key: str      # name of the saved file
    title: str
    group: str
    body: str


def _rect(x, y, w, h, r, fill):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" ry="{r}" fill="{fill}"/>'


def _dot(x, y, r, fill):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}"/>'


def _line(d, color, width=5):
    return (f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}" '
            'stroke-linecap="round" stroke-linejoin="round"/>')


def _solid(d, fill, soft=3):
    """Filled shape with soft corners (stroked in its own fill colour)."""
    return (f'<path d="{d}" fill="{fill}" stroke="{fill}" stroke-width="{soft}" '
            'stroke-linejoin="round"/>')


def _path(d, fill):
    return f'<path d="{d}" fill="{fill}"/>'


@lru_cache(maxsize=256)
def text_path(text: str, x: float, y: float, w: float, h: float, fill: str = "F") -> str:
    """Text converted to a path and fitted into a box, so the result needs no font."""
    font = QFont("Segoe UI")
    font.setPixelSize(100)
    font.setWeight(QFont.Weight.Bold)
    path = QPainterPath()
    path.addText(QPointF(0, 0), font, text)
    box = path.boundingRect()
    if box.isEmpty():
        return ""
    k = min(w / box.width(), h / box.height())
    t = QTransform()
    t.translate(x + w / 2, y + h / 2)
    t.scale(k, k)
    t.translate(-box.center().x(), -box.center().y())
    path = t.map(path)
    d, i = [], 0
    while i < path.elementCount():
        e = path.elementAt(i)
        if e.isMoveTo():
            d.append(f"M{e.x:.2f} {e.y:.2f}")
        elif e.isLineTo():
            d.append(f"L{e.x:.2f} {e.y:.2f}")
        else:
            c2, end = path.elementAt(i + 1), path.elementAt(i + 2)
            d.append(f"C{e.x:.2f} {e.y:.2f} {c2.x:.2f} {c2.y:.2f} {end.x:.2f} {end.y:.2f}")
            i += 2
        i += 1
    return f'<path d="{"".join(d)}Z" fill="{fill}" fill-rule="nonzero"/>'


def app_badge(letters: str) -> str:
    """Program badge: a frame in the accent colour with two letters inside."""
    return ('<rect x="6" y="6" width="52" height="52" rx="12" ry="12" fill="none" '
            'stroke="A" stroke-width="5"/>' + text_path(letters, 15, 17, 34, 30))


def custom_text(text: str) -> str:
    return text_path(text, 4, 8, 56, 48)


_bars = [(5, 14), (14, 30), (23, 48), (32, 22), (41, 40), (50, 26), (59, 12)]
_audio = "".join(_line(f"M{x} {32 - h / 2 + 3}V{32 + h / 2 - 3}", "A" if i in (2, 4) else "F", 6)
                 for i, (x, h) in enumerate(_bars))

VIDEO, SOUND, APPS, DESIGN, WORK, OWN = (
    "فيديو", "صوت", "برامج", "تصميم", "تنظيم العمل", "خاص بك")
GROUPS = (VIDEO, SOUND, APPS, DESIGN, WORK, OWN)


def build_templates() -> list[Template]:
    T = Template
    return [
        # ------------------------------------------------ video
        T("Videos", "فيديوهات", VIDEO,
          _rect(3, 14, 42, 36, 9, "F") + _solid("M51 27L59 21V43L51 37Z", "A", 4)
          + _solid("M19.5 25L31 32L19.5 39Z", "B")),
        T("Series", "حلقات متسلسلة", VIDEO,
          _line("M18 8H46", "A") + _line("M12 18H52", "A")
          + _rect(4, 26, 56, 32, 8, "F") + _solid("M28 35.5L39 42L28 48.5Z", "B")),
        T("Raw Footage", "لقطات خام", VIDEO,
          _solid("M14 6H38L52 19V58H14Z", "F", 6)
          + "".join(_line(f"M{x} 10V18", "B", 4) for x in (20, 28, 36))
          + _rect(19, 32, 28, 20, 4, "A")),
        T("B-Roll", "لقطات مساندة", VIDEO,
          _rect(4, 10, 56, 44, 7, "F")
          + "".join(_rect(x, y, 6, 5, 1.5, "B") for x in (10, 22.6, 35.3, 48) for y in (14.5, 44.5))
          + _rect(10, 24, 44, 16, 3, "A")),
        T("Reels", "ريلز وشورتس", VIDEO,
          _rect(14, 3, 36, 58, 9, "F") + _solid("M26.5 23L40 31L26.5 39Z", "A", 4)
          + _line("M27 52H37", "B", 3.5)),
        T("Intro Outro", "مقدمة وخاتمة", VIDEO,
          _rect(5, 27, 54, 31, 6, "F") + _solid("M6 20L55 8L57 15L8 27Z", "A", 4)
          + _path("M17 15.8L25 13.8L22 24L14 26Z", "B") + _path("M33 11.9L41 9.9L38 20.1L30 22.1Z", "B")
          + _line("M14 40H36", "B", 4) + _line("M14 49H28", "B", 4)),
        T("Transitions", "انتقالات", VIDEO,
          _solid("M7 13L28 32L7 51Z", "F", 6) + _solid("M57 13L36 32L57 51Z", "A", 6)),
        T("Subtitles", "ترجمة وكابشن", VIDEO,
          _rect(4, 10, 56, 44, 9, "F") + _line("M14 32H24", "B") + _line("M33 32H50", "B")
          + _line("M14 43H36", "A") + _line("M45 43H50", "B")),
        T("Live", "بث مباشر", VIDEO,
          _dot(32, 32, 8, "A") + _line("M20 20A17 17 0 0 0 20 44", "F") + _line("M44 20A17 17 0 0 1 44 44", "F")
          + _line("M11 11A29.7 29.7 0 0 0 11 53", "F") + _line("M53 11A29.7 29.7 0 0 1 53 53", "F")),
        # ------------------------------------------------ sound
        T("Audio", "صوتيات", SOUND, _audio),
        T("Sound Effects", "مؤثرات صوتية", SOUND,
          _solid("M6 24H16L31 11V53L16 40H6Z", "F", 5) + _solid("M51 9L40 33H48L45 55L59 27H50Z", "A", 2.5)),
        T("Voice Over", "تعليق صوتي", SOUND,
          _rect(21, 3, 22, 36, 11, "F") + _line("M12 28A20 20 0 0 0 52 28", "A")
          + _line("M32 49V59", "A") + _line("M22 60H42", "A")),
        T("Music", "موسيقى", SOUND,
          _line("M23 48V13L53 7V42", "F", 6) + _dot(15.5, 49, 9.5, "A") + _dot(45.5, 43, 9.5, "A")),
        T("Podcast", "بودكاست", SOUND,
          _line("M9 40V33A23 23 0 0 1 55 33V40", "F", 6) + _rect(4, 34, 16, 25, 7, "A")
          + _rect(44, 34, 16, 25, 7, "A")),
        # ------------------------------------------------ programs
        T("Premiere Pro", "بريمير", APPS, app_badge("Pr")),
        T("After Effects", "أفتر إفكت", APPS, app_badge("Ae")),
        T("Photoshop", "فوتوشوب", APPS, app_badge("Ps")),
        T("Illustrator", "إليستريتور", APPS, app_badge("Ai")),
        T("Audition", "أوديشن", APPS, app_badge("Au")),
        T("DaVinci Resolve", "دافينشي ريزولف", APPS, app_badge("Dv")),
        # ------------------------------------------------ design
        T("Style", "ستايل", DESIGN,
          _path("M32 4C15.500 4 3 16.500 3 32C3 47.500 15.500 60 31 60C36 60 38.500 56.500 37.500 52.500"
                "C36.300 47.500 39 43.500 44.500 43.500H50C56.500 43.500 61 39 61 31.500C61 15.500 48.500 4 32 4Z", "F")
          + _dot(17, 33, 5, "B") + _dot(24, 18.5, 5, "A") + _dot(40.5, 17, 5, "B") + _dot(50, 29, 5, "A")),
        T("Thumbnails", "صور مصغرة", DESIGN,
          _rect(3, 10, 58, 44, 8, "F") + _dot(24, 26, 7, "B")
          + _path("M10 46C10 38 16 35.500 24 35.500C32 35.500 38 38 38 46Z", "B") + _rect(42, 40, 14, 9, 3, "A")),
        T("Images", "صور", DESIGN,
          _rect(4, 8, 56, 48, 8, "F") + _dot(20, 22, 5.5, "A")
          + _solid("M12 48L25 33L33 41L43 28L52 40V48Z", "B")),
        T("Graphics", "عناصر جرافيك", DESIGN,
          _dot(17.5, 17.5, 13, "F") + _rect(36, 5, 24, 24, 5, "A")
          + _solid("M17.5 38L29 57H6Z", "A", 5) + _solid("M48 35.5L59 47L48 58.5L37 47Z", "F", 4)),
        T("Fonts", "خطوط", DESIGN,
          text_path("ع", 31, 8, 30, 50, "A") + text_path("A", 2, 12, 31, 31)),
        T("Color Grading", "تلوين و LUTs", DESIGN,
          _dot(32, 22, 17, "F") + '<circle cx="21" cy="41" r="17" fill="A"/>'
          '<circle cx="43" cy="41" r="17" fill="F" fill-opacity="0.62"/>' + _dot(32, 35, 5, "B")),
        T("Templates", "قوالب", DESIGN,
          _rect(4, 5, 56, 15, 5, "A") + _rect(4, 25, 24, 34, 5, "F") + _rect(33, 25, 27, 14.5, 5, "F")
          + _rect(33, 44.5, 27, 14.5, 5, "F")),
        # ------------------------------------------------ organising work
        T("Export", "ملفات التصدير", WORK,
          _line("M8 38V50A7 7 0 0 0 15 57H49A7 7 0 0 0 56 50V38", "F", 6.5)
          + _line("M32 42V9", "A", 6.5) + _line("M19 21L32 8L45 21", "A", 6.5)),
        T("Projects", "مشاريع المونتاج", WORK,
          _rect(3, 13, 24, 11, 3.5, "F") + _rect(41, 13, 20, 11, 3.5, "F")
          + _rect(10, 28, 51, 11, 3.5, "F") + _rect(3, 43, 40, 11, 3.5, "F")
          + _line("M34 9V58", "B", 9) + _line("M34 9V58", "A", 4) + _solid("M28 4H40V9L34 14L28 9Z", "A", 3)),
        T("Scripts", "نصوص وسكربت", WORK,
          _rect(8, 4, 42, 56, 7, "F") + _line("M18 17H40", "B", 4) + _line("M18 28H34", "B", 4)
          + _line("M18 39H27", "B", 4) + _line("M56 27L36 48", "B", 13) + _line("M56 27L38 46", "A", 7.5)
          + _solid("M35 44L40 49L31.500 53Z", "A", 2)),
        T("Ideas", "أفكار", WORK,
          _path("M32 3C19.500 3 10 12.500 10 24.500C10 32 14 37.500 18.500 41.500C20.500 43.300 21.500 45 21.500 47H42.500"
                "C42.500 45 43.500 43.300 45.500 41.500C50 37.500 54 32 54 24.500C54 12.500 44.500 3 32 3Z", "F")
          + _line("M25 25L32 31L39 25", "B", 4) + _line("M32 31V46", "B", 4)
          + _line("M25 53H39", "A") + _line("M29 60.500H35", "A", 4)),
        T("Clients", "عملاء", WORK,
          _line("M22 17V12A5 5 0 0 1 27 7H37A5 5 0 0 1 42 12V17", "A")
          + _rect(4, 17, 56, 40, 8, "F") + _line("M6 34H58", "B", 3.5) + _rect(26, 29, 12, 11, 3, "A")),
        T("Published", "منشور", WORK,
          _solid("M5 29L58 7L43 55L29 38Z", "F", 5) + _solid("M29 38L58 7L24 34Z", "B", 1)
          + _solid("M21 38.500L28.500 42L21 55Z", "A", 4)),
        T("Social Media", "سوشيال ميديا", WORK,
          _line("M16 32L47 14", "F") + _line("M16 32L47 50", "F") + _dot(15, 32, 11, "A")
          + _dot(48, 14, 10, "F") + _dot(48, 50, 10, "F")),
        T("Archive", "أرشيف", WORK,
          _rect(3, 7, 58, 15, 5, "A") + _path("M8 26H56V50A8 8 0 0 1 48 58H16A8 8 0 0 1 8 50Z", "F")
          + _line("M25 36H39", "B")),
        T("Done", "مكتمل", WORK,
          _dot(32, 32, 28, "F") + _line("M19 33L28.500 42.500L46 23", "A", 7)),
    ]
