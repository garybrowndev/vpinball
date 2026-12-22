"""Where can a ball go on this spec? Offline, before the first build: about 30 s instead of a test run.

    python -I -X utf8 check_floor.py <spec.json> [--picture <figure.png> --out <floor.png>]
    python -I -X utf8 check_floor.py <draft.json> --mend <better draft.json> [--picture ... --out ...]

It lays a ball (50 across) on every place of the playfield, between the spec's walls, posts, bands, pops, slings and targets, and says:
  no way     parts with a switch that no ball gets to from the flippers
  one way    a lane whose far end is closed: a ball that goes in comes back out the same way
  rests      places where a ball lies still: a pocket, or a floor with no slope (under about 2 degrees)
Exit 1 when a milestone 1 part has no way, or a ball rests somewhere. A lane with one end is only told: on a flat table many end at a toy.

--mend is for a draft whose walls were read off a figure (draft_spec.py: walls named Solid_NN), never for a finished spec. It changes only
those walls, and writes what it did into their "src" and into the spec's "mended" list:
  cap        a wall where a pop's cap is drawn: a ball rolls under the cap, up to the body
  joined     two floors that nearly touch (TOUCH units of wall between them or less): only a line of the drawing keeps the ball out
  plate      the closed end of a rollover lane with another floor behind a narrow plate (PLATE units or less): usually a one-way gate drawn from
             above. It is opened both ways, and "unplaced" gets the gate to look at: which way it lets a ball through is on the assembly page
  face       a target's face with FACE units of wall or less before it: the face is read off a line, the wall off a rougher picture
  pocket     a pocket with a floor below it behind PLATE units of wall or less: opened, often a number box hides the way there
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
FACE = 20                          # wall before a target's face that is only the rougher picture
PLATE = 48                         # wall between a lane's closed end and the next floor that can be a gate's plate
FLAT = 0.04                        # slope below which a ball may stay: 2.3 degrees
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
        self.pops = [(p['x'], p['y'], float(p.get('radius', 45)) + BALL + 2) for p in spec['parts'] if p['type'] == 'bumper']      # nothing rests on a pop
        self.exits = [(p['x'], p['y']) for p in spec['parts'] if p['type'] == 'kicker' or p.get('role') == 'impulse_plunger']
        self.hard = self.paint(self.things())            # what --mend never touches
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
        self.solid = self.paint([('poly', outline(p)) for p in self.walls if READ.fullmatch(p['name'])])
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
                yield p, {'trigger': 18, 'spinner': 30, 'kicker': 30, 'bumper': BALL + float(p.get('radius', 45)) + 8}.get(p['type'], BALL + 14)

    def near(self, mask, x, y, r):
        x0, y0 = max(0, int(x - r)), max(0, int(y - r))
        m = mask[y0:int(y + r) + 1, x0:int(x + r) + 1]
        yy, xx = np.nonzero(m)
        return bool(((xx + x0 - x) ** 2 + (yy + y0 - y) ** 2 <= r * r).any())

    def no_way(self):
        return [p for p, r in self.switches() if not self.near(self.lab == self.main, p['x'], p['y'], r)]

    def lanes(self):
        """Rollovers a ball rolls over and past; not the one under the resting ball."""
        pl = places.plunger(self.spec)
        return [p for p in self.spec['parts'] if p['type'] == 'trigger' and 'switch' in p and math.hypot(p['x'] - pl['x'], p['y'] - pl['y']) > 60]

    def rooms(self):
        """Parts of the main floor a ball gets to only over rollovers: [(mask, [those rollovers])]. One with a drain, a hole or the plunger in it is a
        way out and not listed."""
        m = self.lab == self.main
        yy, xx = np.ogrid[:self.H, :self.W]
        lanes = [p for p in self.lanes() if self.near(m, p['x'], p['y'], 18)]
        cut = m.copy()
        for p in lanes:
            cut[(xx - p['x']) ** 2 + (yy - p['y']) ** 2 <= 30 ** 2] = False
        lab, ps = FS.pieces(cut, 150)
        x, y = self.start
        home = lab[y - 20:y + 21, x - 20:x + 21].max()
        out = []
        for n, *_ in ps:
            q = lab == n
            if n == home or any(self.near(q, *e, 45) for e in self.exits):
                continue
            out.append((q, [p for p in lanes if self.near(q, p['x'], p['y'], 34)]))
        return out

    def rests(self):
        """[(x, y, how long the flat piece is, pocket or flat)] where a ball on the main floor has no way down."""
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
                if any(math.hypot(x - q[0], y - q[1]) < q[2] for q in self.pops) or any(math.hypot(x - ex, y - ey) < 60 for ex, ey in self.exits) or any(math.hypot(x - bx, y - by) < 130 for bx, by in self.bats):
                    continue
                if y >= self.H - BALL - 3:
                    continue
                out.append((float(x), int(y), int(b - a), 'pocket' if pocket else 'flat'))
        return out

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

    def between(self, a, b, limit):
        """The thin wall between two floors, along its whole length."""
        near = [distance(~m, int(limit + FITS) + 2) - FITS for m in (a, b)]
        return (near[0] > 0) & (near[1] > 0) & (near[0] + near[1] <= limit + 3)

    def carve(self, way, why, more=None):
        """Takes a way as wide as a ball (and the mask `more`) out of the read walls; a wall it cuts in two becomes two."""
        hole = self.paint([('bar', p, p, BALL + 1.5) for p in way[::3] + way[-1:]])
        if more is not None:
            hole |= more
        beside = distance(~hole, 14) <= 14
        for w in [w for w in self.walls if READ.fullmatch(w['name'])]:
            m = self.paint([('poly', outline(w))])
            if not (m & hole).any():
                continue
            m &= ~hole
            thick = distance(~(distance(m, 5) > 4), 6) <= 5            # slivers beside the hole go too: a ball lies on them
            new = [FS.simplify(FS.contour(q) + [x0, y0], 1.2) for q, x0, y0 in FS.without_holes(m & (thick | ~beside)) if q.sum() > 40]
            i = self.spec['parts'].index(w)
            self.spec['parts'].pop(i)
            self.walls.remove(w)
            for q in new:
                v = dict(w, points=[[round(float(a), 1), round(float(b), 1)] for a, b in q], approx=True)
                v['src'] = w['src'] + '; ' + why
                self.spec['parts'].insert(i, v)
                self.walls.append(v)
                i += 1
        for n, w in enumerate([p for p in self.spec['parts'] if p['type'] == 'wall' and READ.fullmatch(p['name'])], 1):
            w['name'] = 'Solid_%02d' % n
        self.update()

    def slope(self):
        """Every flat piece of a read wall that a ball can lie on gets RISE, higher at the end it can't leave by. Returns how many."""
        n = 0
        at = [(x, y) for x, y, _, kind in self.rests() if kind == 'flat']
        for w in self.walls:
            if not READ.fullmatch(w['name']):
                continue
            q = w['points']
            for i in range(len(q)):
                j = (i + 1) % len(q)
                (ax, ay), (bx, by) = q[i], q[j]
                if abs(bx - ax) < 8 or abs(by - ay) > FLAT * abs(bx - ax):
                    continue
                if not any(min(ax, bx) - 25 < x < max(ax, bx) + 25 and abs(y + BALL - (ay + by) / 2) < 5 for x, y in at):
                    continue
                before, after = q[i - 1], q[(j + 1) % len(q)]
                falls = [before[1] > ay + 1, after[1] > by + 1]       # on which side does the edge go down?
                if falls[0] == falls[1]:
                    continue                                          # a pocket (or a hump): not for a rule
                k, up = (j, by) if falls[0] else (i, ay)
                q[k] = [q[k][0], round(min(up, (by if k == i else ay)) - RISE * abs(bx - ax), 1)]
                w['src'] += '; %.0f, %.0f raised, the floor there had no slope' % (q[k][0], up)
                n += 1
        if n:
            self.update()
        return n


