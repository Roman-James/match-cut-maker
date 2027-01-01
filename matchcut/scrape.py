"""Beelden van een webpagina halen, met de browser die al op de computer staat."""
from __future__ import annotations

import hashlib
import html
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import unquote, urljoin, urlparse

MAX_IMAGES, MAX_BYTES = 200, 40_000_000
JUNK = re.compile(r"(logo|icon|sprite|avatar|button|badge|favicon|pixel|spacer|emoji|captcha|tracking)", re.I)
PICTURE = re.compile(r"/(?![^/]*:)[^/]+\.(jpe?g|png|webp|avif)$", re.I)      # echt een bestand, geen pagina als 'File:naam.jpg'
KIND = {b"\xff\xd8": ".jpg", b"\x89P": ".png", b"GI": ".gif", b"BM": ".bmp"}

FIND = r"""() => {
  const out = [];
  const best = (s) => { let u = null, m = 0; for (const p of (s || '').split(/,\s+/)) { const [a, d] = p.trim().split(/\s+/), v = parseFloat(d) || 1; if (a && v > m) { m = v; u = a } } return u };
  const file = /\.(jpe?g|png|webp|avif|bmp|tiff?)(\?|$)/i;
  document.querySelectorAll('img').forEach(i => {
    if (i.closest('header nav, footer')) return;
    const a = i.closest('a'), r = i.getBoundingClientRect(), w = i.naturalWidth || r.width, h = i.naturalHeight || r.height;
    const set = [...(i.closest('picture')?.querySelectorAll('source') || [])].map(s => best(s.srcset)).find(Boolean);
    const alt = [];
    if (a && file.test(a.pathname)) alt.push(a.href);
    for (const u of [best(i.srcset), i.dataset.src, i.dataset.original, i.dataset.lazySrc, set, i.currentSrc, i.src]) if (u) alt.push(u);
    const urls = [];
    for (const u of alt) try { const x = new URL(u, document.baseURI).href; if (/^https?:/.test(x) && !urls.includes(x)) urls.push(x) } catch (e) {}
    if (urls.length) out.push({urls, w, h, k: 'img'});
  });
  document.querySelectorAll('meta[property="og:image"]').forEach(m => { try { out.push({urls: [new URL(m.content, document.baseURI).href], w: 0, h: 0, k: 'meta'}) } catch (e) {} });
  document.querySelectorAll('a[href]').forEach(a => { if (file.test(a.pathname) && !a.querySelector('img')) out.push({urls: [a.href], w: 0, h: 0, k: 'link'}) });
  document.querySelectorAll('body *').forEach(e => { const b = getComputedStyle(e).backgroundImage, m = b && b.match(/url\(["']?(http[^"')]+)/), r = m && e.getBoundingClientRect(); if (m && r.width >= 200 && r.height >= 200) out.push({urls: [m[1]], w: r.width, h: r.height, k: 'css'}) });
  return out;
}"""


NOTHING = "De beelden op deze pagina konden niet worden opgehaald. Sla ze zelf op in een map en kies die map."


class ScrapeError(Exception):
    """Fout met een tekst die de gebruiker mag zien."""


def launch(p):
    for channel in ((None, "chrome", "msedge") if sys.platform == "darwin" else ("msedge", "chrome", None)):    # de Mac-app heeft er zelf een bij zich
        try:
            return p.chromium.launch(channel=channel, headless=True)
        except Exception:
            continue
    raise ScrapeError("Er is geen Edge of Chrome gevonden om de website mee te openen.")


def pick(found: list[dict]) -> list[list[str]]:
    seen, out = set(), []
    for f in found:
        if f["w"] and f["h"] and (min(f["w"], f["h"]) < 100 or max(f["w"], f["h"]) / min(f["w"], f["h"]) > 4):
            continue                   # knoppen, balken en stippen
        urls = [u for u in f["urls"] if not urlparse(u).path.lower().endswith(".svg")]
        if not urls or JUNK.search(unquote(urlparse(urls[0]).path).rsplit("/", 1)[-1]):
            continue
        if any(u in seen for u in urls):
            continue
        seen.update(urls)
        out.append(urls)
    return out


def larger(u: str) -> list[str]:
    """Bekende verkleinde versies: probeer eerst het grotere beeld, anders het gevonden beeld."""
    out = []
    press = re.sub(r"-\d{2,4}x\d{2,4}(\.\w+)$", r"\1", u)
    if press != u and "/wp-content/" in u:
        out.append(press)
    return out + [u]


def key(u: str) -> str:
    return hashlib.sha1(u.encode()).hexdigest()[:6]


