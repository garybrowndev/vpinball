"""The openings between the parts of a spec, against the same openings on the manual's figures (lesson 107: every part near its place, the hole between two).

    python -I -X utf8 check_gaps.py <spec.json> <work>\\manual-read\\places.json [--logs "<build>/**/at.log" ...] [--look <folder>] [--list]

An opening is the narrowest place between two solid parts of the floor with nothing in between. Each one is measured on the spec and on the figures: between the two drawn
lines nearest to the spec's edges (12 units at most) where both are there, else (marked ~) between the outlines read_figures.py made. A ball is 50 across, 47 units an inch. It tells
  not drawn  45 to 80 wide in the spec, closed on the figure: a way through, or a place to get stuck, that the machine doesn't have (--wide: up to 110)
  narrow     narrower than drawn by more than --off (5): shots that fit on the machine clip a part here
  closed     too narrow for a ball in the spec, open on the figure
  wide       wider than drawn by more than --off (a ~ sees at most 20). Only told with --list: read outlines run a little inside the real edge, so many of these are nothing,
             but it is how a slingshot traced through its posts' middles instead of round its rubber shows. Like
  floor      over 80 wide in the spec, closed on the figure: usually a lane's end or a place under a toy, and
  agrees     all the others
Only openings a ball can get to count. Parts that move (flaps, doors, posts) count as open and shut: one of the two has to agree. A line that ends in "look:" has a reason
why the reading itself can be wrong there: the figures show no heights, so a ramp's flap or a plate over the floor is solid on them.
--logs counts the balls of test runs that went through (paths are kept every 0.02 s; the same path in two runs counts once).
--look writes gaps-1.png and so on: every finding on both figures, the spec's parts red, the read outlines blue. Look at each before changing anything: the photos decide.
Exit 1 when something is not drawn, narrow or closed without such a reason. Needs numpy and Pillow.
"""
import argparse
import glob
import json
import math
import os
import re
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import figure_solid as FS              # noqa: E402
from gen_table import guide_outline    # noqa: E402

BALL = 50.0
STUCK = 45.0            # a ball doesn't fit through this, but wedges in it: the table's pitch and a hard shot press it in
FAR = 110.0             # openings wider than this are floor
ASIDE = 10              # how far beside its place in the spec an opening may lie on the figure
ALONG = 30              # and how far along the ball's way it is looked at
LINE = 12               # a drawn line this near to an edge of the spec is taken for that edge
MOVES = ('flaps', 'mechs', 'motors', 'locks')


class Solids:
    """Solid parts on the floor: [(name, kind of part, [bars (ax, ay, bx, by, radius)], [polygons])]. Polygons are given as bars of radius 0 and their inside."""
    def __init__(self, width, height):
        self.W, self.H, self.names, self.kinds, self.polys = width, height, [], [], []
        self.bars, self.owner = [], []

    def add(self, name, kind, bars=(), poly=None):
        i = len(self.names)
        self.names.append(name)
        self.kinds.append(kind)
        self.polys.append(None if poly is None else np.asarray(poly, float))
        if poly is not None:
            q = [tuple(map(float, p[:2])) for p in poly]
            bars = [(*a, *b, 0.0) for a, b in zip(q, q[1:] + q[:1]) if a != b]
        for b in bars:
            self.bars.append(tuple(map(float, b)))
            self.owner.append(i)

    def mask(self):
        im = Image.new('1', (self.W, self.H))
        d = ImageDraw.Draw(im)
        for q in self.polys:
            if q is not None:
                d.polygon([tuple(p) for p in q], fill=1, outline=1)
        for x0, y0, x1, y1, r in self.bars:
            if r > 0:
                for x, y in ((x0, y0), (x1, y1)):
                    d.ellipse((x - r, y - r, x + r, y + r), fill=1)
                n = math.hypot(x1 - x0, y1 - y0)
                if n > 1:
                    u, v = -(y1 - y0) / n * r, (x1 - x0) / n * r
                    d.polygon([(x0 + u, y0 + v), (x1 + u, y1 + v), (x1 - u, y1 - v), (x0 - u, y0 - v)], fill=1)
        return np.array(im, bool)

    def done(self):
        self.A = np.array(self.bars)
        self.owner = np.array(self.owner)
        self.solid = self.mask()
        self.room = FS.distance(np.pad(~self.solid, 1), int(FAR / 2) + 5)[1:-1, 1:-1]      # to the nearest solid thing, the table's edge included
        return self


