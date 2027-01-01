"""Tijdelijke proef op een Mac bij GitHub."""
import json, os, re, subprocess, sys, threading, time, traceback, shutil, platform
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
R = Path(__file__).resolve().parents[1]; U = R / "uit"; U.mkdir(exist_ok=True); F = R / "proef/fotos"; sys.path.insert(0, str(R))
sh = lambda *a, **k: subprocess.run(a, capture_output=True, text=True, **k)
def step(f):
    print(f"\n=== {f.__name__}", flush=True); t = time.time()
    try: f()
    except Exception: traceback.print_exc(file=sys.stdout)
    print(f"({time.time()-t:.1f} s)", flush=True)
APP = Path("/tmp/proefapp/Match cut maker.app"); EXE = APP / "Contents/MacOS/Match cut maker"

def info():
    print(platform.mac_ver(), platform.machine(), sh("sysctl", "-n", "machdep.cpu.brand_string").stdout, sh("sysctl", "-n", "hw.memsize", "hw.ncpu").stdout)
    for f in (R / "dist").iterdir(): print(f.name, sh("du", "-sh", str(f)).stdout.split()[0])

def install():
    print(sh("hdiutil", "attach", "-nobrowse", str(next((R / "dist").glob("*.dmg")))).stdout[-200:])
    V = Path("/Volumes/Match cut maker"); print(list(V.iterdir())); APP.parent.mkdir(exist_ok=True)
    print(sh("ditto", str(V / APP.name), str(APP))); sh("hdiutil", "detach", str(V))
    r = sh("codesign", "--verify", "--deep", "--strict", "-v", str(APP)); print(r.returncode, r.stderr[-400:])
    r = sh("spctl", "-a", "-vv", str(APP)); print("gatekeeper", r.returncode, r.stderr)
    bad = 0                                             # verwijzingen naar bestanden buiten de app
    for f in APP.rglob("*"):
        if f.is_file() and not f.is_symlink() and (f.suffix in (".so", ".dylib") or os.access(f, os.X_OK)):
            for l in sh("otool", "-L", str(f)).stdout.splitlines()[1:]:
                p = l.strip().split(" (")[0]
                if p.startswith("/") and not p.startswith(("/usr/lib/", "/System/")) and not p.endswith(":"): bad += 1; print("buiten", f.name, p)
    print("verwijzingen naar buiten:", bad)

def bench():
    import numpy as np, onnxruntime as ort
    from matchcut import images, segment
    M = str(R / "models/birefnet_lite_fp16.onnx"); im = images.read_rgb(F / "full_moon_f40b3a.jpg")
    import cv2
    x = ((cv2.resize(im, (1024, 1024), interpolation=cv2.INTER_AREA).astype(np.float32) / 255 - segment.MEAN) / segment.STD).transpose(2, 0, 1)[None]; ref = None
    print(ort.get_available_providers())
    for name, prov in (("cpu", ["CPUExecutionProvider"]), ("coreml", ["CoreMLExecutionProvider", "CPUExecutionProvider"]),
                       ("mlprogram", [("CoreMLExecutionProvider", {"ModelFormat": "MLProgram"}), "CPUExecutionProvider"]),
                       ("mlprogram-gpu", [("CoreMLExecutionProvider", {"ModelFormat": "MLProgram", "MLComputeUnits": "CPUAndGPU"}), "CPUExecutionProvider"])):
        try:
            t = time.time(); s = ort.InferenceSession(M, providers=prov); t1 = time.time(); ts = []
            for _ in range(3): a = time.time(); y = s.run(None, {s.get_inputs()[0].name: x})[-1][0, 0].astype(np.float32); ts.append(round(time.time() - a, 2))
            y = y > 0; ref = y if ref is None else ref; print(name, "laden", round(t1 - t, 1), "per beeld", ts, "anders dan cpu", round(float((y != ref).mean()), 5), flush=True)
        except Exception as e: print(name, repr(e)[:400], flush=True)

def server():
    W = Path("/tmp/www"); shutil.rmtree(W, ignore_errors=True); W.mkdir(); P = sorted(F.glob("*.jpg"))[:6]
    for p in P: shutil.copy(p, W / ("web_" + p.name))
    (W / "index.html").write_text("".join(f'<img src="web_{p.name}" width=400>' for p in P))
    s = ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(W))); threading.Thread(target=s.serve_forever, daemon=True).start(); return s.server_port

SYPHON = r'''
import sys,time,numpy as np
from Foundation import NSRunLoop,NSDate
import syphon,Metal
from syphon.utils.numpy import *
from syphon.client import SyphonMetalClient
from PIL import Image
d=syphon.SyphonServerDirectory(); s=[]
for _ in range(30):
    NSRunLoop.currentRunLoop().runUntilDate_(NSDate.dateWithTimeIntervalSinceNow_(.2)); s=d.servers
    if s: break
print("servers",[(x.name,x.app_name) for x in s])
c=SyphonMetalClient(s[0]); n=0; t=time.time(); img=None
while time.time()-t<4:
    NSRunLoop.currentRunLoop().runUntilDate_(NSDate.dateWithTimeIntervalSinceNow_(.002))
    if c.has_new_frame: img=c.new_frame_image; n+=1
print("beelden in 4 s",n,img.width(),img.height())
import syphon.utils.numpy as u
f=next(getattr(u,k) for k in dir(u) if 'mtl_texture_to' in k or 'texture_to_image' in k or ('copy' in k and 'to_image' in k)); a=np.asarray(f(img)); print(f.__name__,a.shape); Image.fromarray(a[...,:3]).resize((720,540)).save(sys.argv[1])
'''

