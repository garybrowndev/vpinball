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


def distance(free, most=80):
    """For every pixel the distance to the nearest pixel that isn't free (exact, by columns and rows), up to `most`."""
    h, w = free.shape
    g = np.where(free, most, 0).astype(np.int32)
    for y in range(1, h):
        np.minimum(g[y], g[y - 1] + 1, out=g[y])
    for y in range(h - 2, -1, -1):
        np.minimum(g[y], g[y + 1] + 1, out=g[y])
    g *= g
    out = g.copy()
    for d in range(1, min(most, w)):
        far = g + d * d
        np.minimum(out[:, d:], far[:, :-d], out=out[:, d:])
        np.minimum(out[:, :-d], far[:, d:], out=out[:, :-d])
    return np.sqrt(out)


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


def standing(gray, grey, line=55, lighter=6, darker=14):
    """Pixels that aren't bare wood: patches of another shade, and lines dark enough to be an edge (print and cut-outs in the wood are
    drawn fainter)."""
    d = gray.astype(np.float32) - grey
    other = (d > lighter) | (d < -darker)
    d = np.abs(d)
    m = Image.fromarray((other * 255).astype(np.uint8))
    patch = np.asarray(m.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.MaxFilter(5))) > 0
    near = np.asarray(Image.fromarray(np.clip(d, 0, 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(7))) > line
    return patch | other & near


def flat_things(gray, solid):
    """Parts of the solid mask that only lie in the wood: a thin rim of their own, light inside: inserts the switch figure hides,
    slots, holes for lamps. Returns their mask and a list [(x, y, w, h, pixels, centre of area x, y)]."""
    out, items = np.zeros_like(solid), []
    lab, ps = pieces(solid, 30)
    for n, x0, y0, x1, y1, area in ps:
        w, h = x1 - x0, y1 - y0
        if max(w, h) > 128 or min(w, h) < 9:
            continue
        rim = np.pad(lab[y0:y1, x0:x1] == n, 1)
        hl, hs = pieces(~rim, 1)
        full = (hl != hl[0, 0])[1:-1, 1:-1]          # the part with its inside
        a = int(full.sum())
        if a > 9000 or a < 0.3 * w * h or max(w, h) > 95 and a < 0.2 * max(w, h) ** 2:      # longer than a slot and as thin: a lane guide
            continue
        g = gray[y0:y1, x0:x1]
        inner = distance(np.pad(full, 1))[1:-1, 1:-1] > 4
        if not inner.any() or np.percentile(g[inner], 4) <= 128 or np.percentile(g[full], 2) <= 60:   # dark inside, or a thick black ring: a part
            continue
        out[y0:y1, x0:x1] |= full
        ys, xs = np.nonzero(full)
        items.append(((x0 + x1) / 2, (y0 + y1) / 2, w, h, a, float(xs.mean() + x0), float(ys.mean() + y0)))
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
        h = 1 if r < 27 else 2 if r < 45 else 3     # centres scatter, by more the larger the circle: add up what falls within h
        a = np.pad(acc, h)
        a = sum(a[k:k + acc.shape[0]] for k in range(2 * h + 1))
        out[r] = sum(a[:, k:k + acc.shape[1]] for k in range(2 * h + 1)) / (2 * math.pi * r * 1.6)
    return out


def peaks(maps, least, apart):
    """[(score, x, y, r)] of the best circles, none closer than `apart` to a better one."""
    c = []
    for r, m in maps.items():
        ys, xs = np.nonzero(m >= least)
        c += zip(m[ys, xs].tolist(), xs.tolist(), ys.tolist(), [r] * len(ys))
    out = []
    taken = np.zeros(next(iter(maps.values())).shape, bool)
    a = int(apart)
    disc = np.hypot(*np.mgrid[-a:a + 1, -a:a + 1]) < apart
    for s, x, y, r in sorted(c, reverse=True):
        if taken[y, x]:
            continue
        out.append((s, x, y, r))
        y0, x0 = max(0, y - a), max(0, x - a)
        w = taken[y0:y + a + 1, x0:x + a + 1]
        w |= disc[y0 - y + a:y0 - y + a + w.shape[0], x0 - x + a:x0 - x + a + w.shape[1]]
    return out


def windows(gray, grey):
    """Even patches with a plain form and at most a thin rim, where they touch a wall's line or a post: inserts and cut-outs in the
    wood. Returns their mask and a list like flat_things'."""
    g = gradient(gray)[2]
    lab, ps = pieces((g < 3) & (gray > 135) & (gray < 246) & (np.abs(gray.astype(int) - grey) > 5), 250)
    out, items = np.zeros(gray.shape, bool), []
    for n, x0, y0, x1, y1, a in ps:
        w, h = x1 - x0, y1 - y0
        if max(w, h) > 66 or min(w, h) < 18 or max(w, h) > 1.4 * min(w, h):
            continue
        rim = np.pad(lab[y0:y1, x0:x1] == n, 1)
        hl, _ = pieces(~rim, 1)
        full = (hl != hl[0, 0])[1:-1, 1:-1]
        v = gray[y0:y1, x0:x1][full]
        if full.sum() < 0.7 * w * h or (np.abs(v.astype(float) - np.median(v)) > 12).mean() > 0.12:
            continue
        Y0, X0, Y1, X1 = max(0, y0 - 8), max(0, x0 - 8), y1 + 8, x1 + 8
        m = np.zeros((Y1 - Y0, X1 - X0), np.uint8)
        m[y0 - Y0:y1 - Y0, x0 - X0:x1 - X0] = full
        m = np.asarray(Image.fromarray(m * 255).filter(ImageFilter.MaxFilter(13))) > 0
        out[Y0:Y1, X0:X1] |= m[:out.shape[0] - Y0, :out.shape[1] - X0]
        items.append(((x0 + x1) / 2, (y0 + y1) / 2, w + 5, h + 5, int(full.sum() * (w + 5) * (h + 5) / (w * h)), (x0 + x1) / 2, (y0 + y1) / 2))
    return out, items

def beside(solid, hidden):
    """The mask under hidden places (number boxes, leader lines): like the nearest place beside them. Print and thin rims count as
    what they lie in, so a box over a wall's edge continues the edge about where it was."""
    out = solid.copy()
    left = hidden.copy()
    for _ in range(80):
        if not left.any():
            break
        ys, xs = np.nonzero(left)
        n, s = np.zeros(len(ys)), np.zeros(len(ys))
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)):
            y, x = np.clip(ys + dy, 0, left.shape[0] - 1), np.clip(xs + dx, 0, left.shape[1] - 1)
            k = ~left[y, x]
            n += k
            s += k & out[y, x]
        ok = n > 0
        out[ys[ok], xs[ok]] = s[ok] > n[ok] / 2
        left[ys[ok], xs[ok]] = False
    return out


