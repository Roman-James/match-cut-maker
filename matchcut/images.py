"""Beelden lezen: elk gangbaar formaat, met de juiste draaiing, zonder doorzichtigheid."""
from __future__ import annotations

import io
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps

from . import raw

try:
    from pi_heif import register_heif_opener
    register_heif_opener()
except ImportError:
    pass

Image.MAX_IMAGE_PIXELS = 200_000_000
EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff", ".gif", ".heic", ".heif", ".avif"} | raw.EXTENSIONS


def read_rgb(source: Path | bytes) -> np.ndarray:
    """Geeft een RGB-beeld (h, w, 3). Gooit een fout als het bestand geen leesbaar beeld is."""
    if isinstance(source, (str, Path)) and Path(source).suffix.lower() in raw.EXTENSIONS:
        return raw.read_raw(Path(source))
    data = source if isinstance(source, bytes) else Path(source).read_bytes()
    if data[:2] == b"\xff\xd8":  # JPEG: OpenCV is sneller en past de EXIF-draaiing zelf toe
        img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
        if img is not None:
            return cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    with Image.open(io.BytesIO(data)) as im:
        im = ImageOps.exif_transpose(im)
        if im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info:
            im = im.convert("RGBA")
            im = Image.alpha_composite(Image.new("RGBA", im.size, (255, 255, 255, 255)), im)
        return np.array(im.convert("RGB"))


def fit(img: np.ndarray, side: int) -> np.ndarray:
    """Verklein zodat de langste kant hooguit `side` is."""
    h, w = img.shape[:2]
    k = side / max(h, w)
    if k >= 1:
        return img
    return cv2.resize(img, (max(1, round(w * k)), max(1, round(h * k))), interpolation=cv2.INTER_AREA)


def jpeg(img: np.ndarray, quality: int = 88) -> bytes:
    return cv2.imencode(".jpg", cv2.cvtColor(img, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, quality])[1].tobytes()


def dhash(img: np.ndarray) -> int:
    """Vingerafdruk waarmee dubbele beelden te herkennen zijn, ook na verkleinen."""
    g = cv2.resize(cv2.cvtColor(img, cv2.COLOR_RGB2GRAY), (9, 8), interpolation=cv2.INTER_AREA)
    return int.from_bytes(np.packbits(g[:, 1:] > g[:, :-1]).tobytes(), "big")
