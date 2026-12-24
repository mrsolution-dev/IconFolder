"""Shared widgets. The interface is neutral grey so only the brand colours stand out."""
from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (QAbstractButton, QButtonGroup, QFrame, QHBoxLayout, QLabel,
                               QPushButton, QSizePolicy, QWidget)

INK, MUTED, LINE = "#1C1C1C", "#5C5C5C", "#C9C9C9"
SURROUND, PANEL, WELL = "#E3E3E3", "#F3F3F3", "#FFFFFF"
SHELF = {"light": ("#FFFFFF", "#1C1C1C", "#E6E6E6"), "dark": ("#202020", "#F2F2F2", "#3A3A3A")}

QSS = f"""
* {{ font-family: "Segoe UI"; font-size: 14px; color: {INK}; }}
QMainWindow, QDialog, QMessageBox {{ background: {SURROUND}; }}
QToolTip {{ background: {INK}; color: white; border: none; padding: 5px 8px; }}
#header {{ background: {PANEL}; border-bottom: 1px solid {LINE}; }}
#panel {{ background: {PANEL}; }}
#footer {{ background: {PANEL}; border-top: 1px solid {LINE}; }}
#heading {{ font-size: 15px; font-weight: 600; }}
#muted {{ color: {MUTED}; font-size: 13px; }}
#error {{ color: #A3211B; font-size: 13px; }}
QPushButton {{ background: {WELL}; border: 1px solid {LINE}; border-radius: 6px;
               padding: 7px 14px; min-height: 18px; }}
QPushButton:hover {{ border-color: #8A8A8A; }}
QPushButton:pressed {{ background: #E9E9E9; }}
QPushButton:focus {{ border: 2px solid {INK}; padding: 6px 13px; }}
QPushButton:disabled {{ color: #8C8C8C; background: #ECECEC; border-color: #DADADA; }}
#primary {{ background: {INK}; color: white; border: 2px solid {INK}; font-weight: 600; padding: 9px 22px; }}
#primary:hover {{ background: #3A3A3A; border-color: #3A3A3A; }}
#primary:pressed {{ background: #000000; }}
#primary:focus {{ border: 2px solid #8A8A8A; padding: 9px 22px; }}
#primary:disabled {{ background: #BDBDBD; border-color: #BDBDBD; color: #F3F3F3; }}
#link {{ background: transparent; border: none; padding: 4px 2px; text-decoration: underline; }}
#link:hover {{ color: #000000; background: transparent; }}
#link:focus {{ border: 1px solid {INK}; padding: 3px 1px; }}
#link:disabled {{ color: #8C8C8C; }}
#tab {{ background: transparent; border: none; border-bottom: 3px solid transparent; border-radius: 0;
        font-size: 16px; min-height: 30px; padding: 10px 6px 9px 6px; color: {MUTED}; }}
#tab:hover {{ color: {INK}; }}
#tab:checked {{ color: {INK}; font-weight: 600; border-bottom-color: {INK}; }}
#tab:focus {{ background: #E6E6E6; border-bottom-color: #8A8A8A; }}
#seg {{ background: transparent; border: none; border-radius: 5px; padding: 6px 4px; color: {MUTED}; }}
#seg:hover {{ color: {INK}; }}
#seg:checked {{ background: {WELL}; color: {INK}; font-weight: 600; }}
#seg:focus {{ border: 2px solid {INK}; padding: 4px 2px; }}
#segbox {{ background: #DCDCDC; border-radius: 7px; }}
QLineEdit {{ background: {WELL}; border: 1px solid {LINE}; border-radius: 6px; padding: 7px 10px;
             selection-background-color: {INK}; selection-color: white; }}
QLineEdit:focus {{ border: 2px solid {INK}; padding: 6px 9px; }}
QScrollArea {{ border: none; background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 12px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #A8A8A8; border-radius: 4px; min-height: 40px; }}
QScrollBar::handle:vertical:hover {{ background: #7E7E7E; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page
    {{ background: transparent; border: none; height: 0; }}
"""


def ltr(text: str) -> str:
    """Isolate Latin paths and symbols so Arabic text does not reorder them."""
    return f"\u2066{text}\u2069"


def label(text: str, name: str = "", wrap: bool = False) -> QLabel:
    w = QLabel(text)
    if name:
        w.setObjectName(name)
    w.setWordWrap(wrap)
    return w


def button(text: str, name: str = "", slot=None, tip: str = "") -> QPushButton:
    b = QPushButton(text)
    if name:
        b.setObjectName(name)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    if slot:
        b.clicked.connect(lambda _=False: slot())
    if tip:
        b.setToolTip(tip)
    return b


