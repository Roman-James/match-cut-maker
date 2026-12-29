"""De verzameling beelden: inlezen, analyseren en het resultaat bewaren voor de volgende keer."""
from __future__ import annotations

import hashlib
import threading
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np

from . import images, segment, shapes

HOME = Path.home() / ".matchcutmaker"
CACHE = HOME / "cache"
MIN_SIDE = 200
WORK, THUMB, PROXY = segment.MASK_SIDE, 320, 1280
CACHE_VERSION = 1


@dataclass
class Item:
    id: str
    path: Path
    name: str
    on: bool = False
    pick: bool | None = None           # eigen keuze voor dit ene beeld, gaat voor de groep
    state: str = "wacht"               # wacht, klaar, fout
    note: str = ""
    w: int = 0
    h: int = 0
    hash: int = 0
    shape: shapes.Shape | None = None
    outline: list = field(default_factory=list)


class Library:
    def __init__(self, model: Path, changed):
        """`changed(soort)` wordt aangeroepen als er iets te melden is: 'items' of 'klaar'."""
        self.model, self.changed = model, changed
        self.items: dict[str, Item] = {}
        self.lock = threading.RLock()
        self.pool = ThreadPoolExecutor(6)
        self.gpu: deque = deque()
        self.wake = threading.Condition()
        self.segmenter = None
        self.provider = ""
        self.skipped = {"dubbel": 0, "klein": 0, "fout": 0}
        self.pending = 0
        self.round = 0
        CACHE.mkdir(parents=True, exist_ok=True)
        threading.Thread(target=self._analyse, daemon=True).start()

    # Toevoegen --------------------------------------------------------------------------
    def add_folder(self, folder: Path) -> int:
        files = [p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in images.EXTENSIONS]
        if not files:                  # niets in de map zelf: kijk ook in de submappen
            files = [p for p in folder.rglob("*") if p.is_file() and p.suffix.lower() in images.EXTENSIONS]
        return self.add(sorted(files, key=lambda p: p.name.lower()))

    def add(self, files: list[Path]) -> int:
        n = 0
        with self.lock:
            for p in files:
                st = p.stat()
                id = hashlib.sha1(f"{p.resolve()}|{st.st_mtime_ns}|{st.st_size}".encode()).hexdigest()[:16]
                if id in self.items:
                    continue
                self.items[id] = Item(id, p.resolve(), p.name)
                self.pending += 1
                n += 1
                self.pool.submit(self._load, id, self.round)
        self.changed("items")
        return n

    def clear(self):
        with self.lock:
            self.items.clear()
            self.round += 1
            self.pending = 0
            self.skipped = dict.fromkeys(self.skipped, 0)
        self.changed("klaar")

    # Analyse ----------------------------------------------------------------------------
    def _load(self, id, round_):
        with self.lock:
            it = self.items.get(id) if round_ == self.round else None
        if not it:
            return
        store = CACHE / f"{id}.npz"
        try:
            if self._restore(it, store):
                return self._ready(it, round_)
            rgb = images.read_rgb(it.path)
            it.h, it.w = rgb.shape[:2]
            if min(it.w, it.h) < MIN_SIDE:
                return self._skip(it, "klein", round_)
            small = images.fit(rgb, WORK)
            it.hash = images.dhash(small)
            (CACHE / f"{id}_t.jpg").write_bytes(images.jpeg(images.fit(rgb, THUMB), 85))
            (CACHE / f"{id}_p.jpg").write_bytes(images.jpeg(images.fit(rgb, PROXY), 88))
            net = cv2.resize(rgb, (segment.SIZE, segment.SIZE), interpolation=cv2.INTER_AREA if max(it.w, it.h) > segment.SIZE else cv2.INTER_LINEAR)
        except Exception:
            return self._skip(it, "fout", round_)
        with self.wake:
            while len(self.gpu) > 16:      # niet verder vooruit lezen dan nodig, dat scheelt geheugen
                self.wake.wait(1)
            self.gpu.append((it, small, net, round_))
            self.wake.notify_all()

    def _restore(self, it, store) -> bool:
        if not store.exists() or not (CACHE / f"{it.id}_p.jpg").exists() or not (CACHE / f"{it.id}_t.jpg").exists():
            return False
        try:
            with np.load(store) as z:
                if int(z["version"]) != CACHE_VERSION:
                    return False
                it.w, it.h, it.hash = int(z["w"]), int(z["h"]), int(z["hash"])
                self._finish(it, z["mask"], z["gray"], bool(z["clear"]))
            return True
        except Exception:
            return False

    def _finish(self, it, mask, gray, clear):
        it.shape = shapes.make_shape(it.id, it.w, it.h, mask, gray, clear)
        glow = CACHE / f"{it.id}_m.png"
        if not glow.exists():          # zwart met doorzichtigheid, zodat de UI het zo over de foto kan leggen
            h = shapes.halo(mask)
            glow.write_bytes(cv2.imencode(".png", np.dstack([np.zeros((*h.shape, 3), np.uint8), 255 - h]))[1].tobytes())
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        c = cv2.approxPolyDP(max(contours, key=cv2.contourArea), 0.6, True)[:, 0].astype(float) + 0.5
        it.outline = np.round(c * [it.w / mask.shape[1], it.h / mask.shape[0]], 1).tolist()

    def _ready(self, it, round_):
        with self.lock:
            if round_ != self.round or it.id not in self.items:
                return
            ratio = it.w / it.h
            for o in self.items.values():
                if o is not it and o.state == "klaar" and (o.hash ^ it.hash).bit_count() <= 3 and abs(o.w / o.h - ratio) < 0.02 * ratio:
                    if np.abs(o.shape.gray.astype(int).mean() - it.shape.gray.astype(int).mean()) < 6:
                        return self._skip(it, "dubbel", round_)
            it.state = "klaar"
            self._count()

    def _skip(self, it, why, round_):
        with self.lock:
            if round_ != self.round:
                return
            self.items.pop(it.id, None)
            self.skipped[why] += 1
            self._count()

    def _count(self):
        self.pending -= 1
        self.changed("items" if self.pending else "klaar")

    def _analyse(self):
        """Eén draad voor de videokaart; het inlezen gebeurt ernaast."""
        tried = False
        while True:
            with self.wake:
                while not self.gpu:
                    self.wake.wait()
                it, small, net, round_ = self.gpu.popleft()
                self.wake.notify_all()
            if round_ != self.round:
                continue
            if not tried:
                tried = True
                try:
                    self.segmenter = segment.Segmenter(self.model)
                    self.provider = self.segmenter.provider
                except Exception as e:
                    self.provider = f"geen model: {e}"
            try:
                try:
                    prob = self.segmenter(net) if self.segmenter else None
                except Exception:
                    prob = None
                mask, clear = segment.find_shape(small, prob)
                gray = cv2.cvtColor(small, cv2.COLOR_RGB2GRAY)
                self._finish(it, mask, gray, clear)
                if prob is not None:
                    np.savez_compressed(CACHE / f"{it.id}.npz", version=CACHE_VERSION, w=it.w, h=it.h, hash=np.uint64(it.hash), mask=mask, gray=gray, clear=clear)
            except Exception:
                self._skip(it, "fout", round_)
                continue
            self._ready(it, round_)

    # Opvragen ---------------------------------------------------------------------------
    def ready(self) -> list[Item]:
        with self.lock:
            return [i for i in self.items.values() if i.state == "klaar"]
