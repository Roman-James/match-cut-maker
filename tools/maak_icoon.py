"""Maakt het app-icoon en het logo uit echte foto's: een halve sinaasappel die in een halve maan overgaat.

Expres korrelig: klein gemaakt, weinig kleuren, harde rand en dan met grote pixels weer vergroot.
De foto's in bouw/bron zijn publiek domein, zie THIRD-PARTY.md.
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
SRC, UI = ROOT / "bouw" / "bron", ROOT / "matchcut" / "ui"


def disc(name, cx, cy, r, side):
    """De ronde vorm uit een foto, precies passend in een vierkant."""
    im = Image.open(SRC / name).convert("RGB")
    return im.transform((side, side), Image.AFFINE, (2 * r / side, 0, cx - r, 0, 2 * r / side, cy - r), Image.BICUBIC)


def crunch(im, side, colors):
    im = im.resize((side, side), Image.LANCZOS)
    im = ImageEnhance.Contrast(ImageEnhance.Color(im).enhance(1.25)).enhance(1.15)
    im = im.filter(ImageFilter.UnsharpMask(1, 130, 0))
    return im.quantize(colors, dither=Image.Dither.FLOYDSTEINBERG).convert("RGB")


def icon(side):
    big = 720
    orange, moon = np.array(disc("sinaasappel.jpg", 346, 361, 342, big)), np.array(disc("maan.jpg", *MOON, big))
    y, x = np.mgrid[:big, :big] / big
    both = np.where((x + 0.28 * (y - 0.5) < 0.5)[..., None], orange, moon)     # schuine cut door het midden
    small = np.array(crunch(Image.fromarray(both.astype(np.uint8)), side, 40 if side >= 48 else 24))
    c = (np.arange(side) + 0.5) / side - 0.5
    d = np.hypot(c[None], c[:, None])
    small[(d > 0.5 - 1.1 / side) & (d <= 0.5) & (small.sum(2) > 330)] //= 2     # donker randje, ook op wit goed te zien
    return Image.fromarray(np.dstack([small, np.where(d <= 0.5, 255, 0).astype(np.uint8)]))


MOON = (0, 0, 1)


def main():
    global MOON
    m = np.array(Image.open(SRC / "maan.jpg").convert("L"))
    ys, xs = np.nonzero(m > 60)
    MOON = ((xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2, min(np.ptp(xs), np.ptp(ys)) / 2)
    base = icon(64)
    sizes = {s: icon(s) for s in (16, 20, 24, 32, 40, 48)} | {s: base.resize((s, s), Image.NEAREST) for s in (64, 128, 256)}
    sizes[256].save(ROOT / "bouw" / "icoon.ico", sizes=[(s, s) for s in sizes], append_images=[sizes[s] for s in sizes if s != 256])
    base.resize((1024, 1024), Image.NEAREST).save(ROOT / "bouw" / "icoon.icns")
    base.save(UI / "logo.png")
    base.resize((256, 256), Image.NEAREST).save(ROOT / "docs" / "logo.png")


if __name__ == "__main__":
    main()
