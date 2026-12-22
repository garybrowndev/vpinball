"""Wire ramps (wireforms, habitrails): the rails, the cross wires, the uprights and the end ring, drawn from the spec's own ramps.

    python -I -X utf8 wire_look.py <spec.json> [<looks-wires.json>] --check                  sizes; does a ball touch a wire; what the uprights stand on
    python -I -X utf8 wire_look.py <spec.json> [<looks-wires.json>] --side <out.png> [--ramp <name>] [--scale 2]
                                                                                             from the side and from above, with balls, without VPX
    looks_build.py calls make(): {"file": "looks-wires.json", "by": "wire_look"}, or {"by": "wire_look"}: every wire ramp with the values below

A wire ramp is a spec ramp with "ramp_type" 1 (4 wires), 2 (2 wires), 3 or 4 (3 wires, the third one left or right in driving order) or 5 (one
wire: a ball guide). It keeps its place, heights, width and collision: only its own drawing is switched off, and one still mesh stands in for
all wire ramps of the table (one draw call, made once: nothing per frame). VPX's own wires are smooth pipes without cross wires, legs or end.

The data file is optional, and so is every key:
  "wire": 5.9      thickness (1/8 inch: what builders of wire ramps use)         "apart": 38    between the middles of the two rails the ball runs on
  "side": 36       height of the side rails' middle over the floor               "every": 150   from one cross wire to the next
  "steel": {"up": 215, "side": 92, "down": 80, "tint": [1, 1.005, 1.02]}          brightness of steel facing up, sideways, down: measure it in the title's photo
  "ramps": [{"name": "LeftWire", "of": ["LeftWireUp", "LeftWireDown"],           spec ramps in driving order (without "ramps": all, joined where they meet)
             "apart", "side", "every": as above, "cross": [40, 160, ...],         places of the cross wires along the ramp, if the photo shows them
             "ring": ["end"],                                                    a full ring at "start", "end", both or [] (a 1-wire guide has none)
             "legs": [[x, y], [x, y, h], ...],                                   uprights: their feet, h = what they stand on (without: found in the spec)
             "mesh": "LookWires"}]                                               another name = a mesh of its own (a ramp that is hidden sometimes)
Without "legs" the script proposes uprights where something solid stands under the ramp, so none is ever in a ball's way, and says where it found none.

How the wires lie. The ball rolls on the ramp's flat floor, its middle 25 above it. The rails lie where they touch that ball (radius 25 + r round its
middle), so it is drawn rolling on them. A ramp wider than a ball lets it wander off the middle, and then it would cut a rail: --check says how deep, and
which width is right. VPX raises its own wires by 3 for the same reason (ramp.cpp PrepareHabitrail).
VPX gives a wire ramp fixed side walls (WALL below) and one width; gen_table.py makes that the spec's width.
Measured 2026-12-22 with real balls on a made-up ramp: their middles ran 25.0 to 25.2 over the floor, as assumed here."""
import json
import math
import os
import sys

os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ramp_look as rl   # noqa: E402

BALL = 25.
WALL = {1: 62, 2: 31, 3: 62, 4: 62, 5: 31}                 # what VPX gives each kind as side walls, whatever the spec says (ramp.cpp PhysicSetup)
WIRES = {1: 4, 2: 2, 3: 3, 4: 3, 5: 1}
DEFAULT = {'wire': 5.9, 'apart': 38., 'side': 36., 'every': 150.}
STEEL = {'up': 215, 'side': 92, 'down': 80, 'tint': [1., 1.005, 1.02]}
MATERIAL = {'roughness': .45, 'edge': .5, 'glossy_color': 8421504}      # a plain surface, not VPX's metal: that mirrors a dark sky and comes out black
CUT = 2.                                                   # a ball may be drawn this deep in a wire (units; about 4 pixels at 4K)
SIDES = 8                                                  # faces round a wire