def slit(q, hole, outside):
    """Opens a hole (mask) of a part (mask q) to the outside (mask) the shortest way, two pixels wide."""
    ys, xs = np.nonzero(hole)
    for most in (24, 80, 240, 720, 2160):
        y0, x0 = max(0, ys.min() - most), max(0, xs.min() - most)
        c = (slice(y0, ys.max() + most + 1), slice(x0, xs.max() + most + 1))
        if outside[c].any():
            d = np.where(hole[c], distance(~outside[c], most), 1e9)
            y, x = np.unravel_index(np.argmin(d), d.shape)
            if d[y, x] < most:
                break
    v, u = np.nonzero(outside[c])
    k = int(np.argmin((v - y) ** 2 + (u - x) ** 2))
    n = 2 * max(abs(v[k] - y), abs(u[k] - x)) + 1
    for a, b in {(int(round(s)), int(round(t))) for s, t in zip(np.linspace(y, v[k], n), np.linspace(x, u[k], n))}:
        q[y0 + a:y0 + a + 2, x0 + b:x0 + b + 2] = False


def without_holes(mask, small=60):
    """Cuts parts of a mask into pieces without holes (a wall outline can't have one): tiny holes are filled, others are opened to the
    outside the shortest way. Returns [(piece as mask, x0, y0)]."""
    out = []
    todo = [(mask, 0, 0)]
    while todo:
        m, ox, oy = todo.pop()
        lab, ps = pieces(m, 40)
        for n, x0, y0, x1, y1, a in ps:
            q = np.pad(lab[y0:y1, x0:x1] == n, 1)
            hl, hs = pieces(~q, 1)
            outside = hl[0, 0]
            hs = [h for h in hs if h[0] != outside]
            for h in hs:
                if h[5] < small:
                    q[hl == h[0]] = True
            hs = [h for h in hs if h[5] >= small]
            if not hs:
                out.append((q[1:-1, 1:-1], x0 + ox, y0 + oy))
                continue
            slit(q, hl == max(hs, key=lambda h: h[5])[0], hl == outside)
            todo.append((q[1:-1, 1:-1], x0 + ox, y0 + oy))
    return out


