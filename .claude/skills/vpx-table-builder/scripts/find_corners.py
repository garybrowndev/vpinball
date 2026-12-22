"""Proposes the corners and edges of a toy out of photos whose cameras are known, so that nobody reads them by hand: a person (or an
agent) only says yes or no to numbered points on a picture.

    python -X utf8 find_corners.py find <looks.json> <toy> --photos a,b,c [--box s0,t0,h0,s1,t1,h1] [--frame x,y,h,turn] [--out <folder>]
                                        [--max 40] [--tol 3] [--pad 8] [--part <mesh>] [--turn]
    python -X utf8 find_corners.py near <looks.json> <toy> <proposals.json> roofL@<photo>:812,440 roofR@-20,14,70 [--r 6]      for a corner find doesn't list
    python -X utf8 find_corners.py take <looks.json> <toy> <proposals.json> "1=roofFrontL 4 7-9"      the ones that are right
    python -X utf8 find_corners.py test <looks.json> <toy> <proposals.json>                          against corners read by hand

find   needs the photos' cameras (photo_cam.py: "cam" in <looks.json>) and a rough box round the toy, in the toy's own axes (s right along
       its front, t to the player, h up; "frame" as in plates.py, or --frame for a toy that has none yet). The box may be 5 to 10 units too
       large; --pad is added all round. Without --box: "find": {"photos": [...], "box": [...]} in the toy's entry. A big building goes part by
       part (porch, tower, gable), each with an --out of its own: the time grows much faster than the box. --part looks for the corners of one
       moving part (an open lid): every photo's "pose" of it, as plates.py uses it, is taken back first. --turn also says which way the toy's
       straight lines run, as far as the photos agree: a check of the frame's "turn".
       Writes <out>/<toy>-proposals.json, -points.jpg (every point in every photo, close up), -overview.jpg (points and edges on the photos)
       and -photos.jpg (the same photos bare, with the photo's own pixels along the edges, to read a rough place for near).
       <out> is <root>/corners by default: the pictures show the photos, so they stay out of the repo.
near   the way to a certain corner: say roughly where it is (within --r units), as pixels in one photo or better two (the same name twice), or as
       s,t,h. It answers with the three best places near there, close up in every photo: <toy>-near.json and -near.jpg, for take. It looks at
       all the points find kept, not only the listed ones. Printed brickwork, letters and the like fill find's list; near gets past them
take   writes the accepted points into the JSON the way hand readings stand there: "corners" of the toy (s, t, h) and "see" of each photo that
       shows the point. photo_cam.py and `plates.py corners` go on from there. A number without a name gets one: <toy>7 (from near: the name it has)
test   how many hand-read corners inside the box were found, how far off, what near makes of rough readings, and how many proposals lie on none of the toy's faces

How: in each photo straight edges are found (colour gradient, grown into lines), and every place where two of them end or meet is a corner
candidate. Two candidates in two photos belong together when their lines of sight pass within --tol units, inside the box, when both edges run
the same way in space, and when the face between them shows the same print in both photos. Other photos then vote for or against it. Points
that share an edge the photos show strengthen each other.
Each point comes with: photos (how many show it as a corner), miss (units between it and those corners, on average) and s, t, h with
their own +- (from how well the lines are read, 1.5 px for the camera, and how far apart the views are). A point only two photos
from nearly the same side show has a large +- along the line of sight: that is what a third photo is for.
It can't find: corners only one photo shows, round shapes, a corner whose edges are shorter than 5 units. A part that stands differently in
one photo (an open lid) is found from the others only, or with --part."""
import glob
import json
import math
import os
import sys

os.environ.setdefault('OPENBLAS_NUM_THREADS', '2')
import numpy as np   # noqa: E402
from PIL import Image, ImageDraw, ImageFont   # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import photo_cam as pc   # noqa: E402

SCALE = 3.0          # photos are brought to about this many pixels per unit: the same thresholds then fit all of them
LONG = 5.0           # shortest edge that counts, in units
TONE = .5           # below this brightness (0..1) contrast counts more and more, as for the eye: an edge in the dark is an edge
LOW, HIGH = .012, .03                         # colour steps per pixel: an edge goes on above LOW, starts above HIGH
W = dict(support=.5, like=1.3, axis=.35, gap=.7, long=1.2, vote=1., edge=1., miss=.25)     # what a point's score is made of
PATCH = np.stack(np.meshgrid(np.linspace(.8, 9, 9), np.linspace(.8, 9, 9)), -1).reshape(-1, 2)      # places on the face beside a corner


# ---------------------------------------------------------------- straight edges in one photo
def blur(a, s):
    r = int(3 * s + 1)
    k = np.exp(-.5 * (np.arange(-r, r + 1) / s) ** 2)
    k /= k.sum()
    for ax in (0, 1):
        p = np.pad(a, [(r, r) if i == ax else (0, 0) for i in range(a.ndim)], 'edge')
        a = sum(w * p[tuple(slice(i, p.shape[ax] - 2 * r + i) if j == ax else slice(None) for j in range(a.ndim))] for i, w in enumerate(k))
    return a


def at(a, x, y):
    """bilinear"""
    x, y = np.clip(x, 0, a.shape[1] - 1.001), np.clip(y, 0, a.shape[0] - 1.001)
    i, j = x.astype(int), y.astype(int)
    u, v = x - i, y - j
    if a.ndim > 2:
        u, v = u[..., None], v[..., None]
    return (a[j, i] * (1 - u) + a[j, i + 1] * u) * (1 - v) + (a[j + 1, i] * (1 - u) + a[j + 1, i + 1] * u) * v


def edgels(im, low, sigma=1.1):
    """places (x, y), direction of the gradient and strength where the colour changes most: thin lines, to a fraction of a pixel"""
    b = blur(im, sigma)
    gx = np.zeros_like(b)
    gy = np.zeros_like(b)
    gx[:, 1:-1], gy[1:-1] = (b[:, 2:] - b[:, :-2]) / 2, (b[2:] - b[:-2]) / 2
    xx, yy, xy = (gx * gx).sum(2), (gy * gy).sum(2), (gx * gy).sum(2)
    m = np.sqrt((xx + yy + np.sqrt((xx - yy) ** 2 + 4 * xy * xy)) / 2)      # all three colours together (Di Zenzo)
    th = .5 * np.arctan2(2 * xy, xx - yy)
    s = np.cos(th) * gx.sum(2) + np.sin(th) * gy.sum(2) < 0                 # it points from dark to light
    th = np.where(s, th + np.pi, th)
    j, i = np.nonzero(m > low)
    ok = (i > 2) & (j > 2) & (i < m.shape[1] - 3) & (j < m.shape[0] - 3)
    i, j = i[ok], j[ok]
    c, d = np.cos(th[j, i]), np.sin(th[j, i])
    p, q, z = at(m, i + c, j + d), at(m, i - c, j - d), m[j, i]
    k = (z >= p) & (z > q)
    o = (.5 * (q - p) / np.minimum(p + q - 2 * z, -1e-9))[k].clip(-.6, .6)
    i, j, c, d = i[k], j[k], c[k], d[k]
    return np.c_[i - o * c, j - o * d], np.arctan2(d, c), z[k], (j, i)


