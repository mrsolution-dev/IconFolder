"""Run with: python -m unittest discover tests"""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
work = tempfile.TemporaryDirectory()
os.environ["ICONFOLDER_OUT"] = str(Path(work.name) / "icons")
os.environ["ICONFOLDER_SETTINGS"] = str(Path(work.name) / "settings.ini")

from PIL import Image, ImageDraw  # noqa: E402

from iconfolder import app, glyphs, imaging, palette, render  # noqa: E402

QT, WINDOW = app.make_app()


def sample() -> Image.Image:
    img = Image.new("RGBA", (400, 300), "white")
    ImageDraw.Draw(img).rectangle((50, 50, 250, 250), fill="#1155CC")
    ImageDraw.Draw(img).rectangle((250, 50, 350, 250), fill="#FF8800")
    return img


class Icons(unittest.TestCase):
    def test_ico_holds_every_size(self):
        path = Path(work.name) / "a.ico"
        imaging.write_ico(imaging.frames_from_square(imaging.make_square(sample())), path)
        with Image.open(path) as ico:
            self.assertEqual({s for s, _ in ico.info["sizes"]}, set(imaging.ICO_SIZES))

    def test_every_template_renders_in_every_style(self):
        roles = palette.assign_roles(palette.extract(sample()))
        for style, _ in render.STYLES:
            for t in glyphs.build_templates():
                q = render.render(t.body, t.group, render.Look(roles, style), 48)
                self.assertGreater(q.pixelColor(24, 24).alpha(), 0, (style, t.key))

    def test_unreadable_file_is_reported(self):
        path = Path(work.name) / "broken.png"
        path.write_bytes(b"not an image")
        with self.assertRaises(imaging.UnreadableImage):
            imaging.open_image(path)

    def test_names_are_safe_for_windows(self):
        self.assertEqual(imaging.safe_name('a<b>:"c/..'), "abc")
        self.assertEqual(imaging.safe_name("CON"), "CON_")

    def test_convert_page_saves_and_keeps_existing_files(self):
        source = Path(work.name) / "photo.png"
        sample().save(source)
        page = WINDOW.convert
        for _ in range(2):
            page.add_paths([source])
            while page.queue:
                page._load_next()
            page.save()
        names = sorted(p.name for p in app.OUT.glob("photo*.ico"))
        self.assertEqual(names, ["photo (2).ico", "photo.ico"])


if __name__ == "__main__":
    unittest.main()
