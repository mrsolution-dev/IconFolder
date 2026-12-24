"""The main window: a page that converts to ICO and a page of brand icons."""
from __future__ import annotations

import ctypes
import itertools
import os
import re
import sys
from pathlib import Path

from PIL import Image
from PySide6.QtCore import (QEvent, QLibraryInfo, QLocale, QSettings, Qt, QTimer, QTranslator,
                            QUrl, Signal)
from PySide6.QtGui import QColor, QDesktopServices, QIcon, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (QApplication, QButtonGroup, QColorDialog, QFileDialog, QFrame,
                               QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMessageBox,
                               QScrollArea, QStackedWidget, QVBoxLayout, QWidget)

from . import glyphs, imaging
from . import palette as pal
from . import render as rnd
from .widgets import (QSS, IconCard, ImageWell, RoleRow, Segmented, Shelf, SizesPreview, Swatch,
                      button, label, ltr)

OUT = Path(os.environ.get("ICONFOLDER_OUT", r"C:\ICONS"))
IMAGE_EXTS = ("png jpg jpeg jfif webp avif gif bmp tif tiff ico svg svgz psd heic heif tga dds jp2 "
              "qoi icns pdf ai ppm pcx hdr exr cr2 cr3 nef arw dng raf orf rw2").split()
FILTER = "صور (" + " ".join(f"*.{e}" for e in IMAGE_EXTS) + ");;كل الملفات (*.*)"
NEUTRAL = pal.Roles("#8E8E8E", "#6E6E6E", "#D2D2D2")
CANT_READ = "تعذر فتح هذا الملف كصورة. احفظه بصيغة PNG أو JPG ثم أضفه من جديد."


def resource(name: str) -> str:
    base = getattr(sys, "_MEIPASS", str(Path(__file__).resolve().parent.parent))
    return str(Path(base) / "assets" / name)


def open_folder(path: Path) -> None:
    try:
        path.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))


def save_error(e: OSError, folder: Path) -> str:
    if isinstance(e, PermissionError):
        return f"ويندوز يمنع الكتابة في {ltr(str(folder))}. تحقق من صلاحيات المجلد أو أغلق البرنامج الذي يستعمل الملف."
    if e.errno == 28:
        return "القرص ممتلئ. أفرغ بعض المساحة ثم أعد الحفظ."
    return f"تعذر الحفظ في {ltr(str(folder))}: {e.strerror or e}"


def clear(layout) -> None:
    while layout.count():
        item = layout.takeAt(0)
        if item.widget():
            item.widget().deleteLater()


# =============================================================== convert page

class ImageRow(QFrame):
    selected = Signal(object)
    removed = Signal(object)
    changed = Signal()

    def __init__(self, name: str, fit: str, shape: str, path: Path | None, image=None):
        super().__init__()
        self.path, self.image = path, image
        self.fit, self.shape = fit, shape
        self.square: Image.Image | None = None
        self.saved: Path | None = None
        self.failed = False
        self.setObjectName("row")
        self.setFixedHeight(76)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 8, 12, 8)
        row.setSpacing(14)
        self.thumb = QLabel()
        self.thumb.setFixedSize(48, 48)
        self.name = QLineEdit(imaging.safe_name(name) or "Icon")
        self.name.setAccessibleName("اسم الأيقونة")
        self.name.setMinimumWidth(170)
        self.name.textEdited.connect(self._name_edited)
        self.name.installEventFilter(self)
        self.info = label("يُقرأ الملف", "muted")
        self.info.setMinimumWidth(10)
        row.addWidget(self.thumb)
        row.addWidget(self.name, 3)
        row.addWidget(self.info, 4)
        row.addWidget(button("إزالة", "link", lambda: self.removed.emit(self),
                             "إزالة من القائمة فقط، ولا يُحذف أي ملف"))
        self.set_active(False)

    def eventFilter(self, obj, e):
        if e.type() == QEvent.Type.FocusIn:
            self.selected.emit(self)
        return False

    def mousePressEvent(self, _):
        self.selected.emit(self)

    def set_active(self, on: bool) -> None:
        self.setStyleSheet("#row { background: %s; border: 1px solid %s; border-radius: 8px; }"
                           % (("#FFFFFF", "#1C1C1C") if on else ("#F3F3F3", "#F3F3F3")))

    def _name_edited(self) -> None:
        self.saved = None
        self.show_info()
        self.changed.emit()

    def load(self) -> None:
        try:
            if self.image is None:
                self.image = imaging.open_image(self.path)
            self.refresh()
        except (imaging.UnreadableImage, MemoryError):
            self.failed = True
            self.name.setEnabled(False)
            self.info.setObjectName("error")
            self.info.setStyleSheet("color: #A3211B; font-size: 13px;")
            self.info.setWordWrap(True)
            self.info.setText(CANT_READ)

    def refresh(self) -> None:
        self.square = imaging.make_square(self.image, self.fit, self.shape)
        self.saved = None
        ratio = self.devicePixelRatioF()
        n = round(48 * ratio)
        pix = QPixmap.fromImage(imaging.to_qimage(self.square.resize((n, n), Image.Resampling.LANCZOS)))
        pix.setDevicePixelRatio(ratio)
        self.thumb.setPixmap(pix)
        self.show_info()

    def show_info(self) -> None:
        if self.saved:
            self.info.setText(f"حُفظت باسم {ltr(self.saved.name)}")
            return
        if self.image is None:
            return
        w, h = self.image.info.get("original_size", self.image.size)
        text = ltr(f"{w} × {h}")
        vector = self.path and self.path.suffix.lower() in (".svg", ".svgz", ".pdf", ".ai")
        if max(w, h) < 256 and not vector:
            text += "  صورة صغيرة، قد تبدو ضبابية في المقاسات الكبيرة"
        self.info.setText(text)


