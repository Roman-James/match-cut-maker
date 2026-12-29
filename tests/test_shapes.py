import numpy as np
import cv2
from matchcut import shapes as S


def disc(id, w, h, x, y, r, tilt=None):
    mask = np.zeros((round(256 * h / max(w, h)), round(256 * w / max(w, h))), np.uint8)
    k = mask.shape[1] / w
    axes = (round(r * k), round(r * k * (0.5 if tilt is not None else 1)))
    cv2.ellipse(mask, (round(x * k), round(y * k)), axes, tilt or 0, 0, 360, 1, -1)
    return S.make_shape(id, w, h, mask, mask * 200, True)


SHAPES = [disc("a", 1600, 900, 500, 450, 200), disc("b", 1200, 1200, 700, 500, 260), disc("c", 3000, 2000, 1500, 900, 350), disc("d", 2000, 1500, 900, 800, 300)]


def test_vormen_komen_op_dezelfde_plek_en_grootte():
    W, H = 1920, 1080
    r = S.arrange(SHAPES, W, H, 0.2)
    assert len(r["order"]) == 4
    for s in SHAPES:
        m = r["poses"][s.id]
        back = np.linalg.inv(np.vstack([m, [0, 0, 1]]))
        x, y, _ = back @ [s.cx, s.cy, 1]
        assert abs(x - r["target"][0] * W) < 25 and abs(y - r["target"][1] * H) < 25
        assert abs(s.r * np.hypot(back[0, 0], back[1, 0]) / (r["target"][2] * H) - 1) < 0.06


def test_nooit_zwarte_randen_op_elke_stand_van_uitlijnen():
    for W, H in ((1440, 1080), (1920, 1080), (1080, 1920)):
        r = S.arrange(SHAPES, W, H, 0.5)
        by = {s.id: s for s in SHAPES}
        for id, m in r["poses"].items():
            for a in np.linspace(0, 1, 21):
                assert S.covers(by[id], S.cover(by[id], W, H) * (1 - a) + m * a, W, H, 1e-6)


def test_draaiing_brengt_ovalen_dichter_bij_elkaar():
    ovals = [disc("a", 2000, 1500, 1000, 750, 220, 0), disc("b", 2000, 1500, 1000, 750, 220, 15), disc("c", 2000, 1500, 1000, 750, 220, -10)]
    r = S.arrange(ovals, 1440, 1080, 0)
    tilt = {i: np.degrees(np.arctan2(m[1, 0], m[0, 0])) for i, m in r["poses"].items()}
    angles = [0 - tilt["a"], 15 - tilt["b"], -10 - tilt["c"]]
    assert np.ptp(angles) <= 10.5        # was 25 graden


def test_route_bezoekt_alles_een_keer_en_groepeert():
    rng = np.random.default_rng(1)
    p = np.concatenate([rng.normal(c, 0.02, 20) for c in (0, 0.5, 1)])
    sim = 1 - np.abs(p[:, None] - p[None])
    t = S.tour(sim)
    assert sorted(t) == list(range(60))
    assert sum((t[i] // 20) != (t[i - 1] // 20) for i in range(60)) <= 4
