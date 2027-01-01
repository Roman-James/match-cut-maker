"""Het live beeld. Draait in een eigen proces, zodat analyse en UI de cuts nooit ophouden.

Alles wordt in één textuur getekend. Die gaat naar Spout of Syphon, naar het losse venster en
naar de video. De beelden die eraan komen staan al klaar op de videokaart.
"""
from __future__ import annotations

import math
import sys
import threading
import time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np

FPS = 60
BUDGET = 3 * 1024 ** 3 if sys.platform == "win32" else 1536 * 1024 ** 2   # videogeheugen voor beelden
AHEAD = 32                                                                # beelden die vooruit geladen worden
MAX_SIDE = 8192

VERT = """#version 330
in vec2 p; out vec2 uv;
void main(){ uv = p; gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0); }"""

DRAW = """#version 330
uniform sampler2D tex; uniform sampler2D glow; uniform mat3x2 m; uniform float dim; in vec2 uv; out vec4 c;
void main(){  // buiten het beeld wordt het gespiegeld, met de helling van voor het spiegelen
  vec2 q = m * vec3(uv.x, 1.0 - uv.y, 1.0);
  c = vec4(textureGrad(tex, 1.0 - abs(mod(q, 2.0) - 1.0), dFdx(q), dFdy(q)).rgb, 1.0);
  vec2 inside = step(abs(q - 0.5), vec2(0.5));
  c.rgb *= 1.0 - dim * (1.0 - texture(glow, q).r * inside.x * inside.y);   // alles om de vorm donkerder
}"""

COPY = """#version 330
uniform sampler2D tex; in vec2 uv; out vec4 c;
void main(){ c = texture(tex, uv); }"""

# NV12 in een grijstextuur van w x 1,5h: eerst helderheid, daaronder om en om Cb en Cr op halve maat
NV12 = """#version 330
uniform sampler2D tex; uniform ivec2 size; out float c;
vec3 px(ivec2 q){ return texelFetch(tex, ivec2(q.x, size.y - 1 - q.y), 0).rgb; }
void main(){
  ivec2 o = ivec2(gl_FragCoord.xy);
  if (o.y < size.y) { c = (16.0 + 219.0 * dot(px(o), vec3(.2126, .7152, .0722))) / 255.0; return; }
  ivec2 b = ivec2(o.x / 2 * 2, (o.y - size.y) * 2);
  vec3 v = (px(b) + px(b + ivec2(1,0)) + px(b + ivec2(0,1)) + px(b + ivec2(1,1))) * .25;
  float y = dot(v, vec3(.2126, .7152, .0722));
  c = (128.0 + 224.0 * (o.x % 2 == 0 ? (v.b - y) / 1.8556 : (v.r - y) / 1.5748)) / 255.0;
}"""


def decode(path: str, glow: str, k: float) -> tuple[np.ndarray, np.ndarray]:
    from .images import read_rgb
    img = read_rgb(path)
    h, w = img.shape[:2]
    k = min(k, 1.0, MAX_SIDE / max(w, h))
    if k < 0.95:
        img = cv2.resize(img, (max(2, round(w * k)), max(2, round(h * k))), interpolation=cv2.INTER_AREA)
    dark = cv2.imdecode(np.fromfile(glow, np.uint8), cv2.IMREAD_UNCHANGED)[:, :, 3]
    return cv2.cvtColor(img, cv2.COLOR_RGB2RGBA), np.ascontiguousarray(255 - dark)


def stay_awake():
    """Mac: geen tweede icoon in het Dock, en niet vertragen als het live beeld op de achtergrond draait."""
    import AppKit
    import Foundation
    AppKit.NSApplication.sharedApplication().setActivationPolicy_(1)           # hulpprogramma zonder Dock-icoon
    why = 0x00FFFFFF & ~(1 << 20) | 0xFF00000000                               # bezig voor de gebruiker, strakke timing
    return Foundation.NSProcessInfo.processInfo().beginActivityWithOptions_reason_(why, "Live beeld")