def fit(P):
    """middle, direction and rms of a straight line through points"""
    c = P.mean(0)
    w, v = np.linalg.eigh(np.cov((P - c).T))
    return c, v[:, 1], math.sqrt(max(w[0], 0))


def segments(im, shortest):
    """straight edges: [x0, y0, x1, y1] with the light side always on the same hand, and their strength. Lines are grown from the strongest places"""
    P, A, M, (J, I) = edgels(im, LOW)
    grid = np.full(im.shape[:2], -1, int)
    grid[J, I] = np.arange(len(P))
    grid = np.pad(grid, 2, constant_values=-1)
    near = [(a, b) for a in range(-2, 3) for b in range(-2, 3) if a or b]
    used = np.zeros(len(P), bool)
    ca, sa = np.cos(A), np.sin(A)
    out = []
    for s in np.argsort(-M):
        if M[s] < HIGH:
            break
        if used[s]:
            continue
        reg, todo, sc, ss = [s], [s], ca[s], sa[s]
        used[s] = True
        while todo:
            k = todo.pop()
            y, x = J[k] + 2, I[k] + 2
            n = math.hypot(sc, ss)
            for a, b in near:
                q = grid[y + a, x + b]
                if q < 0 or used[q] or ca[q] * sc + sa[q] * ss < .94 * n:                       # within 20 degrees of the line so far
                    continue
                if len(reg) > 6 and abs((P[q, 0] - P[s, 0]) * sc + (P[q, 1] - P[s, 1]) * ss) > (1.2 + .04 * math.dist(P[q], P[s])) * n:
                    continue
                used[q] = True
                reg.append(q)
                todo.append(q)
                sc, ss = sc + ca[q], ss + sa[q]
        if len(reg) >= .6 * shortest:
            out += split(P[reg], M[reg], (sc, ss), shortest)
    S = join(out, shortest)
    return ends(join(follow(S, P, A, M, shortest), shortest))


def follow(S, P, A, M, shortest):
    """each line goes on over a gap (a screw, a tab, a letter in front of it) when more of it lies behind"""
    out = []
    b = ((A % np.pi) / np.pi * 24).astype(int) % 24                                        # places by direction: only those that fit are looked at
    by = [np.nonzero(b == i)[0] for i in range(24)]
    for Q, m, g in S:
        c, d, _ = fit(Q)
        d = d if d @ g > 0 else -d
        for _ in range(2):
            i = int(((math.atan2(d[1], d[0]) + math.pi / 2) % math.pi) / math.pi * 24)
            k = np.concatenate([by[(i + o) % 24] for o in (-2, -1, 0, 1, 2)])
            k = k[np.abs((P[k] - c) @ [-d[1], d[0]]) < 1.2]
            k = k[np.abs(np.sin(A[k]) * d[0] - np.cos(A[k]) * d[1]) > .96]
            t = (P[k] - c) @ d
            o = np.argsort(t)
            k, u = k[o], t[o]
            w = (Q - c) @ d
            lo, hi = w.min(), w.max()
            runs = np.split(np.arange(len(k)), np.nonzero(np.diff(u) > 2.6)[0] + 1)
            runs = [(u[r[0]], u[r[-1]]) for r in runs if len(r) > 4 and u[r[-1]] - u[r[0]] > .3 * shortest]
            for a, b in sorted(runs):
                if b > hi and a - hi < min(3 * shortest, .5 * (hi - lo)):
                    hi = b
            for a, b in sorted(runs, reverse=True):
                if a < lo and lo - b < min(3 * shortest, .5 * (hi - lo)):
                    lo = a
            q = k[(u >= lo) & (u <= hi)]
            if len(q) <= len(Q):
                break
            Q, m = P[q], float(M[q].mean())
            c, e, r = fit(Q)
            d = e if e @ d > 0 else -e
            if r > .9:
                break
        out.append((Q, m, d))
    return out


def split(P, M, g, shortest, depth=0):
    """a grown region -> straight pieces: where it bends it is cut at the place farthest from its chord"""
    c, d, rms = fit(P)
    if d[0] * -g[1] + d[1] * g[0] < 0:
        d = -d
    t = (P - c) @ d
    if t.max() - t.min() < shortest:
        return []
    if rms > .75 and depth < 4:
        o = np.argsort(t)
        a, b = P[o[:3]].mean(0), P[o[-3:]].mean(0)
        e = (b - a) / max(np.hypot(*(b - a)), 1e-9)
        f = np.abs((P - a) @ [-e[1], e[0]])
        k = t[f.argmax()]
        return [s for m in (t < k, t >= k) if m.sum() > 5 for s in split(P[m], M[m], g, shortest, depth + 1)]
    return [(P, float(M.mean()), d)]


def join(S, shortest):
    """pieces of one straight line, broken by print or shine, become one"""
    line = lambda P, d: (lambda c, e, r: (c, e if e @ d > 0 else -e, r))(*fit(P))
    S = [(P, m, *line(P, d)) for P, m, d in S]
    changed = True
    while changed and len(S) > 1:
        changed = False
        S.sort(key=lambda s: -len(s[0]))
        C, D = np.array([s[2] for s in S]), np.array([s[3] for s in S])
        T = np.array([[f((s[0] - s[2]) @ s[3]) for f in (np.min, np.max)] for s in S])
        dead = np.zeros(len(S), bool)
        for i in range(len(S)):
            if dead[i]:
                continue
            n = np.array([-D[i, 1], D[i, 0]])
            e0, e1 = C + D * T[:, :1], C + D * T[:, 1:]
            t = np.c_[(e0 - C[i]) @ D[i], (e1 - C[i]) @ D[i]]
            gap = np.maximum(t.min(1) - T[i, 1], T[i, 0] - t.max(1))
            L = T[:, 1] - T[:, 0]
            k = np.nonzero(~dead & (D @ D[i] > .9985) & (np.abs((e0 - C[i]) @ n) < 1.3) & (np.abs((e1 - C[i]) @ n) < 1.3) & (gap < np.minimum(30, .6 * (L + L[i]))))[0]
            k = k[k != i]
            if len(k):
                P = np.vstack([S[i][0]] + [S[q][0] for q in k])
                q = line(P, S[i][3])
                if q[2] < .9:
                    dead[k] = True
                    S[i] = (P, max(S[i][1], *(S[q][1] for q in k)), *q)
                    changed = True
        S = [s for s, x in zip(S, dead) if not x]
    return [(P, m, d) for P, m, c, d, r in S]