# ---------------------------------------------------------------- the ramp's line
def curve(p):
    """the centre line VPX makes of a ramp's points: x, y, height, width"""
    q = np.array([[a[0], a[1], a[2] if len(a) > 2 else 0.] for a in p['points']], float)
    out = []
    for i in range(len(q) - 1):
        a, b = q[i], q[i + 1]
        if p.get('smooth', True):                          # centripetal Catmull-Rom (src/math/MeshUtils.h)
            v = [q[max(i - 1, 0)], a, b, q[min(i + 2, len(q) - 1)]]
            d = [math.sqrt(np.linalg.norm(v[k + 1] - v[k])) for k in range(3)]
            d[1] = d[1] if d[1] >= 1e-4 else 1.
            d = [d[0] if d[0] >= 1e-4 else d[1], d[1], d[2] if d[2] >= 1e-4 else d[1]]
            t1 = ((v[1] - v[0]) / d[0] - (v[2] - v[0]) / (d[0] + d[1]) + (v[2] - v[1]) / d[1]) * d[1]
            t2 = ((v[2] - v[1]) / d[1] - (v[3] - v[1]) / (d[1] + d[2]) + (v[3] - v[2]) / d[2]) * d[1]
        else:
            t1 = t2 = b - a
        s = np.linspace(0, 1, 16, endpoint=False)[:, None]
        out.append(a + t1 * s + (-3 * a + 3 * b - 2 * t1 - t2) * s ** 2 + (2 * a - 2 * b + t1 + t2) * s ** 3)
    c = np.vstack(out + [q[-1:]])
    t = rl.run(c)
    t = t / t[-1]
    h0, h1, w0 = float(p.get('height_bottom', 0)), float(p.get('height_top', 0)), float(p.get('width_bottom', 80))      # gen_table.py's defaults
    return np.c_[c[:, :2], c[:, 2] + h0 + t * (h1 - h0), w0 + t * (float(p.get('width_top', w0)) - w0)]


