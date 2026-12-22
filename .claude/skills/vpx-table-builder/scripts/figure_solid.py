"""Walls and rails from the manual's rubber figure, by asking where a ball can go.

Stern draws the rubber figure without ramps and plastics, so what is on it stands on the playfield. The bare wood has one flat
grey. Everything else is something: inserts, slots and labels lie flat and are taken out; what is left is solid. A ball (radius 25)
is rolled over every place it fits, starting from the inserts and the rollover slots; what it never covers is a wall. That gives
closed outlines, rounded where a ball can't reach into a corner, which is how the ball sees them.
Works on the page's picture in table units (figure_align.picture), 1 px = 1 unit. Used by read_figures.py.
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

BALL = 25


def blur(a, r):
    return np.asarray(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r)), np.float32)


def gradient(gray):
    a = blur(gray, 0.8)
    gx = np.zeros_like(a); gy = np.zeros_like(a)
    gx[:, 1:-1] = (a[:, 2:] - a[:, :-2]) / 2
    gy[1:-1] = (a[2:] - a[:-2]) / 2
    return gx, gy, np.hypot(gx, gy)


def wood(gray, inner):
    """The bare playfield's grey: the commonest value inside the frame that isn't white."""
    v = gray[inner].astype(int)
    h = np.bincount(v[(v > 120) & (v < 251)], minlength=256)
    return int(np.argmax(h))


def distance(free):
    """For every pixel the distance to the nearest pixel that isn't free (exact, by columns and rows)."""
    h, w = free.shape
    big = 1e6
    g = np.where(free, big, 0.0)
    for y in range(1, h):
        g[y] = np.minimum(g[y], g[y - 1] + 1)
    for y in range(h - 2, -1, -1):
        g[y] = np.minimum(g[y], g[y + 1] + 1)
    g = np.minimum(g, 80.0)
    g2 = g * g
    out = g2.copy()
    for d in range(1, 80):
        out[:, d:] = np.minimum(out[:, d:], g2[:, :-d] + d * d)
        out[:, :-d] = np.minimum(out[:, :-d], g2[:, d:] + d * d)
    return np.sqrt(out)


def flood(mask, seeds):
    """The parts of a mask that hang together with one of the seed points."""
    from figure_labels import blobs
    im = Image.fromarray(np.where(mask, 0, 255).astype(np.uint8))
    for x, y in seeds:
        x, y = int(round(x)), int(round(y))
        if 0 <= y < mask.shape[0] and 0 <= x < mask.shape[1] and im.getpixel((x, y)) == 0:
            ImageDraw.floodfill(im, (x, y), 128)
    return np.asarray(im) == 128


def pieces(mask, least=1):
    """Connected parts of a mask: a label image (0 = none) and [(number, x0, y0, x1, y1, pixels)]."""
    h, w = mask.shape
    lab = np.zeros((h, w), np.int32)
    parent = [0]

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    runs, prev = [], []
    for y in range(h):
        d = np.diff(np.concatenate([[0], mask[y].astype(np.int8), [0]]))
        cur, p = [], 0
        for a, b in zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)):
            me = None
            while p < len(prev) and prev[p][1] < a:
                p += 1
            q = p
            while q < len(prev) and prev[q][0] <= b:
                r = root(prev[q][2])
                if me is None:
                    me = r
                elif r != me:
                    parent[r] = me
                q += 1
            if me is None:
                me = len(parent)
                parent.append(me)
            cur.append((a, b, me))
            runs.append((y, a, b, me))
        prev = cur
    box = {}
    for y, a, b, me in runs:
        r = root(me)
        q = box.get(r)
        box[r] = [a, y, b, y + 1, b - a] if q is None else [min(q[0], a), q[1], max(q[2], b), y + 1, q[4] + b - a]
    num = {r: i + 1 for i, r in enumerate(r for r in box if box[r][4] >= least)}
    for y, a, b, me in runs:
        lab[y, a:b] = num.get(root(me), 0)
    return lab, [(num[r], *map(int, box[r])) for r in num]


