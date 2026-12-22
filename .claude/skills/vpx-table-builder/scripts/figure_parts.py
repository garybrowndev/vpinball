"""What the shapes of a playfield drawing can be: rollover slots, target faces, pop caps, inserts, posts, flippers.

Sizes are Stern's, the same on every game: a rollover's slot is 3/16 x 1.67 in (8.8 x 78.8 VPX units), a stand-up target's face
about 1 in, a pop bumper's cap 2.4 in. A slot or a face that a plastic or a label covers in part is still found from what shows.
Works on the Shapes of figure_lines.py; used by read_figures.py.
"""
import math

import numpy as np

from figure_lines import once, resample, rings

SLOT = 78.8         # a rollover slot's length (Elvira p17: three slots drawn in full, 78.8 to 78.9)
SLOT_W = (7.8, 9.8)


class Ink:
    """Every line of the drawing as points, to ask how far the nearest line is."""
    def __init__(self, shapes, step=0.6):
        p = np.concatenate([np.zeros((0, 2))] + [resample(s.pts, step) for s in shapes if s.kind != 'arc' and s.length > 0.5])   # a picture has none
        self.cell = {}
        for k, q in zip(map(tuple, np.floor(p / 4).astype(int)), p):
            self.cell.setdefault(k, []).append(q)
        self.cell = {k: np.array(v) for k, v in self.cell.items()}

    def near(self, x, y, r):
        """Is there a line within r (up to 4) of this point?"""
        a, b = math.floor(x / 4), math.floor(y / 4)
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                c = self.cell.get((a + i, b + j))
                if c is not None and (((c - [x, y]) ** 2).sum(1) < r * r).any():
                    return True
        return False


def segments(shapes, least=8.0):
    """The straight pieces of all lines, n x 4 (x1, y1, x2, y2), each once. The boxes of the number labels are left out."""
    out = []
    for s in shapes:
        if s.kind == 'arc' or label_box(s):
            continue
        p = s.pts
        d = np.diff(p, axis=0)
        ok = np.hypot(d[:, 0], d[:, 1]) > 1e-6
        t = np.arctan2(d[:, 1], d[:, 0])
        i = 0
        while i < len(d):
            if not ok[i]:
                i += 1
                continue
            j = i
            while j + 1 < len(d) and ok[j + 1] and abs((t[j + 1] - t[i] + math.pi) % (2 * math.pi) - math.pi) < math.radians(1.5):
                j += 1
            a, b = p[i], p[j + 1]
            if math.hypot(*(b - a)) >= least:
                out.append(([tuple(a), tuple(b)], 0))
            i = j + 1
    return np.array([[*q[0], *q[1]] for q, _ in once(out)]).reshape(-1, 4)


def pairs(seg, dmin, dmax, lmin, lmax=9e9, flush=None):
    """Two parallel pieces dmin to dmax apart that run beside each other: [(point on the middle line, unit direction, from, to, distance, (i, j))].
    flush: both start and both end within this of each other."""
    a, b = seg[:, :2], seg[:, 2:]
    d = b - a
    ln = np.hypot(*d.T)
    keep = np.flatnonzero((ln >= lmin) & (ln <= lmax))
    a, b, d, ln = a[keep], b[keep], d[keep] / ln[keep, None], ln[keep]
    out = []
    for i in range(len(keep)):
        u = d[i]
        n = np.array([-u[1], u[0]])
        o = np.arange(len(keep)) > i
        o &= np.abs(d @ n) < math.sin(math.radians(2.0))
        off = ((a + b) / 2 - a[i]) @ n
        o &= (np.abs(off) >= dmin) & (np.abs(off) <= dmax)
        for j in np.flatnonzero(o):
            s = sorted(((a[j] - a[i]) @ u, (b[j] - a[i]) @ u))
            lo, hi = max(0.0, s[0]), min(ln[i], s[1])
            if hi - lo < 0.6 * min(ln[i], ln[j]):
                continue
            if flush is not None and (abs(s[0]) > flush or abs(s[1] - ln[i]) > flush):
                continue
            out.append((a[i] + n * off[j] / 2, u, lo, hi, abs(float(off[j])), (int(keep[i]), int(keep[j])), (min(0.0, s[0]), max(ln[i], s[1]))))
    return out