class Wire:
    """one wire ramp: its line, and the frame of a ball rolling on it"""

    def __init__(self, name, parts, d):
        self.name, self.parts, self.d = name, parts, d
        kinds = {int(p.get('ramp_type', 0)) for p in parts}
        if len(kinds) > 1 or kinds == {0}:
            raise SystemExit('wires: %s: ramp_type %s: wire ramps have 1 to 5, and one run has one kind' % (name, sorted(kinds)))
        self.kind = kinds.pop()
        rows = [curve(p) for p in parts]
        for a, b, p in zip(rows, rows[1:], parts[1:]):
            gap = np.linalg.norm(a[-1, :3] - b[0, :3])
            if gap > 6:
                raise SystemExit('wires: %s: %s starts %.1f units from the end of the ramp before it' % (name, p['name'], gap))
        c = np.vstack([rows[0]] + [r[1:] for r in rows[1:]])
        c = c[np.r_[True, np.linalg.norm(np.diff(c[:, :3], axis=0), axis=1) > .01]]
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c[:, :3], axis=0), axis=1))]
        self.L = float(s[-1])
        self.s = np.linspace(0, self.L, max(int(self.L / 4), 8) + 1)
        c = np.stack([np.interp(self.s, s, c[:, k]) for k in range(4)], 1)
        self.P, self.w = c[:, :3], c[:, 3]
        T = np.gradient(self.P, axis=0)
        for _ in range(3):                                 # two spec ramps may meet at a small angle: a bent wire has no corner there
            T = np.vstack([T[:1], (T[:-2] + 2 * T[1:-1] + T[2:]) / 4, T[-1:]])
        self.T = T / np.linalg.norm(T, axis=1)[:, None]
        self.N = np.c_[-self.T[:, 1], self.T[:, 0], np.zeros(len(T))]      # to the right in driving direction (y grows toward the player)
        self.N /= np.linalg.norm(self.N, axis=1)[:, None]
        U = np.array([0, 0, 1.]) - self.T * self.T[:, 2:]
        self.U = U / np.linalg.norm(U, axis=1)[:, None]
        self.r = r = float(d['wire']) / 2
        self.play = max(float(self.w.max()) / 2 - BALL, 0.)                # how far a ball's middle can leave the ramp's
        half = float(d['apart']) / 2
        if half >= BALL + r - 1:
            raise SystemExit('wires: %s: rails %g apart: a ball falls through (less than %.0f)' % (name, 2 * half, 2 * (BALL + r) - 2))
        self.low = (half, BALL - math.sqrt((BALL + r) ** 2 - half ** 2))
        z = float(d['side'])
        out = min(self.play, 6.) + math.sqrt(max((BALL + r + .5) ** 2 - (z - BALL) ** 2, half ** 2))
        self.high = (out, z)
        self.rails = [] if self.kind == 5 else [(-half, self.low[1]), (half, self.low[1])]
        if self.kind in (1, 3):
            self.rails.append((-out, z))
        if self.kind in (1, 4):
            self.rails.append((out, z))
        if self.kind == 5:
            self.rails = [(0., 0.)]

    def at(self, s, x=0., z=0.):
        """the point x to the right and z over the floor, s along the ramp"""
        f = [np.stack([np.interp(s, self.s, a[:, k]) for k in range(3)], -1) for a in (self.P, self.N, self.U)]
        return f[0] + f[1] * np.asarray(x)[..., None] + f[2] * np.asarray(z)[..., None]

    def frame(self, s):
        return [np.array([np.interp(s, self.s, a[:, k]) for k in range(3)]) for a in (self.N, self.U)]

    def stations(self, bend=3.5, step=80.):
        """places along the ramp close enough for a smooth wire: more in a bend, few where it is straight"""
        out, turn, last = [0], 0., 0.
        for i in range(1, len(self.s)):
            turn += math.degrees(math.acos(np.clip(self.T[i] @ self.T[i - 1], -1, 1)))
            if turn >= bend or self.s[i] - last >= step:
                out.append(i)
                turn, last = 0., self.s[i]
        if out[-1] != len(self.s) - 1:
            out.append(len(self.s) - 1)
        return self.s[out]

    def round(self, whole):
        """a cross wire in the frame of the ball: x to the right, z over the floor. It lies outside the rails and touches them"""
        r, c = self.r, BALL
        low = math.atan2(self.low[0], c - self.low[1])
        near = c + 3 * r                                   # the ball's radius, the rail, half the cross wire
        side = lambda k: self.kind in ((1, 3) if k < 0 else (1, 4))
        high = math.atan2(self.high[0], c - self.high[1])
        far = math.hypot(self.high[0], self.high[1] - c) + 2 * r

        def rho(a):
            k = -1 if a < 0 else 1
            t = np.clip((abs(a) - low) / max(high - low, 1e-6), 0, 1)
            f = far if side(k) else near + (min(self.play, 6.) if whole else 0)
            return near + (f - near) * t * t * (3 - 2 * t)
        if whole:
            a = np.linspace(-math.pi, math.pi, 37)
        else:
            e = [(high if side(k) else low) + 2.5 * r / near for k in (-1, 1)]
            a = np.linspace(-e[0], e[1], max(int(math.degrees(e[0] + e[1]) / 13), 6) + 1)
        q = np.array([[rho(v) * math.sin(v), c - rho(v) * math.cos(v)] for v in a])
        return q

    def cross(self):
        """where the cross wires sit along the ramp"""
        if self.kind == 5:
            return []
        if 'cross' in self.d:
            return [float(v) for v in self.d['cross']]
        ring = self.d.get('ring', ['end'])
        a, b = (self.d['every'] if 'start' in ring else 12.), self.L - (self.d['every'] if 'end' in ring else 12.)
        a, b = min(a, self.L / 2), max(b, self.L / 2)
        n = max(int(round((b - a) / float(self.d['every']))), 0)
        return list(np.linspace(a, b, n + 1)) if b - a > 20 else [self.L / 2]

    def outside(self, k):
        """where an upright meets the ramp on side k (-1 left, 1 right): outside the outermost rail"""
        x, z = max((q for q in self.rails if q[0] * k > 0), key=lambda q: abs(q[0]))
        return x + k * 2 * self.r, z


# ---------------------------------------------------------------- what stands under it
def inside(poly, x, y):
    return bool(rl.inside(poly, np.array([[x, y]], float))[0])


def support(spec, x, y, below, room=0.):
    """the highest solid block under a point, lower than `below`: (height, name)"""
    best = None
    for p in spec['parts']:
        if not p.get('collidable', True):
            continue
        if p['type'] == 'wall' and 'points' in p:
            hit, h = inside(p['points'], x, y), float(p.get('height', 50))
        elif p['type'] == 'post':
            hit, h = math.hypot(x - p['x'], y - p['y']) <= float(p['radius']) + room, float(p.get('height', 50))
        else:
            continue
        if hit and h < below and (best is None or h > best[0]):
            best = (h, p['name'])
    return best