def run():
    from playwright.sync_api import sync_playwright
    H = Path("/tmp/home"); shutil.rmtree(H, ignore_errors=True); H.mkdir(); env = {"HOME": str(H), "PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "TMPDIR": "/tmp"}
    sh("curl", "-sL", "-m", "120", "-o", "/tmp/sony.ARW", "http://www.rawsamples.ch/raws/sony/RAW_SONY_ILCE-7M2.ARW"); M = Path("/tmp/map"); shutil.rmtree(M, ignore_errors=True); shutil.copytree(F, M); shutil.copy("/tmp/sony.ARW", M)
    log = open(U / "app.txt", "w"); t = time.time(); p = subprocess.Popen([str(EXE), "--zonder-venster", str(M)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log, text=True, env=env)
    url = p.stdout.readline().strip(); print("gestart na", round(time.time() - t, 1), bool(url))
    with sync_playwright() as pw:
        b = pw.chromium.launch(); g = b.new_page(viewport={"width": 1400, "height": 900}); SS = []
        g.on("websocket", lambda w: w.on("framereceived", lambda d: SS.append(d) if isinstance(d, str) and "stats" in d[:40] else None)); g.on("pageerror", lambda e: print("JS", e))
        g.goto(url); g.wait_for_function("live.lang"); t = time.time()
        g.wait_for_function("items.items.length>10&&!items.pending&&seq.list.length>2", timeout=600000); print("bekeken na", round(time.time() - t, 1), "snelheid", list((H / ".matchcutmaker").glob("*.json")) and [f.read_text() for f in (H / ".matchcutmaker").glob("*.json")])
        print(g.evaluate("[items.items.map(i=>[i[1],i[3],i[5],i[6]]),items.skipped,items.groups.map(x=>[x.word,x.ids.length]),live.lang,live.mac,document.getElementById('full').textContent]")); g.screenshot(path=U / "beelden.png")
        g.evaluate("send('mirror',true);send('all',true)"); g.wait_for_timeout(2500); g.keyboard.press("2"); g.evaluate("dim.value=60;dim.oninput();tempo.value=6;tempo.oninput();send('share',true);send('play',true)"); g.wait_for_timeout(6000)
        print("stats", SS[-4:], g.evaluate("[live.fatal,live.share,live.share_error,seq.list.length]")); g.screenshot(path=U / "live.png")
        r = sh(sys.executable, "-c", SYPHON, str(U / "syphon.png"), timeout=60); print("SYPHON", r.stdout, r.stderr[-900:])
        g.evaluate("send('record',true)"); g.wait_for_timeout(9000); print("opnemen", g.evaluate("[live.recording,live.record_error]"), SS[-2:]); g.evaluate("send('record',false)"); g.wait_for_function("live.saved||live.record_error", timeout=60000); f = g.evaluate("live.saved"); print(f, g.evaluate("live.record_error"))
        import imageio_ffmpeg
        r = sh(imageio_ffmpeg.get_ffmpeg_exe(), "-i", f, "-f", "null", "-"); print("\n".join(l for l in r.stderr.splitlines() if "Video:" in l or "frame=" in l or "Duration" in l)[-500:]); sh(imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-ss", "3", "-i", f, "-frames:v", "1", str(U / "video.png"))
        g.keyboard.press("1"); g.evaluate(f"send('web','http://127.0.0.1:{server()}/')"); g.wait_for_function("live.web_error||(pv&&!pv.text&&!pv.measuring)", timeout=120000); print("website", g.evaluate("[live.web_error,pv&&pv.found,pv]")); g.screenshot(path=U / "website.png")
        b.close()
    t = time.time(); p.stdin.close(); print("afgesloten", p.wait(40), round(time.time() - t, 1))

def window():
    M = Path("/tmp/map"); print(sh("open", "-n", str(APP), "--args", str(M))); time.sleep(75)
    print(sh("screencapture", "-x", str(U / "venster.png"))); ps = lambda: [l[:140] for l in sh("ps", "-axo", "pid,%cpu,rss,command").stdout.splitlines() if "proefapp" in l]; print("\n".join(ps()))
    print(re.findall(r'"[^"]*[Mm]atch[^"]*"[^\n]*(?:\n[^\n]*){0,6}type="[A-Za-z]+"', sh("lsappinfo", "list").stdout))
    print(sh("osascript", "-e", 'tell application id "nl.matchcutmaker.app" to quit')); time.sleep(8); print("nog over", ps())
    for f in (Path.home() / "Library/Logs/DiagnosticReports").glob("*atch*"): print(f.name); shutil.copy(f, U)
for f in (info, install, bench, run, window): step(f)