def ends(S):
    out = []
    for P, m, g in S:
        c, d, _ = fit(P)
        d = d if d @ g > 0 else -d
        t = (P - c) @ d
        out.append([*(c + d * t.min()), *(c + d * t.max()), m])
    return np.array(out).reshape(-1, 5)


def corner_points(S, k, most=3000):
    """every place where two edges end or meet. k = pixels per unit. Rows: x, y, edge 1, edge 2, direction 1 (x, y), direction 2, shorter length"""
    a, b = S[:, :2], S[:, 2:4]
    L = np.hypot(*(b - a).T)
    d = (b - a) / L[:, None]
    i, j = np.triu_indices(len(S), 1)
    cr = d[i, 0] * d[j, 1] - d[i, 1] * d[j, 0]
    m = np.abs(cr) > .3
    i, j, cr = i[m], j[m], cr[m]
    w = a[j] - a[i]
    ti = (w[:, 0] * d[j, 1] - w[:, 1] * d[j, 0]) / cr
    tj = (w[:, 0] * d[i, 1] - w[:, 1] * d[i, 0]) / cr
    g = lambda n: np.minimum(9 * k, .25 * L[n] + 1.3 * k)      # how far from its end an edge may still meet another: round corners, blur
    out = lambda t, n: np.maximum(-t, t - L[n])
    ok = (out(ti, i) < g(i)) & (out(tj, j) < g(j))
    end = lambda t, n: np.minimum(np.abs(t), np.abs(t - L[n])) < g(n)
    ei, ej = end(ti, i), end(tj, j)
    ok &= ei | ej
    i, j, ti, tj, ei, ej = i[ok], j[ok], ti[ok], tj[ok], ei[ok], ej[ok]
    p = a[i] + d[i] * ti[:, None]
    rows = []
    for si in (1, -1):
        for sj in (1, -1):
            u = np.where(ei, (ti < L[i] / 2) == (si > 0), (L[i] - ti if si > 0 else ti) > LONG * k)      # an edge that ends here goes one way; one that runs on, both
            v = np.where(ej, (tj < L[j] / 2) == (sj > 0), (L[j] - tj if sj > 0 else tj) > LONG * k)
            m = u & v
            rows.append(np.c_[p[m], i[m], j[m], d[i[m]] * si, d[j[m]] * sj, np.minimum(np.where(ei, L[i], L[i] / 2), np.where(ej, L[j], L[j] / 2))[m]])
    r = np.vstack(rows)
    return r[np.argsort(-r[:, 8])[:most]]


# ---------------------------------------------------------------- one photo, ready
class View:
    def __init__(self, root, key, p, cam, B, only_look=False):
        """B: the box's corners on the table"""
        im = Image.open(pc.photo_path(root, p['file'])).convert('RGB')
        self.key, c = key, B.mean(0)
        uv, z = pc.project(cam, B, True)
        if (z <= 0).any():
            raise SystemExit('%s: the box lies behind this camera' % key)
        self.native = float(cam[0] / pc.project(cam, [c], True)[1][0])
        q = float(np.clip(SCALE / self.native, .2, 2))
        lo = np.maximum(uv.min(0) - 12, 0).astype(int)
        hi = np.minimum(uv.max(0) + 12, im.size).astype(int)
        if (hi - lo).min() < 20:
            raise SystemExit('%s does not show the box' % key)
        w, h = np.maximum(((hi - lo) * q).round().astype(int), 8)
        self.pic = im.crop((*map(int, lo), *map(int, hi))).resize((int(w), int(h)), Image.LANCZOS)
        self.lo, self.q = lo, np.array([w, h]) / (hi - lo)
        self.cam, self.k = cam, self.native * q
        if only_look:
            return
        self.im = np.log1p(np.asarray(self.pic, np.float32) / 255 / TONE) / math.log1p(1 / TONE)
        self.eye = pc.eye(cam)
        S = segments(self.im, LONG * self.k)
        hide = Image.new('L', im.size, 0)
        for poly in p.get('hide', []):
            ImageDraw.Draw(hide).polygon([tuple(v) for v in poly], fill=255)
        hide = np.asarray(hide)
        inside = lambda P: hide[tuple(np.clip(self.back(P).round().astype(int), 0, np.array(im.size) - 1).T[::-1])] > 0
        if len(S):
            S = S[~(inside(S[:, :2]) & inside(S[:, 2:4]))]
        self.S = S
        self.C = corner_points(S, self.k) if len(S) > 1 else np.zeros((0, 9))
        self.ray = self.rays(self.C[:, :2]) if len(self.C) else np.zeros((0, 3))
        long = np.hypot(S[:, 2] - S[:, 0], S[:, 3] - S[:, 1]) if len(S) else np.zeros(0)
        self.L = np.sort(long[self.C[:, 2:4].astype(int)], 1) if len(self.C) else np.zeros((0, 2))       # both edges of a place, shorter first
        n = np.cross(self.rays(S[:, :2]), self.rays(S[:, 2:4]))                 # the plane through the eye and each edge
        self.N = n / np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
        self.edge_maps()

    def back(self, P):
        return np.asarray(P) / self.q + self.lo

    def rays(self, P):
        return pc.ray(self.cam, self.back(P))[1]

    def see(self, X):
        X = np.asarray(X, float)
        return ((pc.project(self.cam, X.reshape(-1, 3)) - self.lo) * self.q).reshape(*X.shape[:-1], 2)

    def edge_maps(self, bins=12):
        """for each direction: where an edge of that direction runs, 2 pixels wide on both sides"""
        h, w = self.im.shape[:2]
        self.maps = np.zeros((bins, h, w), bool)
        for x0, y0, x1, y1, _ in self.S:
            b = int((math.atan2(y1 - y0, x1 - x0) % math.pi) / math.pi * bins) % bins
            n = int(math.hypot(x1 - x0, y1 - y0)) + 2
            x, y = np.linspace(x0, x1, n).round().astype(int), np.linspace(y0, y1, n).round().astype(int)
            for a in range(-2, 3):
                for c in range(-2, 3):
                    self.maps[b, np.clip(y + a, 0, h - 1), np.clip(x + c, 0, w - 1)] = True
        self.maps = self.maps | np.roll(self.maps, 1, 0) | np.roll(self.maps, -1, 0)

    def along(self, X, d, a, b, n=10):
        """share of the way from X + a d to X + b d (rows) where the photo has an edge of that direction"""
        t = np.linspace(0, 1, n)[:, None]
        p = self.see(X[:, None] + d[:, None] * (np.asarray(a)[:, None, None] * (1 - t) + np.asarray(b)[:, None, None] * t))
        e = p[:, -1] - p[:, 0]
        k = ((np.arctan2(e[:, 1], e[:, 0]) % np.pi) / np.pi * len(self.maps)).astype(int) % len(self.maps)
        h, w = self.im.shape[:2]
        x, y = p[..., 0].round().astype(int), p[..., 1].round().astype(int)
        ok = (x >= 0) & (y >= 0) & (x < w) & (y < h)
        return (self.maps[k[:, None], np.clip(y, 0, h - 1), np.clip(x, 0, w - 1)] & ok).mean(1)