def legs(w, spec):
    """uprights: [foot x, y, h, s along the ramp, side, what it stands on]"""
    out = []
    if w.kind == 5:
        return out
    given = w.d.get('legs')
    if given is not None:
        for q in given:
            i = int(np.hypot(*(w.P[:, :2] - q[:2]).T).argmin())
            k = 1 if (np.array(q[:2]) - w.P[i, :2]) @ w.N[i, :2] >= 0 else -1
            z = w.at(w.s[i], *w.outside(k))[2]
            on = support(spec, q[0], q[1], z - 10)
            h = float(q[2]) if len(q) > 2 else on[0] if on else 0.
            out.append((float(q[0]), float(q[1]), h, float(w.s[i]), k, 'given' if len(q) > 2 else on[1] if on else 'the playfield'))
        return out
    n = max(int(round(w.L / 350)) + 1, 2)
    for want in np.linspace(.08, .92, n) * w.L:
        best = None
        for s in np.arange(want - 110, want + 110.1, 5):
            if not 6 <= s <= w.L - 6 or any(abs(s - q[3]) < 120 for q in out):
                continue
            for k in (-1, 1):
                x, y, z = w.at(s, *w.outside(k))
                on = support(spec, x, y, z - 20)
                if on and (best is None or abs(s - want) < abs(best[3] - want)):
                    best = (float(x), float(y), on[0], float(s), k, on[1])
        if best:
            out.append(best)
    return out


# ---------------------------------------------------------------- mesh
def uv(n):
    """a place in the picture for a direction: round the compass, and from straight up to straight down"""
    return np.stack([np.arctan2(n[..., 0], n[..., 1]) / (2 * np.pi) + .5, np.arccos(np.clip(n[..., 2], -1, 1)) / np.pi], -1)


def skin(m, V, N, closed_round=True):
    """a grid of points (along x round) as quads with corners of their own: the picture's place comes from the direction alone, and the compass
    has a seam and two poles"""
    a, b = V.shape[:2]
    i = np.arange(a - 1)[:, None]
    j = np.arange(b if closed_round else b - 1)[None]
    k = (j + 1) % b
    at = [(i, j), (i + 1, j), (i + 1, k), (i, k)]
    P = np.stack([V[p] for p in at], 2).reshape(-1, 4, 3)
    Q = np.stack([N[p] for p in at], 2).reshape(-1, 4, 3)
    mid = Q.sum(1)
    mid /= np.maximum(np.linalg.norm(mid, axis=1), 1e-9)[:, None]
    t, c = uv(Q), uv(mid)[:, None, :1]
    t[..., :1] = c + (t[..., :1] - c + .5) % 1 - .5        # the short way round the seam
    pole = np.hypot(Q[..., 0], Q[..., 1]) < .05            # straight up has no compass direction: take the face's
    t[..., 0] = np.where(pole, c[..., 0], t[..., 0])
    n = len(P)
    q = np.arange(4 * n).reshape(n, 4)
    m.add(P.reshape(-1, 3), Q.reshape(-1, 3), t.reshape(-1, 2), np.r_[q[:, [0, 1, 2]], q[:, [0, 2, 3]]])


def tube(m, p, r, up=(0, 0, 1.), closed=False, sides=SIDES):
    """a round wire along points, with rounded ends"""
    p = np.asarray(p, float)
    if closed:
        p = p[:-1] if np.linalg.norm(p[0] - p[-1]) < 1e-6 else p
        T = np.roll(p, -1, 0) - np.roll(p, 1, 0)
    else:
        T = np.gradient(p, axis=0)
    T /= np.linalg.norm(T, axis=1)[:, None]
    A = np.zeros_like(p)                                   # one direction across the wire, carried along without a twist
    a = np.asarray(up, float) - T[0] * (np.asarray(up, float) @ T[0])
    if np.linalg.norm(a) < .1:
        a = np.array([1., 0, 0]) - T[0] * T[0][0]
    for i in range(len(p)):
        a = a - T[i] * (a @ T[i])
        a /= np.linalg.norm(a)
        A[i] = a
    B = np.cross(T, A)
    if closed:                                             # flat in its own plane, so it meets itself without a step
        P, TT, A, B = np.vstack([p, p[:1]]), np.vstack([T, T[:1]]), np.vstack([A, A[:1]]), np.vstack([B, B[:1]])
    else:
        P, TT = p, T
    v = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    n = A[:, None] * np.cos(v)[None, :, None] + B[:, None] * np.sin(v)[None, :, None]
    V, R = P[:, None] + n * r, n
    if not closed:                                         # a rounded end: a smaller ring and a point
        for e, k in ((0, -1), (-1, 1)):
            t = TT[e] * k
            cap = [(np.repeat((P[e] + t * r * .55)[None], sides, 0) + n[e] * r * .8, n[e] * .75 + t * .66), (np.repeat((P[e] + t * r * .8)[None], sides, 0) + n[e] * .01, np.repeat(t[None], sides, 0) + n[e] * 1e-3)]
            cap = cap if k > 0 else cap[::-1]
            v2, n2 = np.stack([q[0] for q in cap]), np.stack([q[1] for q in cap])
            n2 = n2 / np.linalg.norm(n2, axis=2)[..., None]
            V, R = (np.concatenate([V, v2]), np.concatenate([R, n2])) if k > 0 else (np.concatenate([v2, V]), np.concatenate([n2, R]))
    skin(m, V, R)