class ConvertPage(QWidget):
    def __init__(self, window: "Window"):
        super().__init__()
        self.window_ = window
        self.rows: list[ImageRow] = []
        self.active: ImageRow | None = None
        self.queue: list[ImageRow] = []

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        main = QVBoxLayout()
        main.setContentsMargins(20, 20, 20, 20)
        main.setSpacing(12)
        self.well = ImageWell("أسقط صورك هنا، أو انقر لاختيارها",
                              "أي صيغة: PNG وJPG وWEBP وSVG وPSD وPDF وغيرها. ويمكنك لصق صورة منسوخة بـ Ctrl+V")
        self.well.browse.connect(self.browse)
        self.well.setMinimumHeight(120)
        main.addWidget(self.well, 1)
        self.list_box = QWidget()
        self.list = QVBoxLayout(self.list_box)
        self.list.setContentsMargins(0, 0, 0, 0)
        self.list.setSpacing(6)
        self.list.addStretch()
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setWidget(self.list_box)
        self.scroll.viewport().setStyleSheet("background: transparent;")
        self.list_box.setStyleSheet("background: transparent;")
        self.scroll.hide()
        main.addWidget(self.scroll, 3)
        root.addLayout(main, 1)

        side = QFrame()
        side.setObjectName("panel")
        side.setFixedWidth(330)
        col = QVBoxLayout(side)
        col.setContentsMargins(20, 20, 20, 20)
        col.setSpacing(8)
        self.preview = SizesPreview()
        col.addWidget(self.preview)
        self.mode = Segmented([("light", "خلفية فاتحة"), ("dark", "خلفية داكنة")], "light")
        self.mode.changed.connect(self.preview.set_mode)
        col.addWidget(self.mode)
        col.addSpacing(14)
        col.addWidget(label("ملاءمة الصورة", "heading"))
        self.fit = Segmented([("contain", "كاملة"), ("crop", "قص مربع")], "contain")
        col.addWidget(self.fit)
        col.addSpacing(10)
        col.addWidget(label("شكل الحواف", "heading"))
        self.shape = Segmented([("square", "كما هي"), ("rounded", "مستديرة"), ("circle", "دائرة")], "square")
        col.addWidget(self.shape)
        self.fit.changed.connect(self.options_changed)
        self.shape.changed.connect(self.options_changed)
        self.apply_all = button("طبّق على كل الصور", "link", self.apply_to_all)
        self.apply_all.hide()
        col.addWidget(self.apply_all, 0, Qt.AlignmentFlag.AlignLeft)
        col.addStretch()
        self.save_btn = button("تحويل وحفظ", "primary", self.save)
        col.addWidget(self.save_btn)
        root.addWidget(side)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._load_next)
        self.sync()

    # -------------------------------------------------- adding images
    def browse(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(self, "اختر الصور", self.window_.last_dir, FILTER)
        if files:
            self.window_.last_dir = str(Path(files[0]).parent)
            self.add_paths([Path(f) for f in files])

    def add_paths(self, paths: list[Path]) -> None:
        files: list[Path] = []
        for p in paths:
            if p.is_dir():
                files += sorted(f for f in p.iterdir()
                                if f.is_file() and f.suffix.lower().lstrip(".") in IMAGE_EXTS)
            else:
                files.append(p)
        if not files:
            self.window_.say("لا توجد صور في هذا المجلد.")
            return
        rows = [self._add_row(f.stem, f) for f in files]
        self.select(rows[0])
        self.timer.start(0)

    def add_image(self, image: Image.Image) -> None:
        self.select(self._add_row("صورة ملصقة", None, image))
        self.timer.start(0)

    def _add_row(self, name: str, path: Path | None, image=None) -> ImageRow:
        row = ImageRow(name, self.fit.value(), self.shape.value(), path, image)
        row.selected.connect(self.select)
        row.removed.connect(self.remove)
        row.changed.connect(self.sync)
        self.rows.append(row)
        self.queue.append(row)
        self.list.insertWidget(self.list.count() - 1, row)
        return row

    def _load_next(self) -> None:
        if not self.queue:
            self.timer.stop()
            return
        row = self.queue.pop(0)
        row.load()
        if row is self.active:
            self.preview.set_square(row.square)
        self.sync()

    # -------------------------------------------------- selection and options
    def select(self, row: ImageRow | None) -> None:
        if row is self.active and row is not None:
            return
        if self.active:
            self.active.set_active(False)
        self.active = row
        if row:
            row.set_active(True)
            self.fit.set(row.fit)
            self.shape.set(row.shape)
        self.preview.set_square(row.square if row else None)
        self.sync()

    def remove(self, row: ImageRow) -> None:
        i = self.rows.index(row)
        self.rows.remove(row)
        if row in self.queue:
            self.queue.remove(row)
        self.list.removeWidget(row)
        row.hide()
        row.deleteLater()
        if row is self.active:
            self.active = None
            self.select(self.rows[min(i, len(self.rows) - 1)] if self.rows else None)
        self.sync()

    def options_changed(self, _=None) -> None:
        self._apply([self.active] if self.active else [])

    def apply_to_all(self) -> None:
        fit, shape = self.fit.value(), self.shape.value()
        self._apply([r for r in self.rows if (r.fit, r.shape) != (fit, shape)])

    def _apply(self, rows) -> None:
        for r in rows:
            r.fit, r.shape = self.fit.value(), self.shape.value()
            if r.image is not None:
                r.refresh()
        if self.active:
            self.preview.set_square(self.active.square)
        self.sync()

    def sync(self) -> None:
        self.scroll.setVisible(bool(self.rows))
        now = (self.fit.value(), self.shape.value())
        self.apply_all.setVisible(any((r.fit, r.shape) != now and not r.failed for r in self.rows))
        pending = len(self.pending())
        self.save_btn.setEnabled(pending > 0 and not self.queue)
        self.save_btn.setText(f"تحويل وحفظ ({pending})" if pending > 1 else "تحويل وحفظ")

    def pending(self) -> list[ImageRow]:
        return [r for r in self.rows if r.square is not None and not r.saved]

    # -------------------------------------------------- saving
    def save(self) -> None:
        done: list[Path] = []
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            for r in self.pending():
                name = imaging.safe_name(r.name.text()) or "Icon"
                path = imaging.free_path(OUT, name)
                imaging.write_ico(imaging.frames_from_square(r.square), path)
                r.saved = path
                r.show_info()
                done.append(path)
        except OSError as e:
            self.window_.say(save_error(e, OUT), error=True)
            return
        finally:
            QApplication.restoreOverrideCursor()
            self.sync()
        what = f"حُفظت {ltr(done[0].name)}" if len(done) == 1 else f"حُفظت الأيقونات ({len(done)})"
        self.window_.say(f"{what} في {ltr(str(OUT))}", OUT)


# =============================================================== brand page

ROLES = [("primary", "الأساسي", "جسم الأيقونة"), ("secondary", "الثانوي", "ظهر المجلد"),
         ("accent", "اللمسة", "تفاصيل الرمز")]


class BrandPage(QWidget):
    def __init__(self, window: "Window"):
        super().__init__()
        self.window_ = window
        self.logo_path = ""
        self.logo: rnd.Logo | None = None
        self.colors: list[str] = []
        self.look = rnd.Look(pal.Roles(**vars(NEUTRAL)))
        self.role = "primary"
        self.combo = 0
        self.templates = glyphs.build_templates()
        self.cards: dict[str, IconCard] = {}
        self.jobs: list = []

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_side())
        root.addWidget(self._build_main(), 1)

        self.redraw = QTimer(self, singleShot=True, interval=15)
        self.redraw.timeout.connect(self._redraw)
        self.saver = QTimer(self)
        self.saver.timeout.connect(self._save_next)
        self._show_colors()
        self._redraw()

    # -------------------------------------------------- building
    def _build_side(self) -> QWidget:
        side = QFrame()
        side.setObjectName("panel")
        col = QVBoxLayout(side)
        col.setContentsMargins(20, 20, 20, 20)
        col.setSpacing(8)

        self.well = ImageWell("أضف شعار الهوية", "أسقط صورة الشعار هنا أو انقر لاختيارها، وستتلون كل الأيقونات بألوانه",
                              height=156)
        self.well.browse.connect(self.browse)
        self.well.picked.connect(self.set_role_color)
        col.addWidget(self.well)
        self.change_logo = button("تغيير الشعار", "link", self.browse)
        self.change_logo.hide()
        col.addWidget(self.change_logo, 0, Qt.AlignmentFlag.AlignLeft)

        self.colors_box = QWidget()
        inner = QVBoxLayout(self.colors_box)
        inner.setContentsMargins(0, 6, 0, 0)
        inner.setSpacing(8)
        inner.addWidget(label("ألوان الشعار", "heading"))
        self.swatches = QHBoxLayout()
        self.swatches.setSpacing(4)
        inner.addLayout(self.swatches)
        col.addWidget(self.colors_box)

        col.addSpacing(6)
        col.addWidget(label("توزيع الألوان", "heading"))
        self.role_hint = label("اختر خانة، ثم انقر لونًا من ألوان الشعار أو نقطة من صورته.", "muted", True)
        col.addWidget(self.role_hint)
        self.role_rows: dict[str, RoleRow] = {}
        group = QButtonGroup(self)
        for key, title, hint in ROLES:
            row = RoleRow(title, hint)
            row.clicked.connect(lambda _=False, k=key: setattr(self, "role", k))
            row.edit.connect(lambda k=key: self.edit_color(k))
            group.addButton(row)
            self.role_rows[key] = row
            col.addWidget(row)
        self.role_rows["primary"].setChecked(True)
        self.shuffle = button("جرّب توزيعًا آخر", "", self.next_combo)
        col.addWidget(self.shuffle)

        col.addSpacing(12)
        col.addWidget(label("شكل الأيقونة", "heading"))
        self.style_seg = Segmented(rnd.STYLES, self.look.style)
        self.style_seg.changed.connect(self.set_style)
        col.addWidget(self.style_seg)
        self.spread = Segmented([("one", "لون واحد للكل"), ("group", "لون لكل قسم")], "one")
        self.spread.changed.connect(self.set_spread)
        col.addWidget(self.spread)

        col.addSpacing(12)
        col.addWidget(label("أيقونات بنص من عندك", "heading"))
        self.texts = QLineEdit()
        self.texts.setPlaceholderText("مثال: S01، S02، EP5")
        self.texts.setAccessibleName("أيقونات بنص من عندك")
        self.texts.textChanged.connect(self._texts_changed)
        col.addWidget(self.texts)
        col.addWidget(label("افصل بين النصوص بفاصلة لتحصل على أيقونة لكل نص.", "muted", True))
        col.addStretch()

        scroll = QScrollArea()
        scroll.setObjectName("panel")
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(side)
        scroll.setFixedWidth(344)
        return scroll

    def _build_main(self) -> QWidget:
        box = QWidget()
        col = QVBoxLayout(box)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)
        self.shelf = Shelf()
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setWidget(self.shelf)
        col.addWidget(self.scroll, 1)

        foot = QFrame()
        foot.setObjectName("footer")
        row = QHBoxLayout(foot)
        row.setContentsMargins(18, 12, 18, 12)
        row.setSpacing(12)
        row.addWidget(label("اسم الهوية"))
        self.name = QLineEdit()
        self.name.setPlaceholderText("اسم المجلد داخل ICONS")
        self.name.setAccessibleName("اسم الهوية")
        self.name.setMinimumWidth(110)
        self.name.setMaximumWidth(200)
        row.addWidget(self.name)
        self.mode = Segmented([("light", "فاتحة"), ("dark", "داكنة")], "light")
        self.mode.setToolTip("خلفية العرض هنا فقط، ولا تؤثر على الأيقونات")
        self.mode.changed.connect(self._set_mode)
        row.addWidget(self.mode)
        row.addStretch()
        self.clear_sel = button("إلغاء التحديد", "link", self.clear_selection)
        row.addWidget(self.clear_sel)
        self.save_btn = button("", "primary", self.save)
        row.addWidget(self.save_btn)
        col.addWidget(foot)

        self._rebuild_cards()
        return box

    def _set_mode(self, mode: str) -> None:
        self.shelf.set_mode(mode)
        self.scroll.viewport().update()

    def _rebuild_cards(self) -> None:
        """Rebuild the shelf. Existing cards keep their selection."""
        wanted = [(t.key, t.title, t.group) for t in self.templates]
        if self.logo:
            wanted.append(("Logo", "الشعار", glyphs.OWN))
        wanted += [(t, t, glyphs.OWN) for t in self.custom_texts()]
        keys = {k for k, _, _ in wanted}
        for key in [k for k in self.cards if k not in keys]:
            card = self.cards.pop(key)
            card.hide()
            card.deleteLater()
        heads = {g: head for g, head in getattr(self, "heads", {}).items()}
        sections = []
        for g in glyphs.GROUPS:
            head = heads.setdefault(g, QLabel(g))
            cards = []
            for key, title, group in wanted:
                if group != g:
                    continue
                if key not in self.cards:
                    c = IconCard(key, title)
                    c.toggled.connect(self._sync_save)
                    self.cards[key] = c
                cards.append(self.cards[key])
            sections.append((head, cards))
        self.heads = heads
        self.shelf.set_sections(sections)
        self._sync_save()

    # -------------------------------------------------- logo and colours
    def browse(self) -> None:
        f, _ = QFileDialog.getOpenFileName(self, "اختر صورة الشعار", self.window_.last_dir, FILTER)
        if f:
            self.window_.last_dir = str(Path(f).parent)
            self.load_logo(Path(f))

    def load_logo(self, path: Path) -> None:
        try:
            image = imaging.open_image(path)
        except (imaging.UnreadableImage, MemoryError):
            self.window_.say(CANT_READ, error=True)
            return
        old = Path(self.logo_path).stem if self.logo_path else ""
        self.logo_path = str(path)
        if not self.name.text().strip() or self.name.text() == imaging.safe_name(old):
            self.name.setText(imaging.safe_name(path.stem))
        self.use_logo(image)

    def use_logo(self, image: Image.Image, keep_colors: bool = False) -> None:
        self.logo = rnd.prepare_logo(image)
        self.well.set_image(imaging.to_qimage(image))
        self.change_logo.show()
        if not keep_colors:
            self.colors = pal.extract(image)
            self.combo = 0
            self.look.roles = pal.assign_roles(self.colors)
        self.look.extra = self.colors
        self._rebuild_cards()
        self._show_colors()
        self.redraw.start()

    def _show_colors(self) -> None:
        clear(self.swatches)
        for c in self.colors:
            s = Swatch(c)
            s.clicked.connect(lambda _=False, c=c: self.set_role_color(c))
            self.swatches.addWidget(s)
        self.swatches.addStretch()
        self.colors_box.setVisible(bool(self.colors))
        self.role_hint.setVisible(bool(self.colors))
        self.shuffle.setVisible(len(self.colors) > 1)
        for key, row in self.role_rows.items():
            row.set_color(getattr(self.look.roles, key))

    def set_role_color(self, color: str) -> None:
        setattr(self.look.roles, self.role, color)
        self.role_rows[self.role].set_color(color)
        self.redraw.start()

    def edit_color(self, role: str) -> None:
        self.role = role
        self.role_rows[role].setChecked(True)
        c = QColorDialog.getColor(QColor(getattr(self.look.roles, role)), self, "اختر لونًا")
        if c.isValid():
            self.set_role_color(c.name().upper())

    def next_combo(self) -> None:
        """Cycle through the logo colour arrangements, back to the first suggestion at the end."""
        usable = self.colors[:5]
        pool = usable if len(usable) >= 3 else usable + [pal.shift(usable[0], -0.14)]
        first = pal.assign_roles(self.colors)
        combos = [first] + [r for r in (pal.Roles(*c) for c in itertools.permutations(pool, 3))
                            if r != first and pal.lab(r.primary)[0] < 0.95]
        self.combo = (self.combo + 1) % len(combos)
        self.look.roles = pal.Roles(**vars(combos[self.combo]))
        self._show_colors()
        self.redraw.start()

    def set_style(self, style: str) -> None:
        self.look.style = style
        self.redraw.start()

    def set_spread(self, value: str) -> None:
        self.look.by_group = value == "group"
        self.redraw.start()

    # -------------------------------------------------- shelf
    def custom_texts(self) -> list[str]:
        seen, taken = [], {t.key.lower() for t in self.templates} | {"logo"}
        for t in re.split(r"[,،;\n]", self.texts.text()):
            t = t.strip()[:10]
            if t and t.lower() not in taken:
                taken.add(t.lower())
                seen.append(t)
        return seen[:40]

    def _texts_changed(self) -> None:
        self._rebuild_cards()
        self.redraw.start()

    def _items(self) -> dict[str, tuple[str, str, rnd.Logo | None]]:
        items = {t.key: (t.body, t.group, None) for t in self.templates}
        if self.logo:
            items["Logo"] = ("", glyphs.OWN, self.logo)
        for t in self.custom_texts():
            items[t] = (glyphs.custom_text(t), glyphs.OWN, None)
        return items

    def _redraw(self) -> None:
        ratio = self.devicePixelRatioF()
        for key, (body, group, logo) in self._items().items():
            self.cards[key].set_image(rnd.render(body, group, self.look, IconCard.ICON, logo, ratio))

    def selected(self) -> list[str]:
        return [k for k in self._items() if self.cards[k].isChecked()]

    def clear_selection(self) -> None:
        for c in self.cards.values():
            c.setChecked(False)

    def _sync_save(self, _=None) -> None:
        if self.jobs:
            return
        n = sum(c.isChecked() for c in self.cards.values())
        self.clear_sel.setVisible(n > 0)
        self.save_btn.setText(f"حفظ المحدد ({n})" if n else f"حفظ كل الأيقونات ({len(self.cards)})")

    # -------------------------------------------------- saving
    def save(self) -> None:
        name = imaging.safe_name(self.name.text())
        folder = OUT / name if name else OUT
        items = self._items()
        keys = self.selected() or list(items)
        names = {k: imaging.safe_name(k) or "Icon" for k in keys}
        clash = [k for k in keys if (folder / f"{names[k]}.ico").exists()]
        replace = False
        if clash:
            box = QMessageBox(self)
            box.setWindowTitle("أيقونات موجودة")
            box.setText(f"في {ltr(str(folder))} أيقونات بالأسماء نفسها ({len(clash)}).")
            box.setInformativeText("الاستبدال يغيّر أيضًا شكل المجلدات التي تستعمل الأيقونات القديمة.")
            keep = box.addButton("احتفظ بالاثنتين", QMessageBox.ButtonRole.AcceptRole)
            swap = box.addButton("استبدل القديمة", QMessageBox.ButtonRole.DestructiveRole)
            box.addButton("إلغاء", QMessageBox.ButtonRole.RejectRole)
            box.setDefaultButton(keep)
            box.exec()
            if box.clickedButton() not in (keep, swap):
                return
            replace = box.clickedButton() is swap
        look = rnd.Look(pal.Roles(**vars(self.look.roles)), self.look.style, self.look.by_group,
                        list(self.look.extra))
        self.jobs = [(names[k], *items[k]) for k in keys]
        self.job = (folder, replace, look, len(self.jobs))
        self.save_btn.setEnabled(False)
        self.saver.start(0)

    def _save_next(self) -> None:
        folder, replace, look, total = self.job
        error = None
        if self.jobs:
            name, body, group, logo = self.jobs[0]
            path = folder / f"{name}.ico" if replace else imaging.free_path(folder, name)
            try:
                imaging.write_ico(rnd.render_frames(body, group, look, logo), path)
                self.jobs.pop(0)
                self.save_btn.setText(f"حُفظ {total - len(self.jobs)} من {total}")
            except OSError as e:
                error = save_error(e, folder)
                self.jobs = []
        if self.jobs:
            return
        self.saver.stop()
        self.save_btn.setEnabled(True)
        self._sync_save()
        if error:
            self.window_.say(error, error=True)
            return
        if replace:
            imaging.refresh_explorer()
        self.window_.say(f"حُفظت الأيقونات ({total}) في {ltr(str(folder))}", folder)

    # -------------------------------------------------- remembering the last brand
    def store(self, s: QSettings) -> None:
        s.setValue("brand/logo", self.logo_path)
        s.setValue("brand/name", self.name.text())
        s.setValue("brand/colors", ",".join(self.colors))
        s.setValue("brand/roles", ",".join(vars(self.look.roles).values()))
        s.setValue("brand/style", self.look.style)
        s.setValue("brand/spread", self.spread.value())
        s.setValue("brand/texts", self.texts.text())

    def restore(self, s: QSettings) -> None:
        def colors(key):
            return [c for c in str(s.value(key, "") or "").split(",") if re.fullmatch(r"#[0-9A-Fa-f]{6}", c)]
        self.name.setText(str(s.value("brand/name", "") or ""))
        style = str(s.value("brand/style", "folder"))
        if style in dict(rnd.STYLES):
            self.look.style = style
            self.style_seg.set(style)
        spread = str(s.value("brand/spread", "one"))
        self.look.by_group = spread == "group"
        self.spread.set("group" if self.look.by_group else "one")
        self.texts.setText(str(s.value("brand/texts", "") or ""))
        roles = colors("brand/roles")
        self.colors = colors("brand/colors")
        self.look.extra = self.colors
        if len(roles) == 3:
            self.look.roles = pal.Roles(*roles)
        path = str(s.value("brand/logo", "") or "")
        if path:
            try:
                image = imaging.open_image(path)
                self.logo_path = path
                self.use_logo(image, keep_colors=bool(self.colors))
            except (imaging.UnreadableImage, MemoryError):
                pass  # the logo file was moved; the saved colours are enough to go on
        self._show_colors()
        self.redraw.start()


