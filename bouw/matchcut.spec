# PyInstaller: uv run pyinstaller bouw/matchcut.spec --noconfirm
import sys
from pathlib import Path
from PyInstaller.utils.hooks import collect_all, collect_submodules
root = Path(SPECPATH).parent
import subprocess
subprocess.run([sys.executable, str(root / "bouw/licenties.py")], check=True)
datas = [(str(root / "matchcut/ui"), "matchcut/ui"), (str(root / "bouw/icoon.ico"), "bouw"), (str(root / "build/licenties"), "licenties"), (str(root / "models/birefnet_lite_fp16.onnx"), "models"),
         (str(root / "models/clip_vision_int8.onnx"), "models"), (str(root / "matchcut/omschrijvingen.npz"), "matchcut")]
binaries, hidden = [], ["glcontext"]
for p in ["playwright", "glfw", "imageio_ffmpeg", "onnxruntime", "rawpy"] + (["SpoutGL"] if sys.platform == "win32" else ["syphon", "OpenGL"]):
    d, b, h = collect_all(p)
    datas += d; binaries += b; hidden += h
icon = str(root / "bouw" / ("icoon.ico" if sys.platform == "win32" else "icoon.icns"))
a = Analysis([str(root / "start.py")], pathex=[str(root)], datas=datas, binaries=binaries, hiddenimports=hidden, excludes=["tkinter", "pytest", "sympy", "mpmath"])
exe = EXE(PYZ(a.pure), a.scripts, exclude_binaries=True, name="Match cut maker", console=False, icon=icon)
col = COLLECT(exe, a.binaries, a.datas, name="Match cut maker")
if sys.platform == "darwin":
    import tomllib
    version = tomllib.loads((root / "pyproject.toml").read_text("utf-8"))["project"]["version"]
    BUNDLE(col, name="Match cut maker.app", icon=icon, bundle_identifier="nl.matchcutmaker.app", version=version,
           info_plist={"NSHighResolutionCapable": True, "LSMinimumSystemVersion": "14.0", "NSAppTransportSecurity": {"NSAllowsLocalNetworking": True}})