def bend(p, n=6):
    """a wire's own way round its corners"""
    q = np.asarray(p, float)
    out = [q[0]]
    for a, b, c in zip(q, q[1:], q[2:]):
        d = min(12., np.linalg.norm(b - a) * .45, np.linalg.norm(c - b) * .45)
        s, e = b + (a - b) / np.linalg.norm(a - b) * d, b + (c - b) / np.linalg.norm(c - b) * d
        out += [(1 - t) ** 2 * s + 2 * t * (1 - t) * b + t * t * e for t in np.linspace(0, 1, n)]
    return np.array(out + [q[-1]])


def draw(w, spec, m):
    r = w.r
    st = w.stations()
    ring = w.d.get('ring', [] if w.kind == 5 else ['end'])
    for x, z in w.rails:
        p = w.at(st, np.full(len(st), x), np.full(len(st), z))
        if w.kind == 5:                                    # a guide: one wire with its two ends bent down into the wood
            down = []
            for e in (0, -1):
                on = support(spec, p[e, 0], p[e, 1], p[e, 2] - 5)
                down.append([p[e, 0], p[e, 1], on[0] if on else 0.])
            if p[0, 2] - down[0][2] > 8 and w.d.get('legs') != []:
                q = bend(np.vstack([down[0], p[:2]]))
                p = np.vstack([q[:-1], p[1:]])
            if p[-1, 2] - down[1][2] > 8 and w.d.get('legs') != []:
                q = bend(np.vstack([p[-2:], down[1]]))
                p = np.vstack([p[:-1], q[1:]])
        tube(m, p, r)
    half = w.round(False)
    for s in w.cross():
        n, u = w.frame(s)
        tube(m, w.at(s) + half[:, :1] * n + half[:, 1:] * u, r, up=np.cross(n, u))
    full = w.round(True)
    for e in ring:
        s = 0. if e == 'start' else w.L
        n, u = w.frame(s)
        tube(m, w.at(s) + full[:, :1] * n + full[:, 1:] * u, r, up=np.cross(n, u), closed=True)
    feet = legs(w, spec)
    for x, y, h, s, k, _ in feet:
        n, _ = w.frame(s)
        a = w.at(s, *w.outside(k))
        f = np.array([x, y, h + r])
        off = math.hypot(x - a[0], y - a[1])
        if off < 3:                                        # straight down beside the ramp, turned out at the bottom into an eye with a screw
            line = [a + [0, 0, r], [a[0], a[1], f[2]], [*(a[:2] + n[:2] * k * 9), f[2]]]
            eye = a[:2] + n[:2] * k * 16
        else:
            o = np.array([x - a[0], y - a[1]]) / off
            line = [a, [*(a[:2] + o * min(off * .5, 14)), a[2] - 4], [x, y, max(f[2], a[2] - 14 - off)], [x, y, f[2]]] if a[2] - 14 - off > f[2] + 6 else [a, [x, y, f[2]]]
            eye = np.array([x, y]) + o * 7
        tube(m, bend(np.array(line, float)), r)
        c = rl.circle(*eye, 7.)
        tube(m, np.c_[np.vstack([c, c[:1]]), np.full(len(c) + 1, f[2])], r, closed=True, sides=6)
        e, v = np.linspace(0, np.pi / 2, 4)[::-1], np.linspace(0, 2 * np.pi, 13)[:-1]      # the screw's head
        q = np.dstack([np.outer(np.cos(e), np.cos(v)), np.outer(np.cos(e), np.sin(v)), np.outer(np.sin(e), np.ones(12))])
        skin(m, q * [6.5, 6.5, 3.5] + [*eye, f[2] + r * .6], q)
    return feet


