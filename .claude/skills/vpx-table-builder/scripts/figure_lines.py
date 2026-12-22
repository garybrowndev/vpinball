"""The line drawing on a manual page as shapes in table coordinates (VPX units).

Stern's top views are CAD drawings: thousands of short paths, a circle as about 20 straight pieces, an outline cut into many
paths, many lines drawn twice. This joins what belongs together and says what each closed outline is by its form: circle, slot,
bar, rounded box, triangle, arrow, bat. Circles that are partly hidden come out as arcs. Used by read_figures.py; nothing here
knows a title.
"""
import math

import numpy as np

JOIN = 0.35   # ends this close (VPX units) are one point; the drawings round to about 0.7


class Shape:
    """One polyline. pts: n x 2 array in VPX units; closed: its ends meet. x, y, w (long side), h, rot: its tightest box."""
    __slots__ = ('pts', 'closed', 'ids', 'kind', 'x', 'y', 'w', 'h', 'rot', 'r', 'span', 'area', 'length', 'box')

    def __init__(self, pts, closed, ids):
        self.pts, self.closed, self.ids = np.asarray(pts, float), closed, ids
        d = np.diff(self.pts, axis=0)
        self.length = float(np.hypot(d[:, 0], d[:, 1]).sum())
        self.box = (*self.pts.min(0), *self.pts.max(0))
        self.kind = self.r = None
        self.x, self.y = (self.box[0] + self.box[2]) / 2, (self.box[1] + self.box[3]) / 2
        self.w = self.h = self.rot = self.area = 0.0
        self.span = 360.0