def contour(mask):
    """The outer edge of the largest part of a mask, as points round it (pixel corners)."""
    m = np.pad(mask, 1)
    ys, xs = np.nonzero(m)
    y, x = int(ys[0]), int(xs[ys == ys[0]][0])
    # walk along pixel edges, the mask on the right hand; positions are pixel corners
    pos, d = (x, y), 0
    dirs = [(1, 0), (0, 1), (-1, 0), (0, -1)]
    start, out = (pos, d), []

    def solid(px, py):
        return bool(m[py, px])
    while True:
        px, py = pos
        # the two pixels ahead of this corner, left and right of the walking direction
        a = {0: ((px, py - 1), (px, py)), 1: ((px, py), (px - 1, py)), 2: ((px - 1, py), (px - 1, py - 1)), 3: ((px - 1, py - 1), (px, py - 1))}[d]
        left, right = solid(*a[0]), solid(*a[1])
        if left:
            nd = (d - 1) % 4
        elif right:
            nd = d
        else:
            nd = (d + 1) % 4
        if nd != d:
            out.append((px - 1, py - 1))
            d = nd
            if (pos, d) == start:
                break
            continue
        pos = (px + dirs[d][0], py + dirs[d][1])
        if (pos, d) == start:
            break
    return np.array(out, float)


def simplify(p, tol):
    """Douglas-Peucker on a closed outline."""
    if len(p) < 5:
        return p
    a = int(np.argmax(((p - p[0]) ** 2).sum(1)))

    def run(q):
        keep = np.zeros(len(q), bool)
        keep[[0, -1]] = True
        st = [(0, len(q) - 1)]
        while st:
            i, j = st.pop()
            if j - i < 2:
                continue
            u = q[j] - q[i]
            n = math.hypot(*u)
            v = q[i + 1:j] - q[i]
            d = np.abs(v[:, 0] * u[1] - v[:, 1] * u[0]) / n if n > 1e-9 else np.hypot(*v.T)
            k = int(np.argmax(d))
            if d[k] > tol:
                k += i + 1
                keep[k] = True
                st += [(i, k), (k, j)]
        return q[keep]
    return np.concatenate([run(p[:a + 1])[:-1], run(np.concatenate([p[a:], p[:1]]))[:-1]])


def flat_things(gray, solid, base):
    """Parts of the solid mask that only lie in the wood: a thin rim, light inside, all round free. Inserts the switch figure hides,
    slots, holes for lamps. Returns their mask and list [(x, y, w, h, pixels, filled)]."""
    out, items = np.zeros_like(solid), []
    # an insert's inside may have the wood's grey, so look at closed rims: what the free wood can't be reached from
    lab, ps = pieces(~solid, 1)
    if not ps:
        return out, items
    main = max(ps, key=lambda q: q[5])[0]
    lab2, ps2 = pieces(lab != main, 60)
    for n, x0, y0, x1, y1, area in ps2:
        w, h = x1 - x0, y1 - y0
        if max(w, h) > 128 or min(w, h) < 9 or area > 9000:
            continue
        m = lab2[y0:y1, x0:x1] == n
        g = gray[y0:y1, x0:x1]
        inner = distance(np.pad(m, 1))[1:-1, 1:-1] > 4
        if not inner.any():
            continue
        v = g[inner]
        if np.percentile(v, 4) > 128 and np.percentile(g[m], 2) > 60:   # nothing dark inside, no thick black ring
            out[y0:y1, x0:x1] |= m
            items.append(((x0 + x1) / 2, (y0 + y1) / 2, w, h, area))
    return out, items