# =============================================================== window

class Window(QMainWindow):
    def __init__(self, settings: QSettings):
        super().__init__()
        self.settings = settings
        self.last_dir = str(settings.value("last_dir", "") or str(Path.home() / "Pictures"))
        self.setWindowTitle("IconFolder")
        self.setWindowIcon(QIcon(resource("app.ico")))
        self.setAcceptDrops(True)
        self.setMinimumSize(960, 620)
        self.resize(1240, 820)

        self.convert, self.brand = ConvertPage(self), BrandPage(self)
        self.stack = QStackedWidget()
        self.stack.addWidget(self.convert)
        self.stack.addWidget(self.brand)

        head = QFrame()
        head.setObjectName("header")
        row = QHBoxLayout(head)
        row.setContentsMargins(20, 0, 20, 0)
        row.setSpacing(22)
        group = QButtonGroup(self)
        self.tabs = []
        for i, text in enumerate(("تحويل صورة إلى ICO", "أيقونات الهوية")):
            t = button(text, "tab")
            t.setCheckable(True)
            t.setFocusPolicy(Qt.FocusPolicy.TabFocus)  # focus frame for the keyboard only
            t.clicked.connect(lambda _=False, i=i: self.go(i))
            group.addButton(t)
            self.tabs.append(t)
            row.addWidget(t)
        row.addStretch()
        row.addWidget(button("فتح مجلد الأيقونات", "", lambda: open_folder(OUT), ltr(str(OUT))))

        self.notice = QFrame()
        self.notice.setObjectName("notice")
        nrow = QHBoxLayout(self.notice)
        nrow.setContentsMargins(20, 9, 20, 9)
        nrow.setSpacing(16)
        self.notice_text = label("", "", True)
        self.notice_open = button("فتح المجلد", "link", lambda: open_folder(self.notice_path))
        self.notice_close = button("إخفاء", "link", self.notice.hide)
        nrow.addWidget(self.notice_text, 1)
        nrow.addWidget(self.notice_open)
        nrow.addWidget(self.notice_close)
        self.notice.hide()
        self.notice_path = OUT

        body = QWidget()
        col = QVBoxLayout(body)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)
        col.addWidget(head)
        col.addWidget(self.notice)
        col.addWidget(self.stack, 1)
        self.setCentralWidget(body)

        QShortcut(QKeySequence.StandardKey.Paste, self, activated=self.paste)
        self.brand.restore(settings)
        self.go(int(settings.value("tab", 0) or 0))
        self.setFocus()

    def go(self, i: int) -> None:
        i = 1 if i == 1 else 0
        self.tabs[i].setChecked(True)
        self.stack.setCurrentIndex(i)
        self.notice.hide()

    def say(self, text: str, folder: Path | None = None, error: bool = False) -> None:
        self.notice_text.setText(text)
        self.notice_open.setVisible(folder is not None)
        if folder:
            self.notice_path = folder
        bg, ink = ("#F3D9D6", "#7A1712") if error else ("#1C1C1C", "#FFFFFF")
        self.notice.setStyleSheet(f"#notice {{ background: {bg}; }} #notice * {{ color: {ink}; }}")
        self.notice.show()

    # -------------------------------------------------- drop and paste
    def _well(self):
        return self.brand.well if self.stack.currentIndex() == 1 else self.convert.well

    def dragEnterEvent(self, e):
        if e.mimeData().hasImage() or any(u.isLocalFile() for u in e.mimeData().urls()):
            e.setDropAction(Qt.DropAction.CopyAction)
            e.accept()
            self._well().set_hot(True)

    def dragLeaveEvent(self, _):
        self._well().set_hot(False)

    def dropEvent(self, e):
        self._well().set_hot(False)
        e.setDropAction(Qt.DropAction.CopyAction)
        e.accept()
        self.take(e.mimeData())

    def paste(self) -> None:
        self.take(QApplication.clipboard().mimeData())

    def take(self, mime) -> None:
        paths = [Path(u.toLocalFile()) for u in mime.urls() if u.isLocalFile()]
        on_brand = self.stack.currentIndex() == 1
        if paths:
            self.brand.load_logo(paths[0]) if on_brand else self.convert.add_paths(paths)
        elif mime.hasImage():
            image = imaging.from_qimage(mime.imageData())
            if on_brand:
                self.brand.logo_path = ""
                self.brand.use_logo(image)
            else:
                self.convert.add_image(image)

    def closeEvent(self, e):
        s = self.settings
        s.setValue("last_dir", self.last_dir)
        s.setValue("tab", self.stack.currentIndex())
        s.setValue("geometry", self.saveGeometry())
        self.brand.store(s)
        s.sync()
        super().closeEvent(e)


def make_app() -> tuple[QApplication, Window]:
    if os.name == "nt":
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("IconFolder.App")
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    app.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    QLocale.setDefault(QLocale.c())  # plain digits in number fields on every system
    tr = QTranslator(app)
    if tr.load("qtbase_ar", QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
        app.installTranslator(tr)
    app.setStyleSheet(QSS)
    ini = os.environ.get("ICONFOLDER_SETTINGS")
    settings = (QSettings(ini, QSettings.Format.IniFormat) if ini
                else QSettings("IconFolder", "IconFolder"))
    win = Window(settings)
    if (geo := settings.value("geometry")):
        win.restoreGeometry(geo)
    return app, win


def main() -> int:
    app, win = make_app()
    win.show()
    # Images passed to the tool: dropped on its icon or sent by "Open with"
    files = [Path(a) for a in sys.argv[1:] if Path(a).exists()]
    if files:
        win.go(0)
        win.convert.add_paths(files)
    return app.exec()