def named(x):
    if isinstance(x, str):
        return {x}
    return set().union(*map(named, x.values() if isinstance(x, dict) else x)) if isinstance(x, (dict, list)) else set()


def ramp_low(p):
    """The stretch of a ramp a ball on the floor runs into from the side or from behind: its floor between 6 and 45 high. As outlines."""
    q = [np.array(v[:2], float) for v in p['points']]
    at = np.concatenate([[0], np.cumsum([np.hypot(*(b - a)) for a, b in zip(q, q[1:])])])
    n = max(2, int(at[-1] / 8))
    out, last = [], None
    for k in range(n + 1):
        s = at[-1] * k / n
        i = min(len(q) - 2, int(np.searchsorted(at, s, 'right')) - 1)
        u = (q[i + 1] - q[i]) / max(1e-6, at[i + 1] - at[i])
        c, t = q[i] + u * (s - at[i]), k / n
        h = p['height_bottom'] + t * (p['height_top'] - p['height_bottom'])
        w = (p['width_bottom'] + t * (p['width_top'] - p['width_bottom'])) / 2
        e = np.array([-u[1], u[0]]) * w
        if last is not None and 6 < h < 45:
            out.append([last[0], c + e, c - e, last[1]])
        last = (c + e, c - e)
    return out


def of_spec(spec, moving=True):
    s = Solids(int(spec['table']['width']), int(spec['table']['height']))
    moves = named([spec.get(k) for k in MOVES])
    for p in spec['parts']:
        t, n = p['type'], p['name']
        kind = 'moves' if n in moves or p.get('mech') else t
        if p.get('collidable') is False or kind == 'moves' and not moving:
            continue
        if t == 'wall' and p.get('height_bottom', 0) < 45 and p.get('height', 50) > 12:
            s.add(n, kind, poly=guide_outline(p['guide'], float(p.get('thick', 8))) if 'guide' in p else p['points'])
        elif t == 'post':
            s.add(n, kind, [(p['x'], p['y'], p['x'], p['y'], p['radius'] + float(p.get('ring', 0)))])
        elif t == 'bumper':
            s.add(n, kind, [(p['x'], p['y'], p['x'], p['y'], p.get('radius', 45))])
        elif t == 'rubber' and p.get('posts'):
            q = p['posts']
            s.add(n, kind, [(*a, *b, float(p.get('post_r', 9)) + float(p.get('thickness', 4))) for a, b in zip(q, q[1:] + q[:1] if len(q) > 2 else q[1:])])
        elif t in ('target', 'droptarget'):
            w, a = float(p.get('size_x', 32)) * 1.35 / 2, math.radians(p.get('rot', 0))
            s.add(n, kind, [(p['x'] - w * math.cos(a), p['y'] - w * math.sin(a), p['x'] + w * math.cos(a), p['y'] + w * math.sin(a), 6)])
        elif t == 'flipper':
            a = math.radians(p['start'])
            s.add(n, 'flipper', [(p['x'], p['y'], p['x'] + p['length'] * math.sin(a), p['y'] - p['length'] * math.cos(a), 11)])
        elif t == 'ramp' and 'width_bottom' in p:
            for q in ramp_low(p):
                s.add(n, 'ramp', poly=q)
    return s.done()


def of_figures(pl):
    s = Solids(*map(int, pl['size']))
    for i, w in enumerate(pl['walls'], 1):
        s.add('outline %d' % i, 'wall', poly=w['points'])
    for p in pl['posts']:
        s.add('post %s' % p.get('ring', ''), 'post', [(p['x'], p['y'], p['x'], p['y'], p['radius'] + (0 if 'band' in p['how'] else 4))])
    for b in pl['bands']:
        s.add('band', 'rubber', [(*b['posts'][0], *b['posts'][1], 13)])
    for f in pl['flippers']:
        a = math.radians(f['angle'])
        s.add('flipper', 'flipper', [(f['x'], f['y'], f['x'] + f['length'] * math.sin(a), f['y'] - f['length'] * math.cos(a), 11)])
    for p in pl['switches']:
        if p['conf'] >= 0.5 and p['part'] == 'target':
            a, w = math.radians(p['rot']), (p['face'] + (2.9 if p['face'] > 40 else 0)) / 2
            s.add('target %d' % p['switch'], 'target', [(p['x'] - w * math.cos(a), p['y'] - w * math.sin(a), p['x'] + w * math.cos(a), p['y'] + w * math.sin(a), 6)])
        elif p['conf'] >= 0.5 and p['part'] == 'bumper':
            s.add('pop %d' % p['switch'], 'bumper', [(p['x'], p['y'], p['x'], p['y'], p.get('radius', 28.5))])
    return s.done()


