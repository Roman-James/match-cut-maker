"""Voorbeeld van een map of website: wat zit erin en hoelang duurt het, voordat het echte werk begint.

De duur komt uit een meting: een paar beelden worden alvast bekeken. Dat werk wordt bewaard en hoeft niet nog eens.
"""
from __future__ import annotations

import time
from pathlib import Path

SHOW, MEASURE = 8, 5                   # aantal voorbeeldbeelden, en hoeveel daarvan de meting gebruikt
PATIENCE = 8                           # zo lang mag het meten ongeveer duren, in seconden


def spread(items: list, n: int) -> list:
    """`n` beelden, gelijk verdeeld over de hele lijst."""
    if n >= len(items):
        return list(items)
    if n < 2:
        return items[:n]
    return [items[int(i * (len(items) - 1) / (n - 1) + 0.5)] for i in range(n)]


class Preview:
    """`page` is er alleen bij een website; `entries` zijn dan nog links in plaats van bestanden."""

    def __init__(self, library, name: str, changed, page=None):
        self.library, self.name, self.changed, self.page = library, name, changed, page
        self.key = str(time.monotonic_ns())
        self.entries: list = []
        self.samples: list[Path] = []
        self.looked: list[Path] = []
        self.known: set[int] = set()       # plekken in `entries` die al eerder zijn bekeken
        self.local: set[int] = set()       # en die al zijn opgehaald
        self.take = self.present = self.failed = 0
        self.text: str | None = "Map doorzoeken..."
        self.measuring = False
        self.fetch_time = self.bytes_each = None
        self.stopped = False

    # Vullen -------------------------------------------------------------------------------
    def fill(self, entries: list):
        files = [self.page.local(e) for e in entries] if self.page else entries
        lib, keep = self.library, []
        for e, f in zip(entries, files):
            id = lib.id_of(f) if f else None
            if id and id in lib.items:
                self.present += 1
            else:
                keep.append((e, bool(f), bool(id and lib.is_known(id))))
        self.entries = [e for e, _, _ in keep]
        self.local = {i for i, k in enumerate(keep) if k[1]}
        self.known = {i for i, k in enumerate(keep) if k[2]}
        self.take, self.text, self.measuring = len(self.entries), None, True

    def measure(self):
        try:
            if self.page:
                self._fetch_samples()
            else:
                self.samples = spread(self.entries, SHOW)
            self.changed()
            new = [f for f in self.samples if not self.library.is_known(self.library.id_of(f))]
            if not self.page and len(new) < MEASURE:
                new = spread([e for i, e in enumerate(self.entries) if i not in self.known], MEASURE)
            self.looked = new[:MEASURE]
            end = time.monotonic() + PATIENCE
            for n in self.library.measure(self.looked, lambda: self.stopped):
                self._recount()
                self.changed()
                if n >= 2 and time.monotonic() > end:
                    break
        finally:
            self.measuring = False
            self._recount()
            self.changed()

    def _recount(self):
        """Wat voor de meting is bekeken, hoeft straks niet meer."""
        looked = set(self.samples) | set(self.looked)
        for i, e in enumerate(self.entries):
            if i not in self.known:
                f = self.page.local(e) if self.page else e
                if f in looked and self.library.is_known(self.library.id_of(f)):
                    self.known.add(i)

    def _fetch_samples(self):
        todo = spread(self.entries, SHOW)
        new = sum(not self.page.local(e) for e in todo)
        start = time.monotonic()
        def got(f):
            self.samples.append(f)
            self.changed()
        self.failed = len(todo) - self.page.fetch(todo, lambda n: None, got, lambda: self.stopped)
        if new:
            self.fetch_time = (time.monotonic() - start) / new
        self.samples = list(dict.fromkeys(self.samples))
        if self.samples:
            self.bytes_each = sum(f.stat().st_size for f in self.samples) / len(self.samples)
        self.local = {i for i, e in enumerate(self.entries) if self.page.local(e)}

    # Uitkomst -----------------------------------------------------------------------------
    def chosen(self) -> list[int]:
        return spread(list(range(len(self.entries))), self.take)

    def seconds(self, chosen) -> float | None:
        photo = self.library.rate()
        known = sum(i in self.known for i in chosen)
        look = (len(chosen) - known) * photo + known * self.library.speed["known"] if photo else None
        if known == len(chosen):
            look = known * self.library.speed["known"]
        away = sum(i not in self.local for i in chosen) if self.page else 0
        if look is None or away and self.fetch_time is None:
            return None
        return max(look, away * (self.fetch_time or 0))   # ophalen en bekijken gaan tegelijk

    def state(self) -> dict:
        chosen = self.chosen()
        away = sum(i not in self.local for i in chosen) if self.page else 0
        return {"key": self.key, "name": self.name, "web": bool(self.page), "text": self.text, "measuring": self.measuring,
                "total": len(self.entries), "take": len(chosen), "known": sum(i in self.known for i in chosen), "present": self.present,
                "bytes": round(away * self.bytes_each) if self.bytes_each else None, "away": away, "failed": self.failed,
                "seconds": self.seconds(chosen), "samples": len(self.samples)}
