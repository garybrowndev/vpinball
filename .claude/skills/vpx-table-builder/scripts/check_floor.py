"""Where can a ball go on this spec? Offline, before the first build: about 30 s instead of a test run.

    python -I -X utf8 check_floor.py <spec.json> [--picture <figure.png> --out <floor.png>]
    python -I -X utf8 check_floor.py <draft.json> --mend <better draft.json> [--picture ... --out ...]

It lays a ball (50 across) on every place of the playfield, between the spec's walls, posts, bands, pops, slings and targets, and says:
  no way     parts with a switch that no ball gets to from the flippers
  closed     an outlane or return lane that a ball can't come into from above
  one way    a lane whose far end is closed: a ball that goes in comes back out the same way
  rests      places where a ball lies still: a pocket, or a floor with no slope (under about 2 degrees)
Exit 1 when a milestone 1 part has no way, a lane beside the flippers is closed, or a ball rests somewhere. A lane with one end is only told: on a flat table many end at a toy.

--mend is for a draft whose walls were read off a figure (draft_spec.py: walls named Solid_NN), never for a finished spec. It changes only
those walls, and writes what it did into their "src" and into the spec's "mended" list:
  cap        a wall where a pop's cap is drawn: a ball rolls under the cap, up to the body
  joined     two floors that nearly touch (TOUCH units of wall between them or less): only a line of the drawing keeps the ball out
  plate      the closed end of a rollover lane with another floor behind a narrow plate (PLATE units or less): usually a one-way gate drawn from
             above. It is opened both ways, and "unplaced" gets the gate to look at: which way it lets a ball through is on the assembly page
  lane       an outlane or return lane closed from above by LANE units of wall or less, often under its own number box
  drain      a drain or a hole that kicks, a unit or two inside a wall: moved to where a ball has room
  face       a target with FACE units of wall or less before it: the target is read off a line, the wall off a rougher picture. The ball has to touch the target,
             so the wall goes back to the target's own line
  filled     a pocket up to SHALLOW units deep, or one with nothing below it: filled up to its lip, so the ball rolls over it
  pocket     a deeper pocket with a floor below it behind PLATE units of wall or less: opened, often a number box hides the way there
  sloped     a floor without slope: its far end 4 degrees up, so the ball rolls the way it can leave
Nothing here knows heights: a ramp, or a way under a toy, is a closed wall to it. What it opens is a guess with a reason: look at the picture.
"""
import argparse
import heapq
import json
import math
import os
import re
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import figure_solid as FS          # noqa: E402
import table_places as places      # noqa: E402
from gen_table import guide_outline   # noqa: E402
from spec_fmt import dump_spec     # noqa: E402

BALL = 25.0
FITS = BALL - 1.5                  # a ball counts as fitting with this much room round its middle: outlines are read to 1 or 2 units
TOUCH = 13                         # wall between two floors that is only a drawn line
FACE = 30                          # wall before a target's face: there is always floor before a target, so this much is taken for a rough picture or a number box
HITS = 28                          # how near a ball's middle has to come to a target's line. 33 test balls in VPX (2026-12-22): up to 28.5 the target closed 6 of 6 times, at 29.5 2 of 5, from 30 on 0 of 22
LANE = 80                          # wall over an outlane or return lane that is opened: these lanes are always open from above
PLATE = 48                         # wall between a lane's closed end and the next floor that can be a gate's plate
FLAT = 0.04                        # slope below which a ball may stay: 2.3 degrees
SHALLOW, DEEP = 14, 60             # a pocket this deep is filled at once; one deeper than DEEP is left and told
RISE = 0.07                        # the slope it gets instead: 4 degrees
READ = re.compile(r'Solid_\d+')    # walls draft_spec.py made


def distance(free, most):
    """Like figure_solid.distance, but only up to `most` units: much quicker."""
    h, w = free.shape
    g = np.where(free, most + 1, 0).astype(np.int32)
    for y in range(1, h):
        np.minimum(g[y], g[y - 1] + 1, out=g[y])
    for y in range(h - 2, -1, -1):
        np.minimum(g[y], g[y + 1] + 1, out=g[y])
    g *= g
    out = g.copy()
    for d in range(1, int(most) + 1):
        far = g + d * d
        np.minimum(out[:, d:], far[:, :-d], out=out[:, d:])
        np.minimum(out[:, :-d], far[:, d:], out=out[:, :-d])
    return np.sqrt(out)


def outline(p):
    return [tuple(q[:2]) for q in (guide_outline(p['guide'], float(p.get('thick', 8))) if 'guide' in p else p['points'])]


