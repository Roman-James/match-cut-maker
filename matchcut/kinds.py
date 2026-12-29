"""Wat voor beeld is het? Voor de filters: screenshots, tekst, memes, wazig en heel donker.

De eerste drie komen uit CLIP: het beeld wordt vergeleken met omschrijvingen die vooraf zijn uitgerekend
(tools/maak_omschrijvingen.py). Wazig en donker worden gewoon gemeten. Alles gebeurt op de eigen computer.
"""
from __future__ import annotations

import re
import threading
from pathlib import Path

import cv2
import numpy as np

VERSION = 1
FILTERS = {"screenshot": True, "tekst": True, "meme": True, "wazig": False, "donker": False}     # wat er standaard aan staat
KINDS = ("screenshot", "tekst", "meme")
TOGETHER, MEME = 0.55, 0.3             # vanaf welke score het geen gewone foto meer is
BLUR, DARK = 10.0, 35.0
NAME = re.compile(r"screen[ _-]?shot|schermafbeelding|schermopname|bildschirmfoto|capture d.écran|screencap", re.I)
MEAN, STD = np.array([0.48145466, 0.4578275, 0.40821073], np.float32), np.array([0.26862954, 0.26130258, 0.27577711], np.float32)
WORDS = Path(__file__).with_name("omschrijvingen.npz")


def sharpness(rgb: np.ndarray) -> float:
    """Hoe scherp het scherpste deel is. Een onscherpe achtergrond telt dus niet als wazig."""
    k = 640 / max(rgb.shape)
    g = cv2.cvtColor(cv2.resize(rgb, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) if k < 1 else rgb, cv2.COLOR_RGB2GRAY)
    lap = np.abs(cv2.Laplacian(cv2.GaussianBlur(g, (3, 3), 0), cv2.CV_32F))
    h, w = lap.shape
    blocks = lap[:h // 32 * 32, :w // 32 * 32].reshape(h // 32, 32, w // 32, 32)
    return float(np.percentile(np.percentile(blocks, 95, axis=(1, 3)), 95))


def light(rgb: np.ndarray) -> float:
    """Helderheid van de lichtste delen: een maan in een zwarte lucht is dus niet donker."""
    return float(np.percentile(cv2.cvtColor(cv2.resize(rgb, (64, 64), interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY), 98))


class Judge:
    def __init__(self, model: Path | None):
        self.model, self.session, self.lock = model, None, threading.Lock()

    def _scores(self, rgb) -> dict:
        with self.lock:
            if self.session is None:
                try:
                    import onnxruntime as ort
                    opts = ort.SessionOptions()
                    opts.log_severity_level, opts.intra_op_num_threads = 3, 2
                    self.session = ort.InferenceSession(str(self.model), opts, providers=["CPUExecutionProvider"])
                    with np.load(WORDS) as z:
                        self.words, self.kind = z["words"], z["kind"]
                except Exception:              # zonder model werken alleen wazig, donker en de bestandsnaam
                    self.session = False
        if not self.session:
            return {}
        x = cv2.resize(rgb, (224, 224), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
        e = self.session.run(None, {"pixel_values": ((x - MEAN) / STD).transpose(2, 0, 1)[None]})[0][0]
        p = np.exp(100 * (self.words @ (e / np.linalg.norm(e))))
        p /= p.sum()
        return {k: float(p[self.kind == k].sum()) for k in KINDS}

    def __call__(self, rgb: np.ndarray, name: str) -> dict:
        got = {k: round(v, 3) for k, v in self._scores(rgb).items()}
        if NAME.search(name):
            got["screenshot"] = 1.0
        return got | {"wazig": round(sharpness(rgb), 1), "donker": round(light(rgb), 1), "version": VERSION}


def matches(kind: dict, what: str) -> bool:
    dark = kind.get("donker", 255) < DARK
    if what == "donker":
        return dark
    if dark:                               # in het donker is de rest niet goed te beoordelen
        return False
    if what == "wazig":
        return kind.get(what, 255) < BLUR
    score = {k: kind.get(k, 0) for k in KINDS}
    if score["meme"] > MEME:
        return what == "meme"
    return sum(score.values()) > TOGETHER and what == max(score, key=score.get)


def reason(kind: dict, on: dict) -> str | None:
    """Het eerste filter dat aan staat en dit beeld weglaat."""
    return next((k for k in FILTERS if on.get(k) and matches(kind, k)), None)