def focus_ring(p: QPainter, rect, radius: float, color=INK) -> None:
    p.setPen(QPen(QColor(color), 2))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRoundedRect(QRectF(rect).adjusted(1, 1, -1, -1), radius, radius)


class Segmented(QFrame):
    """Pick one of a few adjacent options."""
    changed = Signal(str)

    def __init__(self, options, value: str):
        super().__init__()
        self.setObjectName("segbox")
        row = QHBoxLayout(self)
        row.setContentsMargins(3, 3, 3, 3)
        row.setSpacing(2)
        self._group = QButtonGroup(self)
        self._buttons = {}
        for key, text in options:
            b = button(text, "seg")
            b.setCheckable(True)
            b.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            b.setMinimumWidth(44)
            b.clicked.connect(lambda _=False, k=key: self.changed.emit(k))
            self._group.addButton(b)
            self._buttons[key] = b
            row.addWidget(b)
        self.set(value)

    def set(self, key: str) -> None:
        if key in self._buttons:
            self._buttons[key].setChecked(True)

    def value(self) -> str:
        return next(k for k, b in self._buttons.items() if b.isChecked())


class Swatch(QAbstractButton):
    """A colour sample taken from the logo."""

    def __init__(self, color: str):
        super().__init__()
        self.color = color
        self.setFixedSize(36, 36)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(ltr(color))
        self.setAccessibleName(color)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        inset = 0.5 if self.underMouse() else 3
        r = QRectF(self.rect()).adjusted(inset, inset, -inset, -inset)
        p.setPen(QPen(QColor(0, 0, 0, 60), 1))
        p.setBrush(QColor(self.color))
        p.drawRoundedRect(r, 6, 6)
        if self.hasFocus():
            focus_ring(p, self.rect(), 7)

    def enterEvent(self, _):
        self.update()

    def leaveEvent(self, _):
        self.update()


class RoleRow(QAbstractButton):
    """A brand colour slot (primary/secondary/accent)."""
    edit = Signal()

    def __init__(self, title: str, hint: str):
        super().__init__()
        self.title, self.hint, self.color = title, hint, "#808080"
        self.setCheckable(True)
        self.setFixedHeight(54)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName(title)
        row = QHBoxLayout(self)
        row.setContentsMargins(10, 0, 10, 0)
        row.addStretch()
        row.addWidget(button("تعديل", "link", self.edit.emit, "اختر لونًا آخر يدويًا"))

    def set_color(self, color: str) -> None:
        self.color = color
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self.rect()
        if self.isChecked():
            p.setPen(QPen(QColor(INK), 1.5))
            p.setBrush(QColor(WELL))
            p.drawRoundedRect(QRectF(r).adjusted(1, 1, -1, -1), 8, 8)
        elif self.underMouse():
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#EAEAEA"))
            p.drawRoundedRect(QRectF(r), 8, 8)
        rtl = self.layoutDirection() == Qt.LayoutDirection.RightToLeft
        chip = QRect(r.right() - 9 - 34, 10, 34, 34) if rtl else QRect(10, 10, 34, 34)
        p.setPen(QPen(QColor(0, 0, 0, 60), 1))
        p.setBrush(QColor(self.color))
        p.drawRoundedRect(chip, 6, 6)
        text = QRect(70, 0, r.width() - 70 - 56, r.height())
        align = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute
        f = QFont(self.font())
        f.setWeight(QFont.Weight.DemiBold)
        p.setFont(f)
        p.setPen(QColor(INK))
        p.drawText(text.adjusted(0, 7, 0, -26), align | Qt.AlignmentFlag.AlignVCenter, self.title)
        f.setWeight(QFont.Weight.Normal)
        f.setPixelSize(12)
        p.setFont(f)
        p.setPen(QColor(MUTED))
        p.drawText(text.adjusted(0, 27, 0, -6), align | Qt.AlignmentFlag.AlignVCenter, self.hint)
        if self.hasFocus():
            focus_ring(p, r, 8)

    def enterEvent(self, _):
        self.update()

    def leaveEvent(self, _):
        self.update()


