"""Haalt vrij te gebruiken testfoto's (CC0, publiek domein, CC BY) op via Openverse."""
import concurrent.futures as cf, json, pathlib, sys, urllib.parse, urllib.request
ROOT = pathlib.Path(__file__).resolve().parents[1] / "testbeelden"
Q = ["wall clock", "full moon", "coffee cup top view", "orange fruit slice", "car wheel", "coin macro", "basketball ball", "plate food top view", "sunflower", "ferris wheel", "manhole cover", "lighthouse", "bottle", "tower", "taxi", "vinyl record", "globe"]

UA = {"User-Agent": "Mozilla/5.0 matchcut-test"}
def get(u): return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=20).read()
def search(q):
    p = urllib.parse.urlencode({"q": q, "license": "cc0,pdm,by", "page_size": 9, "category": "photograph"})
    try: return [(q, r) for r in json.loads(get("https://api.openverse.org/v1/images/?" + p))["results"] if not r["mature"]]
    except Exception as e: print(q, e); return []
def load(a):
    q, r = a
    try:
        d = get(r["url"]); ext = ".png" if d[:4] == b"\x89PNG" else ".jpg"
        n = q.replace(" ", "_") + "_" + r["id"][:6] + ext; (ROOT / n).write_bytes(d)
        return {"bestand": n, "maker": r["creator"], "bron": r["foreign_landing_url"], "licentie": r["license_url"]}
    except Exception as e: print(r["url"], e)
ROOT.mkdir(exist_ok=True)
with cf.ThreadPoolExecutor(1) as ex: todo = [x for l in ex.map(search, Q) for x in l]
with cf.ThreadPoolExecutor(12) as ex: out = [x for x in ex.map(load, todo) if x]
f = ROOT / "bronnen.json"; out = (json.loads(f.read_text("utf-8")) if f.exists() else []) + out; f.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8"); print(len(out), "beelden")
