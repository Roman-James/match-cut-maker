"""Vormen vergelijken, uitlijnen en op volgorde zetten.

Elke vorm wordt teruggebracht tot een masker van 64 x 64 met het zwaartepunt in het midden en
overal dezelfde oppervlakte. Twee vormen vergelijken is dan een kwestie van overlap tellen.
"""
from __future__ import annotations

import time
from dataclasses import dataclass

import cv2
import numpy as np

GRID = 64
UNIT = GRID * 0.2                      # straal van een cirkel met dezelfde oppervlakte, in rastercellen
ANGLES = np.arange(-20, 21, 5)         # graden die een beeld gedraaid mag worden
MAX_ZOOM = 3.2                         # verder inzoomen dan dit laat te weinig van het beeld over


@dataclass
class Shape:
    id: str
    w: int
    h: int
    cx: float                          # zwaartepunt en straal in beeldpixels
    cy: float
    r: float
    norm: np.ndarray                   # (hoeken, 64*64) genormaliseerde maskers
    gray: np.ndarray                   # klein grijsbeeld voor de compositie
    clear: bool


def rot(deg: float) -> np.ndarray:
    a = np.deg2rad(deg)
    return np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])


def make_shape(id: str, w: int, h: int, mask: np.ndarray, gray: np.ndarray, clear: bool) -> Shape:
    k = w / mask.shape[1]
    m = cv2.moments(mask, binaryImage=True)
    cx, cy = m["m10"] / m["m00"], m["m01"] / m["m00"]
    r = np.sqrt(m["m00"] / np.pi)
    norm = np.empty((len(ANGLES), GRID * GRID), np.float32)
    f = mask.astype(np.float32)
    for i, a in enumerate(ANGLES):     # rastercel -> maskerpixel
        inv = np.column_stack([rot(-a) * r / UNIT, [cx, cy]])
        inv[:, 2] -= inv[:, :2] @ np.full(2, (GRID - 1) / 2)
        norm[i] = cv2.warpAffine(f, inv, (GRID, GRID), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP).ravel()
    return Shape(id, w, h, (cx + 0.5) * k, (cy + 0.5) * k, r * k, norm, gray, clear)