def pockets(f, note):
    """A way down out of every pocket, if a lower floor is near. Returns how many floors got a slope after it."""
    tried = set()
    while True:
        at = [(x, y) for x, y, _, kind in f.rests() if kind == 'pocket' and (round(x), y) not in tried]
        if not at:
            return f.slope()
        x, y = at[0]
        tried.add((round(x), y))
        yy, xx = np.ogrid[:f.H, :f.W]
        here = (f.lab == f.main) & ((xx - x) ** 2 + (yy - y) ** 2 <= 100)
        got = f.way(here, f.fits & (yy > y + 12), PLATE)
        if got and got[1] <= PLATE:
            p, wall = got
            f.carve(p, 'opened at %d, %d' % (x, y))
            note('pocket', x, y, 'a ball lay here, %.0f units of wall above the next floor' % max(wall, 0))


def mend(f):
    did = []

    def note(kind, x, y, text):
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
            if not sw and a < 2000:
                continue
            got = f.way(f.lab == f.main, other, TOUCH)
            if got and got[1] <= TOUCH:
                p, wall = got
                x, y = p[len(p) // 2]
                f.carve(p, 'opened at %d, %d' % (x, y), f.between(f.lab == f.main, other, TOUCH))
                note('joined', x, y, 'way to %s, closed by %.0f units of wall' % (', '.join('%s (%s)' % (q['switch'], q.get('label', '')) for q in sw) or 'a floor', max(wall, 0)))
                again = True
                break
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
                f.spec.setdefault('unplaced', []).append({'what': 'a one-way gate? A plate is drawn across the way at the closed end of %s; the draft leaves it open both ways' % names,
                                                          'near': [x, y], 'milestone': 'M3'})
                again = True
                break
    n = f.slope()
    n += pockets(f, note)
    # a standup's face just behind a wall's edge
    yy, xx = np.ogrid[:f.H, :f.W]
    for p in [p for p in f.no_way() if p['type'] in ('target', 'droptarget')]:
        a = math.radians(p.get('rot', 0))
        for s in (1, -1):
            x, y = p['x'] - s * math.sin(a) * (BALL + 4), p['y'] + s * math.cos(a) * (BALL + 4)
            m = f.lab == f.main
            if f.near(m, x, y, FACE):
                got = f.way(m, (xx - x) ** 2 + (yy - y) ** 2 <= 5, FACE)
                if got:
                    f.carve(got[0], 'opened before %s' % p['name'])
                    note('face', p['x'], p['y'], '%s %s lay just behind a wall' % (p['switch'], p.get('label', '')))
                    break
    n += pockets(f, note)
    if n:
        note('sloped', 0, 0, '%d floors without slope' % n)
    f.spec['mended'] = did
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
    for x, y, n, kind in f.rests():
        d.ellipse((x - 25, y - 25, x + 25, y + 25), outline=(200, 0, 200), width=4)
    for m in f.spec.get('mended', []):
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
        print('written %s: parts without a way %d, before %d; places where a ball rests %d, before %d' % (a.mend, len(f.no_way()), before[0], len(f.rests()), before[1]))
    bad = 0
    for p in f.no_way():
        m1 = p.get('milestone', 'M1') == 'M1'
        bad += m1
        print('no way  %s %s %s at %.0f, %.0f%s' % (p['type'], p['switch'], p.get('label', p['name']), p['x'], p['y'], '' if m1 else ' (%s)' % p['milestone']))
    for q, lanes in f.rooms():
        yy, xx = np.nonzero(q)
        print('one way %s: the lane ends at %.0f, %.0f, a ball comes back out' % (', '.join('%s %s' % (p['switch'], p.get('label', '')) for p in lanes), xx.mean(), yy.mean()))
    for x, y, n, kind in f.rests():
        bad += 1
        print('rests   at %.0f, %.0f: %s' % (x, y, 'a pocket' if kind == 'pocket' else 'no slope over %d units' % n))
    if a.out:
        picture(f, a.picture, a.out)
        print('picture', a.out)
    print('floor: %s' % ('every milestone 1 part has a way, nowhere a ball rests' if not bad else '%d to look at' % bad))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
