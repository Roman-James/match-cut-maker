"""Match cut maker: start het venster, de analyse en het live beeld, en verbindt ze met elkaar."""
from __future__ import annotations

import argparse
import asyncio
import json
import multiprocessing as mp
import os
import secrets
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from . import engine, kinds, library, scrape, shapes
from .preview import Preview

ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
UI = ROOT / "matchcut" / "ui"
MODEL = ROOT / "models" / "birefnet_lite_fp16.onnx"
JUDGE = ROOT / "models" / "clip_vision_int8.onnx"
SIDE = (240, 7680)                     # kleinste en grootste breedte of hoogte
SETTINGS = library.HOME / "instellingen.json"
MIRROR = 0.6                           # deel van het beeld dat gespiegeld mag worden


def load_settings() -> dict:
    """Kleur en taal van de vorige keer. De eerste keer: wit, en Nederlands als de computer dat ook is."""
    import locale
    region = locale.getlocale()[0] or ""
    if sys.platform == "win32":
        import ctypes
        name = ctypes.create_unicode_buffer(85)
        ctypes.windll.kernel32.GetUserDefaultLocaleName(name, 85)
        region = name.value
    elif sys.platform == "darwin":         # een app uit de Finder krijgt geen taal mee in de omgeving
        import Foundation
        region = str((Foundation.NSLocale.preferredLanguages() or [region])[0])
    look = {"dark": False, "lang": "nl" if region.lower().startswith(("nl", "dutch")) else "en",
            "filters": dict(kinds.FILTERS)}
    try:
        saved = json.loads(SETTINGS.read_text("utf-8"))
        look["dark"] = bool(saved.get("dark"))
        if saved.get("lang") in ("nl", "en"):
            look["lang"] = saved["lang"]
        for k, v in (saved.get("filters") or {}).items():
            if k in kinds.FILTERS:
                look["filters"][k] = bool(v)
    except (OSError, ValueError, AttributeError):
        pass
    return look