def slots(shapes, ink, seg):
    """Rollover slots: [{'x', 'y', 'rot', 'length', 'whole'}]. A slot of which one round end shows is taken to be of the usual length."""
    found = []

    def cap(c, u, r):   # is there a half circle of radius r about c, open towards -u?
        n = np.array([-u[1], u[0]])
        hit = 0
        for t in range(-75, 76, 15):
            q = c + r * (u * math.cos(math.radians(t)) + n * math.sin(math.radians(t)))
            hit += ink.near(q[0], q[1], 0.9)
        return hit >= 10
    for p, u, lo, hi, w, _, (first, last) in pairs(seg, *SLOT_W, 12):
        ends = []
        for sign, at in ((1, last), (-1, first)):
            e = next((at + sign * k for k in (0, -0.8, 0.8, -1.6, 1.6, -2.4, 2.4) if cap(p + u * (at + sign * k), u * sign, w / 2)), None)
            ends.append(None if e is None else e + sign * w / 2)
        b, a = ends
        if a is None and b is None or hi - lo < 14:
            continue
        whole = a is not None and b is not None and abs(b - a - SLOT) < 4
        if not whole and last - first > SLOT + 2:
            continue
        # one round end, or two that are not a slot's length apart (a line that crosses it looks like an end): try the slot from each
        for e, f in [(a, b)] if whole else [(e, f) for e, f in ((a, None if a is None else a + SLOT), (None if b is None else b - SLOT, b)) if e is not None and f is not None]:
            c = p + u * (e + f) / 2
            found.append({'x': float(c[0]), 'y': float(c[1]), 'rot': math.degrees(math.atan2(u[1], u[0])) % 180, 'length': float(f - e), 'whole': whole, 'seen': float(hi - lo)})
    out = []
    for s in sorted(found, key=lambda s: (not s['whole'], abs(s['length'] - SLOT), -s['seen'])):
        if all(math.hypot(s['x'] - o['x'], s['y'] - o['y']) > 12 for o in out):
            out.append(s)
    return out


def faces(seg):
    """Fronts of stand-up targets: a thin double line 28 to 76 long. [{'x', 'y', 'rot' (of the line), 'w', 'thick'}]"""
    out = []
    for p, u, lo, hi, d, _, (first, last) in sorted(pairs(seg, 2.0, 7.0, 28, 76, flush=5.0), key=lambda q: -(q[3] - q[2])):
        c = p + u * (first + last) / 2
        f = {'x': float(c[0]), 'y': float(c[1]), 'rot': math.degrees(math.atan2(u[1], u[0])) % 180, 'w': float(last - first), 'thick': d}
        if all(math.hypot(f['x'] - o['x'], f['y'] - o['y']) > 7 for o in out):
            out.append(f)
    return out


def label_box(s):
    """The white box a label stands on (its outline is a line like any other)."""
    return s.kind in ('box', 'bar') and 46 <= s.h <= 76 and 58 <= s.w <= 140 and abs((s.rot + 45) % 90 - 45) < 1


def inserts(shapes, labels=()):
    """Outlines that can be lit inserts: round, triangle, arrow, square. A shape drawn twice comes once, the inner of two rims too."""
    out = []
    for s in shapes:
        if s.kind == 'arc':
            if not (13 <= s.r <= 36 and s.span >= 200):
                continue
        elif not s.closed or s.kind in (None, 'slot') or s.kind == 'bat' and s.w > 90 or not 300 <= s.area <= 9000 or s.h < 17 or s.w > 160 or s.w > 3.2 * s.h:
            continue
        elif s.kind == 'outline' and s.area / (s.w * s.h) < 0.3:
            continue
        if any(abs(s.x - q[0]) < 3 and abs(s.y - q[1]) < 3 for q in labels) and label_box(s):
            continue
        x, y = (s.x, s.y) if s.kind in ('arc', 'circle', 'box') else middle(s)
        out.append({'x': x, 'y': y, 'form': 'circle' if s.kind == 'arc' else s.kind, 'w': s.w, 'h': s.h, 'rot': s.rot, 'r': s.r, 'whole': s.kind != 'arc', 'area': s.area or math.pi * s.r ** 2, 'pts': s.pts})
    keep = []
    for s in sorted(out, key=lambda s: (not s['whole'], -s['area'])):
        if all(math.hypot(s['x'] - k['x'], s['y'] - k['y']) > 3 or not 0.6 < s['area'] / k['area'] < 1.6 for k in keep):
            keep.append(s)
    return keep