def nearest(A, B):
    """Closest points of the lines of two bars, row by row: (on A, on B)."""
    p, u, q, v = A[:, 0:2], A[:, 2:4] - A[:, 0:2], B[:, 0:2], B[:, 2:4] - B[:, 0:2]
    dot = lambda a, b: (a * b).sum(1)
    best, pa, pb = np.full(len(A), 1e18), p.copy(), q.copy()

    def take(s, t):
        nonlocal best, pa, pb
        a, b = p + u * s[:, None], q + v * t[:, None]
        d = ((a - b) ** 2).sum(1)
        k = d < best - 1e-12
        best, pa, pb = np.where(k, d, best), np.where(k[:, None], a, pa), np.where(k[:, None], b, pb)
    uu, vv = np.maximum(dot(u, u), 1e-12), np.maximum(dot(v, v), 1e-12)
    on = lambda x: np.clip(x, 0, 1)
    for t in (0.0, 1.0):                                                  # an end of one against the other
        e = np.full(len(A), t)
        take(on(dot(q + v * t - p, u) / uu), e)
        take(e, on(dot(p + u * t - q, v) / vv))
    x = u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]                             # or they cross
    w = q - p
    with np.errstate(divide='ignore', invalid='ignore'):
        s, t = (w[:, 0] * v[:, 1] - w[:, 1] * v[:, 0]) / x, (w[:, 0] * u[:, 1] - w[:, 1] * u[:, 0]) / x
    ok = (np.abs(x) > 1e-9) & (s >= 0) & (s <= 1) & (t >= 0) & (t <= 1)
    take(np.where(ok, s, 0), np.where(ok, t, on(dot(p - q, v) / vv)))
    return pa, pb


def openings(s, most=FAR):
    """[(width, a, b, part a, part b)]: pairs of points of two solid edges with nothing solid in the circle over them."""
    A, n = s.A, len(s.A)
    lo, hi = np.minimum(A[:, :2], A[:, 2:4]) - A[:, 4:], np.maximum(A[:, :2], A[:, 2:4]) + A[:, 4:]
    out = []
    for i in range(n - 1):
        near = np.flatnonzero(((lo[i + 1:] - hi[i] < most) & (lo[i] - hi[i + 1:] < most)).all(1)) + i + 1
        if not len(near):
            continue
        a, b = nearest(np.repeat(A[i:i + 1], len(near), 0), A[near])
        d = np.hypot(*(b - a).T)
        g = d - A[i, 4] - A[near, 4]
        for k in np.flatnonzero((g > 4) & (g < most)):
            u = (b[k] - a[k]) / d[k]
            p, q = a[k] + u * A[i, 4], b[k] - u * A[near[k], 4]
            m = (p + q) / 2
            x, y = int(m[0]), int(m[1])
            if not (0 <= x < s.W and 0 <= y < s.H) or s.solid[y, x] or s.room[y, x] < min(g[k] / 2 - 2.5, most / 2 - 2):
                continue
            c = np.repeat(np.array([[*m, *m, 0.0]]), n, 0)                # nothing nearer to the middle than the two
            pa, pb = nearest(c, A)
            if (np.hypot(*(pb - pa).T) - A[:, 4]).min() < g[k] / 2 - 0.05:
                continue
            out.append((float(g[k]), p, q, s.owner[i], s.owner[near[k]]))
    # a lane between two long parts gives one opening per pair of edges: keep the narrowest of those that lie close together
    out.sort(key=lambda o: o[0])
    keep = []
    for o in out:
        m = (o[1] + o[2]) / 2
        if not any({o[3], o[4]} == {k[3], k[4]} and np.hypot(*(m - (k[1] + k[2]) / 2)) < 60 or np.hypot(*(m - (k[1] + k[2]) / 2)) < 14 for k in keep):
            keep.append(o)
    return keep