# ---------------------------------------------------------------- photos together
class Frame:
    def __init__(self, f):
        a = math.radians(f['turn'])
        self.at = np.array(f['at'], float)
        self.R = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1.]])

    def table(self, P):
        return np.asarray(P, float) @ self.R.T + self.at

    def own(self, X):
        return (np.asarray(X, float) - self.at) @ self.R


def cameras(J, toy, keys, F, part=None):
    """the photos' cameras; with a part: as if they had moved and the part had stood still ("pose" and "pivot": plates.py)"""
    cams = {k: np.array(J['photos'][k]['cam'], float) for k in keys}
    M = J.get('toys', {}).get(toy, {}).get('meshes', {})
    if part and part not in M:
        raise SystemExit('%s has no part %s, only: %s' % (toy, part, ', '.join(M)))
    for k in keys:
        q = J['photos'][k].get('pose', {}).get(M[part].get('home', part)) if part else None
        if not q:
            continue
        z, x = math.radians(q.get('turn', 0)), math.radians(q.get('lift', 0))
        Q = np.array([[math.cos(z), -math.sin(z), 0], [math.sin(z), math.cos(z), 0], [0, 0, 1]]) @ np.array([[1, 0, 0], [0, math.cos(x), -math.sin(x)], [0, math.sin(x), math.cos(x)]])
        c = np.array(M[part].get('pivot', [0, 0, 0]), float)
        A = F.R @ Q @ F.R.T                                          # where a point of the table goes with the part: A X + b
        b = F.at - A @ F.at + F.R @ (c - Q @ c)
        R, S = pc.rot(cams[k][1:4]), np.diag([1, 1, -1.])
        n = R @ S @ A @ S
        w = np.array([n[2, 1] - n[1, 2], n[0, 2] - n[2, 0], n[1, 0] - n[0, 1]])
        e = np.linalg.svd(n - np.eye(3))[2][2]                       # its axis: what stays where it is
        e = e if e @ w >= 0 else -e
        cams[k][4:7] += R @ S @ b
        cams[k][1:4] = e * math.atan2(np.linalg.norm(w), np.trace(n) - 1)
    return cams


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1), 1e-12)[..., None]


def same_print(A, B, X, d1, d2):
    """how alike the face between two edges looks in two photos: -1..1. 0 where there is nothing on it"""
    P = X[:, None] + d1[:, None] * PATCH[None, :, :1] + d2[:, None] * PATCH[None, :, 1:]
    a, b = (at(v.im, *np.moveaxis(v.see(P), -1, 0)) for v in (A, B))
    a, b = a - a.mean(1, keepdims=True), b - b.mean(1, keepdims=True)
    return (a * b).sum((1, 2)) / (np.sqrt((a * a).sum((1, 2)) * (b * b).sum((1, 2))) + PATCH.shape[0] * .0012)


POOL = 1500          # so many candidates are looked at closely


def pair(A, B, F, lo, hi, tol):
    """corners of two photos that can be the same point: X, both directions, which corners, a score"""
    out = []
    w0 = A.eye - B.eye
    for i0 in range(0, len(A.C), 400):
        da = A.ray[i0:i0 + 400]
        b = da @ B.ray.T
        d, e = (da @ w0)[:, None], (B.ray @ w0)[None]
        q = np.maximum(1 - b * b, 1e-9)
        s, t = (b * e - d) / q, (e - b * d) / q
        gap2 = (w0 @ w0) + s * s + t * t - 2 * s * t * b + 2 * s * d - 2 * t * e
        i, j = np.nonzero((gap2 < tol * tol) & (s > 0) & (t > 0) & (q > .0035))
        X = (A.eye + da[i] * s[i, j][:, None] + B.eye + B.ray[j] * t[i, j][:, None]) / 2
        o = F.own(X)
        ok = ((o > lo) & (o < hi)).all(1)
        out.append(np.c_[X[ok], i[ok] + i0, j[ok], np.sqrt(np.maximum(gap2[i[ok], j[ok]], 0))])
    K = np.vstack(out)
    if not len(K):
        return None
    ia, ib = K[:, 3].astype(int), K[:, 4].astype(int)
    best = None
    for turn in (0, 1):                                    # which edge is which
        D, good = [], np.ones(len(K), bool)
        for c in (0, 1):
            ea, eb = (2 + c), (2 + (c ^ turn))
            na, nb = A.N[A.C[ia, ea].astype(int)], B.N[B.C[ib, eb].astype(int)]
            d = np.cross(na, nb)
            n = np.linalg.norm(d, axis=1)
            ax = F.R.T                                     # edges both photos see end-on to each other: only the toy's own axes can help
            m = np.maximum(np.abs(na @ ax.T), np.abs(nb @ ax.T))
            d = np.where((n > .07)[:, None], d / np.maximum(n, 1e-9)[:, None], ax[m.argmin(1)])
            good &= (n > .07) | (m.min(1) < .05)
            va, vb = A.C[ia][:, 4 + 2 * c:6 + 2 * c], B.C[ib][:, 4 + 2 * (c ^ turn):6 + 2 * (c ^ turn)]
            pa, pb = (unit(v.see(K[:, :3] + 4 * d) - v.see(K[:, :3])) for v in (A, B))
            sg = np.sign((pa * va).sum(1))
            good &= (np.abs((pa * va).sum(1)) > .95) & ((pb * vb).sum(1) * sg > .95)
            D.append(d * sg[:, None])
        good &= np.abs((D[0] * D[1]).sum(1)) < .94
        r = np.nonzero(good)[0]
        if len(r):
            q = np.c_[K[r, :3], D[0][r], D[1][r], K[r, 3:6]]
            best = q if best is None else np.vstack([best, q])
    return best


