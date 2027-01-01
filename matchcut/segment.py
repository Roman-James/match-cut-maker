"""Hoofdvorm van een beeld vinden: met BiRefNet of op de Mac met Vision van Apple, anders met de grote vlakken."""
from __future__ import annotations

import sys
from pathlib import Path

import cv2
import numpy as np

MASK_SIDE = 256
SIZE = 1024
MEAN = np.array([0.485, 0.456, 0.406], np.float32)
STD = np.array([0.229, 0.224, 0.225], np.float32)


class Segmenter:
    def __init__(self, model: Path):
        import onnxruntime as ort
        opts = ort.SessionOptions()
        opts.log_severity_level = 3
        wanted = {"win32": ["DmlExecutionProvider"], "darwin": ["CoreMLExecutionProvider"]}.get(sys.platform, [])
        have = ort.get_available_providers()
        providers = [p for p in wanted if p in have] + ["CPUExecutionProvider"]
        try:
            self.session = ort.InferenceSession(str(model), opts, providers=providers)
        except Exception:
            self.session = ort.InferenceSession(str(model), opts, providers=["CPUExecutionProvider"])
        self.input = self.session.get_inputs()[0].name
        self.provider = self.session.get_providers()[0]

    def __call__(self, rgb: np.ndarray) -> np.ndarray:
        """Kans per pixel (0..1) dat hij bij het onderwerp hoort, op 1024 x 1024."""
        x = cv2.resize(rgb, (SIZE, SIZE), interpolation=cv2.INTER_AREA if max(rgb.shape) > SIZE else cv2.INTER_LINEAR)
        x = ((x.astype(np.float32) / 255 - MEAN) / STD).transpose(2, 0, 1)[None]
        y = self.session.run(None, {self.input: x})[-1][0, 0]
        return 1 / (1 + np.exp(-np.clip(y.astype(np.float32), -30, 30)))


class VisionSegmenter:
    """Hetzelfde op de Mac, met de onderwerpherkenning die in macOS zit. Die is daar veel sneller dan BiRefNet."""
    provider = "Vision"

    def __init__(self):
        import Quartz
        import Vision
        self.quartz, self.vision = Quartz, Vision

    def __call__(self, rgb: np.ndarray) -> np.ndarray:
        import objc
        with objc.autorelease_pool():
            return self._mask(np.dstack([rgb, np.full(rgb.shape[:2], 255, np.uint8)]))

    def _mask(self, rgba):
        q, v = self.quartz, self.vision
        h, w = rgba.shape[:2]
        data = q.CGDataProviderCreateWithCFData(rgba.tobytes())
        img = q.CGImageCreate(w, h, 8, 32, w * 4, q.CGColorSpaceCreateDeviceRGB(), q.kCGImageAlphaNoneSkipLast, data, None, False, q.kCGRenderingIntentDefault)
        job = v.VNGenerateForegroundInstanceMaskRequest.alloc().init()
        handler = v.VNImageRequestHandler.alloc().initWithCGImage_options_(img, {})
        ok, error = handler.performRequests_error_([job], None)
        if not ok:
            raise RuntimeError(str(error))
        found = job.results()
        if not found:
            return np.zeros((h, w), np.float32)
        buf, error = found[0].generateScaledMaskForImageForInstances_fromRequestHandler_error_(found[0].allInstances(), handler, None)
        if buf is None:
            raise RuntimeError(str(error))
        q.CVPixelBufferLockBaseAddress(buf, 1)
        try:
            H, W, row = q.CVPixelBufferGetHeight(buf), q.CVPixelBufferGetWidth(buf), q.CVPixelBufferGetBytesPerRow(buf)
            raw = q.CVPixelBufferGetBaseAddress(buf).as_buffer(H * row)
            return np.frombuffer(raw, np.float32).reshape(H, row // 4)[:, :W].copy()
        finally:
            q.CVPixelBufferUnlockBaseAddress(buf, 1)


def open_segmenter(model: Path):
    if sys.platform == "darwin":
        try:
            s = VisionSegmenter()
            s(np.zeros((256, 256, 3), np.uint8))          # meteen proberen: werkt het hier niet, dan BiRefNet
            return s
        except Exception as e:
            print("Vision werkt hier niet:", e, file=sys.stderr)
    return Segmenter(model)


def main_blob(mask: np.ndarray) -> np.ndarray:
    """Houd het grootste stuk over en vul de gaten, zodat er een rustig silhouet blijft."""
    m = mask.astype(np.uint8)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
    if n < 2:
        return m
    m = (lab == 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))).astype(np.uint8)
    contours, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    return cv2.drawContours(np.zeros_like(m), contours, -1, 1, cv2.FILLED)


def planes(small: np.ndarray) -> np.ndarray:
    """Zonder duidelijk onderwerp: het vlak dat het best als vorm te lezen is."""
    lab = cv2.cvtColor(cv2.pyrMeanShiftFiltering(small, 12, 28), cv2.COLOR_RGB2LAB)
    h, w = lab.shape[:2]
    best, score = None, -1.0
    border = np.zeros((h, w), bool)
    border[[0, -1], :] = border[:, [0, -1]] = True
    for channel in range(3):
        plane = lab[..., channel]
        if np.ptp(plane) < 12:
            continue
        _, on = cv2.threshold(plane, 0, 1, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        for m in (on, 1 - on):
            blob = main_blob(cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8)))
            area = blob.mean()
            if not 0.02 < area < 0.7:
                continue
            touch = blob[border].mean()
            ys, xs = np.nonzero(blob)
            centre = np.hypot(xs.mean() / w - 0.5, ys.mean() / h - 0.5)
            s = (1 - touch) * (1 - centre) * min(1.0, area / 0.12)
            if s > score:
                best, score = blob, s
    if best is None:  # egaal beeld: neem gewoon het midden
        best = cv2.ellipse(np.zeros((h, w), np.uint8), (w // 2, h // 2), (w // 4, h // 4), 0, 0, 360, 1, -1)
    return best


def find_shape(rgb_small: np.ndarray, prob: np.ndarray | None) -> tuple[np.ndarray, bool]:
    """Silhouet op werkformaat, en of er een duidelijk onderwerp was."""
    h, w = rgb_small.shape[:2]
    if prob is not None:
        m = main_blob(cv2.resize(prob, (w, h), interpolation=cv2.INTER_AREA) > 0.5)
        if 0.01 < m.mean() < 0.85:
            return m, True
    return planes(rgb_small), False