def through(s, a, b):
    """The widest thing that gets through between a and b on this floor, coming from one side and leaving on the other. The opening may lie ASIDE beside its place."""
    g = np.hypot(*(b - a))
    u = (b - a) / g
    v, m = np.array([-u[1], u[0]]), (a + b) / 2
    i, j = np.arange(-int(g / 2) - ASIDE, int(g / 2) + ASIDE + 1), np.arange(-ALONG, ALONG + 1)
    x, y = (m[k] + i[None] * u[k] + j[:, None] * v[k] for k in (0, 1))
    xi, yi = np.rint(x).astype(int), np.rint(y).astype(int)
    ok = (xi >= 0) & (yi >= 0) & (xi < s.W) & (yi < s.H)
    r = np.where(ok, s.room[yi.clip(0, s.H - 1), xi.clip(0, s.W - 1)], 0)
    lo, hi = 0.0, float(r.max())
    while hi - lo > 0.4:
        c = (lo + hi) / 2
        lab, _ = FS.pieces(r >= c)
        if set(lab[0][lab[0] > 0].tolist()) & set(lab[-1][lab[-1] > 0].tolist()):
            lo = c
        else:
            hi = c
    return 2 * lo


class Lines:
    """The figures' own lines. pictures: gray pictures at 1 px per unit; ink: where they are drawn."""
    def __init__(self, index, size):
        self.ink = []
        for n in ('switches', 'rubbers'):
            f = os.path.join(index, 'pf_%s.png' % n)
            if os.path.exists(f):
                g = np.asarray(Image.open(f).convert('L').resize(size), int)
                self.ink.append(g < (150 if n == 'switches' else FS.wood(g, np.ones(g.shape, bool)) - 45))
        self.open = [Room(i) for i in self.ink[:1]]

    def edge(self, e, u):
        """How far outward (along u, away from the opening) from the spec's edge e the nearest drawn line begins, or None. It has to go on for 8 units across u."""
        v, best = np.array([-u[1], u[0]]), None
        k = np.arange(-LINE - 3, LINE + 2)
        for ink in self.ink:
            rows = []
            for t in (-4, 0, 4):
                p = np.rint(e + v * t + u * k[:, None]).astype(int)
                p = p.clip(0, (ink.shape[1] - 1, ink.shape[0] - 1))
                q = ink[p[:, 1], p[:, 0]]
                rows.append(k[2:][q[2:] & ~q[1:-1] & ~q[:-2]])
            for c in rows[1]:
                if all((np.abs(r - c) <= 2.5).any() for r in (rows[0], rows[2])) and (best is None or abs(c) < abs(best)):
                    best = float(c)
        return best


class Room:
    def __init__(self, solid):
        self.H, self.W = solid.shape
        self.solid = solid
        self.room = FS.distance(np.pad(~solid, 1), int(FAR / 2) + 5)[1:-1, 1:-1]


def reached(s, start):
    """Where a ball's middle gets to from above the flippers."""
    lab, _ = FS.pieces(s.room >= BALL / 2 - 1.5, 60)
    x, y = start
    near = lab[max(0, y - 20):y + 21, max(0, x - 20):x + 21]
    if not near.any():
        raise SystemExit('no room for a ball above the flippers (%d, %d)' % (x, y))
    return lab == np.bincount(near[near > 0]).argmax()


def paths(patterns):
    """The balls' paths in test logs, on the floor only, each different one once: [array of x, y]."""
    seen, out = set(), []
    line = re.compile(r"AT ([\d.,]+)s (?:TR (-?[\d.]+),(-?[\d.]+),(-?[\d.]+)|track on)")
    files = sorted({f for p in patterns for f in glob.glob(p, recursive=True)})
    for f in files:
        run, t0 = [], None
        with open(f, encoding='utf-8', errors='replace') as h:
            for m in list(line.finditer(h.read())) + [None]:
                t = None if m is None else float(m[1].replace(',', ''))
                new = m is None or m[2] is None
                p = None if new else (float(m[2]), float(m[3]), float(m[4]))
                if new or p[2] > 20 or t0 is not None and not 0 <= t - t0 < 0.07 or run and math.hypot(p[0] - run[-1][0], p[1] - run[-1][1]) > 160:
                    if len(run) > 2 and tuple(run) not in seen:
                        seen.add(tuple(run))
                        out.append(np.array(run))
                    run = []
                if not new and p[2] <= 20:
                    run.append(p[:2])
                    t0 = t
    return out, len(files)


def passed(runs, a, b):
    """How many balls went between a and b."""
    n = 0
    e = b - a
    for r in runs:
        d = np.diff(r, axis=0)
        x = d[:, 0] * e[1] - d[:, 1] * e[0]
        w = a - r[:-1]
        with np.errstate(divide='ignore', invalid='ignore'):
            s, t = (w[:, 0] * e[1] - w[:, 1] * e[0]) / x, (w[:, 0] * d[:, 1] - w[:, 1] * d[:, 0]) / x
        n += bool(((s >= 0) & (s < 1) & (t > 0) & (t < 1)).any())
    return n