def axes(F, d):
    """1 where a direction is one of the toy's own axes, 0 from 8 degrees off"""
    return np.clip((np.abs(d @ F.R).max(1) - .990) / .008, 0, 1)


def find(V, F, lo, hi, tol, most, pad):
    n = len(V)
    rows = []
    for a in range(n):
        for b in range(a + 1, n):
            q = pair(V[a], V[b], F, lo - pad, hi + pad, tol)
            if q is None:
                continue
            X, d1, d2 = q[:, :3], q[:, 3:6], q[:, 6:9]
            sup = np.zeros((len(q), n))
            for c, v in enumerate(V):
                sup[:, c] = (v.along(X, d1, np.full(len(q), 1.), np.full(len(q), 12.)) + v.along(X, d2, np.full(len(q), 1.), np.full(len(q), 12.))) / 2
            keep = np.minimum(sup[:, a], sup[:, b]) > .45
            q, X, d1, d2, sup = (z[keep] for z in (q, X, d1, d2, sup))
            if not len(q):
                continue
            like = same_print(V[a], V[b], X, d1, d2)
            la, lb = V[a].C[q[:, 9].astype(int), 8] / V[a].k, V[b].C[q[:, 10].astype(int), 8] / V[b].k
            sc = W['support'] * sup.sum(1) + W['like'] * like + W['axis'] * (axes(F, d1) + axes(F, d2)) - W['gap'] * q[:, 11] / tol + W['long'] * np.minimum(np.minimum(la, lb) / 30, 1)
            see = -np.ones((len(q), n))
            see[:, a], see[:, b] = q[:, 9], q[:, 10]
            for c, v in enumerate(V):
                if c in (a, b) or not len(v.C):
                    continue
                p, p1, p2 = v.see(X), v.see(X + 4 * d1), v.see(X + 4 * d2)
                u1, u2 = unit(p1 - p), unit(p2 - p)
                for i0 in range(0, len(q), 2000):
                    s = slice(i0, i0 + 2000)
                    r = np.hypot(p[s, None, 0] - v.C[None, :, 0], p[s, None, 1] - v.C[None, :, 1]) / v.k
                    same = np.maximum(np.minimum(u1[s] @ v.C[:, 4:6].T, u2[s] @ v.C[:, 6:8].T), np.minimum(u1[s] @ v.C[:, 6:8].T, u2[s] @ v.C[:, 4:6].T)) > .95
                    r = np.where(same, r, 99.)
                    k = r.argmin(1)
                    hit = r[np.arange(len(k)), k] < tol
                    see[np.arange(len(q))[s][hit], c] = k[hit]
                    sc[s] += np.where(hit, W['vote'] * (1 - .5 * r[np.arange(len(k)), k] / tol), 0)
            la, lb = V[a].L[q[:, 9].astype(int)] / V[a].k, V[b].L[q[:, 10].astype(int)] / V[b].k
            rows.append(np.c_[X, d1, d2, sc, like, sup.min(1), sup.mean(1), np.minimum(la[:, 0], lb[:, 0]), np.minimum(la[:, 1], lb[:, 1]), q[:, 11], see])
    if not rows:
        return [], [], []
    R = np.vstack(rows)
    R = R[np.argsort(-R[:, 9])]
    out = []
    taken = np.zeros((0, 3))
    for r in R:                                             # the best first; what lies closer than 3 to one that is in is the same point
        if len(taken) and np.linalg.norm(taken - r[:3], axis=1).min() < 3:
            continue
        out.append(refined(r, V, F, n))
        taken = np.vstack([taken, r[:3]])
        if len(out) >= POOL:
            break
    E = edges(out, V)
    for p in out:
        p['long'] = [0., 0.]
    for i, j, s in E:                                       # an edge to another point counts once for each of a corner's two directions
        e = out[j]['X'] - out[i]['X']
        n = float(np.linalg.norm(e))
        for k, g in ((i, e / n), (j, -e / n)):
            c = int(np.argmax([d @ g for d in out[k]['d']]))
            out[k]['long'][c] = max(out[k]['long'][c], min(n / 30, 1))
    for p in out:
        p['edges'] = sum(v > 0 for v in p['long'])
        p['score'] += W['edge'] * sum(p['long']) - W['miss'] * max(p['miss'] - 1, 0)
    order = best(np.array([p['X'] for p in out]), [p['score'] for p in out], most, 5)
    new = {o: k for k, o in enumerate(order)}
    P = [out[i] for i in order]
    return P, neighbours(P, [(new[i], new[j], s) for i, j, s in E if i in new and j in new]), out


def near(pool, cams, F, clicks, r):
    """the best places near a rough reading. clicks: [(photo or None, [x, y] or [s, t, h])]. -> indices into the pool"""
    X = F.table([p['at'] for p in pool])
    off = np.zeros((len(clicks), len(X)))
    for k, (ph, at_) in enumerate(clicks):
        if ph is None:
            off[k] = np.linalg.norm(X - F.table(at_), axis=1)
        else:
            c = cams[ph]
            uv, z = pc.project(c, X, True)
            off[k] = np.hypot(*(uv - at_).T) * z / c[0]
    s = np.array([p['score'] for p in pool]) - .25 * off.mean(0)
    s[(off > 1.5 * r).any(0)] = -1e9
    return best(X, s, 3, 3)


def best(X, s, most, apart):
    """the best points, no two closer than that: a frame of five printed lines has 25 corners in one place, and one of them is enough"""
    s, out = np.array(s, float), []
    while len(out) < most and s.max() > -1e8:
        out.append(int(s.argmax()))
        s[np.linalg.norm(X - X[out[-1]], axis=1) < apart] = -1e9
        s[out[-1]] = -1e9
    return out