class Engine:
    def __init__(self, conn):
        import glfw
        import moderngl
        self.conn, self.glfw = conn, glfw
        mac = sys.platform == "darwin"
        if mac:
            glfw.init_hint(glfw.COCOA_CHDIR_RESOURCES, False)
            glfw.init_hint(glfw.COCOA_MENUBAR, False)
        if not glfw.init():
            raise RuntimeError("OpenGL kon niet starten.")
        if mac:
            self.awake = stay_awake()
        for k, v in ((glfw.VISIBLE, False), (glfw.CONTEXT_VERSION_MAJOR, 3), (glfw.CONTEXT_VERSION_MINOR, 3),
                     (glfw.OPENGL_PROFILE, glfw.OPENGL_CORE_PROFILE), (glfw.OPENGL_FORWARD_COMPAT, True), (glfw.AUTO_ICONIFY, False)):
            glfw.window_hint(k, v)
        self.win = glfw.create_window(960, 540, "Match cut maker live", None, None)
        if not self.win:
            raise RuntimeError("OpenGL 3.3 is niet beschikbaar op deze computer.")
        glfw.make_context_current(self.win)
        glfw.swap_interval(0)
        glfw.set_key_callback(self.win, self.on_key)
        glfw.set_mouse_button_callback(self.win, self.on_mouse)
        self.gl = gl = moderngl.create_context()
        self.moderngl = moderngl
        quad = gl.buffer(np.array([0, 0, 1, 0, 0, 1, 1, 1], "f4").tobytes())
        self.draw = gl.program(vertex_shader=VERT, fragment_shader=DRAW)
        self.copy = gl.program(vertex_shader=VERT, fragment_shader=COPY)
        self.nv12 = gl.program(vertex_shader=VERT, fragment_shader=NV12)
        self.vao = {p: gl.vertex_array(p, [(quad, "2f", "p")]) for p in (self.draw, self.copy)}
        self.vao[self.nv12] = gl.vertex_array(self.nv12, [(quad, "2f", "p")])
        self.items, self.order, self.at = {}, [], 0
        self.shown = None                      # id van het beeld dat nu te zien is
        self.tempo, self.align, self.dim, self.play = 2.0, 1.0, 0.0, False
        self.phase = 0.0
        self.tex: OrderedDict = OrderedDict()  # id -> (textuur, bytes, schaal, masker)
        self.busy: dict = {}
        self.bad: set = set()
        self.pool = ThreadPoolExecutor(6 if sys.platform == "win32" else 4)
        self.share, self.share_on, self.share_error = None, False, None
        self.rec = None
        self.last_click, self.saved = 0.0, (100, 100, 960, 540)
        self.running, self.stats = True, []
        self.encoder: dict = {}                # klein en groot beeld kunnen een andere coder nodig hebben
        self.set_size(1440, 1080)

    # Opzet ------------------------------------------------------------------------------
    def set_size(self, w, h):
        for name in ("fbo", "target"):
            if hasattr(self, name):
                getattr(self, name).release()
        self.w, self.h = w, h
        self.target = self.gl.texture((w, h), 4)
        self.fbo = self.gl.framebuffer([self.target])
        self.fbo.clear(0, 0, 0, 1)

    def send(self, **msg):
        try:
            self.conn.send(msg)
        except OSError:
            self.running = False

    # Losse venster ----------------------------------------------------------------------
    def on_key(self, win, key, code, action, mods):
        g = self.glfw
        if action != g.PRESS:
            return
        if key == g.KEY_F11:
            self.fullscreen()
        elif key == g.KEY_ESCAPE:
            self.fullscreen() if g.get_window_monitor(win) else self.show_window(False)
        elif key == g.KEY_SPACE:
            self.send(toggle=True)

    def on_mouse(self, win, button, action, mods):
        if action == self.glfw.PRESS:
            now = time.perf_counter()
            if now - self.last_click < 0.35:
                self.fullscreen()
            self.last_click = now

    def fullscreen(self):
        g = self.glfw
        if g.get_window_monitor(self.win):
            g.set_window_monitor(self.win, None, *self.saved, 0)
            return
        x, y = g.get_window_pos(self.win)
        w, h = g.get_window_size(self.win)
        self.saved = (x, y, w, h)
        def inside(m):
            mx, my = g.get_monitor_pos(m)
            v = g.get_video_mode(m).size
            return max(0, min(x + w, mx + v.width) - max(x, mx)) * max(0, min(y + h, my + v.height) - max(y, my))
        mon = max(g.get_monitors(), key=inside)
        v = g.get_video_mode(mon)
        g.set_window_monitor(self.win, mon, 0, 0, v.size.width, v.size.height, v.refresh_rate)

    def show_window(self, on):
        g = self.glfw
        if on:
            k = min(960 / self.w, 720 / self.h)
            g.set_window_size(self.win, round(self.w * k), round(self.h * k))
            g.show_window(self.win)
        else:
            if g.get_window_monitor(self.win):
                self.fullscreen()
            g.hide_window(self.win)
        self.send(window=bool(on))

    # Opdrachten van de app ----------------------------------------------------------------
    def command(self, c: dict):
        if "size" in c and tuple(c["size"]) != (self.w, self.h):
            if self.rec:
                self.stop_record()
            self.set_size(*c["size"])
        for k in ("tempo", "align", "dim"):
            if k in c:
                setattr(self, k, c[k])
        if "play" in c:
            if c["play"] and not self.play:
                self.phase = 0.0
            self.play = c["play"]
        if "sequence" in c:
            self.items = {i["id"]: i for i in c["sequence"]}
            self.order = [i["id"] for i in c["sequence"]]
            self.at = self.order.index(self.shown) if self.shown in self.items else 0
            self.bad &= set(self.items)
            for id in [i for i in self.tex if i not in self.items]:
                self.drop(id)
            if not self.order:
                self.shown = None
        if "go" in c and c["go"] in self.items:
            self.at, self.phase = self.order.index(c["go"]), 0.0
        if "step" in c and self.order:
            self.at, self.phase = (self.at + c["step"]) % len(self.order), 0.0
        if "share" in c:
            self.set_share(c["share"])
        if "window" in c:
            self.show_window(c["window"])
        if "record" in c:
            self.start_record(c["record"]) if c["record"] else self.stop_record()
        if c.get("quit"):
            self.running = False

    def set_share(self, on):
        self.share_on = on
        if self.share:
            self.share.close()
            self.share = None
        if on:
            try:
                from .output import open_share
                self.share = open_share()
            except Exception as e:
                self.send(share=False, share_error=str(e))
                return
        self.send(share=on, share_error=None)

    def drop(self, id):
        t = self.tex.pop(id)
        t[0].release()
        t[3].release()

    # Beelden klaarzetten ------------------------------------------------------------------
    def need(self, it) -> float:
        """Texels per beeldpixel die nodig zijn voor een scherp beeld op dit formaat."""
        k = max(1 / math.hypot(it[p][0][0], it[p][1][0]) for p in ("exact", "origin"))
        return min(1.0, k)

    def prefetch(self):
        n = len(self.order)
        if not n:
            return
        want = [self.order[(self.at + i) % n] for i in range(min(n, AHEAD))]
        want += [self.order[self.at - 1]]
        started = 0
        for id in dict.fromkeys(want):
            if id in self.tex:
                self.tex.move_to_end(id)
                k = self.need(self.items[id])
                if self.tex[id][2] >= min(k, 1.0) * 0.9:
                    continue
            if id in self.busy or id in self.bad:
                continue
            if len(self.busy) >= 12 or started >= 3:
                break
            it = self.items[id]
            k = self.need(it)
            self.busy[id] = (self.pool.submit(decode, it["path"], it["glow"], k), k)
            started += 1
        # hooguit één beeld per frame naar de videokaart, het eerst nodige eerst
        for id in [i for i in dict.fromkeys(want) if i in self.busy] + [i for i in self.busy if i not in want]:
            job, k = self.busy[id]
            if not job.done():
                continue
            del self.busy[id]
            if id not in self.items:
                continue
            try:
                a, glow = job.result()
            except Exception as e:
                self.bad.add(id)
                self.send(bad=id, reason=str(e))
                continue
            t = self.gl.texture((a.shape[1], a.shape[0]), 4, a)
            t.build_mipmaps()
            t.filter = (self.moderngl.LINEAR_MIPMAP_LINEAR, self.moderngl.LINEAR)
            t.anisotropy = 4.0
            t.repeat_x = t.repeat_y = False
            g = self.gl.texture((glow.shape[1], glow.shape[0]), 1, glow)
            g.repeat_x = g.repeat_y = False
            if id in self.tex:
                self.drop(id)
            self.tex[id] = (t, a.nbytes * 4 // 3, k, g)
            break
        keep = set(want)
        while sum(v[1] for v in self.tex.values()) > BUDGET:
            old = next((i for i in self.tex if i not in keep and i != self.shown), None)
            if old is None:
                break
            self.drop(old)

    # Tekenen ------------------------------------------------------------------------------
    def advance(self, ticks):
        n = len(self.order)
        if not n:
            return
        if self.play and n > 1:
            self.phase += ticks * self.tempo / FPS
            if self.phase >= 1 - 1e-6:
                steps = int(self.phase + 1e-6)
                target = self.at
                for _ in range(min(steps, n)):
                    target = (target + 1) % n
                    while self.order[target] in self.bad and target != self.at:
                        target = (target + 1) % n
                if self.order[target] in self.tex:
                    self.at = target
                    self.phase = max(0.0, self.phase - steps)
                else:
                    self.phase = 1.0           # nog niet geladen: dit beeld iets langer laten staan
        id = self.order[self.at]
        if id in self.tex and id != self.shown:
            self.shown = id
            self.send(cut=id)

    def render(self):
        self.gl.disable(self.moderngl.BLEND)
        self.fbo.use()
        if self.shown not in self.tex or self.shown not in self.items:
            self.fbo.clear(0, 0, 0, 1)
            return
        it = self.items[self.shown]
        m = np.array(it["origin"]) * (1 - self.align) + np.array(it["exact"]) * self.align
        m = np.column_stack([m[:, 0] * self.w, m[:, 1] * self.h, m[:, 2]]) / [[it["w"]], [it["h"]]]
        t, _, _, glow = self.tex[self.shown]
        t.use(0)
        glow.use(1)
        self.draw["glow"], self.draw["dim"] = 1, self.dim
        self.draw["m"].write(m.T.astype("f4").tobytes())
        self.vao[self.draw].render(self.moderngl.TRIANGLE_STRIP)

    def present(self):
        g = self.glfw
        if not g.get_window_attrib(self.win, g.VISIBLE) or g.get_window_attrib(self.win, g.ICONIFIED):
            return
        W, H = g.get_framebuffer_size(self.win)
        k = min(W / self.w, H / self.h)
        w, h = round(self.w * k), round(self.h * k)
        s = self.gl.screen
        s.use()
        s.viewport = (0, 0, W, H)
        s.clear(0, 0, 0, 1)
        s.viewport = ((W - w) // 2, (H - h) // 2, w, h)
        self.target.filter = (self.moderngl.LINEAR, self.moderngl.LINEAR)
        self.target.use(0)
        self.vao[self.copy].render(self.moderngl.TRIANGLE_STRIP)
        g.swap_buffers(self.win)

    # Opnemen ------------------------------------------------------------------------------
    def start_record(self, path):
        from .recorder import Recorder, ffmpeg_path, pick_encoder
        if self.rec:
            return
        big = max(self.w, self.h) > 4096
        if big not in self.encoder:
            # Een keer uitproberen kost even; dat mag het beeld niet ophouden.
            def probe():
                try:
                    exe = ffmpeg_path()
                    self.encoder[big] = (exe, pick_encoder(exe, big))
                    self.pending_record = path
                except Exception as e:
                    self.send(recording=False, record_error=str(e))
            threading.Thread(target=probe, daemon=True).start()
            return
        w, h = self.w, self.h
        r = Recorder(path, w, h, FPS, *self.encoder[big])
        r.tex = self.gl.texture((w, h * 3 // 2), 1)
        r.fbo = self.gl.framebuffer([r.tex])
        r.ring = [self.gl.buffer(reserve=w * h * 3 // 2) for _ in range(3)]
        r.waiting = []
        self.rec = r
        self.send(recording=True, path=path)

    def capture(self, ticks):
        r = self.rec
        if not r:
            return
        r.fbo.use()
        self.nv12["size"] = (self.w, self.h)
        self.target.use(0)
        self.vao[self.nv12].render(self.moderngl.TRIANGLE_STRIP)
        if len(r.waiting) == len(r.ring):
            buf, n = r.waiting.pop(0)
            r.add(buf.read(), n)
        else:
            buf = r.ring[len(r.waiting)]
        r.fbo.read_into(buf, components=1, alignment=1)
        r.waiting.append((buf, ticks))
        if r.error:
            self.stop_record()

    def stop_record(self):
        r, self.rec = self.rec, None
        if not r:
            return
        for buf, n in r.waiting:
            r.queue.put((buf.read(), n + r.lost))
            r.lost = 0
        for x in (*r.ring, r.fbo, r.tex):
            x.release()
        self.send(recording=False, saving=True)
        def finish():
            err = r.close()
            self.send(recording=False, saved=None if err else r.path, frames=r.frames, record_error=err)
        self.finishing = threading.Thread(target=finish)
        self.finishing.start()

    # Hoofdlus -----------------------------------------------------------------------------
    def loop(self):
        self.pending_record = None
        tick, start = 0, time.perf_counter()
        report, late, worst, work = start + 1, 0, 0.0, 0.0
        while self.running:
            while self.conn.poll():
                try:
                    self.command(self.conn.recv())
                except EOFError:
                    self.running = False
                    break
            if self.pending_record:
                p, self.pending_record = self.pending_record, None
                self.start_record(p)
            now = time.perf_counter()
            due = int((now - start) * FPS)
            ticks = max(1, due - tick)
            if ticks > FPS:                    # pc was in slaapstand of iets dergelijks
                start, tick, ticks, due = now, 0, 1, 1
            tick += ticks
            late += ticks - 1
            self.prefetch()
            self.advance(ticks)
            self.render()
            if self.share:
                try:
                    if not self.share.send(self.target.glo, self.w, self.h):
                        raise RuntimeError("Het beeld kon niet gedeeld worden.")
                except Exception as e:
                    self.share = None
                    self.send(share=False, share_error=str(e))
            self.capture(ticks)
            self.present()
            self.glfw.poll_events()
            if self.glfw.window_should_close(self.win):
                self.glfw.set_window_should_close(self.win, False)
                self.show_window(False)
            done = time.perf_counter()
            work = max(work, done - now)
            if done > report:
                self.send(stats={"late": late, "work_ms": round(work * 1000, 1), "loaded": len(self.tex),
                                 "mb": sum(v[1] for v in self.tex.values()) >> 20, "lost": self.rec.lost if self.rec else 0})
                report, late, work = done + 1, 0, 0.0
            wait = start + tick / FPS - time.perf_counter()
            if wait > 0:
                time.sleep(wait)
        self.stop_record()
        if getattr(self, "finishing", None):
            self.finishing.join()
        if self.share:
            self.share.close()
        self.pool.shutdown(wait=False, cancel_futures=True)
        self.glfw.terminate()


def run(conn):
    try:
        Engine(conn).loop()
    except Exception as e:
        import traceback
        traceback.print_exc()
        try:
            conn.send({"fatal": str(e)})
        except OSError:
            pass
