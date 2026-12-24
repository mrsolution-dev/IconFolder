"""Generate the application's own icon (assets/app.ico) from the template engine."""
import sys
from pathlib import Path

from PySide6.QtGui import QGuiApplication

from iconfolder import glyphs, imaging, palette, render

app = QGuiApplication(sys.argv)
body = next(t.body for t in glyphs.build_templates() if t.key == "Graphics")
look = render.Look(palette.Roles("#2F3A8F", "#E8573F", "#FFC23C"))
imaging.write_ico(render.render_frames(body, glyphs.DESIGN, look), Path("assets/app.ico"))