def refined(r, V, F, n):
    """the point that fits its corners in all the photos that show it, and how well that is known"""
    X, ids = r[:3].copy(), r[16:16 + n].astype(int)
    vs = [(V[c], V[c].C[ids[c], :2]) for c in range(n) if ids[c] >= 0]
    H = np.eye(3)
    for _ in range(4):
        A, b = np.zeros((3, 3)), np.zeros(3)
        for v, uv in vs:
            p = v.see(X)
            J = np.stack([(v.see(X + e) - p) for e in np.eye(3)], 1)
            s = math.hypot(.8, 1.5 * v.q.mean())          # pixels: the lines, and the camera
            A += J.T @ J / s ** 2
            b += J.T @ (uv - p) / s ** 2
        X = X + np.linalg.solve(A + 1e-6 * np.eye(3), b)
        H = A
    cov = F.R.T @ np.linalg.inv(H + 1e-6 * np.eye(3)) @ F.R
    miss = [float(np.hypot(*(v.see(X) - uv)) / v.k) for v, uv in vs]
    return dict(X=X, d=[r[3:6], r[6:9]], score=float(r[9]), like=float(r[10]), support=[float(r[11]), float(r[12])], length=[float(r[13]), float(r[14])], gap=float(r[15]), miss=float(np.mean(miss)), err=np.sqrt(np.diag(cov)),
                see={v.key: v.back(uv).round(1).tolist() for v, uv in vs}, views=len(vs))


def edges(P, V):
    """pairs of points with a straight edge between them that at least two photos show"""
    if len(P) < 2:
        return []
    X = np.array([p['X'] for p in P])
    D = np.array([p['d'] for p in P])
    i, j = np.triu_indices(len(P), 1)
    e = X[j] - X[i]
    L = np.linalg.norm(e, axis=1)
    e = e / np.maximum(L, 1e-9)[:, None]
    far = (np.einsum('nkc,nc->nk', D[i], e).max(1) > .985) & (np.einsum('nkc,nc->nk', D[j], -e).max(1) > .985) & (L > LONG)
    i, j, e, L = i[far], j[far], e[far], L[far]
    if not len(i):
        return []
    s = np.stack([v.along(X[i], e, np.full(len(i), 1.), L - 1, 24) for v in V], 1)
    ok = (s > .7).sum(1) >= 2
    return [(int(a), int(b), round(float(np.sort(q)[-2]), 2)) for a, b, q in zip(i[ok], j[ok], s[ok])]


def neighbours(P, E):
    """without the edges that run over another point"""
    X = np.array([p['X'] for p in P])
    out = []
    for i, j, s in E:
        e = X[j] - X[i]
        t = (X - X[i]) @ e / (e @ e)
        d = np.linalg.norm(X - X[i] - t[:, None] * e, axis=1)
        if not ((t > .05) & (t < .95) & (d < 2.5)).any():
            out.append((i, j, s))
    return out


def turn_of(V):
    """degrees, 0 to 90: which way most straight level edges run, as far as every photo agrees"""
    h = np.ones(360)
    for v in V:
        w = np.hypot(v.S[:, 2] - v.S[:, 0], v.S[:, 3] - v.S[:, 1])
        flat = np.abs(v.N[:, 2]) < .985                                        # an upright edge says nothing about the turn
        a = np.degrees(np.arctan2(-v.N[flat, 0], v.N[flat, 1])) % 90
        g = np.histogram(a, 360, (0, 90), weights=w[flat])[0]
        g = sum(np.roll(g, k) * math.exp(-.5 * (k / 4) ** 2) for k in range(-12, 13))
        h *= (g + .15 * g.max()) / (g.max() * 1.15)
    k = int(h.argmax())
    rest = [h[m] for m in range(360) if min(abs(m - k), 360 - abs(m - k)) > 24]
    return (k + .5) / 4, float(h[k] / max(rest))


# ---------------------------------------------------------------- pictures
def font(n):
    return ImageFont.load_default(n)


def overview(V, P, E, path):
    ims = []
    for v in V:
        im = v.pic.copy()
        d = ImageDraw.Draw(im)
        q = [tuple(v.see(p['X'])) for p in P]
        for i, j, s in E:
            d.line([q[i], q[j]], fill=(255, 220, 0), width=1)
        for k, p in enumerate(P):
            x, y = q[k]
            c = (90, 255, 90) if v.key in p['see'] else (255, 120, 60)
            d.ellipse((x - 3, y - 3, x + 3, y + 3), outline=c)
            d.text((x + 4, y - 11), str(k + 1), fill=c, font=font(12), stroke_width=1, stroke_fill=(0, 0, 0))
        ims.append(im)
    W = Image.new('RGB', (sum(i.width + 6 for i in ims), max(i.height for i in ims) + 20), 'black')
    x = 0
    for v, im in zip(V, ims):
        W.paste(im, (x, 20))
        ImageDraw.Draw(W).text((x + 4, 3), v.key + '   green: seen as a corner here, orange: only where it would be', fill='white', font=font(12))
        x += im.width + 6
    W.save(path, quality=90)