class Page:
    """De gevonden beelden van een pagina. `todo` heeft per beeld een rij links, de beste eerst."""

    def __init__(self, url, host, folder, agent, todo):
        self.url, self.host, self.folder, self.agent, self.todo = url, host, folder, agent, todo
        self.saved = {f.stem[-6:]: f for f in folder.iterdir() if f.suffix != ".part"}
        self.hurry = self.stop = 0.0
        self.busy = threading.Lock()

    def local(self, urls) -> Path | None:
        return next((self.saved[k] for u in urls for v in larger(u) if (k := key(v)) in self.saved), None)

    def fetch(self, todo, progress, found, stopped=lambda: False) -> int:
        """Haalt beelden op, meldt hoeveel er geweest zijn en geeft elk bestand door. Geeft het aantal gelukte terug."""
        good = 0
        with self.busy, ThreadPoolExecutor(4) as ex:
            self.hurry = time.monotonic() + 25     # daarna geen extra pagina's meer openen voor grotere beelden
            self.stop = time.monotonic() + 60 + 5 * len(todo)
            for n, f in enumerate((j.result() for j in as_completed([ex.submit(self.load, t, stopped) for t in todo])), 1):
                progress(n)
                if f and not stopped():
                    good += 1
                    found(f)
        return good

    def _get(self, u, stopped, patient=True):
        if urlparse(u).scheme not in ("http", "https"):
            return None
        req = urllib.request.Request(u, headers={"User-Agent": self.agent, "Referer": self.url, "Accept": "image/*"})
        for _ in range(4 if patient else 1):
            if stopped() or time.monotonic() > self.stop:
                return None
            try:
                with urllib.request.urlopen(req, timeout=20) as r:
                    return r.read(MAX_BYTES + 1)
            except urllib.error.HTTPError as e:
                if e.code not in (429, 503):       # te druk: even wachten zoals de site vraagt
                    return None
                if not patient:                    # de site vindt de extra pagina's te veel: ermee ophouden
                    self.hurry = 0
                    return None
                wait = e.headers.get("Retry-After", "")
                time.sleep(min(10, max(1, int(wait))) if wait.isdigit() else 2)
            except Exception:
                return None
        return None

    def load(self, urls, stopped) -> Path | None:
        """Haalt één beeld op, of neemt het bestand van een vorige keer."""
        if f := self.local(urls):
            return f
        tries = [v for u in urls for v in larger(u)]
        for n, u in enumerate(tries):
            last = n == len(tries) - 1
            if not last and time.monotonic() > self.hurry and not PICTURE.search(urlparse(u).path):
                continue
            data = self._get(u, stopped, last)
            if data and re.match(rb"\s*<(!doctype|html)", data[:200], re.I):
                # link naar de pagina van een beeld: neem het grote beeld dat die pagina zelf aanwijst
                m = re.search(rb'<meta[^>]+property="og:image"[^>]+content="([^"]+)"', data)
                data = self._get(urljoin(u, html.unescape(m[1].decode("utf-8", "replace"))), stopped) if m else None
            if data is None:
                continue
            ext = KIND.get(data[:2]) or (".webp" if data[8:12] == b"WEBP" else ".avif" if data[4:8] == b"ftyp" else None)
            if not ext or len(data) > MAX_BYTES or len(data) < 3000:
                continue
            stem = re.sub(r"[^\w-]+", "_", unquote(urlparse(u).path).rsplit("/", 1)[-1].rsplit(".", 1)[0])[:40] or "beeld"
            f = self.folder / f"{stem}_{key(u)}{ext}"
            f.write_bytes(data)
            self.saved[key(u)] = f
            return f
        return None


def find(url: str, home: Path, progress, stopped=lambda: False) -> Page | None:
    """Zoekt welke beelden er op een pagina staan, zonder ze op te halen. Geeft None na stoppen."""
    from playwright.sync_api import Error, sync_playwright
    url = url.strip()
    if not re.match(r"^[a-z][a-z0-9+.-]*:", url, re.I):
        url = "https://" + url
    host = urlparse(url).hostname
    if urlparse(url).scheme not in ("http", "https") or not host:
        raise ScrapeError("Dit is geen geldige link.")
    folder = home / "web" / f"{re.sub(r'[^a-z0-9.-]', '', host.lower())}_{hashlib.sha1(url.encode()).hexdigest()[:8]}"
    folder.mkdir(parents=True, exist_ok=True)
    progress("Pagina openen...")
    with sync_playwright() as p:
        browser = launch(p)
        try:
            page = browser.new_page(viewport={"width": 1400, "height": 1000})
            try:
                res = page.goto(url, wait_until="domcontentloaded", timeout=30000)
            except Error as e:
                if "Download is starting" in str(e) or "ERR_ABORTED" in str(e):
                    res = None
                else:
                    raise ScrapeError("De pagina kon niet worden geopend. Klopt de link?") from e
            if res and res.status in (401, 403, 407, 429, 503):
                raise ScrapeError("Deze site laat automatisch ophalen niet toe. Sla de beelden zelf op in een map en kies die map.")
            if res and res.status >= 400:
                raise ScrapeError(f"De pagina bestaat niet of werkt niet (fout {res.status}).")
            if res is None or "image/" in res.headers.get("content-type", ""):
                todo = [[url]]
            else:
                height = 0
                for n in range(25):        # naar beneden bladeren, zodat ook late beelden laden
                    if stopped():
                        return None
                    page.mouse.wheel(0, 1600)
                    page.wait_for_timeout(250)
                    y, new = page.evaluate("[scrollY + innerHeight, document.documentElement.scrollHeight]")
                    if y >= new - 5 and new == height:
                        break
                    height = new
                    progress(f"Pagina doorzoeken... ({n + 1})")
                todo = pick(page.evaluate(FIND))[:MAX_IMAGES]
            agent = page.evaluate("navigator.userAgent")
        finally:
            browser.close()
    if not todo:
        raise ScrapeError("Op deze pagina staan geen bruikbare beelden.")
    return Page(url, host, folder, agent, todo)
