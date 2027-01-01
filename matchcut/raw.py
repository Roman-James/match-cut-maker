"""Sony RAW (.ARW) lezen.

Nieuwere camera's zetten een foto op volle grootte in het RAW-bestand, al bewerkt door de camera zelf. Die gebruiken we.
Zit er alleen een kleine in, dan ontwikkelen we het RAW-bestand met LibRaw en nemen we de kleuren van die kleine foto over.
Het resultaat wordt bewaard, want de live weergave leest dezelfde foto steeds opnieuw.
"""
from __future__ import annotations

import hashlib
import os
import threading
from pathlib import Path

import cv2
import numpy as np

EXTENSIONS = {".arw", ".sr2", ".srf"}
CACHE = Path.home() / ".matchcutmaker" / "cache"
LARGE = 0.9                    # vanaf dit deel van de volle breedte is de foto in het bestand groot genoeg
TURN = {3: cv2.ROTATE_180, 5: cv2.ROTATE_90_COUNTERCLOCKWISE, 6: cv2.ROTATE_90_CLOCKWISE}
one = threading.Semaphore(2)   # ontwikkelen kost veel geheugen, dus niet te veel tegelijk


def read_raw(path: Path) -> np.ndarray:
    st = path.stat()
    store = CACHE / (hashlib.sha1(f"{path.resolve()}|{st.st_mtime_ns}|{st.st_size}".encode()).hexdigest()[:16] + "_r.jpg")
    if store.exists():
        img = cv2.imdecode(np.fromfile(store, np.uint8), cv2.IMREAD_COLOR)
        if img is not None:
            return cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    import rawpy
    with rawpy.imread(str(path)) as r:
        small = _inside(r, rawpy)
        if small is not None and max(small.shape) >= LARGE * max(r.sizes.width, r.sizes.height):
            return small
        sensor = r.raw_image_visible
        if sensor[-32:].max() <= sensor.min():       # de onderkant is leeg: het bestand is niet heel
            raise ValueError("onvolledig RAW-bestand")
        # Een andere uitsnede of zwarte balken: dan zijn de kleuren niet over te nemen.
        alike = small is not None and abs(_ratio(small.shape[1], small.shape[0]) / _ratio(r.sizes.iwidth, r.sizes.iheight) - 1) < 0.02
        with one:
            if alike:                 # in 16 bits en zonder ophelderen, zodat lichte delen hun kleur houden
                rgb = _same_look(r.postprocess(use_camera_wb=True, no_auto_bright=True, output_bps=16), small)
            else:
                rgb = r.postprocess(use_camera_wb=True)
    store.parent.mkdir(parents=True, exist_ok=True)
    part = store.with_suffix(f".{os.getpid()}.{threading.get_ident()}")
    part.write_bytes(cv2.imencode(".jpg", cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 95])[1].tobytes())
    os.replace(part, store)
    return rgb


def _ratio(w, h) -> float:
    return max(w, h) / min(w, h)


def _inside(r, rawpy) -> np.ndarray | None:
    """De foto die de camera in het RAW-bestand heeft gezet, rechtop."""
    try:
        t = r.extract_thumb()
    except rawpy.LibRawError:
        return None
    if t.format != rawpy.ThumbFormat.JPEG:
        return None
    img = cv2.imdecode(np.frombuffer(t.data, np.uint8), cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
    if img is None:
        return None
    if r.sizes.flip in TURN:
        img = cv2.rotate(img, TURN[r.sizes.flip])
    return cv2.cvtColor(img, cv2.COLOR_BGR2RGB)


def _same_look(rgb: np.ndarray, small: np.ndarray) -> np.ndarray:
    """Geeft de ontwikkelde foto per kleur dezelfde verdeling van licht en donker als de foto van de camera."""
    mine = cv2.resize(rgb, (small.shape[1], small.shape[0]), interpolation=cv2.INTER_AREA)
    out = np.empty(rgb.shape, np.uint8)
    for c in range(3):
        a = np.cumsum(np.bincount(mine[..., c].ravel(), minlength=65536)) / mine[..., c].size
        b = np.cumsum(np.bincount(small[..., c].ravel(), minlength=256)) / small[..., c].size
        out[..., c] = np.clip(np.round(np.interp(a, b, np.arange(256))), 0, 255).astype(np.uint8)[rgb[..., c]]
    return out