def walls(solid, inner, gray, off, seeds, lanes=(), pops=()):
    """Everything a ball can't cover. solid: what isn't bare wood (without the flat things); inner: the table; off: the unit
    of the first pixel; seeds: places a ball surely gets to; lanes: [(left, right, y)], open up to the next place a ball gets to;
    pops: [(x, y, body's radius, cap's radius)]: a ball rolls under the cap up to the body, and the body is a part of its own.
    Returns {'outlines': [{'pts', 'area', 'box'}], 'reach': mask, 'solid': mask, 'cut_off': [(x, y, pixels)]}."""
    Y, X = np.ogrid[off:off + solid.shape[0], off:off + solid.shape[1]]
    caps, bodies = np.zeros(solid.shape, bool), np.zeros(solid.shape, bool)
    for x, y, body, cap in pops:
        caps |= (X - x) ** 2 + (Y - y) ** 2 <= (cap + 5) ** 2            # with its blurred rim
        bodies |= (X - x) ** 2 + (Y - y) ** 2 <= body ** 2
    solid &= ~caps | ~inner
    # specks: a few pixels alone are print, not parts
    lab, ps = pieces(solid, 1)
    small = np.zeros(len(ps) + 2, bool)
    for n, x0, y0, x1, y1, a in ps:
        small[n] = max(x1 - x0, y1 - y0) < 7
    solid &= ~small[lab]
    room = distance(~(solid | bodies))
    ok = room >= BALL - 3          # the lines have a width of their own, about 3 units on each side
    lab, ps = pieces(ok, 1)
    hit = set()
    for x, y in seeds:
        x, y = int(round(x - off)), int(round(y - off))
        w = lab[max(0, y - 12):y + 13, max(0, x - 12):x + 13]
        hit |= set(np.unique(w[w > 0]).tolist())
    centre = np.isin(lab, list(hit)) if hit else np.zeros_like(ok)
    reach = distance(~centre) <= BALL - 3
    reach |= caps & inner
    for left, right, y in lanes:
        a, b, y = int(round(left - off)), int(round(right - off)), int(round(y - off))
        over = np.flatnonzero(reach[:y, (a + b) // 2])
        reach[(over[-1] if len(over) else y - 400):np.flatnonzero(inner[:, a])[-1] + 1, a:b] = True
    out = []
    for m, x0, y0 in without_holes(~reach & inner):
        g = gray[y0:y0 + m.shape[0], x0:x0 + m.shape[1]][m]
        if m.sum() < 2500 and (g < 110).mean() < 0.01:       # a corner of wood between inserts, nothing stands there
            reach[y0:y0 + m.shape[0], x0:x0 + m.shape[1]] |= m
            continue
        p = contour(m) + [x0 + off, y0 + off]
        out.append({'pts': simplify(p, 1.6).tolist(), 'area': int(m.sum()), 'box': [int(x0 + off), int(y0 + off), int(x0 + off + m.shape[1]), int(y0 + off + m.shape[0])]})
    out.sort(key=lambda o: -o['area'])
    # places with room for a ball that no ball gets to: something is drawn across the way in (a gate, a ramp's flap), or it is a toy's inside
    cut = [((x0 + x1) / 2 + off, (y0 + y1) / 2 + off, a) for n, x0, y0, x1, y1, a in ps if n not in hit and a > 250 and inner[(y0 + y1) // 2, (x0 + x1) // 2] and not reach[(y0 + y1) // 2, (x0 + x1) // 2]]
    return {'outlines': out, 'reach': reach, 'solid': solid, 'cut_off': cut}


class Lines:
    """The switch figure's lines as a fine picture (3 px per unit), to move the read outlines onto them."""
    def __init__(self, shapes, width, height, skip=(), picture=None):
        self.k, self.off = 3, -10
        im = Image.new('L', ((width + 20) * self.k, (height + 20) * self.k), 0)
        d = ImageDraw.Draw(im)
        for s in shapes:
            if s.kind != 'arc' and id(s) not in skip and s.length > 25:
                d.line([((x - self.off) * self.k, (y - self.off) * self.k) for x, y in s.pts], fill=255)
        self.a = np.asarray(im) > 0
        if picture:                      # the figure is one itself: (ink, offset)
            ink, off = picture
            v = Image.fromarray((np.clip(ink, 0, 1) * 255).astype(np.uint8))
            x = (self.off - off, self.off - off)
            self.a = np.asarray(v.transform(im.size, Image.AFFINE, (1 / self.k, 0, x[0], 0, 1 / self.k, x[1]), Image.BICUBIC)) > 64

    def at(self, p):
        q = np.rint((p - self.off) * self.k).astype(int)
        ok = (q[..., 0] >= 0) & (q[..., 1] >= 0) & (q[..., 0] < self.a.shape[1]) & (q[..., 1] < self.a.shape[0])
        out = np.zeros(q.shape[:-1], bool)
        out[ok] = self.a[q[..., 1][ok], q[..., 0][ok]]
        return out


def snap(pts, lines, inside, usual=2.6, reach=7.0):
    """An outline from the picture (good to about 3 units) moved onto the drawing's lines, edge by edge. inside(points) tells which
    side is solid. Where the drawing shows no line it moves in by the usual amount, the picture's own blur. Returns (points, share of the
    length that lies on a drawn line)."""
    p = np.array(pts, float)
    n = len(p)
    if n < 3:
        return p, 0.0
    a, b = p, np.roll(p, -1, 0)
    d = b - a
    ln = np.hypot(*d.T)
    u = d / np.maximum(ln, 1e-9)[:, None]
    v = np.stack([-u[:, 1], u[:, 0]], 1)
    m = (a + b) / 2
    s = np.where(inside(m + 4 * v), 1.0, -1.0)
    v = v * s[:, None]                                 # into the solid
    steps = np.arange(0.2, reach + 0.01, 0.33)         # the picture's edge always lies outside the line it blurs
    move, on = np.full(n, usual), np.zeros(n)
    for i in range(n):
        if ln[i] < 5:
            continue
        t = np.arange(1.5, ln[i] - 1, 1.5)
        q = a[i] + t[:, None] * u[i]
        hit = lines.at(q[None] + steps[:, None, None] * v[i])
        share = hit.mean(1)
        share = np.convolve(share, [0.5, 1, 0.5], 'same')   # a line that runs a little askew
        k = int(np.argmax(share - 0.09 * np.abs(steps - usual)))      # of two lines the one at the usual depth
        if share[k] > 0.6:
            move[i], on[i] = steps[k], 1
    for i in range(n):                                  # short edges go with their neighbours
        if ln[i] < 5:
            move[i] = (move[i - 1] + move[(i + 1) % n]) / 2
    q = a + v * move[:, None]
    out = []
    for i in range(n):                                  # corner between edge i-1 and edge i
        j = i - 1
        c = u[j, 0] * u[i, 1] - u[j, 1] * u[i, 0]
        e1, e2 = p[i] + v[j] * move[j], p[i] + v[i] * move[i]
        x = (e1 + e2) / 2
        if abs(c) > 0.25:
            w = e2 - e1
            x = e1 + u[j] * (w[0] * u[i, 1] - w[1] * u[i, 0]) / c
            if math.hypot(*(x - p[i])) > 12:
                x = (e1 + e2) / 2
        out.append(x)
    out = simplify(np.array(out), 2.2)
    return out, float((on * ln).sum() / max(1e-9, ln.sum()))