def smooth(p, k=9):
    """An outline along pixel edges without its staircase: every point the middle of what lies k units on each side of it, but a real corner stays."""
    q = [np.linspace(a, b, max(1, int(round(np.hypot(*(b - a))))), endpoint=False) for a, b in zip(p, np.roll(p, -1, 0))]
    q = np.concatenate(q)
    if len(q) < 4 * k:
        return p
    s = np.concatenate([[[0, 0]], np.cumsum(np.concatenate([q[-k:], q, q[:k]]), 0)])
    m = (s[2 * k + 1:] - s[:-2 * k - 1]) / (2 * k + 1)
    far = np.hypot(*(m - q).T) > 1.1
    return np.where(far[:, None], q, m)


def named(x):
    """Every text in a piece of a spec: the part names among them."""
    if isinstance(x, str):
        return {x}
    return set().union(*map(named, x.values() if isinstance(x, dict) else x)) if isinstance(x, (dict, list)) else set()


class Floor:
    def __init__(self, spec):
        self.spec, self.W, self.H = spec, int(spec['table']['width']), int(spec['table']['height'])
        moves = named([spec.get(k) for k in ('flaps', 'mechs', 'motors', 'locks')])      # flaps, posts and doors open for a ball or a coil
        self.walls = [p for p in spec['parts'] if p['type'] == 'wall' and p['name'] not in moves and p.get('collidable', True) and p.get('height_bottom', 0) < 50]
        l, r = places.main_pair(spec)
        at = places.places(spec)
        self.start = (int(places.middle_x(spec)), at['INPATH_Y'])
        self.bats = [(f['x'], f['y']) for f in (l, r)]
        self.pops = [(p['x'], p['y'], float(p.get('radius', 45)) + BALL + 2) for p in spec['parts'] if p['type'] == 'bumper']      # nothing balances on a pop; between a pop and a wall it does rest
        self.exits = [(p['x'], p['y']) for p in spec['parts'] if p['type'] == 'kicker' or p.get('role') == 'impulse_plunger']
        self.hard = self.paint(self.things())            # what --mend never touches
        # the read walls as pixels: --mend cuts them there and draws each changed one anew only once, in finish(). (Redrawing after every cut
        # let the outlines wander by up to 16 units in 20 cuts.)
        self.read = [{'wall': p, 'm': self.paint([('poly', outline(p))]), 'why': []} for p in self.walls if READ.fullmatch(p['name'])]
        self.update()

    def blank(self):
        im = Image.new('1', (self.W, self.H))
        return im, ImageDraw.Draw(im)

    def paint(self, shapes):
        im, d = self.blank()
        for kind, *a in shapes:
            if kind == 'poly':
                d.polygon(a[0], fill=1, outline=1)
            else:
                (x0, y0), (x1, y1), r = a
                for x, y in ((x0, y0), (x1, y1)):
                    d.ellipse((x - r, y - r, x + r, y + r), fill=1)
                n = math.hypot(x1 - x0, y1 - y0)
                if n > 1:
                    u, v = -(y1 - y0) / n * r, (x1 - x0) / n * r
                    d.polygon([(x0 + u, y0 + v), (x1 + u, y1 + v), (x1 - u, y1 - v), (x0 - u, y0 - v)], fill=1)
        return np.array(im, bool)

    def things(self):
        out = [('poly', outline(p)) for p in self.walls if not READ.fullmatch(p['name'])]
        for p in self.spec['parts']:
            t = p['type']
            if t == 'post':
                out.append(('bar', (p['x'], p['y']), (p['x'], p['y']), p['radius'] + float(p.get('ring', 0))))
            elif t == 'bumper':
                out.append(('bar', (p['x'], p['y']), (p['x'], p['y']), float(p.get('radius', 45))))
            elif t == 'rubber' and p.get('posts'):
                q = p['posts']
                for a, b in zip(q, q[1:] + q[:1] if len(q) > 2 else q[1:]):
                    out.append(('bar', tuple(a), tuple(b), float(p.get('post_r', 9)) + float(p.get('thickness', 4))))
            elif t in ('target', 'droptarget'):
                w, a = float(p.get('size_x', 32)) * 1.35 / 2, math.radians(p.get('rot', 0))
                out.append(('bar', (p['x'] - w * math.cos(a), p['y'] - w * math.sin(a)), (p['x'] + w * math.cos(a), p['y'] + w * math.sin(a)), 3))
        return out

    def update(self):
        """After the walls changed: where a ball's middle can be, and which of those places hang together."""
        self.solid = np.logical_or.reduce([np.zeros((self.H, self.W), bool)] + [r['m'] for r in self.read])
        room = distance(np.pad(~(self.solid | self.hard), 1), 26)[1:-1, 1:-1]
        self.fits = room >= FITS
        self.lab, self.parts = FS.pieces(self.fits, 60)
        x, y = self.start
        near = self.lab[max(0, y - 20):y + 21, max(0, x - 20):x + 21]
        if not near.any():
            raise SystemExit('no room for a ball above the flippers (%d, %d): is a wall outline wrong?' % (x, y))
        self.main = int(np.bincount(near[near > 0]).argmax())

    # ---- what is wrong ----
    def switches(self):
        for p in self.spec['parts']:
            if 'switch' in p and p['type'] in ('trigger', 'bumper', 'target', 'droptarget', 'spinner', 'kicker'):
                yield p, {'trigger': 18, 'spinner': 30, 'kicker': 30, 'bumper': BALL + float(p.get('radius', 45)) + 2}.get(p['type'], BALL + 14)

    def near(self, mask, x, y, r):
        x0, y0 = max(0, int(x - r)), max(0, int(y - r))
        m = mask[y0:int(y + r) + 1, x0:int(x + r) + 1]
        yy, xx = np.nonzero(m)
        return bool(((xx + x0 - x) ** 2 + (yy + y0 - y) ** 2 <= r * r).any())

    def before(self, p):
        """How near a ball on the main floor comes to a target's line, straight before its face (999: not at all)."""
        a = math.radians(p.get('rot', 0))
        nx, ny = -math.sin(a), math.cos(a)
        for d in np.arange(BALL - 2, 75, 0.5):
            for s in (0, -8, 8):
                x, y = int(round(p['x'] + d * nx + s * ny)), int(round(p['y'] + d * ny - s * nx))
                if 0 <= x < self.W and 0 <= y < self.H and self.lab[y, x] == self.main:
                    return float(d)
        return 999.0

    def no_way(self):
        return [p for p, r in self.switches() if (self.before(p) > HITS + 0.5 if p['type'] in ('target', 'droptarget') else not self.near(self.lab == self.main, p['x'], p['y'], r))]

    def lanes(self):
        """Rollovers a ball rolls over and past; not the one under the resting ball."""
        pl = places.plunger(self.spec)
        return [p for p in self.spec['parts'] if p['type'] == 'trigger' and 'switch' in p and math.hypot(p['x'] - pl['x'], p['y'] - pl['y']) > 60]

    def rooms(self):
        """Parts of the main floor a ball gets to only over rollovers: [(mask, [those rollovers])], when these lie side by side. One with a drain, a hole or the plunger in it is a
        way out and not listed."""
        m = self.lab == self.main
        yy, xx = np.ogrid[:self.H, :self.W]
        lanes = [p for p in self.lanes() if self.near(m, p['x'], p['y'], 18)]
        cut = m.copy()
        for p in lanes:
            cut[(xx - p['x']) ** 2 + (yy - p['y']) ** 2 <= 30 ** 2] = False
        lab, ps = FS.pieces(cut, 800)                       # smaller ones are nooks beside a switch
        x, y = self.start
        home = lab[y - 20:y + 21, x - 20:x + 21].max()
        out = []
        for n, *_ in ps:
            q = lab == n
            if n == home or any(self.near(q, *e, 45) for e in self.exits):
                continue
            at = [p for p in lanes if self.near(q, p['x'], p['y'], 34)]
            if all(math.hypot(p['x'] - r['x'], p['y'] - r['y']) < 130 for p in at for r in at):      # else it is a loop: in at one end, out at the other
                out.append((q, at))
        return out

    def closed(self):
        """[(rollover, the floor above it as a mask, the open table as a mask)]: outlanes and return lanes no ball comes into from above."""
        out, (x, y) = [], self.start
        yy, xx = np.ogrid[:self.H, :self.W]
        beside = [p for p in self.lanes() if places.is_outlane(self.spec, p) or re.search(r'return|\brtn\b|inlane', p.get('label', ''), re.I)]
        cut = self.fits.copy()
        for p in beside:                       # all at once: else the way into one lane could lead up through the next
            cut[((xx - p['x']) ** 2 + (yy - p['y']) ** 2 <= 30 ** 2) | (abs(xx - p['x']) < 40) & (abs(yy - p['y']) < 3)] = False
        lab, _ = FS.pieces(cut, 1)
        home = lab[y - 20:y + 21, x - 20:x + 21].max()
        for p in beside:
            above = lab[max(0, int(p['y']) - 75):int(p['y']) - 3, max(0, int(p['x']) - 30):int(p['x']) + 31]
            n = np.bincount(above[above > 0]) if (above > 0).any() else np.zeros(1, int)
            if n.max() and n.argmax() != home and not (home < len(n) and n[home]):
                out.append((p, lab == n.argmax(), lab == home))
            elif not n.max():                          # wall right above it
                out.append((p, self.fits & ((xx - p['x']) ** 2 + (yy - p['y']) ** 2 <= 34 ** 2), lab == home))
        return out

    def rests(self):
        """[(x, y, how long the flat piece is, pocket or flat, -1 / 0 / 1: open to the left, both sides, the right)] where a ball on the main floor
        has no way down."""
        m = np.pad(self.lab == self.main, 1)
        low = m[1:-1, 1:-1] & ~m[2:, 1:-1]
        out = []
        for y in np.flatnonzero(low.any(1)):
            d = np.diff(np.concatenate([[0], low[y].astype(np.int8), [0]]))
            for a, b in zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)):
                left, right = m[y + 2, a], m[y + 2, b + 1]        # (padded) the cell beside each end, one lower
                left &= m[y + 1, a]; right &= m[y + 1, b + 1]
                pocket = not (left or right)
                if not pocket and b - a < (1.4 if left and right else 1) / FLAT:      # the round top of a guide is level for up to 27 units too
                    continue
                x = (a + b - 1) / 2
                if not pocket and any(math.hypot(x - q[0], y - q[1]) < q[2] for q in self.pops) or any(math.hypot(x - ex, y - ey) < 60 for ex, ey in self.exits) or any(math.hypot(x - bx, y - by) < 130 for bx, by in self.bats):
                    continue
                if y >= self.H - BALL - 3:
                    continue
                out.append((float(x), int(y), int(b - a), 'pocket' if pocket else 'flat', int(right) - int(left)))
        return out

    def level(self, points):
        """Edges of an outline that face up, are level and 3 units long or more, with room for a ball of the main floor on them: it lies there however
        short they are, and pixels don't show it. [(index of the edge's first point, x, y of the ball's middle, length)]"""
        out, wall = [], self.solid | self.hard
        for i in range(len(points)):
            (ax, ay), (bx, by) = points[i], points[(i + 1) % len(points)]
            if abs(bx - ax) < 3 or abs(by - ay) >= FLAT * abs(bx - ax):
                continue
            x, y = int(round((ax + bx) / 2)), (ay + by) / 2
            if not (BALL < y < self.H - BALL - 3 and 0 <= x < self.W) or not wall[int(y) + 2, x] or wall[int(y) - 2, x]:
                continue
            if any(math.hypot(x - ex, y - BALL - ey) < 70 for ex, ey in self.exits):
                continue
            m = self.lab[max(0, int(y - BALL) - 1):int(y - BALL) + 3, x] == self.main
            if m.any() and not wall[max(0, int(y - 20)):int(y) - 2, x].any():
                out.append((i, float(x), float(y - BALL), abs(bx - ax)))
        return out

    def tilt(self):
        """The level edges of the read walls, one end higher: the one the outline comes down to, or the left one on a hump. Returns how many."""
        n = 0
        for w in self.walls:
            if READ.fullmatch(w['name']):
                q = w['points']
                for i, x, y, long in self.level(q):
                    j = (i + 1) % len(q)
                    before, after = q[i - 1], q[(j + 1) % len(q)]
                    k = j if after[1] < q[j][1] - 1 and before[1] >= q[i][1] - 1 else i
                    q[k] = [q[k][0], round(min(q[i][1], q[j][1]) - RISE * long, 1)]
                    n += 1
        return n

    # ---- mending a draft ----
    def way(self, a, b, limit):
        """The way from floor a to floor b (masks) with the least wall in it, clear of everything that isn't a read wall. (points, units of wall) or None."""
        da = distance(~a, int(limit + 2 * FITS) + 2)
        d = np.where(b, da, 1e9)
        k = np.unravel_index(np.argmin(d), d.shape)
        if d[k] > limit + 2 * FITS:
            return None
        clear = distance(np.pad(~self.hard, 1), 26)[1:-1, 1:-1] >= FITS
        y0, y1, x0, x1 = max(0, k[0] - 150), min(self.H, k[0] + 151), max(0, k[1] - 150), min(self.W, k[1] + 151)
        A, B, C, F = (z[y0:y1, x0:x1] for z in (a, b, clear, self.fits))
        cost, prev, heap = np.full(A.shape, 1e9), {}, []
        for s in zip(*np.nonzero(A)):
            cost[s] = 0
            heap.append((0.0, s))
        heapq.heapify(heap)
        while heap:
            c, s = heapq.heappop(heap)
            if c > cost[s]:
                continue
            if B[s]:
                p = [s]
                while p[-1] in prev:
                    p.append(prev[p[-1]])
                return [(int(q[1] + x0), int(q[0] + y0)) for q in p], float(c - 2 * FITS)
            for dy, dx, w in ((1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1), (1, 1, 1.42), (1, -1, 1.42), (-1, 1, 1.42), (-1, -1, 1.42)):
                n = (s[0] + dy, s[1] + dx)
                if 0 <= n[0] < A.shape[0] and 0 <= n[1] < A.shape[1] and C[n] and not (F[n] and not B[n]):
                    if c + w < cost[n]:
                        cost[n] = c + w
                        prev[n] = s
                        heapq.heappush(heap, (c + w, n))
        return None

    def between(self, a, b, limit, x, y):
        """The thin wall between two floors, up to 90 units from where they are joined: further on it can be a real rail."""
        near = [distance(~m, int(limit + FITS) + 10) - FITS for m in (a, b)]
        yy, xx = np.ogrid[:self.H, :self.W]
        return (near[0] > 0) & (near[1] > 0) & (near[0] + near[1] <= limit + 3) & ((xx - x) ** 2 + (yy - y) ** 2 <= 90 ** 2)

    def carve(self, way, why, more=None):
        """Takes a way as wide as a ball (and the mask `more`) out of the read walls."""
        hole = self.paint([('bar', p, p, BALL + 1.5) for p in way[::3] + way[-1:]])
        if more is not None:
            hole |= more
        beside = distance(~hole, 14) <= 14
        for r in self.read:
            if (r['m'] & hole).any():
                m = r['m'] & ~hole
                thick = distance(~(distance(m, 5) > 4), 6) <= 5            # slivers beside the hole go too: a ball lies on them
                r['m'] = m & (thick | ~beside)
                r['why'].append(why)
        self.update()

    def slope(self):
        """Every flat piece of a read wall that a ball can lie on gets a wedge with RISE, higher at the end it can't leave by. Returns how many."""
        n = 0
        for x, y, long, kind, way in self.rests():
            if kind != 'flat':
                continue
            under = [r for r in self.read if r['m'][min(self.H - 1, int(y + BALL + 1)), int(x)] or r['m'][min(self.H - 1, int(y + BALL)), int(x)]]
            if not under:
                continue                                     # it lies on something else than a read wall
            a, b, base = x - long / 2, x + long / 2, y + FITS + 0.5
            if way == 0:                                     # open to both sides: a low roof
                wedge = [(a, base), (b, base), (x, base - RISE * long / 2)]
            else:                                            # up to the wall it lies against, a ball's radius further
                low, high = (a, b + BALL + 2) if way < 0 else (b, a - BALL - 2)
                wedge = [(low, base), (high, base), (high, base - RISE * abs(high - low))]
            under[0]['m'] = under[0]['m'] | self.paint([('poly', wedge)]) & ~self.hard
            under[0]['why'].append('the level floor at %.0f, %.0f given a slope' % (x, y + BALL))
            n += 1
        if n:
            self.update()
        return n

    def fill(self, x, y, most):
        """A pocket filled up to the lip where a ball would leave it, with RISE away from that lip. Its depth, or None when it is deeper than most."""
        m, x, y = self.lab == self.main, int(x), int(y)
        heap, seen, lip = [(0, 0, y, x, x, y)], {(y, x)}, None
        basin = []
        while heap:
            up, n, cy, cx, lx, ly = heapq.heappop(heap)              # the way out that climbs least; lx, ly: its highest place
            if cy > y + 5:
                lip = lx, ly
                break
            if up > most:
                return None
            basin.append((cx, cy))
            for dy, dx in ((1, 0), (0, 1), (0, -1), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                q = cy + dy, cx + dx
                if q not in seen and 0 <= q[0] < self.H and 0 <= q[1] < self.W and m[q]:
                    seen.add(q)
                    h = max(up, y - q[0])
                    heapq.heappush(heap, (h, n + 1, *q, *((q[1], q[0]) if y - q[0] > up else (lx, ly))))
        if lip is None:
            return None
        (lx, ly), side = lip, 1 if x >= lip[0] else -1
        far = max((px - lx) * side for px, py in basin if py >= ly) + BALL + 2
        top = ly + FITS - 1                                          # a little over the lip: drawing it anew takes up to a unit off
        shape = [(lx, top), (lx + side * far, top - RISE * far), (lx + side * far, y + BALL + 4), (lx, y + BALL + 4)]
        near = [(int(r['m'][max(0, y - 40):y + 60, max(0, x - 60):x + 60].sum()), i) for i, r in enumerate(self.read)]
        if not near or not max(near)[0]:
            return None
        r, had = self.read[max(near)[1]], [p['name'] for p in self.no_way()]
        was = r['m']
        r['m'] = was | self.paint([('poly', shape)]) & ~self.hard
        self.update()
        if any(p['name'] not in had for p in self.no_way()):         # not over a pop or a target
            r['m'] = was
            self.update()
            return None
        r['why'].append('the pocket at %d, %d filled' % (x, y))
        return y - ly

    def finish(self):
        """The changed walls back into the spec, each drawn anew once; one that was cut in two becomes two."""
        for r in self.read:
            if not r['why']:
                continue
            w, i = r['wall'], self.spec['parts'].index(r['wall'])
            self.spec['parts'].pop(i)
            whole = np.zeros((self.H + 1, self.W + 1), bool)
            for q, x0, y0 in FS.without_holes(r['m']):
                whole[y0:y0 + q.shape[0], x0:x0 + q.shape[1]] |= q
            # corners at the middle of the edge pixels, the way paint() draws: nothing grows. A neck one pixel wide falls apart by that
            lab, ps = FS.pieces(whole[1:, 1:] & whole[:-1, 1:] & whole[1:, :-1] & whole[:-1, :-1], 30)
            for k, x0, y0, x1, y1, _ in ps:
                p = FS.simplify(smooth(FS.contour(lab[y0:y1, x0:x1] == k)) + [x0, y0], 0.8)
                v = dict(w, points=[[round(float(a), 1), round(float(b), 1)] for a, b in p], approx=True)
                v['src'] = '; '.join([w['src']] + list(dict.fromkeys(r['why'])))
                self.spec['parts'].insert(i, v)
                i += 1
        for n, w in enumerate([p for p in self.spec['parts'] if p['type'] == 'wall' and READ.fullmatch(p['name'])], 1):
            w['name'] = 'Solid_%02d' % n

def pockets(f, note):
    """A way down out of every pocket, if a lower floor is near. Returns how many floors got a slope after it."""
    tried = set()
    while True:
        at = [(x, y) for x, y, _, kind, _ in f.rests() if kind == 'pocket' and (round(x), y) not in tried]
        if not at:
            return f.slope()
        x, y = at[0]
        tried.add((round(x), y))
        deep = f.fill(x, y, SHALLOW)
        if deep is None:
            yy, xx = np.ogrid[:f.H, :f.W]
            here = (f.lab == f.main) & ((xx - x) ** 2 + (yy - y) ** 2 <= 100)
            got = f.way(here, f.fits & (yy > y + 12), PLATE)
            if got and got[1] <= PLATE:
                p, wall = got
                f.carve(p, 'opened at %d, %d' % (x, y))
                note('pocket', x, y, 'a ball lay here, %.0f units of wall above the next floor' % max(wall, 0))
                continue
            deep = f.fill(x, y, DEEP)
        if deep is not None:
            note('filled', x, y, 'a ball lay here, in a pocket %d deep' % deep)

def mend(f):
    did = []

    def note(kind, x, y, text):
        if kind in ('pocket', 'filled') and any(m['kind'] == kind and math.hypot(m['x'] - x, m['y'] - y) < 60 for m in did):
            return                       # the same corner, one step further down
        did.append({'kind': kind, 'x': round(x), 'y': round(y), 'what': text})
    # a pop's cap (twice the body's radius, as read_figures.py takes it) is above the ball
    for p in f.spec['parts']:
        if p['type'] == 'bumper':
            cap = f.paint([('bar', (p['x'], p['y']), (p['x'], p['y']), 2 * p['radius'] + 3)])
            n = int((cap & f.solid).sum())
            if n > 0.1 * cap.sum():
                f.carve([], 'the cap of %s taken out' % p['name'], cap)
                note('cap', p['x'], p['y'], '%s %s stood in a wall as wide as its cap' % (p['switch'], p.get('label', '')))
    # floors that nearly touch: again and again, the next one may hang on the one just joined
    again = True
    while again:
        again = False
        for n, x0, y0, x1, y1, a in f.parts:
            if n == f.main:
                continue
            other = f.lab == n
            sw = [p for p, r in f.switches() if f.near(other, p['x'], p['y'], r)]
            if not sw and a < 2000 or sw and all(p.get('role') == 'vuk' for p in sw):       # a hole alone: the thinnest wall beside it can be the shooter lane's
                continue
            got = f.way(f.lab == f.main, other, TOUCH)
            if got and got[1] <= TOUCH:
                p, wall = got
                x, y = p[len(p) // 2]
                f.carve(p, 'opened at %d, %d' % (x, y), f.between(f.lab == f.main, other, TOUCH, x, y))
                note('joined', x, y, 'way to %s, closed by %.0f units of wall' % (', '.join('%s (%s)' % (q['switch'], q.get('label', '')) for q in sw) or 'a floor', max(wall, 0)))
                again = True
                break
    # the lanes beside the flippers are open from above
    for _ in range(4):
        shut = f.closed()
        if not shut:
            break
        p, a, b = shut[0]
        yy, xx = np.ogrid[:f.H, :f.W]
        got = f.way(a, b & (yy < p['y'] - 40), LANE) if a.any() else None
        if not got:
            break
        q = got[0][len(got[0]) // 2]
        f.carve(got[0], 'opened over %s' % p['name'])
        note('lane', *q, '%s %s was closed from above by %.0f units of wall' % (p['switch'], p.get('label', ''), max(got[1], 0)))
    # a lane's closed end with a floor behind a narrow plate
    again = True
    while again:
        again = False
        for room, lanes in f.rooms():
            rest = f.fits & ~room
            yy, xx = np.ogrid[:f.H, :f.W]
            for p in lanes:                       # not back through the lane itself or beside it
                rest &= (xx - p['x']) ** 2 + (yy - p['y']) ** 2 > 110 ** 2
            got = f.way(room, rest, PLATE) if rest.any() else None
            if got and TOUCH < got[1] <= PLATE:
                p, wall = got
                x, y = p[len(p) // 2]
                f.carve(p, 'opened at %d, %d' % (x, y))
                names = ', '.join('%s (%s)' % (q['switch'], q.get('label', '')) for q in lanes)
                note('plate', x, y, 'closed end of %s: a plate %.0f wide with a floor behind it' % (names, wall))
                if any(q['type'] == 'gate' and math.hypot(q['x'] - x, q['y'] - y) < 70 for q in f.spec['parts']):
                    again = True
                    break
                f.spec.setdefault('unplaced', []).append({'what': 'a one-way gate? A plate is drawn across the way at the closed end of %s; the draft leaves it open both ways' % names,
                                                          'near': [x, y], 'milestone': 'M3'})
                again = True
                break
    n = f.slope()
    n += pockets(f, note)
    # a target behind a wall's edge: the wall before its line goes, a little wider than its face
    for p in [p for p in f.spec['parts'] if p['type'] in ('target', 'droptarget')]:
        d = f.before(p)
        if HITS - 1 < d <= BALL + FACE:
            a, w = math.radians(p.get('rot', 0)), max(BALL + 2, float(p.get('size_x', 32)) / 2 + 10)
            nx, ny = -math.sin(a), math.cos(a)
            slab = f.paint([('poly', [(p['x'] + u * nx + s * ny, p['y'] + u * ny - s * nx) for u, s in ((-2, -w), (-2, w), (FACE + 6, w), (FACE + 6, -w))])])
            f.carve([], 'cut back to the line of %s' % p['name'], slab)
            note('face', p['x'], p['y'], '%s %s stood %.0f units behind a wall' % (p['switch'], p.get('label', ''), d - BALL))
    n += pockets(f, note)
    for _ in range(3):                       # a cut can leave a level floor behind
        n += f.slope()
    if n:
        note('sloped', 0, 0, '%d level floors' % n)
    f.spec['mended'] = did
    f.finish()
    room = distance(np.pad(~(Floor(f.spec).solid | f.hard), 1), 30)[1:-1, 1:-1]
    for p in f.spec['parts']:                # a kicker needs a whole ball's room, or the build stops
        if p.get('role') in ('drain', 'vuk') and 'fit_ok' not in p and room[int(p['y']), int(p['x'])] < BALL + 1:
            yy, xx = np.nonzero(room[int(p['y']) - 30:int(p['y']) + 31, int(p['x']) - 15:int(p['x']) + 16] >= BALL + 1)
            if len(xx):
                k = int(np.argmin((xx - 15) ** 2 + (yy - 30) ** 2))
                note('drain', p['x'], p['y'], '%s moved by %d, %d, it stood in a wall' % (p['name'], xx[k] - 15, yy[k] - 30))
                p['x'], p['y'] = int(p['x']) + int(xx[k]) - 15, int(p['y']) + int(yy[k]) - 30
    for _ in range(6):                       # drawn anew, an edge can come out level: look at it as it was written
        f = Floor(f.spec)
        if not f.rests():
            break
        pockets(f, note)
        f.finish()
    for _ in range(4):                       # and steps too small for pixels
        if not Floor(f.spec).tilt():
            break
    return did


def picture(f, fig, out):
    im = Image.open(fig).convert('RGB').resize((f.W, f.H)) if fig else Image.new('RGB', (f.W, f.H), 'white')
    a = np.array(im, float)
    main = distance(~(f.lab == f.main), 26) <= FITS
    other = (distance(~(f.fits & (f.lab != f.main)), 26) <= FITS) & ~main
    solid = f.solid | f.hard
    for m, c, s in ((main, (90, 200, 120), .35), (other, (240, 150, 40), .5), (solid, (60, 90, 200), .3)):
        a[m] = a[m] * (1 - s) + np.array(c) * s
    im = Image.fromarray(a.astype(np.uint8))
    d = ImageDraw.Draw(im)
    for p in f.no_way():
        d.ellipse((p['x'] - 22, p['y'] - 22, p['x'] + 22, p['y'] + 22), outline=(220, 0, 0), width=5)
    for x, y, n, kind, _ in f.rests():
        d.ellipse((x - 25, y - 25, x + 25, y + 25), outline=(200, 0, 200), width=4)
    for m in f.spec.get('opened', []) + f.spec.get('mended', []):         # opened: what read_figures.py and draft_spec.py did
        if m['kind'] != 'sloped':
            d.rectangle((m['x'] - 32, m['y'] - 32, m['x'] + 32, m['y'] + 32), outline=(0, 60, 255), width=4)
    im.save(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('spec')
    ap.add_argument('--mend', metavar='OUT', help='open and slope the read walls of a draft, write the result here')
    ap.add_argument('--picture', help='the switch figure at 1 px per unit (manual/pf_switches.png)')
    ap.add_argument('--out', help='where the picture goes')
    a = ap.parse_args()
    with open(a.spec, encoding='utf-8') as h:
        spec = json.load(h)
    f = Floor(spec)
    if a.mend:
        if not any(READ.fullmatch(w['name']) for w in f.walls):
            raise SystemExit('no walls named Solid_NN: --mend is only for a draft of draft_spec.py')
        before = len(f.no_way()), len(f.rests())
        for m in mend(f):
            print('mended  %-7s %s%s' % (m['kind'], '' if m['kind'] == 'sloped' else 'at %d, %d: ' % (m['x'], m['y']), m['what']))
        dump_spec(spec, a.mend)
        f = Floor(spec)                       # looked at again as it was written
        print('written %s: parts without a way %d, before %d; places where a ball rests %d, before %d' % (a.mend, len(f.no_way()), before[0], len(f.rests()), before[1]))
    bad = 0
    for p in f.no_way():
        m1 = p.get('milestone', 'M1') == 'M1'
        bad += m1
        print('no way  %s %s %s at %.0f, %.0f%s' % (p['type'], p['switch'], p.get('label', p['name']), p['x'], p['y'], '' if m1 else ' (%s)' % p['milestone']))
    for p, _, _ in f.closed():
        bad += 1
        print('closed  %s %s at %.0f, %.0f: no ball comes into it from above' % (p['switch'], p.get('label', ''), p['x'], p['y']))
    for q, lanes in f.rooms():
        yy, xx = np.nonzero(q)
        print('one way %s: the lane ends at %.0f, %.0f, a ball comes back out' % (', '.join('%s %s' % (p['switch'], p.get('label', '')) for p in lanes), xx.mean(), yy.mean()))
    for x, y, n, kind, _ in f.rests():
        bad += 1
        print('rests   at %.0f, %.0f: %s' % (x, y, 'a pocket' if kind == 'pocket' else 'no slope over %d units' % n))
    for w in f.walls:
        for i, x, y, long in f.level([list(q) for q in outline(w)]):
            bad += 1
            print('rests   at %.0f, %.0f: %s is level there for %.0f units' % (x, y, w['name'], long))
    if a.out:
        picture(f, a.picture, a.out)
        print('picture', a.out)
    print('floor: %s' % ('every milestone 1 part has a way, nowhere a ball rests' if not bad else '%d to look at' % bad))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