# ---------------------------------------------------------------- the title's wire ramps
def ramps(spec, data=None):
    data = data or {}
    base = {**DEFAULT, **{k: data[k] for k in DEFAULT if k in data}}
    by = {p['name']: p for p in spec['parts'] if p['type'] == 'ramp' and int(p.get('ramp_type', 0))}
    want = data.get('ramps')
    if want is None:
        runs, left = [], list(by.values())
        ends = {n: curve(p)[[0, -1]] for n, p in by.items()}
        meet = lambda a, b: a['ramp_type'] == b['ramp_type'] and np.linalg.norm(ends[a['name']][1, :3] - ends[b['name']][0, :3]) <= 6
        while left:                                        # runs of ramps, from the first one nobody leads to
            a = next((p for p in left if not any(meet(q, p) for q in left if q is not p)), left[0])
            run = [a]
            left.remove(a)
            while True:
                b = next((p for p in left if meet(run[-1], p)), None)
                if b is None:
                    break
                run.append(b)
                left.remove(b)
            runs.append({'name': run[0]['name'], 'of': [p['name'] for p in run]})
        want = runs
    out = []
    for q in want:
        lost = [n for n in q.get('of', [q['name']]) if n not in by]
        if lost:
            raise SystemExit('wires: %s: the spec has no wire ramp (ramp_type 1 to 5) named %s' % (q['name'], ', '.join(lost)))
        out.append(Wire(q['name'], [by[n] for n in q.get('of', [q['name']])], {**base, **q}))
    return out


def steel(data=None):
    """polished wire: a picture of what it mirrors, by direction. Bright from above, dark toward the horizon with two streaks (glass, room),
    a little light back from the playfield. Fixed in the picture, so no dark sky of VPX's gets in"""
    g = {**STEEL, **((data or {}).get('steel') or {})}
    h, w = 32, 64
    v = (np.arange(h) + .5) / h * 180
    u = (np.arange(w) + .5) / w * 360
    a = np.interp(v, [0, 22, 48, 72, 96, 135, 180], [g['up'], g['up'] * .97, (g['up'] + g['side']) / 2, g['side'], g['side'] * .85, g['down'] * .85, g['down']])
    ring = np.sin(np.radians(v)) ** 2
    streak = sum(k * np.exp(-.5 * (((u - c + 180) % 360 - 180) / b) ** 2) for c, b, k in ((335, 16, .8), (150, 11, .5)))      # 0 = toward the back of the table
    im = a[:, None] + (g['up'] - a)[:, None] * ring[:, None] * streak[None]
    return Image.fromarray(np.clip(im[..., None] * np.array(g['tint']), 0, 255).round().astype(np.uint8), 'RGB')


def meshes(spec, data=None):
    """{mesh name: (mesh, [names of the ramps in it])}"""
    out = {}
    for w in ramps(spec, data):
        m, names = out.setdefault(w.d.get('mesh', 'LookWires'), (rl.Mesh(), []))
        draw(w, spec, m)
        names.append(w.name)
    return out


def make(spec, data, pack, group='Layout'):
    """mesh, picture, material and part into a VPZ folder pack; the spec's ramps are no longer drawn, everything else about them stays"""
    made, tris = meshes(spec, data), 0
    if not made:
        raise SystemExit('wires: the spec has no wire ramp (ramp_type 1 to 5)')
    os.makedirs(os.path.join(pack, 'images'), exist_ok=True)
    steel(data).save(os.path.join(pack, 'images', 'WireSteel.png'))
    rl.save(os.path.join(pack, 'images', 'WireSteel.json'), {'$type': 'image', 'import_path': 'WireSteel.png', 'width': 64, 'height': 32, 'alpha_test': -1.0, 'opaque': True})
    rl.save(os.path.join(pack, 'materials', 'WireSteel.json'), {**rl.MATERIAL, **MATERIAL, **((data or {}).get('material') or {})})
    for name, (m, _) in made.items():
        V, N, UV, T = m.done()
        tris += len(T)
        at = (V.min(0) + V.max(0)) / 2
        rl.write_glb(os.path.join(pack, 'meshes', name + '.glb'), V - at, N, UV, T)
        rl.save(os.path.join(pack, 'parts', name + '.json'), {**rl.PART, 'part_group': group, 'named_layer': group, 'material': 'WireSteel', 'image': 'WireSteel', 'mesh': 'meshes/%s.glb' % name,
                                                              'disable_lighting_top': .25, 'position': dict(zip('xyzw', [*(round(float(v), 3) for v in at), 0.0])), **((data or {}).get('part') or {})})
    hide = [p['name'] for w in ramps(spec, data) for p in w.parts]
    for n in hide:
        f = os.path.join(pack, 'parts', n + '.json')
        p = rl.load(f)
        p['visible'] = False
        rl.save(f, p)
    return {'parts': list(made), 'materials': ['WireSteel'], 'hide': hide, 'triangles': tris}