def overlap(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """IoU van elke rij in a met elke rij in b."""
    inter = a @ b.T
    return inter / np.maximum(a.sum(1)[:, None] + b.sum(1)[None] - inter, 1e-6)


def shape_similarity(shapes: list[Shape]) -> np.ndarray:
    n = len(shapes)
    flat = np.stack([s.norm[len(ANGLES) // 2] for s in shapes])
    best = np.zeros((n, n), np.float32)
    for k in range(len(ANGLES)):
        best = np.maximum(best, overlap(np.stack([s.norm[k] for s in shapes]), flat))
    best = np.maximum(best, best.T)
    np.fill_diagonal(best, 1)
    return best


# Plaatsing -----------------------------------------------------------------------------------

def pose(s: Shape, target: tuple[float, float, float], W: int, H: int, deg=0.0, dx=0.0, dy=0.0, ds=1.0) -> np.ndarray:
    """2x3-matrix van uitvoerpixel naar beeldpixel, met de vorm op het doel (x, y, straal)."""
    tx, ty, tr = target[0] * W, target[1] * H, target[2] * H
    unit = tr / UNIT                   # uitvoerpixels per rastercel
    a = rot(-deg) * (s.r / (tr * ds))
    return np.column_stack([a, np.array([s.cx, s.cy]) - a @ [tx + dx * unit, ty + dy * unit]])


def cover(s: Shape, W: int, H: int) -> np.ndarray:
    """Het originele beeld, beeldvullend en in het midden."""
    k = min(s.w / W, s.h / H)
    return np.array([[k, 0, (s.w - k * W) / 2], [0, k, (s.h - k * H) / 2]])


def zoom_of(s: Shape, m: np.ndarray, W: int, H: int) -> float:
    return min(s.w / W, s.h / H) / np.hypot(m[0, 0], m[1, 0])


def covers(s: Shape, m: np.ndarray, W: int, H: int, margin=0.0) -> bool:
    """Blijft het kader binnen het beeld? `margin` is het deel dat door spiegelen gevuld mag worden."""
    sx, sy = 0.5 + margin * s.w, 0.5 + margin * s.h
    p = np.array([[0, W, 0, W], [0, 0, H, H], [1, 1, 1, 1]])
    q = m @ p
    return bool((q[0] >= -sx).all() and (q[0] <= s.w + sx).all() and (q[1] >= -sy).all() and (q[1] <= s.h + sy).all())


def choose_target(shapes: list[Shape], W: int, H: int, margin=0.0) -> tuple[tuple[float, float, float], np.ndarray]:
    """Kies de plek en grootte waarop zo veel mogelijk beelden passen zonder zwarte randen."""
    geo = np.array([[s.w, s.h, s.cx, s.cy, s.r] for s in shapes], float).T
    w, h, cx, cy, r = geo
    fitk = np.minimum(w / W, h / H)
    best, top, ok = (0.5, 0.5, 0.3), -1.0, np.zeros(len(shapes), bool)
    for tr in np.arange(0.14, 0.46, 0.02):
        k = r / (tr * H)
        zoom = fitk / k
        for tx in np.arange(0.35, 0.66, 0.05):
            for ty in np.arange(0.35, 0.66, 0.05):
                x0, y0 = cx - k * tx * W, cy - k * ty * H
                over = np.max([-x0 / w, (x0 + k * W) / w - 1, -y0 / h, (y0 + k * H) / h - 1], axis=0)
                good = (over <= margin) & (zoom <= MAX_ZOOM)
                score = (good * (1 - 0.1 * np.maximum(zoom - 1, 0) - 1.2 * np.maximum(over, 0)
                                 + 0.15 * (over <= margin - 0.08))).sum()   # wat speling geeft ruimte om te draaien
                score -= 0.6 * np.hypot(tx - .5, ty - .5) * len(shapes)
                if score > top:
                    best, top, ok = (float(tx), float(ty), float(tr)), score, good
    return best, ok


# Volgorde ------------------------------------------------------------------------------------

def composition_similarity(shapes: list[Shape], poses: list[np.ndarray], W: int, H: int) -> np.ndarray:
    """Lijken licht, donker en lijnrichting op elkaar, gezien door hetzelfde kader?"""
    gw, gh = (32, 18) if W >= H else (18, 32)
    lum, edge = [], []
    for s, m in zip(shapes, poses):
        k = s.gray.shape[1] / s.w
        big = m.copy() * k
        big[:, 0] *= W / (gw * 4)
        big[:, 1] *= H / (gh * 4)
        g = cv2.warpAffine(s.gray, big, (gw * 4, gh * 4), flags=cv2.INTER_AREA | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
        l = cv2.resize(g, (gw // 2, gh // 2), interpolation=cv2.INTER_AREA).ravel()
        lum.append((l - l.mean()) / (l.std() * np.sqrt(l.size) + 1e-3))
        gx, gy = cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)
        mag, ang = np.hypot(gx, gy), (np.arctan2(gy, gx) % np.pi) / np.pi * 6
        bins = [cv2.resize(np.where(ang.astype(int) % 6 == b, mag, 0), (gw // 4, gh // 4), interpolation=cv2.INTER_AREA).ravel() for b in range(6)]
        e = np.sqrt(np.concatenate(bins))
        edge.append(e / (np.linalg.norm(e) + 1e-3))
    lum, edge = np.array(lum), np.array(edge)
    return np.clip(0.5 * (lum @ lum.T + 1) / 2 + 0.5 * edge @ edge.T, 0, 1).astype(np.float32)


def tour(sim: np.ndarray, seconds=0.6) -> list[int]:
    """Rondgaande route langs alle beelden met zo gelijk mogelijke buren (2-opt en verplaatsen)."""
    n = len(sim)
    if n < 4:
        return list(range(n))
    d = (1 - sim).astype(np.float64)
    np.fill_diagonal(d, 0)
    end = time.perf_counter() + seconds
    best, cost = None, np.inf
    for start in np.argsort(d.sum(1))[: min(n, 6)]:
        left = np.ones(n, bool)
        t = [int(start)]
        left[start] = False
        for _ in range(n - 1):
            j = int(np.argmin(np.where(left, d[t[-1]], np.inf)))
            t.append(j)
            left[j] = False
        t = np.array(t)
        while time.perf_counter() < end:
            nxt = np.roll(t, -1)
            e = d[t, nxt]
            two = d[np.ix_(t, t)] + d[np.ix_(nxt, nxt)] - e[:, None] - e[None]
            two[np.tril_indices(n, 1)] = 0
            i, j = np.unravel_index(np.argmin(two), two.shape)
            # een los beeld i tussen j en j+1 zetten
            prv = np.roll(t, 1)
            gain = d[prv, t] + e - d[prv, nxt]
            move = d[np.ix_(t, t)] + d[np.ix_(t, nxt)] - e[None] - gain[:, None]
            idx = np.arange(n)
            move[idx, idx] = move[idx, (idx - 1) % n] = 0
            a, b = np.unravel_index(np.argmin(move), move.shape)
            if min(two[i, j], move[a, b]) > -1e-9:
                break
            if two[i, j] <= move[a, b]:
                t[i + 1:j + 1] = t[i + 1:j + 1][::-1].copy()
            else:
                v = t[a]
                after = t[b]
                rest = np.delete(t, a)
                t = np.insert(rest, int(np.where(rest == after)[0][0]) + 1, v)
        c = d[t, np.roll(t, -1)].sum()
        if c < cost:
            best, cost = t, c
    return [int(x) for x in best]


def choose_angles(shapes: list[Shape], allowed: np.ndarray) -> list[int]:
    """Kies per beeld een draaiing zodat alle buren in de rondgang samen het best overlappen."""
    n, k = len(shapes), len(ANGLES)
    if n < 2:
        return [k // 2] * n
    unary = np.where(allowed, -0.0015 * np.abs(ANGLES)[None], -1e6)
    pair = [overlap(shapes[i].norm, shapes[(i + 1) % n].norm) for i in range(n)]
    best, total = [k // 2] * n, -np.inf
    for first in np.nonzero(allowed[0])[0]:       # sluit de lus door het begin vast te zetten
        score = np.full(k, -1e9)
        score[first] = unary[0, first]
        back = []
        for i in range(1, n):
            s = score[:, None] + pair[i - 1] + unary[i][None]
            back.append(s.argmax(0))
            score = s.max(0)
        score = score + pair[n - 1][:, first]
        if score.max() > total:
            total = score.max()
            path = [int(score.argmax())]
            for b in reversed(back):
                path.append(int(b[path[-1]]))
            best = path[::-1]
    return best


def refine(masks: np.ndarray, rounds=2) -> np.ndarray:
    """Schuif en schaal elk masker een klein beetje tot het beter op zijn buren past. Geeft (dx, dy, ds)."""
    n = len(masks)
    out = np.tile([0.0, 0.0, 1.0], (n, 1))
    if n < 2:
        return out
    cur = masks.reshape(n, GRID, GRID).copy()
    c = (GRID - 1) / 2
    steps = [(dx, dy, ds) for ds in (0.9, 0.95, 1, 1.05, 1.1) for dx in (-3, -1.5, 0, 1.5, 3) for dy in (-3, -1.5, 0, 1.5, 3)]
    cost = np.array([0.006 * np.hypot(x, y) + 0.25 * abs(s - 1) for x, y, s in steps])
    for _ in range(rounds):
        for i in range(n):
            near = np.stack([cur[i - 1], cur[(i + 1) % n]]).reshape(2, -1)
            src = masks[i].reshape(GRID, GRID)
            cand = np.stack([cv2.warpAffine(src, np.array([[s, 0, c - s * c + x], [0, s, c - s * c + y]]), (GRID, GRID)) for x, y, s in steps])
            score = overlap(cand.reshape(len(steps), -1), near).mean(1) - cost
            b = int(score.argmax())
            out[i], cur[i] = steps[b], cand[b]
    return out


def arrange(shapes: list[Shape], W: int, H: int, balance: float, order: list[str] | None = None, sim: np.ndarray | None = None,
            margin=0.0) -> dict:
    """Alles samen: wie past, in welke volgorde, en hoe elk beeld geplaatst wordt."""
    if not shapes:
        return {"order": [], "dropped": [], "poses": {}, "target": (0.5, 0.5, 0.3), "scores": []}
    target, ok = choose_target(shapes, W, H, margin)
    dropped = [s.id for s, k in zip(shapes, ok) if not k]
    keep = np.nonzero(ok)[0]
    use = [shapes[i] for i in keep]
    if not use:
        return {"order": [], "dropped": dropped, "poses": {}, "target": target, "scores": []}
    sim = (shape_similarity(shapes) if sim is None else sim)[np.ix_(keep, keep)]
    if order is None:
        comp = composition_similarity(use, [pose(s, target, W, H) for s in use], W, H) if balance > 0 else sim
        idx = tour((1 - balance) * sim + balance * comp)
    else:
        at = {s.id: i for i, s in enumerate(use)}
        idx = [at[i] for i in order if i in at]
        idx += [i for i in range(len(use)) if i not in set(idx)]
    seq = [use[i] for i in idx]
    allowed = np.array([[covers(s, pose(s, target, W, H, a), W, H, margin) for a in ANGLES] for s in seq])
    allowed[:, len(ANGLES) // 2] = True
    ang = choose_angles(seq, allowed)
    fine = refine(np.stack([s.norm[a] for s, a in zip(seq, ang)]))
    poses = {}
    for s, a, (dx, dy, ds) in zip(seq, ang, fine):
        for part in (1, 0.5, 0):       # past de verfijning niet in het beeld, neem dan minder
            m = pose(s, target, W, H, ANGLES[a], dx * part, dy * part, 1 + (ds - 1) * part)
            if covers(s, m, W, H, margin):
                break
        else:
            m = pose(s, target, W, H)
        poses[s.id] = m
    n = len(idx)
    return {"order": [s.id for s in seq], "dropped": dropped, "poses": poses, "target": target,
            "scores": [float(sim[idx[i], idx[(i + 1) % n]]) for i in range(n)]}


# Groepen -------------------------------------------------------------------------------------

def groups(sim: np.ndarray, clear: np.ndarray, limit: float) -> list[tuple[int, list[int]]]:
    """Verdeel beelden in groepen rond een voorbeeld waar alle leden minstens `limit` op lijken.

    Geeft (voorbeeld, leden), de grootste groep eerst en het meest gelijkende lid vooraan. Wat nergens
    bij past of geen duidelijke vorm heeft, zit in geen enkele groep.
    """
    n = len(sim)
    least = 2 if n < 8 else 3
    left = clear.copy()
    heads = []
    while left.sum() >= least:
        near = (sim >= limit) & left[None] & left[:, None]
        count = near.sum(1)
        head = int(np.argmax(count + (sim * near).sum(1) / (count + 1)))
        if count[head] < least:
            break
        heads.append(head)
        left &= ~near[head]
    while heads:                       # iedereen naar het voorbeeld waar hij het meest op lijkt
        best = np.argmax(sim[:, heads], 1)
        member = clear & (sim[np.arange(n), np.array(heads)[best]] >= limit)
        size = np.bincount(best[member], minlength=len(heads))
        if size.min() >= least:
            break
        heads.pop(int(size.argmin()))
    out = [(h, sorted(np.nonzero(member & (best == g))[0].tolist(), key=lambda i: -sim[i, h])) for g, h in enumerate(heads)]
    return sorted(out, key=lambda g: -len(g[1]))


def describe(s: Shape) -> str:
    """Een woord voor de vorm, of niets als er geen goed woord voor is."""
    m = s.norm[len(ANGLES) // 2].reshape(GRID, GRID)
    y, x = np.mgrid[:GRID, :GRID] - (GRID - 1) / 2
    if overlap(m.reshape(1, -1), (np.hypot(x, y) <= UNIT).astype(np.float32).reshape(1, -1))[0, 0] > 0.85:
        return "rond"
    wide = np.sqrt((m * x * x).sum() / (m * y * y).sum())
    return "liggend" if wide > 1.35 else "staand" if wide < 1 / 1.35 else ""


def halo(mask: np.ndarray) -> np.ndarray:
    """Zacht masker (0-255) voor het donker maken van de omgeving: de vorm zelf blijft helemaal helder."""
    r = np.sqrt(np.count_nonzero(mask) / np.pi)
    soft = max(1.0, 0.045 * r)
    k = 2 * int(np.ceil(1.6 * soft)) + 1
    m = cv2.dilate((mask > 0).astype(np.float32), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
    return np.round(cv2.GaussianBlur(m, (0, 0), soft) * 255).astype(np.uint8)
