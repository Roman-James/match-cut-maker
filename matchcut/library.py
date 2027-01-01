"""De verzameling beelden: inlezen, analyseren en het resultaat bewaren voor de volgende keer."""
from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np

from . import images, kinds, segment, shapes

HOME = Path.home() / ".matchcutmaker"
CACHE = HOME / "cache"
MIN_SIDE = 200
WORK, THUMB, PROXY = segment.MASK_SIDE, 320, 1280
CACHE_VERSION = 1
SPEED = HOME / "snelheid.json"          # hoe snel deze computer is, gemeten tijdens het werk
READERS = 6


@dataclass
class Item:
    id: str
    path: Path
    name: str
    known: bool = False                # al eerder bekeken, dus zo klaar
    on: bool = False
    pick: bool | None = None           # eigen keuze voor dit ene beeld, gaat voor de groep
    state: str = "wacht"               # wacht, klaar, fout
    note: str = ""
    w: int = 0
    h: int = 0
    hash: int = 0
    shape: shapes.Shape | None = None
    outline: list = field(default_factory=list)
    kind: dict = field(default_factory=dict)   # wat voor beeld het is, zie kinds.py


class Library:
    def __init__(self, model: Path, changed, judge: Path | None = None):
        """`changed(soort)` wordt aangeroepen als er iets te melden is: 'items' of 'klaar'."""
        self.model, self.changed = model, changed
        self.items: dict[str, Item] = {}
        self.lock = threading.RLock()
        self.pool = ThreadPoolExecutor(READERS)
        self.gpu: deque = deque()
        self.wake = threading.Condition()
        self.segmenter = None
        self.tried = False
        self.judge = kinds.Judge(judge)
        self.seg_lock = threading.Lock()
        self.times: deque = deque(maxlen=12)   # wanneer de laatste nieuwe beelden klaar waren
        self.speed = {"known": 0.02}           # seconden per beeld
        self.provider = ""
        self.skipped = {"dubbel": 0, "klein": 0, "fout": 0}
        self.pending = 0
        self.round = 0
        CACHE.mkdir(parents=True, exist_ok=True)
        try:
            self.speed["photo"] = min(60.0, max(0.01, float(json.loads(SPEED.read_text("utf-8"))["photo"])))
        except (OSError, ValueError, KeyError, TypeError):
            pass
        threading.Thread(target=self._analyse, daemon=True).start()

    # Toevoegen --------------------------------------------------------------------------
    @staticmethod
    def find_files(folder: Path, progress=lambda n: None, stopped=lambda: False) -> list[Path]:
        """De beelden in een map. Staat er niets in de map zelf, dan die uit de submappen."""
        files: list[Path] = []
        for where, _, names in os.walk(folder):
            if stopped():
                return []
            files += [Path(where, n) for n in names if os.path.splitext(n)[1].lower() in images.EXTENSIONS]
            if files and Path(where) == folder:
                break
            progress(len(files))
        return sorted(files, key=lambda p: p.name.lower())

    @staticmethod
    def id_of(p: Path) -> str:
        st = p.stat()
        return hashlib.sha1(f"{p.resolve()}|{st.st_mtime_ns}|{st.st_size}".encode()).hexdigest()[:16]

    @staticmethod
    def is_known(id: str) -> bool:
        return (CACHE / f"{id}.npz").exists()

    def add(self, files: list[Path]) -> int:
        n = 0
        with self.lock:
            if not self.pending:
                self.times.clear()
            for p in files:
                try:
                    id = self.id_of(p)
                except OSError:            # intussen verplaatst of weggegooid
                    continue
                if id in self.items:
                    continue
                self.items[id] = Item(id, p.resolve(), p.name, self.is_known(id))
                self.pending += 1
                n += 1
                self.pool.submit(self._load, id, self.round)
        self.changed("items")
        return n

    def thumb(self, p: Path) -> bytes:
        f = CACHE / f"{self.id_of(p)}_t.jpg"
        return f.read_bytes() if f.exists() else images.jpeg(images.fit(images.read_rgb(p), THUMB), 85)

    # Tijd -------------------------------------------------------------------------------
    def rate(self) -> float | None:
        """Seconden per nieuw beeld: van de laatste paar, en anders van de vorige meting."""
        t = list(self.times)
        return (t[-1] - t[0]) / (len(t) - 1) if len(t) > 3 else self.speed.get("photo")

    def left(self, coming=0) -> float | None:
        """Hoeveel seconden het bekijken nog duurt, met `coming` beelden die nog binnen moeten komen."""
        with self.lock:
            wait = [i.known for i in self.items.values() if i.state == "wacht"]
            rate = self.rate()
        new = wait.count(False) + coming
        return None if new and rate is None else new * (rate or 0) + wait.count(True) * self.speed["known"]

    def _save_speed(self, photo: float):
        self.speed["photo"] = photo
        try:
            SPEED.write_text(json.dumps({"photo": round(photo, 4)}), "utf-8")
        except OSError:
            pass

    def measure(self, files: list[Path], stopped):
        """Bekijkt een paar beelden echt en houdt de tijd bij. Geeft na elk beeld het aantal tot nu toe."""
        read, look = [], []
        if not self.pending:
            self.times.clear()
        for p in files:
            if stopped():
                return
            if self.pending:               # er loopt al werk: dat geeft zelf een betere meting
                return
            try:
                it = Item(self.id_of(p), p.resolve(), p.name)
                t0 = time.perf_counter()
                got = self._prepare(it)
                t1 = time.perf_counter()
                if not got:
                    continue
                self._look(it, *got)
            except Exception:
                continue
            read.append(t1 - t0)
            look.append(time.perf_counter() - t1)
            # Het eerste beeld telt niet mee als er meer zijn: dan start het model nog op.
            typical = lambda v: float(np.median(v[1:] if len(v) > 1 else v))
            if len(read) > 1 or len(files) == 1:
                self._save_speed(max(typical(look), typical(read) / READERS * 1.5))
            yield len(read)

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
            got = self._prepare(it)
            if not got:
                return self._skip(it, "klein", round_)
            small, net = got
        except Exception:
            return self._skip(it, "fout", round_)
        with self.wake:
            while len(self.gpu) > 16:      # niet verder vooruit lezen dan nodig, dat scheelt geheugen
                self.wake.wait(1)
            self.gpu.append((it, small, net, round_))
            self.wake.notify_all()

    def _prepare(self, it):
        """Leest een beeld en bewaart de verkleinde versies. Geeft None als het te klein is."""
        rgb = images.read_rgb(it.path)
        it.h, it.w = rgb.shape[:2]
        if min(it.w, it.h) < MIN_SIDE:
            return None
        small = images.fit(rgb, WORK)
        self._judge(it, rgb)
        it.hash = images.dhash(small)
        (CACHE / f"{it.id}_t.jpg").write_bytes(images.jpeg(images.fit(rgb, THUMB), 85))
        (CACHE / f"{it.id}_p.jpg").write_bytes(images.jpeg(images.fit(rgb, PROXY), 88))
        return small, cv2.resize(rgb, (segment.SIZE, segment.SIZE), interpolation=cv2.INTER_AREA if max(it.w, it.h) > segment.SIZE else cv2.INTER_LINEAR)

    def _judge(self, it, rgb=None):
        """Bepaalt voor de filters wat voor beeld het is. Ook dat wordt bewaard."""
        f = CACHE / f"{it.id}_k.json"
        try:
            it.kind = json.loads(f.read_text("utf-8"))
            if it.kind["version"] == kinds.VERSION:
                return
        except (OSError, ValueError, KeyError, TypeError):
            pass
        if rgb is None:
            rgb = images.read_rgb(CACHE / f"{it.id}_p.jpg")
        it.kind = self.judge(images.fit(rgb, PROXY), it.name)
        f.write_text(json.dumps(it.kind), "utf-8")

    def _look(self, it, small, net):
        """Zoekt de hoofdvorm en bewaart het resultaat."""
        with self.seg_lock:
            if not self.tried:
                self.tried = True
                try:
                    self.segmenter = segment.open_segmenter(self.model)
                    self.provider = self.segmenter.provider
                except Exception as e:
                    self.provider = f"geen model: {e}"
            try:
                prob = self.segmenter(net) if self.segmenter else None
            except Exception:
                prob = None
        mask, clear = segment.find_shape(small, prob)
        gray = cv2.cvtColor(small, cv2.COLOR_RGB2GRAY)
        self._finish(it, mask, gray, clear)
        if prob is not None:
            np.savez_compressed(CACHE / f"{it.id}.npz", version=CACHE_VERSION, w=it.w, h=it.h, hash=np.uint64(it.hash), mask=mask, gray=gray, clear=clear)

    def _restore(self, it, store) -> bool:
        if not store.exists() or not (CACHE / f"{it.id}_p.jpg").exists() or not (CACHE / f"{it.id}_t.jpg").exists():
            return False
        try:
            with np.load(store) as z:
                if int(z["version"]) != CACHE_VERSION:
                    return False
                it.w, it.h, it.hash = int(z["w"]), int(z["h"]), int(z["hash"])
                self._finish(it, z["mask"], z["gray"], bool(z["clear"]))
            self._judge(it)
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
        if not self.pending and len(self.times) > 5:
            self._save_speed(self.rate())
        self.changed("items" if self.pending else "klaar")

    def _analyse(self):
        """Eén draad voor de videokaart; het inlezen gebeurt ernaast."""
        while True:
            with self.wake:
                while not self.gpu:
                    self.wake.wait()
                it, small, net, round_ = self.gpu.popleft()
                self.wake.notify_all()
            if round_ != self.round:
                continue
            try:
                self._look(it, small, net)
            except Exception:
                self._skip(it, "fout", round_)
                continue
            self.times.append(time.monotonic())
            self._ready(it, round_)

    # Opvragen ---------------------------------------------------------------------------
    def ready(self) -> list[Item]:
        with self.lock:
            return [i for i in self.items.values() if i.state == "klaar"]