class ImageWell(QAbstractButton):
    """Image drop area. Once it holds a logo it is an eyedropper: a click picks that colour."""
    browse = Signal()
    picked = Signal(str)

    def __init__(self, title: str, hint: str, height: int = 0):
        super().__init__()
        self.title, self.hint = title, hint
        self.image: QImage | None = None
        self.hot = False
        self._hover: QPoint | None = None
        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName(title)
        if height:
            self.setFixedHeight(height)
        self.clicked.connect(self._on_click)

    def set_image(self, image: QImage | None) -> None:
        self.image = image
        self.setCursor(Qt.CursorShape.CrossCursor if image else Qt.CursorShape.PointingHandCursor)
        self.setToolTip("انقر على أي نقطة لالتقاط لونها" if image else "")
        self.update()

    def set_hot(self, hot: bool) -> None:
        self.hot = hot
        self.update()

    def _target(self) -> QRectF:
        box = QRectF(self.rect()).adjusted(16, 16, -16, -16)
        size = QSize(self.image.size()).scaled(box.size().toSize(), Qt.AspectRatioMode.KeepAspectRatio)
        r = QRectF(0, 0, size.width(), size.height())
        r.moveCenter(box.center())
        return r

    def _color_at(self, pos: QPoint) -> str | None:
        t = self._target()
        if not self.image or not t.contains(pos):
            return None
        x = int((pos.x() - t.x()) / t.width() * self.image.width())
        y = int((pos.y() - t.y()) / t.height() * self.image.height())
        c = self.image.pixelColor(min(x, self.image.width() - 1), min(y, self.image.height() - 1))
        return c.name().upper() if c.alpha() > 128 else None

    def _on_click(self) -> None:
        if not self.image or self._hover is None:
            self.browse.emit()
        elif (c := self._color_at(self._hover)):
            self.picked.emit(c)

    def mouseMoveEvent(self, e):
        self._hover = e.position().toPoint()
        self.update()
        super().mouseMoveEvent(e)

    def mousePressEvent(self, e):
        self._hover = e.position().toPoint()
        super().mousePressEvent(e)

    def leaveEvent(self, _):
        self._hover = None
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        active = self.hot or (self.underMouse() and not self.image)
        pen = QPen(QColor(INK if self.hot else "#8A8A8A" if active else "#A8A8A8"), 2 if self.hot else 1.4)
        if not self.image:
            pen.setStyle(Qt.PenStyle.CustomDashLine)
            pen.setDashPattern([5, 4])
        else:
            pen.setColor(QColor(INK if self.hot else LINE))
        p.setPen(pen)
        p.setBrush(QColor(WELL if self.image or active else "#EDEDED"))
        p.drawRoundedRect(r, 10, 10)
        if self.image:
            target = self._target()
            path = QPainterPath()
            path.addRect(target)
            if self.image.hasAlphaChannel():  # checkerboard under transparency
                p.save()
                p.setClipPath(path)
                p.fillRect(target, QColor("#F4F4F4"))
                n = 9
                for iy in range(int(target.height() // n) + 1):
                    for ix in range(iy % 2, int(target.width() // n) + 1, 2):
                        p.fillRect(QRectF(target.x() + ix * n, target.y() + iy * n, n, n), QColor("#E2E2E2"))
                p.restore()
            p.drawImage(target, self.image)
            if self._hover and (c := self._color_at(self._hover)):
                spot = QRectF(self._hover.x() + 12, self._hover.y() - 38, 30, 30)
                if spot.right() > self.width() - 4:
                    spot.moveRight(self._hover.x() - 12)
                spot.moveTop(max(4, spot.top()))
                p.setPen(QPen(QColor("white"), 3))
                p.setBrush(QColor(c))
                p.drawEllipse(spot)
                p.setPen(QPen(QColor(INK), 1))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawEllipse(spot.adjusted(-2, -2, 2, 2))
        else:
            f = QFont(self.font())
            f.setWeight(QFont.Weight.DemiBold)
            f.setPixelSize(16)
            p.setFont(f)
            p.setPen(QColor(INK))
            mid = self.rect().center().y()
            p.drawText(QRect(12, mid - 32, self.width() - 24, 28), Qt.AlignmentFlag.AlignCenter, self.title)
            f.setWeight(QFont.Weight.Normal)
            f.setPixelSize(13)
            p.setFont(f)
            p.setPen(QColor(MUTED))
            p.drawText(QRect(12, mid, self.width() - 24, 44),
                       Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap,
                       self.hint)
        if self.hasFocus():
            focus_ring(p, self.rect(), 10)


class IconCard(QAbstractButton):
    """An icon on the shelf, shown the way Windows Explorer shows it."""
    W, H, ICON = 124, 142, 96

    def __init__(self, key: str, title: str):
        super().__init__()
        self.key, self.title = key, title
        self.pix: QPixmap | None = None
        self.shelf = "light"
        self.setCheckable(True)
        self.setFixedSize(self.W, self.H)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName(title)
        self.setToolTip(ltr(f"{key}.ico"))

    def set_image(self, q: QImage) -> None:
        self.pix = QPixmap.fromImage(q)
        self.update()

    def paintEvent(self, _):
        _bg, ink, tint = SHELF[self.shelf]
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        if self.isChecked():
            p.setPen(QPen(QColor(ink), 1.5))
            p.setBrush(QColor(tint))
            p.drawRoundedRect(r, 6, 6)
        elif self.underMouse():
            p.setPen(Qt.PenStyle.NoPen)
            c = QColor(tint)
            c.setAlpha(140)
            p.setBrush(c)
            p.drawRoundedRect(r, 6, 6)
        if self.pix:
            p.drawPixmap((self.W - self.ICON) // 2, 8, self.pix)
        f = QFont(self.font())
        f.setPixelSize(13)
        p.setFont(f)
        p.setPen(QColor(ink))
        p.drawText(QRect(4, 106, self.W - 8, 32), Qt.AlignmentFlag.AlignCenter, self.title)
        if self.isChecked():
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(ink))
            p.drawEllipse(QRectF(self.W - 27, 7, 20, 20))
            p.setPen(QPen(QColor(tint), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                          Qt.PenJoinStyle.RoundJoin))
            x, y = self.W - 27, 7
            p.drawPolyline([QPoint(x + 6, y + 10), QPoint(x + 9, y + 13), QPoint(x + 14, y + 7)])
        if self.hasFocus():
            focus_ring(p, r, 6, ink)

    def enterEvent(self, _):
        self.update()

    def leaveEvent(self, _):
        self.update()


class Shelf(QWidget):
    """The icon shelf: sections, each with rows that wrap to the width."""
    PAD = 18

    def __init__(self):
        super().__init__()
        self.mode = "light"
        self.sections: list[tuple[QLabel, list[IconCard]]] = []

    def set_sections(self, sections) -> None:
        self.sections = sections
        for head, cards in sections:
            for w in (head, *cards):
                w.setParent(self)
                w.show()
        self.set_mode(self.mode)
        self.relayout()

    def set_mode(self, mode: str) -> None:
        self.mode = mode
        for head, cards in self.sections:
            head.setStyleSheet(f"color: {SHELF[mode][1]}; font-size: 15px; font-weight: 600;")
            for c in cards:
                c.shelf = mode
                c.update()
        self.update()

    def resizeEvent(self, _):
        self.relayout()

    def relayout(self) -> None:
        width = self.width() - 2 * self.PAD
        cols = max(1, width // IconCard.W)
        step = width / cols if cols > 1 else IconCard.W
        step = min(step, IconCard.W + 14)
        y = 14
        for head, cards in self.sections:
            shown = [c for c in cards if not c.isHidden()]
            head.setVisible(bool(shown))
            if not shown:
                continue
            head.adjustSize()
            head.move(self.width() - self.PAD - 6 - head.width(), y)
            y += head.height() + 6
            for i, c in enumerate(shown):
                x = self.width() - self.PAD - round((i % cols) * step) - IconCard.W
                c.move(x, y + (i // cols) * (IconCard.H + 4))
            y += ((len(shown) - 1) // cols + 1) * (IconCard.H + 4) + 16
        self.setMinimumHeight(y)

    def paintEvent(self, _):
        QPainter(self).fillRect(self.rect(), QColor(SHELF[self.mode][0]))


class SizesPreview(QWidget):
    """The icon at its real sizes, as Windows will show it."""

    def __init__(self):
        super().__init__()
        self.mode = "light"
        self.square = None
        self._cache: dict[int, QPixmap] = {}
        self.setFixedHeight(258)

    def set_square(self, square) -> None:
        from PIL import Image

        from .imaging import to_qimage
        self.square = square
        self._cache = {}
        if square is not None:
            ratio = self.devicePixelRatioF()
            for s in (128, 48, 32, 16):
                n = round(s * ratio)
                pix = QPixmap.fromImage(to_qimage(square.resize((n, n), Image.Resampling.LANCZOS)))
                pix.setDevicePixelRatio(ratio)
                self._cache[s] = pix
        self.update()

    def set_mode(self, mode: str) -> None:
        self.mode = mode
        self.update()

    def paintEvent(self, _):
        bg, ink, _t = SHELF[self.mode]
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor(LINE), 1))
        p.setBrush(QColor(bg))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 10, 10)
        f = QFont(self.font())
        f.setPixelSize(12)
        p.setFont(f)
        faint = QColor(ink)
        faint.setAlpha(170)
        p.setPen(faint)
        if not self._cache:
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "تظهر هنا معاينة الأيقونة")
            return
        cx = self.width() // 2
        p.drawPixmap(cx - 64, 18, self._cache[128])
        for s, x in ((48, cx + 62), (32, cx), (16, cx - 58)):
            p.drawPixmap(x - s // 2, 212 - s, self._cache[s])
            p.drawText(QRect(x - 30, 220, 60, 20), Qt.AlignmentFlag.AlignCenter, str(s))