def rounds(gray, radii, dark=False):
    """Circles by their edges: for every radius a map of how much of the rim is there (0 to 1), by the centre's pixel.
    dark: only rims that are darker than what lies outside them."""
    gx, gy, g = gradient(gray)
    ys, xs = np.nonzero(g > 6)
    ux, uy = gx[ys, xs] / g[ys, xs], gy[ys, xs] / g[ys, xs]
    out = {}
    for r in radii:
        acc = np.zeros(gray.shape, np.float32)
        for s in ((-1,) if dark else (1, -1)):      # the gradient points from dark to light
            cx, cy = np.rint(xs + s * r * ux).astype(int), np.rint(ys + s * r * uy).astype(int)
            ok = (cx >= 0) & (cy >= 0) & (cx < gray.shape[1]) & (cy < gray.shape[0])
            a = np.zeros(gray.shape, np.float32)
            np.add.at(a, (cy[ok], cx[ok]), 1)
            acc = np.maximum(acc, a)
        k = np.asarray(Image.fromarray(acc).filter(ImageFilter.BoxBlur(1)), np.float32) * 9   # centres scatter by a pixel
        out[r] = k / (2 * math.pi * r * 1.6)
    return out


def peaks(maps, least, apart):
    """[(score, x, y, r)] of the best circles, none closer than `apart` to a better one."""
    c = []
    for r, m in maps.items():
        for _ in range(4000):
            pass
        ys, xs = np.nonzero(m >= least)
        c += [(float(m[y, x]), int(x), int(y), r) for y, x in zip(ys, xs)]
    out = []
    for s, x, y, r in sorted(c, reverse=True):
        if all(math.hypot(x - o[1], y - o[2]) >= apart for o in out):
            out.append((s, x, y, r))
            if len(out) > 400:
                break
    return out


def walls(gray, off, width, height, clear, seeds, tol=14):
    """Everything a ball can't get to. gray: the rubber figure in table units; off: the unit of its first pixel; clear: polygons
    [(points)] of flat things known from the switch figure and of labels drawn over the figure; seeds: places a ball surely
    gets to. Returns {'outlines': [points], 'reach': mask, 'solid': mask, 'flat': [...], 'grey': n}."""
    inner = np.zeros(gray.shape, bool)
    inner[-off:-off + height, -off:-off + width] = True
    base = wood(gray, inner)
    solid = np.abs(gray.astype(np.float32) - base) > tol
    im = Image.fromarray(solid.astype(np.uint8))
    d = ImageDraw.Draw(im)
    for p in clear:
        d.polygon([(x - off, y - off) for x, y in p], fill=0, outline=0)
    solid = np.asarray(im) > 0
    solid[~inner] = True
    flat, items = flat_things(gray, solid, base)
    solid = solid & ~flat
    # specks: a few pixels alone are print, not parts
    lab, ps = pieces(solid, 1)
    small = np.zeros(len(ps) + 2, bool)
    for n, x0, y0, x1, y1, a in ps:
        small[n] = max(x1 - x0, y1 - y0) < 7
    solid &= ~small[lab]
    room = distance(~solid)
    ok = room >= BALL - 3          # the lines have a width of their own, about 3 units on each side
    lab, ps = pieces(ok, 1)
    hit = set()
    for x, y in seeds:
        x, y = int(round(x - off)), int(round(y - off))
        w = lab[max(0, y - 12):y + 13, max(0, x - 12):x + 13]
        hit |= set(np.unique(w[w > 0]).tolist())
    centre = np.isin(lab, list(hit)) if hit else np.zeros_like(ok)
    reach = distance(~centre) <= BALL - 3
    shut = ~reach & inner
    lab, ps = pieces(shut, 40)
    out = []
    for n, x0, y0, x1, y1, a in sorted(ps, key=lambda q: -q[5]):
        p = contour(lab[y0:y1, x0:x1] == n) + [x0 + off, y0 + off]
        out.append({'pts': simplify(p, 1.6), 'area': a, 'box': [x0 + off, y0 + off, x1 + off, y1 + off]})
    return {'outlines': out, 'reach': reach, 'solid': solid, 'flat': [(x + off, y + off, w, h, a) for x, y, w, h, a in items], 'grey': base}