def bare(V, path):
    """the photos alone, with the photo's own pixels along the edges"""
    ims = []
    for v in V:
        im = Image.new('RGB', (v.pic.width + 44, v.pic.height + 38), 'black')
        im.paste(v.pic, (44, 38))
        d = ImageDraw.Draw(im)
        d.text((44, 3), v.key, fill='white', font=font(12))
        step = next(s for s in (20, 50, 100, 200, 500) if s * v.q[0] > 38)
        for ax in (0, 1):
            for n in range(int(v.lo[ax] // step + 1) * step, int(v.lo[ax] + v.pic.size[ax] / v.q[ax]), step):
                c = (n - v.lo[ax]) * v.q[ax] + (44, 38)[ax]
                d.line([(c, 32), (c, 40)] if ax == 0 else [(38, c), (46, c)], fill=(255, 220, 0))
                d.text((c - 12, 18) if ax == 0 else (4, c - 7), str(n), fill='white', font=font(12))
        ims.append(im)
    W = Image.new('RGB', (sum(i.width + 6 for i in ims), max(i.height for i in ims)), 'black')
    x = 0
    for im in ims:
        W.paste(im, (x, 0))
        x += im.width + 6
    W.save(path, quality=90)


def close_ups(V, P, path, s=112, cols=3):
    w, h = len(V) * (s + 3) + 8, s + 22
    W = Image.new('RGB', (cols * w, -(-len(P) // cols) * h), (24, 24, 24))
    d = ImageDraw.Draw(W)
    for k, p in enumerate(P):
        x0, y0 = k % cols * w + 4, k // cols * h
        d.text((x0, y0 + 3), '%d %s  %s  +-%.1f   %d photos, miss %.1f' % (k + 1, p.get('name', ''), ' '.join('%.0f' % c for c in p['own']), max(p['err']), p['views'], p['miss']), fill='white', font=font(12))
        for i, v in enumerate(V):
            c = v.see(p['X'])
            r = 11 * v.k                                       # 22 units across
            t = v.pic.transform((s, s), Image.EXTENT, (c[0] - r, c[1] - r, c[0] + r, c[1] + r), Image.BICUBIC)
            q = ImageDraw.Draw(t)
            col = (90, 255, 90) if v.key in p['see'] else (255, 120, 60)
            for e in p['d']:
                u = unit(v.see(p['X'] + 4 * e) - c)
                q.line([(s / 2 + u[0] * 7, s / 2 + u[1] * 7), (s / 2 + u[0] * 24, s / 2 + u[1] * 24)], fill=col)
            q.point((s / 2, s / 2), fill=col)
            W.paste(t, (x0 + i * (s + 3), y0 + 20))
    W.save(path, quality=90)


# ---------------------------------------------------------------- commands
def opts(a):
    o = {}
    while a:
        k = a.pop(0)
        if not k.startswith('--'):
            raise SystemExit('what is %s?' % k)
        k, eq, v = k[2:].partition('=')                       # --box=-8,... : a value that starts with a minus
        o[k] = v if eq else a.pop(0) if a and not a[0].startswith('--') else True
    return o


def main(a):
    cmd, path, toy = a[:3]
    J = json.load(open(path, encoding='utf-8'))
    T = J.get('toys', {}).get(toy, {})
    if cmd == 'find':
        o = opts(a[3:])
        q = T.get('find', {})
        f = T.get('frame', {'at': [0, 0, 0], 'turn': 0})
        if 'frame' in o:
            v = [float(x) for x in o['frame'].split(',')]
            f = {'at': v[:3], 'turn': v[3]}
        keys = o['photos'].split(',') if 'photos' in o else q['photos']
        b = np.array([float(x) for x in o['box'].split(',')] if 'box' in o else np.array(q['box'], float).ravel()).reshape(2, 3)
        F, pad = Frame(f), float(o.get('pad', 8))
        lo, hi = b.min(0), b.max(0)
        B = F.table([[x, y, z] for x in (lo[0] - pad, hi[0] + pad) for y in (lo[1] - pad, hi[1] + pad) for z in (max(lo[2] - pad, 0), hi[2] + pad)])
        bad = [k for k in keys if 'cam' not in J['photos'].get(k, {})]
        if bad or len(keys) < 2:
            raise SystemExit('no camera for: %s' % ', '.join(bad) if bad else 'two photos at least')
        part = o.get('part')
        cams = cameras(J, toy, keys, F, part)
        V = []
        for k in keys:
            v = View(J['root'], k, J['photos'][k], cams[k], B)
            print('%-16s %.1f px per unit, %d edges, %d places where edges meet' % (v.key, v.native, len(v.S), len(v.C)), flush=True)
            V.append(v)
        if 'turn' in o:
            t, s = turn_of(V)
            print('level edges run at %.1f degrees (mod 90), %.1f times clearer than the next best%s; frame: %.1f' % (t, s, '' if s > 2 else ' (too little to go by)', f['turn'] % 90))
        P, E, pool = find(V, F, lo, hi, float(o.get('tol', 3)), int(o.get('max', 40)), pad)
        for p in pool:
            p['own'] = F.own(p['X'])
        out = o.get('out', os.path.join(J['root'], 'corners'))
        os.makedirs(out, exist_ok=True)
        base = os.path.join(out, toy + ('-' + part if part else ''))
        save({'toy': toy, 'part': part, 'frame': f, 'photos': keys, 'box': b.tolist(), 'edges': [[i + 1, j + 1, s] for i, j, s in E], 'points': [dict(n=k + 1, **plain(p)) for k, p in enumerate(P)],
              'pool': [plain(p) for p in pool]}, base + '-proposals.json')
        bare(V, base + '-photos.jpg')
        if P:
            overview(V, P, E, base + '-overview.jpg')
            close_ups(V, P, base + '-points.jpg')
        print('%d points of %d, %d edges between them -> %s-proposals.json, -overview.jpg, -points.jpg, -photos.jpg' % (len(P), len(pool), len(E), base))
    elif cmd == 'near':
        q = json.load(open(a[3], encoding='utf-8'))
        F, i = Frame(q['frame']), next((i for i, w in enumerate(a) if w.startswith('--')), len(a))
        o, by = opts(a[i:]), {}
        cams = cameras(J, toy, q['photos'], F, q.get('part'))
        for w in a[4:i]:
            name, _, w = w.partition('@')
            ph, _, v = w.rpartition(':')
            by.setdefault(name, []).append((ph or None, [float(x) for x in v.split(',')]))
        P = []
        for name, c in by.items():
            got = near(q['pool'], cams, F, c, float(o.get('r', 6)))
            for g in got:
                p = q['pool'][g]
                P.append(dict(p, n=len(P) + 1, name=name))
            print('%-14s %s' % (name, '   '.join('%d: %s +-%.1f, %d photos' % (p['n'], ' '.join('%.0f' % x for x in p['at']), max(p['err']), p['photos']) for p in P[len(P) - len(got):]) or 'nothing near there'))
        base = os.path.splitext(a[3])[0].replace('-proposals', '') + '-near'
        save(dict(q, points=P, edges=[], pool=[]), base + '.json')
        if P:
            B = F.table([[x, y, z] for x in (q['box'][0][0] - 15, q['box'][1][0] + 15) for y in (q['box'][0][1] - 15, q['box'][1][1] + 15) for z in (max(q['box'][0][2] - 15, 0), q['box'][1][2] + 15)])
            close_ups([View(J['root'], k, J['photos'][k], cams[k], B, True) for k in q['photos']],
                      [dict(p, X=F.table(p['at']), d=np.array(p['d']), own=p['at'], views=p['photos']) for p in P], base + '.jpg')
        print('-> %s.json, .jpg' % base)
    elif cmd == 'take':
        q = json.load(open(a[3], encoding='utf-8'))
        by = {p['n']: p for p in q['points']}
        c = J['toys'].setdefault(toy, {'frame': q['frame']}).setdefault('corners', {})
        got = []
        for w in ' '.join(a[4:]).replace(',', ' ').split():
            n, _, name = w.partition('=')
            i, _, j = n.partition('-')
            for k in range(int(i), int(j or i) + 1):
                m = name or by[k].get('name') or '%s%d' % (toy, k)
                c[m] = by[k]['at'] + ([q['part']] if q.get('part') else [])
                for ph, uv in by[k]['see'].items():
                    J['photos'][ph].setdefault('see', {})[m] = uv
                got.append(m)
        import plates
        plates.save_json(J, path)
        print('%d corners taken: %s' % (len(got), ' '.join(got)))
    elif cmd == 'test':
        test(J, toy, T, json.load(open(a[3], encoding='utf-8')))
    else:
        raise SystemExit(__doc__)


def plain(p):
    return dict(at=p['own'].round(1).tolist(), err=p['err'].round(1).tolist(), photos=p['views'], miss=round(p['miss'], 2), edges=p['edges'], score=round(p['score'], 2),
                like=round(p['like'], 2), d=[np.round(d, 3).tolist() for d in p['d']], see=p['see'])


def save(q, path):
    """one point a line"""
    row = lambda v: '[\n' + ',\n'.join('  ' + json.dumps(x) for x in v) + ']' if v else '[]'
    with open(path, 'w', encoding='utf-8') as f:
        f.write('{\n' + ',\n'.join(' %s: %s' % (json.dumps(k), row(v) if k in ('points', 'pool') else json.dumps(v)) for k, v in q.items()) + '\n}\n')


def rays_meet(cams, uvs):
    """the point nearest to several lines of sight"""
    A, b = np.zeros((3, 3)), np.zeros(3)
    for c, uv in zip(cams, uvs):
        e, d = pc.ray(c, uv)
        m = np.eye(3) - np.outer(d[0], d[0])
        A, b = A + m, b + m @ e
    return np.linalg.solve(A, b)


def test(J, toy, T, q):
    """the proposals against what was read by hand in the same photos, and against the finished toy's faces"""
    F, keys = Frame(q['frame']), q['photos']
    P = F.table([p['at'] for p in q['points']])
    hand, moved = {}, set()
    part = q.get('part')
    lo, hi = np.array(q['box'], float)
    for k in keys:
        for n, uv in J['photos'][k].get('see', J['photos'].get(k.split('/')[0], {}).get('see', {})).items():
            c = T.get('corners', {}).get(n)
            if not c or part and c[3:] != [part] or (np.array(c[:3], float) < lo).any() or (np.array(c[:3], float) > hi).any():
                continue
            if not part and any(c[3:] and c[3] in J['photos'][m].get('pose', {}) for m in keys):
                moved.add('%s: %s' % (c[3], n))
                continue
            hand.setdefault(n, {})[k] = uv[:2]
    if moved:
        print('left out, their part stands differently in one of the photos (--part): ' + ', '.join(sorted(moved)))
    rows = []
    cam = cameras(J, toy, keys, F, part)

    def off(X, s):
        """units between points and the readings of one corner, on average over its photos"""
        e = [(uv, *pc.project(cam[k], X, True), cam[k][0]) for k, uv in s.items()]
        return np.mean([np.hypot(*(p - uv).T) * z / f for uv, p, z, f in e], 0)
    for n, s in hand.items():
        d = off(P, s)
        own = float(off(rays_meet([cam[k] for k in s], list(s.values()))[None], s)[0]) if len(s) > 1 else None
        i = int(d.argmin())
        rows.append((n, len(s), i + 1, d[i], own))
    print('hand-read corners in this box and these photos: %d, in two or more: %d' % (len(rows), sum(r[1] > 1 for r in rows)))
    for n, c, i, d, own in sorted(rows, key=lambda r: r[3]):
        print('  %-14s in %d photos   nearest: %2d, %5.1f units off%s' % (n, c, i, d, '   (the hand readings among themselves: %.1f)' % own if own is not None else ''))
    two = [r for r in rows if r[1] > 1]
    for lim in (2, 3, 5):
        print('within %d units: %d of %d' % (lim, sum(r[3] < lim for r in two), len(two)))
    two = {n: s for n, s in hand.items() if len(s) > 1}
    if q.get('pool') and two:
        L = F.table([p['at'] for p in q['pool']])
        D = {n: off(L, s) for n, s in two.items()}
        print('near can reach (within 3 units): %d of %d%s' % (sum(d.min() < 3 for d in D.values()), len(two), ''.join('   not ' + n for n, d in D.items() if d.min() >= 3)))
        rng = np.random.default_rng(1)
        for many in (1, 2):
            for r in (3, 6, 10):
                n = [0, 0, 0]
                for c, s in two.items():
                    z = {k: cam[k][0] / pc.project(cam[k], [L[D[c].argmin()]], True)[1][0] for k in s}
                    for _ in range(16):
                        a, g = rng.uniform(0, 2 * np.pi, many), rng.uniform(.3, 1, many) * r
                        ks = rng.permutation(list(s))[:many]
                        got = near(q['pool'], cam, F, [(str(k), np.add(s[k], [g_ * math.cos(a_) * z[k], g_ * math.sin(a_) * z[k]])) for k, a_, g_ in zip(ks, a, g)], r)
                        n = np.add(n, [1, bool(got) and D[c][got[0]] < 3, any(D[c][i] < 3 for i in got)])
                print('   rough readings up to %2d units off in %d photo%s: the right one first %2.0f %%, among the three %2.0f %%' % (r, many, 's'[many < 2:], 100 * n[1] / n[0], 100 * n[2] / n[0]))
    if T.get('meshes'):
        import plates
        from tempfile import mkdtemp
        T2 = dict(T, out=mkdtemp())
        K = dict(J, toys={toy: T2})
        f = os.path.join(T2['out'], 'x.json')
        json.dump(K, open(f, 'w'))
        t = plates.Toy(f, toy)
        tri = [t.table(np.asarray(g.P)[np.asarray(g.tri)]) for n, m in t.mesh.items() for g in m if not part or n == part]
        tri = np.vstack([x.reshape(-1, 3, 3) for x in tri])
        d = np.min([plates.point_triangle(P, *x)[0] for x in tri], 0)
        print('proposals: %d. On a face of the finished toy (3 units): %d, 3 to 6 off: %d, farther: %d (%s)' % (
            len(P), (d < 3).sum(), ((d >= 3) & (d < 6)).sum(), (d >= 6).sum(), ' '.join(str(i + 1) for i in np.nonzero(d >= 6)[0])))


if __name__ == '__main__':
    if len(sys.argv) < 4 and not (len(sys.argv) > 1 and sys.argv[1] == 'find'):
        raise SystemExit(__doc__)
    main(sys.argv[1:])