def shapes(spec, data=None):
    """for playfield_image.py: every wire as flat outlines with their heights (what hides the playfield in a photo), and the ramps they replace"""
    out, names = [], set()

    def line(n, p, r):
        for a, b in zip(p, p[1:]):
            d = b[:2] - a[:2]
            q = np.array([-d[1], d[0]]) / max(np.hypot(*d), 1e-6) * (r + .5)
            out.append((n, [(a[:2] + q).tolist(), (b[:2] + q).tolist(), (b[:2] - q).tolist(), (a[:2] - q).tolist()], float(min(a[2], b[2])) - r, float(max(a[2], b[2])) + r))
    for w in ramps(spec, data):
        names |= {p['name'] for p in w.parts}
        st = w.stations(8.)
        for x, z in w.rails:
            line(w.name, w.at(st, np.full(len(st), x), np.full(len(st), z)), w.r)
        ends = [(0. if e == 'start' else w.L, w.round(True)) for e in w.d.get('ring', [] if w.kind == 5 else ['end'])]
        for s, q in [(s, w.round(False)) for s in w.cross()] + ends:
            n, u = w.frame(s)
            line(w.name, w.at(s) + q[:, :1] * n + q[:, 1:] * u, w.r)
        for x, y, h, s, k, _ in legs(w, spec):
            out.append((w.name, rl.circle(x, y, w.r + 1, 10).tolist(), h, float(w.at(s, *w.outside(k))[2])))
    return out, names


# ---------------------------------------------------------------- checks and pictures
def cut(w, off):
    """how deep a ball whose middle is `off` to the right of the ramp's stands in a wire (below 0: it clears it)"""
    return max(BALL + w.r - math.hypot(x - off, z - BALL) for x, z in w.rails)


def check(spec, data):
    bad = 0
    for w in ramps(spec, data):
        print('%s: %d wire%s, %.0f long, floor %.0f to %.0f high, ramp %.0f wide; VPX gives it side walls of %d, whatever the spec says' % (
            w.name, WIRES[w.kind], 's' * (w.kind < 5), w.L, w.P[0, 2], w.P[-1, 2], w.w.max(), WALL[w.kind]))
        if w.kind != 5:
            c = max(cut(w, v) for v in np.linspace(-w.play, w.play, 41))
            ok = next(v for v in np.arange(8, -.01, -.1) if max(cut(w, v), cut(w, -v)) <= CUT)
            bad += c > CUT
            print('   ball against the wires: %.1f deep at worst%s' % (c, '' if c <= CUT else '   OVER %g. The ramp lets it wander %.1f off the middle: make it %.0f wide or less' % (CUT, w.play, 2 * (BALL + ok))))
            steep = float(np.degrees(np.arcsin(np.abs(w.T[:, 2]).max())))
            r = np.linalg.norm(np.gradient(w.T, axis=0), axis=1) / np.gradient(w.s)
            tight = 1 / max(float(r.max()), 1e-9)
            print('   steepest %.0f degrees, tightest bend %s' % (steep, 'none' if tight > 5000 else 'radius %.0f' % tight))
            if tight < w.high[0] + 2 * w.r:
                bad += 1
                print('   OVER: the inner rail folds over itself in that bend (radius %.0f, the rail is %.0f off the middle)' % (tight, w.high[0]))
            print('   %d cross wires at %s, ring at %s' % (len(w.cross()), ' '.join('%.0f' % v for v in w.cross()), ', '.join(w.d.get('ring', ['end'])) or 'neither end'))
            f = legs(w, spec)
            for x, y, h, s, k, on in f:
                print('   upright %.0f along: foot %.0f,%.0f at height %.0f, on %s' % (s, x, y, h, on))
            if not f:
                print('   NO UPRIGHT: nothing solid stands under it. Read the feet off the top-view figure ("legs")')
    n = 0
    for name, (m, names) in meshes(spec, data).items():
        V, N, _, T = m.done()
        n += 1
        zero = int((np.linalg.norm(N, axis=1) < .5).sum())
        bad += zero > 0
        print('%s: %d triangles, %d points%s: %s' % (name, len(T), len(V), ', %d WITHOUT A DIRECTION' % zero if zero else '', ', '.join(names)))
    print('%d draw call%s, still (made once, nothing per frame); %s' % (n, 's' * (n > 1), '%d over the limit' % bad if bad else 'no fault'))
    return bad