def gap(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def polylines(page, frame, width, margin=60):
    """[(points, path index)] of every stroked path on the page, in table coordinates, inside the frame plus a margin."""
    x0, y0, x1, y1 = frame
    k = width / (x1 - x0)
    H = (y1 - y0) * k
    out = []
    for n, g in enumerate(page.get_drawings()):
        if g['fill'] == (1.0, 1.0, 1.0):
            continue
        runs, cur = [], []

        def add(a, b):
            nonlocal cur
            if cur and abs(cur[-1][0] - a[0]) < 1e-3 and abs(cur[-1][1] - a[1]) < 1e-3:
                cur.append(b)
            else:
                if len(cur) > 1:
                    runs.append(cur)
                cur = [a, b]
        for it in g['items']:
            if it[0] == 'l':
                add((it[1].x, it[1].y), (it[2].x, it[2].y))
            elif it[0] == 'c':
                p = it[1:5]
                q = (p[0].x, p[0].y)
                for i in range(1, 9):
                    t = i / 8
                    b = [(1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3]
                    e = (sum(b[j] * p[j].x for j in range(4)), sum(b[j] * p[j].y for j in range(4)))
                    add(q, e)
                    q = e
            elif it[0] in ('re', 'qu'):
                r = it[1]
                c = [(r.x0, r.y0), (r.x1, r.y0), (r.x1, r.y1), (r.x0, r.y1)] if it[0] == 're' else [(r.ul.x, r.ul.y), (r.ur.x, r.ur.y), (r.lr.x, r.lr.y), (r.ll.x, r.ll.y)]
                for a, b in zip(c, c[1:] + c[:1]):
                    add(a, b)
        if len(cur) > 1:
            runs.append(cur)
        for r in runs:
            q = [((x - x0) * k, (y - y0) * k) for x, y in r]
            xs, ys = [a[0] for a in q], [a[1] for a in q]
            if max(xs) < -margin or min(xs) > width + margin or max(ys) < -margin or min(ys) > H + margin:
                continue
            out.append((q, n))
    return out


def once(lines):
    """Lines that are drawn twice, once."""
    seen, out = set(), []
    for q, n in lines:
        a, b = sorted(((round(q[0][0] / 0.8), round(q[0][1] / 0.8)), (round(q[-1][0] / 0.8), round(q[-1][1] / 0.8))))
        m = q[len(q) // 2] if len(q) > 2 else ((q[0][0] + q[1][0]) / 2, (q[0][1] + q[1][1]) / 2)
        k = (a, b, round(m[0] / 1.5), round(m[1] / 1.5))
        if k not in seen:
            seen.add(k)
            out.append((q, n))
    return out


def join(lines):
    """Joins runs whose ends meet. Where more than two meet, the pair that runs on straightest belongs together (a rim that others
    end at). Returns Shapes."""
    lines = once(lines)
    ends, done, live = {}, [], {}
    key = lambda p: (round(p[0] / JOIN), round(p[1] / JOIN))
    for i, (q, n) in enumerate(lines):
        if gap(q[0], q[-1]) <= JOIN and len(q) > 3:
            done.append(Shape(q, True, [n]))
            continue
        live[i] = q
        for side in (0, -1):
            ends.setdefault(key(q[side]), []).append((i, side, q[side]))

    def near(p):
        a, b = key(p)
        return [e for i in (-1, 0, 1) for j in (-1, 0, 1) for e in ends.get((a + i, b + j), ()) if gap(e[2], p) <= JOIN]

    def heading(e):   # the direction in which a run leaves this end
        q = live[e[0]]
        p, r = q[e[1]], q[1 if e[1] == 0 else -2]
        return math.atan2(r[1] - p[1], r[0] - p[0])

    def bend(a, b):   # 0 = b runs straight on from a
        return abs((heading(a) - heading(b)) % (2 * math.pi) - math.pi)
    mate = {}
    for es in list(ends.values()):
        for e in es:
            if (e[0], e[1]) in mate:
                continue
            m = [a for a in near(e[2]) if (a[0], a[1]) not in mate]
            if len(m) < 2:
                continue
            pairs = sorted(((bend(a, b), i, j) for i, a in enumerate(m) for j, b in enumerate(m) if i < j))
            taken = set()
            for t, i, j in pairs:
                if i in taken or j in taken:
                    continue
                if len(m) > 2 and t > math.radians(24):
                    break
                a, b = m[i], m[j]
                mate[(a[0], a[1])], mate[(b[0], b[1])] = (b[0], b[1]), (a[0], a[1])
                taken |= {i, j}
    used = set()
    for i in live:
        if i in used:
            continue
        used.add(i)
        chain, ids, closed = list(live[i]), [lines[i][1]], False
        for start in (-1, 0):
            at = (i, start)
            while at in mate:
                j, s = mate[at]
                if j in used:
                    closed = gap(chain[0], chain[-1]) <= JOIN and len(chain) > 3
                    break
                used.add(j)
                q = live[j] if s == 0 else live[j][::-1]   # q starts at the shared point
                ids.append(lines[j][1])
                chain = chain + list(q[1:]) if start == -1 else list(q[::-1][:-1]) + chain
                at = (j, -1 if s == 0 else 0)
            if closed:
                break
        done.append(Shape(chain, closed, ids))
    return done


def resample(pts, step):
    d = np.hypot(*np.diff(pts, axis=0).T)
    s = np.concatenate([[0], np.cumsum(d)])
    if s[-1] == 0:
        return pts[:1]
    t = np.linspace(0, s[-1], max(2, int(s[-1] / step) + 1))
    return np.column_stack([np.interp(t, s, pts[:, 0]), np.interp(t, s, pts[:, 1])])


def hull(pts):
    p = sorted(set(map(tuple, np.round(pts, 3))))
    if len(p) < 3:
        return np.array(p)

    def half(p):
        o = []
        for q in p:
            while len(o) > 1 and (o[-1][0] - o[-2][0]) * (q[1] - o[-2][1]) - (o[-1][1] - o[-2][1]) * (q[0] - o[-2][0]) <= 0:
                o.pop()
            o.append(q)
        return o
    a, b = half(p), half(p[::-1])
    return np.array(a[:-1] + b[:-1])


def tight_box(h):
    """Smallest rectangle round a hull: (centre x, y, long side, short side, direction of the long side in degrees)."""
    best = None
    for a, b in zip(h, np.roll(h, -1, axis=0)):
        t = math.atan2(b[1] - a[1], b[0] - a[0])
        c, s = math.cos(-t), math.sin(-t)
        q = h @ np.array([[c, s], [-s, c]])
        lo, hi = q.min(0), q.max(0)
        w, d = hi - lo
        if best is None or w * d < best[0]:
            m = (lo + hi) / 2 @ np.array([[c, -s], [s, c]])
            best = (w * d, m[0], m[1], *((w, d, math.degrees(t)) if w >= d else (d, w, math.degrees(t) + 90)))
    _, x, y, w, d, rot = best
    return x, y, w, d, (rot + 90) % 180 - 90


def polygon_area(p):
    x, y = p[:, 0], p[:, 1]
    return abs(float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))) / 2


def classify(s):
    """Names a closed outline by its form and fills in its centre, size and direction."""
    if not s.closed or s.length < 12:
        return s
    p = resample(s.pts, max(0.5, s.length / 160))[:-1]
    h = hull(p)
    if len(h) < 3:
        return s
    s.area = polygon_area(p)
    s.x, s.y, s.w, s.h, s.rot = map(float, tight_box(h))
    ha = polygon_area(h)
    solid = s.area / ha if ha else 0
    fill = s.area / (s.w * s.h) if s.w * s.h else 0
    c = p.mean(0)
    rs = np.hypot(*(p - c).T)
    if rs.std() < 0.035 * rs.mean() and s.w < 1.12 * s.h:
        s.kind, s.r = 'circle', float(rs.mean())
        s.x, s.y = map(float, c)
        return s
    if solid > 0.96:
        if s.w > 2.2 * s.h:
            end = s.w * s.h - (1 - math.pi / 4) * s.h ** 2   # a slot: two half circles at the ends
            if abs(s.area - end) < 0.035 * s.w * s.h and fill < 0.99:
                s.kind = 'slot'
            elif fill > 0.9:
                s.kind = 'bar'
            elif fill > 0.6:
                s.kind = 'bat'                                # tapered with round ends: a flipper, a long insert
            else:
                s.kind = 'triangle'
        elif fill > 0.86:
            s.kind = 'box'
        elif 0.45 < fill < 0.72:
            s.kind = 'triangle'
        else:
            s.kind = 'blob'
    elif solid > 0.45:
        s.kind = 'arrow' if 0.25 < fill < 0.7 and mirror(p, s) else 'outline'
    else:
        s.kind = 'outline'
    return s


def mirror(p, s):
    """Is the outline its own mirror image about the long or the short axis of its box?"""
    best = 9e9
    for a in (s.rot, s.rot + 90):
        t = math.radians(a)
        u = np.array([math.cos(t), math.sin(t)])
        q = p - [s.x, s.y]
        m = 2 * np.outer(q @ u, u) - q
        d = np.sqrt(((m[:, None, :] - q[None, :, :]) ** 2).sum(2)).min(1)
        best = min(best, float(d.mean()))
    return best < 0.04 * s.w


def fit_circle(p):
    """(x, y, r, largest miss) of the circle through these points, or None for a straight line."""
    m = p.mean(0)
    u, v = p[:, 0] - m[0], p[:, 1] - m[1]
    z = u * u + v * v
    a, b, c, d, e = float(u @ u), float(u @ v), float(v @ v), float(u @ z) / 2, float(v @ z) / 2
    det = a * c - b * b
    if det <= 1e-9 * (a + c) ** 2:
        return None
    x, y = (d * c - e * b) / det, (e * a - d * b) / det
    r = math.sqrt(x * x + y * y + (a + c) / len(u))
    return x + float(m[0]), y + float(m[1]), r, float(np.abs(np.hypot(u - x, v - y) - r).max())


def bends(p, n, rmax):
    """For every start point: do the next n points bend like a circle no larger than rmax?"""
    w = np.lib.stride_tricks.sliding_window_view(p, n, axis=0)
    q = w - w.mean(2, keepdims=True)
    u, v = q[:, 0], q[:, 1]
    z = u * u + v * v
    a, b, c, d, e = (u * u).sum(1), (u * v).sum(1), (v * v).sum(1), (u * z).sum(1) / 2, (v * z).sum(1) / 2
    det = np.maximum(a * c - b * b, 1e-12)
    x, y = (d * c - e * b) / det, (e * a - d * b) / det
    return np.sqrt(x * x + y * y + (a + c) / n) <= rmax


def arcs(shapes, rmin=3.6, rmax=75, need=80):
    """Circles that are partly hidden: stretches of a line that bend evenly over at least `need` degrees (span says how far)."""
    out = []
    for s in shapes:
        if s.kind == 'circle' or s.length < 8:
            continue
        step = 1.5 if s.length > 40 else 0.8
        p = resample(s.pts, step)
        n, i = len(p), 0
        if n < 7:
            continue
        good = bends(p, 6, 1.6 * rmax)
        while i < n - 6:
            if not good[i]:
                i += 1
                continue
            best, j = None, i + 6
            while j <= n:
                c = fit_circle(p[i:j])
                if c is not None and c[3] <= max(0.35, 0.012 * c[2]) and c[2] <= 1.5 * rmax:
                    best = (j, c)
                elif best or j - i > 14:
                    break
                j += 2
            if best:
                j, (x, y, r, e) = best
                span = math.degrees((j - i) * step / r)
                if rmin <= r <= rmax and span >= need:
                    q = Shape(p[i:j], False, s.ids)
                    q.kind, q.x, q.y, q.r, q.span = 'arc', x, y, r, min(360.0, span)
                    q.w = q.h = 2 * r
                    out.append(q)
                    i = j - 1
                    continue
            i += 2
    return out

def read(page, frame, width):
    """Every shape of the page's drawing: closed outlines named by form, partly hidden circles as arcs, and open lines."""
    s = [classify(q) for q in join(polylines(page, frame, width))]
    return s + arcs(s)


def rings(shapes, tol=1.6, span=200):
    """Circles about one centre (a post in its rubber, a screw in its washer): [(x, y, [radii, inner first])]."""
    out = []
    for c in sorted((s for s in shapes if s.kind == 'circle' or s.kind == 'arc' and s.span >= span), key=lambda c: -c.r):
        for g in out:
            if gap(g, (c.x, c.y)) <= tol:
                if all(abs(c.r - q) > 0.4 for q in g[2]):
                    g[2].append(c.r)
                break
        else:
            out.append([c.x, c.y, [c.r]])
    return [(x, y, sorted(r)) for x, y, r in out]