def picture(found, spec, read, index, out):
    figs = [Image.open(os.path.join(index, 'pf_%s.png' % n)).convert('RGB').resize((spec.W, spec.H)) for n in ('switches', 'rubbers') if os.path.exists(os.path.join(index, 'pf_%s.png' % n))]
    if not figs:
        figs = [Image.new('RGB', (spec.W, spec.H), 'white')]
    R, K = 80, 2.4
    w = int(2 * R * K)
    cols = 2 if len(found) > 1 else 1
    sheet = Image.new('RGB', (cols * (len(figs) * (w + 4) + 14), ((len(found) + cols - 1) // cols) * (w + 24)), 'white')
    for n, f in enumerate(found):
        m = (f['a'] + f['b']) / 2
        X, Y = (n % cols) * (len(figs) * (w + 4) + 14), n // cols * (w + 24)
        P = lambda p: ((p[0] - m[0] + R) * K, (p[1] - m[1] + R) * K)
        for k, fig in enumerate(figs):
            im = fig.crop([int(v) for v in (m[0] - R, m[1] - R, m[0] + R, m[1] + R)]).resize((w, w), Image.LANCZOS)
            d = ImageDraw.Draw(im)
            for s, c in ((read, (0, 60, 255)), (spec, (225, 0, 0))):
                for x0, y0, x1, y1, r in s.bars:
                    if min(x0, x1) - r > m[0] + R or max(x0, x1) + r < m[0] - R or min(y0, y1) - r > m[1] + R or max(y0, y1) + r < m[1] - R:
                        continue
                    if r:
                        for x, y in ((x0, y0), (x1, y1)):
                            q = P((x, y))
                            d.ellipse((q[0] - r * K, q[1] - r * K, q[0] + r * K, q[1] + r * K), outline=c, width=2)
                        l = math.hypot(x1 - x0, y1 - y0)
                        if l > 1:
                            e = (-(y1 - y0) / l * r, (x1 - x0) / l * r)
                            for z in (1, -1):
                                d.line([P((x0 + z * e[0], y0 + z * e[1])), P((x1 + z * e[0], y1 + z * e[1]))], fill=c, width=2)
                    else:
                        d.line([P((x0, y0)), P((x1, y1))], fill=c, width=2)
            d.line([P(f['a']), P(f['b'])], fill=(0, 160, 0), width=4)
            sheet.paste(im, (X + k * (w + 4), Y + 20))
        ImageDraw.Draw(sheet).text((X + 4, Y + 4), f['text'][:150], fill='black')
    sheet.save(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('spec')
    ap.add_argument('places')
    ap.add_argument('--logs', nargs='*', default=[])
    ap.add_argument('--look', help='a folder for the pictures; in the work folder, it shows Stern\'s drawings')
    ap.add_argument('--index', help='where pf_switches.png and pf_rubbers.png are (else index\\ beside places.json)')
    ap.add_argument('--list', action='store_true')
    ap.add_argument('--wide', action='store_true', help='not drawn: up to 110 wide, not 80')
    ap.add_argument('--off', type=float, default=5)
    a = ap.parse_args()
    with open(a.spec, encoding='utf-8') as h:
        sj = json.load(h)
    with open(a.places, encoding='utf-8') as h:
        pl = json.load(h)
    spec, shut, read = of_spec(sj, False), of_spec(sj), of_figures(pl)
    index = a.index or os.path.join(os.path.dirname(os.path.abspath(a.places)), 'index')
    lines = Lines(index, (spec.W, spec.H))
    pops = [(p['x'], p['y'], p.get('radius', 28.5)) for p in sj['parts'] if p['type'] == 'bumper']
    bats = sorted((p['y'], p['x']) for p in sj['parts'] if p['type'] == 'flipper')[-2:]
    can = reached(spec, (int(sum(b[1] for b in bats) / 2), int(bats[0][0] - 276)))
    ball_at = FS.distance(~can, 60)
    runs, files = paths(a.logs) if a.logs else ([], 0)
    said, rows = [], []

    def look(p, q, g, na, nb, first):
        m = (p + q) / 2
        if ball_at[int(np.clip(m[1], 0, spec.H - 1)), int(np.clip(m[0], 0, spec.W - 1))] > g / 2 + 12 or any(np.hypot(*(m - o)) < 22 for o in said):
            return
        w, x, r = (through(z, p, q) for z in (spec, shut, read))
        kinds = {spec.kinds[k] for k in (na, nb)} if first else set()
        if not first:                                    # an opening of the figure: which parts of the spec stand there?
            d = [np.hypot(*(nearest(np.array([[*z, *z, 0.0]]), spec.A[k:k + 1])[1][0] - z)) - spec.A[k, 4] for z in (p, q) for k in range(len(spec.A))]
            k = len(spec.A)
            na, nb = (spec.owner[int(np.argmin(v))] for v in (d[:k], d[k:]))
            kinds = {spec.kinds[na], spec.kinds[nb]}
        u = (q - p) / np.hypot(*(q - p))
        ea, eb = (lines.edge(p, -u), lines.edge(q, u)) if first else (None, None)
        drawn, exact = (g + ea + eb, True) if ea is not None and eb is not None else (r, False)
        mine = g if exact else w
        kind = None
        if abs(w - r) <= a.off or abs(x - r) <= a.off or w < STUCK and r < STUCK or x < STUCK and r < STUCK:
            pass
        elif w >= STUCK and r < STUCK:
            kind = 'not drawn' if g < (FAR if a.wide else 80) else 'floor'
        elif w < BALL <= r:
            kind = 'closed'
        if kind is None and w >= STUCK and r >= STUCK and abs(drawn - mine) > a.off:
            kind = 'narrow' if drawn > mine else 'wide'
        said.append(m)
        why = []
        if 'flipper' in kinds:
            why.append('a bat')
        if x < w - 2:
            why.append('a part that moves stands here, %.0f with it' % x)
        if 'ramp' in kinds:
            why.append('a ramp\'s side')
        if kind in ('not drawn', 'floor') and any(math.hypot(m[0] - v[0], m[1] - v[1]) < 2.2 * v[2] + 10 for v in pops):
            why.append('under a pop\'s cap, which hides the floor')
        if kind in ('not drawn', 'floor') and read.solid[max(0, int(m[1]) - 45):int(m[1]) + 46, max(0, int(m[0]) - 45):int(m[0]) + 46].mean() > 0.9:
            why.append('the figure is solid all round, a plate or a ramp above?')
        if kind in ('not drawn', 'floor') and lines.open and through(lines.open[0], p, q) >= STUCK:
            why.append('the switch figure has no line across it')
        rows.append({'kind': kind or 'agrees', 'a': p, 'b': q, 'w': mine, 'r': drawn, 'exact': exact, 'names': (spec.names[na], spec.names[nb]), 'why': why, 'balls': passed(runs, p, q) if runs else None})
    for g, p, q, na, nb in openings(spec):
        look(p, q, g, na, nb, True)
    for g, p, q, na, nb in openings(read):
        look(p, q, g, na, nb, False)
    order = ['not drawn', 'closed', 'narrow', 'wide', 'floor', 'agrees']
    rows.sort(key=lambda f: (order.index(f['kind']) if f['kind'] not in order[:3] else -1 + bool(f['why']) / 2, order.index(f['kind']), -(f['balls'] or 0), f['a'][1]))
    n = 0
    for f in rows:
        f['bad'] = f['kind'] in order[:3]
        n += f['bad']
        m = (f['a'] + f['b']) / 2
        f['text'] = '%s%-9s at %3.0f, %-4.0f spec %3.0f, figure %s%3.0f  %s / %s%s%s' % (
            '%2d ' % n if f['bad'] else '   ', f['kind'], m[0], m[1], f['w'], ' ' if f['exact'] else '~', f['r'], *f['names'], '' if f['balls'] is None else '  balls through: %d' % f['balls'], '  look: ' + ', '.join(f['why']) if f['why'] else '')
        if f['bad'] or a.list:
            print(f['text'])
    print('%d openings up to %.0f wide that a ball gets to: %s%s' % (len(rows), FAR, ', '.join('%d %s' % (sum(f['kind'] == k for f in rows), k) for k in order),
                                                                  '; %d different ball paths from %d logs' % (len(runs), files) if a.logs else ''))
    if a.look and n:
        os.makedirs(a.look, exist_ok=True)
        show = [f for f in rows if f['bad'] or a.list and f['kind'] in order[3:5]]
        for k in range(0, len(show), 8):
            out = os.path.join(a.look, 'gaps-%d.png' % (k // 8 + 1))
            picture(show[k:k + 8], spec, read, index, out)
            print('picture', out)
    return int(any(f['bad'] and not f['why'] for f in rows))


if __name__ == '__main__':
    sys.exit(main())