class Side:
    """a plain drawing view for legacy_view.Picture: along y (from the player's side), along x, or from above"""

    def __init__(self, V, axis, scale, pad=40):
        self.axis = axis
        q = self.flat(V)
        self.lo = q[:, :2].min(0) - pad
        self.k = scale
        self.upright_size = tuple(int(v) for v in (q[:, :2].max(0) + pad - self.lo) * scale)

    def flat(self, P):
        P = np.asarray(P, float).reshape(-1, 3)
        return {'front': np.c_[P[:, 0], -P[:, 2], -P[:, 1]], 'left': np.c_[P[:, 1], -P[:, 2], P[:, 0]], 'top': np.c_[P[:, 0], P[:, 1], -P[:, 2]]}[self.axis]

    def project(self, P):
        q = self.flat(P)
        return np.c_[(q[:, :2] - self.lo) * self.k, q[:, 2] + 1e4]


def side(spec, data, out, only=None, scale=2.):
    """the ramp from its long side and from above, with balls rolling on it"""
    import legacy_view as lv
    ws = [w for w in ramps(spec, data) if only in (None, w.name)]
    if not ws:
        raise SystemExit('no wire ramp named %s' % only)
    im = np.asarray(steel(data), float)
    pics = []
    for w in ws:
        m = rl.Mesh()
        draw(w, spec, m)
        V, N, UV, T = m.done()
        span = np.ptp(w.P, 0)
        floor = np.array([[*V[:, :2].min(0), 0], [*V[:, :2].max(0), 0]])
        for axis in ('front' if span[0] >= span[1] else 'left', 'top'):
            v = Side(np.vstack([V, floor]), axis, scale)
            p = lv.Picture(v, 1.)
            p.img[:] = 70

            def paint(n, k, UV=UV, T=T):
                t = k @ UV[T[n]]
                return im[np.clip((t[:, 1] * 32).astype(int), 0, 31), (t[:, 0] * 64).astype(int) % 64]
            p.draw(V, T, paint)
            e, a = np.linspace(-np.pi / 2, np.pi / 2, 13), np.linspace(0, 2 * np.pi, 25)
            q = np.dstack([np.outer(np.cos(e), np.cos(a)), np.outer(np.cos(e), np.sin(a)), np.outer(np.sin(e), np.ones(25))]).reshape(-1, 3)
            i = np.arange(12 * 24)
            i = i // 24 * 25 + i % 24
            F = np.r_[np.c_[i, i + 1, i + 26], np.c_[i, i + 26, i + 25]]
            if w.kind != 5:
                for s in np.linspace(.15, .85, 3) * w.L:
                    c = w.at(s, 0., BALL)
                    p.draw(c + q * BALL, F, lambda n, k: np.repeat((np.array([150, 158, 172]) * (.55 + .45 * q[F[n]].mean(0)[2]))[None], len(k), 0))
            if axis != 'top':
                z = int((0 - v.lo[1]) * scale)
                p.img[z:z + 2] = [150, 110, 60]                # the playfield
            pics.append(np.clip(p.img, 0, 255).astype(np.uint8))
    W = max(p.shape[1] for p in pics)
    sheet = np.vstack([np.pad(p, ((0, 10), (0, W - p.shape[1]), (0, 0)), constant_values=25) for p in pics])
    Image.fromarray(sheet).save(out)
    print('wrote %s, %d x %d: %s' % (out, sheet.shape[1], sheet.shape[0], ', '.join(w.name for w in ws)))


def main():
    a = sys.argv[1:]

    def opt(n):
        if n in a:
            i = a.index(n)
            v = a[i + 1]
            del a[i:i + 2]
            return v
    out, only, scale = opt('--side'), opt('--ramp'), float(opt('--scale') or 2)
    do = '--check' in a
    a = [v for v in a if v != '--check']
    spec, data = rl.load(a[0]), rl.load(a[1]) if len(a) > 1 else None
    if out:
        side(spec, data, out, only, scale)
    if do or not out:
        sys.exit(bool(check(spec, data)))


if __name__ == '__main__':
    main()
