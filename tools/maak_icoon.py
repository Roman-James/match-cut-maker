"""Tekent het app-icoon uit het logo: twee kaders over elkaar met oranje op de overlap."""
from pathlib import Path
from PIL import Image, ImageDraw
im = Image.new("RGBA", (256, 256), (0, 0, 0, 0)); d = ImageDraw.Draw(im); k = 6; oy = 38
def r(x, y, w, h, **a): d.rectangle([8 + x * k, oy + y * k, 8 + (x + w) * k - 1, oy + (y + h) * k - 1], **a)
r(0, 0, 26, 20, fill="#2b2b2b"); r(2, 2, 22, 16, fill="#fff"); r(12, 9, 28, 21, fill="#2b2b2b"); r(14, 11, 24, 17, fill="#fff"); r(14, 11, 10, 7, fill="#ff7a00")
out = Path(__file__).resolve().parents[1] / "bouw"
im.save(out / "icoon.ico", sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)]); im.resize((1024, 1024), Image.NEAREST).save(out / "icoon.icns")