def middle(s):
    """Centre of area of an outline."""
    p = s.pts
    x, y = p[:, 0], p[:, 1]
    x1, y1 = np.roll(x, -1), np.roll(y, -1)
    c = x * y1 - x1 * y
    a = c.sum()
    if abs(a) < 1e-6:
        return s.x, s.y
    return float(((x + x1) * c).sum() / (3 * a)), float(((y + y1) * c).sum() / (3 * a))


def caps(shapes):
    """Pop bumper caps: large round rims, whole or in part. [{'x', 'y', 'r', 'span'}]"""
    c = [s for s in shapes if s.kind in ('circle', 'arc') and 48 <= s.r <= 66]
    out = []
    for s in sorted(c, key=lambda s: -s.span):
        g = next((o for o in out if math.hypot(o['x'] - s.x, o['y'] - s.y) < 6), None)
        if g:
            g['span'] = min(360.0, g['span'] + s.span / 2)
            g['r'] = max(g['r'], s.r)
        else:
            out.append({'x': s.x, 'y': s.y, 'r': s.r, 'span': s.span})
    return [o for o in out if o['span'] >= 90]


def bats(shapes):
    """Flipper outlines: tapered with two round ends, 95 to 150 long. [{'x', 'y' (of the pivot), 'length' (pivot to the tip's centre),
    'angle' (VPX: 0 = up, clockwise), 'r1', 'r2'}]"""
    out = []
    for s in shapes:
        if not s.closed or s.kind not in ('bat', 'blob', 'triangle', 'bar') or not 80 <= s.w <= 155 or not 15 <= s.h <= 36:
            continue
        p = resample(s.pts, 0.7)
        c = p.mean(0)
        u = np.linalg.eigh(np.cov((p - c).T))[1][:, 1]      # the outline is its own mirror image about this line
        n = np.array([-u[1], u[0]])
        a, w = (p - c) @ u, np.abs((p - c) @ n)
        lo, hi = float(a.min()), float(a.max())

        def end(e):   # radius of the round end: the half width where the circle meets the sides
            t = (hi - a) if e > 0 else (a - lo)
            r = 8.0
            for _ in range(20):
                r = float(w[(t > 0.8 * r) & (t < 1.3 * r)].max(initial=r * 0.9))
            return r
        r = {1: end(1), -1: end(-1)}
        big = 1 if r[1] > r[-1] else -1
        if r[big] < 1.2 * r[-big]:
            continue
        ends = {1: hi - r[1], -1: lo + r[-1]}
        q, tip = c + u * ends[big], c + u * ends[-big]
        d = tip - q
        out.append({'x': float(q[0]), 'y': float(q[1]), 'length': float(math.hypot(*d)), 'angle': math.degrees(math.atan2(d[0], -d[1])), 'r1': r[big], 'r2': r[-big], 'w': hi - lo})
    keep = []
    for f in sorted(out, key=lambda f: -f['w']):
        if all(math.hypot(f['x'] - k['x'], f['y'] - k['y']) > 25 for k in keep):
            keep.append(f)
    return keep

def posts(shapes):
    """Round things with a common centre: screws, posts, their rubbers: [{'x', 'y', 'r': [radii]}]."""
    return [{'x': float(x), 'y': float(y), 'r': [round(float(v), 1) for v in r]} for x, y, r in rings([s for s in shapes if s.kind in ('circle', 'arc') and s.r <= 30], tol=1.6, span=170)]


def assign(cost):
    """Hungarian method: for each row the column it gets (rows <= columns), least total cost."""
    c = np.asarray(cost, float)
    n, m = c.shape
    u, v, p, way = np.zeros(n + 1), np.zeros(m + 1), np.zeros(m + 1, int), np.zeros(m + 1, int)
    for i in range(1, n + 1):
        p[0], j0 = i, 0
        low, used = np.full(m + 1, np.inf), np.zeros(m + 1, bool)
        while True:
            used[j0] = True
            i0 = p[j0]
            free = np.flatnonzero(~used[1:]) + 1
            cur = c[i0 - 1, free - 1] - u[i0] - v[free]
            better = cur < low[free]
            low[free[better]] = cur[better]
            way[free[better]] = j0
            j1 = free[int(np.argmin(low[free]))]
            d = low[j1]
            u[p[used]] += d
            v[used] -= d
            low[~used] -= d
            j0 = j1
            if p[j0] == 0:
                break
        while j0:
            j1 = way[j0]
            p[j0] = p[j1]
            j0 = j1
    out = np.full(n, -1)
    for j in range(1, m + 1):
        if p[j]:
            out[p[j] - 1] = j - 1
    return out