class App:
    def __init__(self):
        self.token = secrets.token_urlsafe(24)
        self.loop = asyncio.new_event_loop()
        self.sockets: set = set()
        self.live = {"play": False, "tempo": 2, "align": 100, "dim": 0, "limit": 75, "balance": 20, "size": [1440, 1080], "mirror": False,
                     "share": False, "share_error": None, "window": False, "recording": False, "saving": False,
                     "saved": None, "record_error": None, "current": None, "web": None, "web_error": None, "folder_error": None,
                     "share_name": "Syphon" if sys.platform == "darwin" else "Spout", "arranging": False, "fatal": None, "full": False, "mac": sys.platform == "darwin"}
        self.live |= load_settings()
        self.reasons: dict[str, str] = {}  # beelden die een filter weglaat, met de reden
        self.stats: dict = {}
        self.sequence: list[dict] = []
        self.dropped: list[str] = []
        self.manual: list[str] | None = None
        self.sim_ids: list[str] = []
        self.was_max = False
        self.sim = None
        self.sim_lock = threading.Lock()
        self.groups: list[dict] = []
        self.kind_count: dict[str, int] = {}   # hoeveel beelden elk filter herkent
        self.match: dict[str, int] = {}    # hoeveel procent elk beeld op zijn voorbeeld lijkt
        self.wanted: set[str] | None = None    # beelden uit de gekozen groepen; None is steeds de grootste groep
        self.web_round = 0
        self.preview: Preview | None = None
        self.coming = 0                    # beelden die nog van een website moeten komen
        self.fetch_time = 0.0
        self.dirty = threading.Event()
        self.items_dirty = threading.Event()
        self.worker = ThreadPoolExecutor(6)
        self.window = None
        self.library = library.Library(MODEL, self.library_changed, JUDGE)
        ctx = mp.get_context("spawn")
        self.pipe, child = ctx.Pipe()
        self.pipe_lock = threading.Lock()
        self.engine = ctx.Process(target=engine.run, args=(child,), daemon=False)
        self.engine.start()
        child.close()
        self.to_engine(size=self.live["size"], tempo=2, align=1.0)
        for f in (self.listen, self.arrange_loop, self.items_loop):
            threading.Thread(target=f, daemon=True).start()

    # Berichten --------------------------------------------------------------------------
    def to_engine(self, **c):
        with self.pipe_lock:
            try:
                self.pipe.send(c)
            except OSError:
                pass

    def push(self, kind: str, data):
        text = json.dumps({"kind": kind, "data": data}, separators=(",", ":"))
        async def go():
            for ws in list(self.sockets):
                try:
                    await ws.send_str(text)
                except Exception:
                    self.sockets.discard(ws)
        if self.loop.is_running():
            asyncio.run_coroutine_threadsafe(go(), self.loop)

    def set(self, **kw):
        self.live.update(kw)
        self.push("live", kw)

    def listen(self):
        """Wat het live beeld terugmeldt."""
        while True:
            try:
                m = self.pipe.recv()
            except (EOFError, OSError):
                if not self.live["fatal"]:
                    self.set(fatal="Het live beeld is gestopt. Start de app opnieuw.", play=False)
                return
            if "cut" in m:
                self.live["current"] = m["cut"]
                self.push("cut", m["cut"])
            elif "stats" in m:
                self.stats = m["stats"]
                self.push("stats", m["stats"])
            elif "toggle" in m:
                self.play(not self.live["play"])
            elif "bad" in m:
                pass                   # een beeld dat intussen weg is wordt gewoon overgeslagen
            else:
                m.pop("frames", None)
                if m.get("recording") or m.get("record_error") or m.get("saved"):
                    m.setdefault("saving", False)
                    m.setdefault("record_error", None)
                m.pop("path", None)
                self.set(**m)

    # Beelden ----------------------------------------------------------------------------
    def library_changed(self, what):
        self.items_dirty.set()
        if what == "klaar":
            self.dirty.set()

    def items_loop(self):
        while True:
            self.items_dirty.wait()
            self.items_dirty.clear()
            self.push("items", self.items())
            time.sleep(0.2)

    def items(self):
        lib = self.library
        with lib.lock:
            return {"items": [[i.id, i.name, i.on, i.state, self.match.get(i.id), bool(i.shape and i.shape.clear), self.reasons.get(i.id)] for i in lib.items.values()], "pending": lib.pending,
                    "skipped": lib.skipped, "coming": self.coming, "left": self.left(), "dropped": self.dropped, "groups": self.groups, "kinds": self.kind_count}

    def left(self):
        """Hoeveel seconden het nog duurt. Ophalen en bekijken gaan tegelijk, dus de langste telt."""
        look = self.library.left(self.coming)
        return None if look is None else round(max(look, self.coming * self.fetch_time), 1)

    def fullscreen(self, on):
        """Een gemaximaliseerd venster eerst herstellen, anders is het na volledig scherm zijn gewone maat kwijt."""
        if sys.platform == "darwin":       # de groene knop kan het venster al groot of klein hebben gemaakt
            from PyObjCTools import AppHelper
            win = self.window.native
            def turn():
                if bool(win.styleMask() & 1 << 14) != on:
                    win.setCollectionBehavior_(1 << 7)
                    win.toggleFullScreen_(None)
            AppHelper.callAfter(turn)
            return
        if on:
            self.was_max = sys.platform == "win32" and str(self.window.native.WindowState) == "Maximized"
            if self.was_max:
                self.window.restore()
        self.window.toggle_fullscreen()
        if not on and self.was_max:
            self.window.maximize()

    def arrange_loop(self):
        while True:
            self.dirty.wait()
            time.sleep(0.03)               # snelle schuifbewegingen samennemen
            self.dirty.clear()
            if self.library.pending:
                continue
            self.set(arranging=True)
            try:
                self.regroup()
                self.arrange()
            except Exception:
                import traceback
                traceback.print_exc()
            self.set(arranging=False)

    def similarity(self, items):
        ids = [i.id for i in items]
        with self.sim_lock:
            if ids != self.sim_ids:
                self.sim, self.sim_ids = shapes.shape_similarity([i.shape for i in items]) if items else None, ids
            return self.sim

    def regroup(self):
        """Verdeel de beelden in vormgroepen en zet aan wat bij een gekozen groep hoort."""
        ready = self.library.ready()
        self.kind_count = {k: sum(kinds.matches(i.kind, k) for i in ready) for k in kinds.FILTERS}
        self.reasons = {i.id: why for i in ready if i.pick is not True and (why := kinds.reason(i.kind, self.live["filters"]))}
        for i in ready:
            if i.id in self.reasons:
                i.on = False
        ready = self.usable()
        if not ready:
            self.groups, self.match = [], {}
            self.items_dirty.set()
            return
        sim = self.similarity(ready)
        found = shapes.groups(sim, np.array([i.shape.clear for i in ready]), self.live["limit"] / 100)
        heads = [h for h, _ in found]
        group, match, on = [], {}, set()
        for n, (h, members) in enumerate(found):
            ids = [ready[m].id for m in members]
            if self.wanted is None:
                chosen = n == 0
            else:
                chosen = 2 * len(self.wanted.intersection(ids)) >= len(ids)
            on |= set(ids) if chosen else set()
            match |= {ready[m].id: int(100 * sim[m, h]) for m in members}
            o = np.array(ready[h].outline)
            o = (o - (o.min(0) + o.max(0)) / 2) / np.ptp(o, axis=0).max() * 100
            group.append({"id": ready[h].id, "ids": ids, "on": chosen, "word": shapes.describe(ready[h].shape), "outline": np.round(o, 1).tolist()})
        for m, i in enumerate(ready):
            if i.id not in match and heads:
                match[i.id] = int(100 * sim[m, heads].max())
            i.on = i.id in on if i.pick is None else i.pick
        self.groups, self.match = group, match
        self.items_dirty.set()

    def usable(self):
        return [i for i in self.library.ready() if i.id not in self.reasons]

    def arrange(self):
        ready = self.usable()
        sim = self.similarity(ready)
        pos = [n for n, i in enumerate(ready) if i.on]
        use = [ready[n] for n in pos]
        W, H = self.live["size"]
        r = shapes.arrange([i.shape for i in use], W, H, self.live["balance"] / 100, self.manual,
                           sim[np.ix_(pos, pos)] if use else None, MIRROR if self.live["mirror"] else 0.0)
        by = {i.id: i for i in use}
        self.dropped = r["dropped"]
        self.sequence = [{"id": id, "name": by[id].name, "w": by[id].w, "h": by[id].h, "exact": r["poses"][id].tolist(),
                          "origin": shapes.cover(by[id].shape, W, H).tolist(), "outline": by[id].outline} for id in r["order"]]
        self.to_engine(size=(W, H), sequence=[{k: v for k, v in s.items() if k not in ("outline", "name")} | {"path": str(by[s["id"]].path), "glow": str(library.CACHE / f"{s['id']}_m.png")} for s in self.sequence])
        self.push("sequence", self.seq())
        self.items_dirty.set()

    def seq(self):
        return {"size": self.live["size"], "list": self.sequence}

    # Opdrachten uit de UI -----------------------------------------------------------------
    def play(self, on):
        self.to_engine(play=on)
        self.set(play=on)

    def command(self, c: dict):
        do, v = c.get("do"), c.get("v")
        lib = self.library
        if do == "play":
            self.play(bool(v))
        elif do == "tempo":
            self.live["tempo"] = min(12, max(1, int(v)))
            self.to_engine(tempo=self.live["tempo"])
        elif do == "align":
            self.live["align"] = min(100, max(0, int(v)))
            self.to_engine(align=self.live["align"] / 100)
        elif do == "dim":
            self.live["dim"] = min(100, max(0, int(v)))
            self.to_engine(dim=self.live["dim"] / 100)
        elif do == "limit":
            self.live["limit"] = min(95, max(50, int(v)))
            self.changed_choice()
        elif do == "balance":
            self.live["balance"], self.manual = min(100, max(0, int(v))), None
            self.dirty.set()
        elif do == "mirror":
            self.set(mirror=bool(v))
            self.dirty.set()
        elif do == "size" and not self.live["recording"]:
            self.set(size=[min(SIDE[1], max(SIDE[0], int(x) // 2 * 2)) for x in v[:2]])   # video wil even maten
            self.dirty.set()
        elif do == "dark":
            self.set(dark=bool(v))
            self.save_settings()
            self.worker.submit(self.title_bar)
        elif do == "lang" and v in ("nl", "en"):
            self.set(lang=v)
            self.save_settings()
        elif do == "filter" and c.get("id") in kinds.FILTERS:
            self.set(filters=self.live["filters"] | {c["id"]: bool(v)})
            self.save_settings()
            self.changed_choice()
        elif do == "step":
            self.play(False)
            self.to_engine(step=1 if v > 0 else -1)
        elif do == "go":
            self.play(False)
            self.to_engine(go=str(v))
        elif do == "order":
            known = {s["id"] for s in self.sequence}
            self.manual = [i for i in v if i in known]
            self.dirty.set()
        elif do in ("share", "window"):
            self.to_engine(**{do: bool(v)})
        elif do == "record":
            if v and not self.live["recording"] and self.sequence:
                folder = Path.home() / ("Movies" if sys.platform == "darwin" else "Videos") / "Match cut maker"
                folder.mkdir(parents=True, exist_ok=True)
                self.set(saved=None, record_error=None, recording=True)
                self.to_engine(record=str(folder / time.strftime("matchcut_%Y-%m-%d_%H-%M-%S.mp4")))
            elif not v:
                self.to_engine(record=None)
        elif do == "reveal" and self.live["saved"]:
            f = self.live["saved"]
            subprocess.Popen(["explorer", "/select,", os.path.normpath(f)] if sys.platform == "win32" else ["open", "-R", f])
        elif do == "on":
            with lib.lock:
                if c["id"] in lib.items:
                    lib.items[c["id"]].pick = bool(v)
            self.changed_choice()
        elif do == "group":
            ids = next((set(g["ids"]) for g in self.groups if g["id"] == c["id"]), set())
            on = set().union(*(g["ids"] for g in self.groups if g["on"]))
            self.wanted = on | ids if v else on - ids
            self.changed_choice(ids)
        elif do == "best":
            self.wanted = None
            self.changed_choice(lib.items)
        elif do == "all":
            self.wanted = {id for g in self.groups for id in g["ids"]} if v else set()
            self.changed_choice(lib.items)
        elif do == "clear":
            self.web_round += 1
            self.coming = 0
            self.manual = self.wanted = None
            self.set(web=None, web_error=None, folder_error=None)
            lib.clear()
        elif do == "fullscreen" and self.window:
            on = not self.live["full"] if v is None else bool(v)
            if on != self.live["full"]:
                self.set(full=on)
                self.worker.submit(self.fullscreen, on)
        elif do == "folder":
            self.worker.submit(self.pick_folder)
        elif do == "web" and str(v).strip():
            self.web_round += 1
            threading.Thread(target=self.fetch, args=(str(v).strip(), self.web_round), daemon=True).start()
        elif do == "web_stop":
            self.web_round += 1
            self.coming = 0
            self.set(web=None)
            self.items_dirty.set()
        elif do == "take" and self.preview:
            self.preview.take = max(1, min(len(self.preview.entries), int(v)))
            self.show_preview()
        elif do == "begin" and self.preview and not self.preview.text:
            self.begin(self.close_preview())
        elif do == "cancel":
            self.close_preview()

    def save_settings(self):
        SETTINGS.write_text(json.dumps({k: self.live[k] for k in ("dark", "lang", "filters")}), "utf-8")

    def title_bar(self):
        """Laat de titelbalk meekleuren."""
        if sys.platform == "darwin" and self.window:
            import AppKit
            from PyObjCTools import AppHelper
            look = AppKit.NSAppearance.appearanceNamed_("NSAppearanceNameDarkAqua" if self.live["dark"] else "NSAppearanceNameAqua")
            AppHelper.callAfter(self.window.native.setAppearance_, look)
            return
        if sys.platform != "win32" or not self.window:
            return
        import ctypes
        on = ctypes.c_int(self.live["dark"])
        ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(self.window.native.Handle.ToInt64()), 20, ctypes.byref(on), 4)

    def changed_choice(self, forget=()):
        """Pas een keuze meteen toe. Van beelden in `forget` vervalt de losse keuze."""
        with self.library.lock:
            for id in forget:
                if id in self.library.items:
                    self.library.items[id].pick = None
        if not self.library.pending:
            self.regroup()
        self.dirty.set()

    def pick_folder(self):
        import webview
        kind = getattr(webview, "FileDialog", None)
        found = self.window.create_file_dialog(kind.FOLDER if kind else webview.FOLDER_DIALOG)
        if found:
            self.open_paths([found if isinstance(found, str) else found[0]])

    def open_paths(self, paths, ask=True):
        """Een map krijgt eerst een voorbeeld; een paar losse beelden gaan meteen de lijst in."""
        from .images import EXTENSIONS
        paths = [Path(p) for p in paths]
        folders = [p for p in paths if p.is_dir()]
        files = [p for p in paths if p.suffix.lower() in EXTENSIONS and p.is_file()]
        ask = ask and (bool(folders) or len(files) > 20)
        view = None
        if ask:
            view = self.open_preview(Preview(self.library, str(folders[0]) if len(folders) == 1 and not files else "", self.show_preview))
        last = [0.0]
        def progress(n):
            if view and time.monotonic() > last[0] + 0.2:
                last[0] = time.monotonic()
                view.text = f"Map doorzoeken... ({n})"
                view.changed()
        for p in folders:
            files += self.library.find_files(p, progress, lambda: bool(view and view.stopped))
        self.set(web_error=None, folder_error=None if files or view and view.stopped else "In deze map staan geen beelden.")
        if not view:
            self.manual = None
            self.library.add(files)
            return
        if view.stopped:
            return
        view.fill(files)
        if not view.entries:
            self.close_preview()
            if files:
                self.set(folder_error="Deze beelden staan al in de lijst.")
            return
        self.show_preview()
        view.measure()

    # Voorbeeld ----------------------------------------------------------------------------
    def open_preview(self, view: Preview) -> Preview:
        self.close_preview()
        self.preview = view
        view.changed = lambda: self.preview is view and self.show_preview()
        self.show_preview()
        return view

    def close_preview(self) -> Preview | None:
        view, self.preview = self.preview, None
        if view:
            view.stopped = True
        self.show_preview()
        return view

    def show_preview(self):
        view = self.preview
        self.push("preview", view.state() if view else None)

    def begin(self, view: Preview):
        chosen = [view.entries[i] for i in view.chosen()]
        self.manual = None
        if view.page:
            self.fetch_time = view.fetch_time or 0.0
            self.web_round += 1
            self.set(web=f"Beelden ophalen: 0 van {len(chosen)}", web_error=None)
            threading.Thread(target=self.fetch_page, args=(view.page, chosen, self.web_round), daemon=True).start()
        else:
            self.worker.submit(self.library.add, chosen)

    def web_work(self, round_, work):
        """Draait een stap voor een website en zet een fout netjes in beeld."""
        error = None
        try:
            work()
        except scrape.ScrapeError as e:
            error = str(e)
        except Exception:
            import traceback
            traceback.print_exc()
            error = "Het ophalen is mislukt."
        if round_ == self.web_round:
            self.coming = 0
            self.set(web=None, web_error=error)
            self.items_dirty.set()

    def fetch(self, url, round_):
        same = lambda: round_ == self.web_round
        self.set(web="Pagina openen...", web_error=None)
        def work():
            page = scrape.find(url, library.HOME, lambda t: same() and self.set(web=t), lambda: not same())
            if not page or not same():
                return
            view = Preview(self.library, url, self.show_preview, page)
            view.fill(page.todo)
            if not view.entries:
                raise scrape.ScrapeError("Deze beelden staan al in de lijst.")
            self.open_preview(view)
            self.worker.submit(self.measure_page, view)
        self.web_work(round_, work)

    def measure_page(self, view):
        view.measure()
        if self.preview is view and view.failed == len(view.entries):
            self.close_preview()
            self.set(web_error=scrape.NOTHING)

    def fetch_page(self, page, todo, round_):
        same = lambda: round_ == self.web_round
        self.coming = len(todo)
        start = time.monotonic()
        def progress(n):
            if same():
                self.coming = len(todo) - n
                if n > 3:
                    self.fetch_time = (time.monotonic() - start) / n
                self.set(web=f"Beelden ophalen: {n} van {len(todo)}")
        def work():
            if not page.fetch(todo, progress, lambda f: same() and self.library.add([f]), lambda: not same()):
                raise scrape.ScrapeError(scrape.NOTHING)
        self.web_work(round_, work)

    # Webserver, alleen bereikbaar vanaf deze computer en met de sleutel van deze sessie --------
    async def serve(self, ready):
        from aiohttp import WSMsgType, web

        @web.middleware
        async def guard(req, handler):
            own = {f"127.0.0.1:{self.port}"}
            if req.host not in own or not secrets.compare_digest(req.match_info.get("token", ""), self.token):
                raise web.HTTPForbidden()
            origin = req.headers.get("Origin")
            if origin and origin != f"http://127.0.0.1:{self.port}":
                raise web.HTTPForbidden()
            r = await handler(req)
            if not isinstance(r, web.WebSocketResponse):
                r.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self' ws://127.0.0.1:*"
                r.headers["Referrer-Policy"] = "no-referrer"
            return r

        async def file(req):
            name = req.match_info["name"] or "index.html"
            if name not in ("index.html", "app.js", "taal.js", "style.css", "logo.png"):
                raise web.HTTPNotFound()
            if name == "index.html":       # meteen in de goede kleur, zonder witte flits
                look = f'<html lang="{self.live["lang"]}" class="{"donker" if self.live["dark"] else ""}">'
                r = web.Response(text=(UI / name).read_text("utf-8").replace('<html lang="nl">', look), content_type="text/html")
            else:
                r = web.FileResponse(UI / name)
            r.headers["Cache-Control"] = "no-cache"
            return r

        async def image(req):
            id, kind = req.match_info["id"], req.match_info["kind"]
            f = library.CACHE / f"{id}_{kind}.{'png' if kind == 'm' else 'jpg'}"
            if id not in self.library.items or kind not in ("t", "p", "m") or not f.exists():
                raise web.HTTPNotFound()
            r = web.FileResponse(f)
            r.headers["Cache-Control"] = "max-age=86400"
            return r

        async def sample(req):
            """Een voorbeeldbeeld, klein gemaakt. Alleen beelden uit het open voorbeeld zijn op te vragen."""
            view, n = self.preview, int(req.match_info["n"])
            if not view or req.match_info["key"] != view.key or n >= len(view.samples):
                raise web.HTTPNotFound()
            try:
                data = await asyncio.get_running_loop().run_in_executor(self.worker, self.library.thumb, view.samples[n])
            except Exception:
                raise web.HTTPNotFound()
            return web.Response(body=data, content_type="image/jpeg", headers={"Cache-Control": "max-age=3600"})

        async def socket(req):
            ws = web.WebSocketResponse(heartbeat=20, max_msg_size=2 ** 22)
            await ws.prepare(req)
            for kind, data in (("live", self.live), ("items", self.items()), ("sequence", self.seq()), ("cut", self.live["current"]), ("preview", self.preview.state() if self.preview else None)):
                await ws.send_str(json.dumps({"kind": kind, "data": data}))
            self.sockets.add(ws)
            try:
                async for m in ws:
                    if m.type == WSMsgType.TEXT:
                        try:
                            self.command(json.loads(m.data))
                        except Exception:
                            import traceback
                            traceback.print_exc()
            finally:
                self.sockets.discard(ws)
            return ws

        app = web.Application(middlewares=[guard])
        app.router.add_get("/{token}/ws", socket)
        app.router.add_get("/{token}/img/{id}/{kind}", image)
        app.router.add_get("/{token}/voorbeeld/{key}/{n:[0-9]+}", sample)
        app.router.add_get("/{token}/{name:[a-z.]*}", file)
        runner = web.AppRunner(app, access_log=None)
        await runner.setup()
        site = web.TCPSite(runner, "127.0.0.1", 0)
        await site.start()
        self.port = site._server.sockets[0].getsockname()[1]
        self.url = f"http://127.0.0.1:{self.port}/{self.token}/"
        ready.set()

    def start_server(self):
        ready = threading.Event()
        def go():
            asyncio.set_event_loop(self.loop)
            self.loop.run_until_complete(self.serve(ready))
            self.loop.run_forever()
        threading.Thread(target=go, daemon=True).start()
        ready.wait(10)

    def close(self):
        self.to_engine(quit=True)
        self.engine.join(20)               # een lopende opname wordt eerst netjes afgemaakt
        if self.engine.is_alive():
            self.engine.terminate()


def main():
    args = argparse.ArgumentParser(description="Match cut maker")
    args.add_argument("map", nargs="?", help="map met beelden om meteen te openen")
    args.add_argument("--zonder-venster", action="store_true", help="alleen de server; print het adres (voor testen)")
    a = args.parse_args()
    app = App()
    app.start_server()
    if a.map:
        app.open_paths([a.map], ask=False)
    if a.zonder_venster:
        print(app.url, flush=True)
        try:
            sys.stdin.read()
        except KeyboardInterrupt:
            pass
    else:
        if sys.platform == "win32":        # eigen icoon in de taakbalk in plaats van dat van Python
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("MatchCutMaker")
        import webview
        from webview.dom import DOMEventHandler
        app.window = webview.create_window("Match cut maker", app.url, width=1300, height=860, min_size=(420, 480), background_color="#0b0b0b" if app.live["dark"] else "#ffffff")
        def dropped(e):
            files = [f.get("pywebviewFullPath") for f in e["dataTransfer"]["files"]]
            app.worker.submit(app.open_paths, [f for f in files if f])
        def bind():
            app.title_bar()
            app.window.dom.document.events.dragover += DOMEventHandler(lambda e: None, True, False, debounce=500)
            app.window.dom.document.events.drop += DOMEventHandler(dropped, True, False)
        webview.start(bind, icon=str(ROOT / "bouw" / "icoon.ico"))
    app.close()
    os._exit(0)
