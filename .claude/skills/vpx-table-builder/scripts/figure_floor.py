"""The floor between the walls that were read off a figure: where a ball gets to from the flippers, and which walls are only a drawn line.

figure_solid.py takes every line it sees for a wall. This lays a ball on the finished outlines together with the read posts, bands, slings,
targets and pops, and opens what can't be meant:
  joined     two floors with TOUCH units of wall between them or less, when a switch or a large floor lies behind: only a line of the
             drawing keeps the ball out. The line goes along its whole length
  plate      the closed end of a rollover lane with another floor behind PLATE units or less: usually a one-way gate drawn from above. It is
             opened both ways and listed in "gates": which way it lets a ball through is on the assembly page
  face       a target whose face lies FACE units or less behind a wall's edge: the face is read off a line, the wall off a rougher picture
  pocket     a pocket with a lower floor behind PLATE units or less, often hidden by a number box
  sloped     a floor without slope: a ball would lie there for ever. Its far end goes 4 degrees up
Every opened wall says so in its "how". Heights are unknown here: a way under a toy or up a ramp stays a closed wall.
The rules and limits are check_floor.py's, which looks at a finished spec the same way. Used by read_figures.py.
"""
import heapq
import math
import re

import numpy as np
from PIL import Image, ImageDraw

import figure_solid as FS
from figure_lines import resample

BALL = 25.0
FITS = BALL - 1.5       # room round a ball's middle that counts as enough: outlines are good to 1 or 2 units
TOUCH, FACE, PLATE = 13, 20, 48
FLAT, RISE = 0.04, 0.07        # a slope below 2.3 degrees holds a ball; it gets 4


class Floor:
    """walls: read outlines ({'pts', 'how', ...}); hard: what is never cut, [('poly', points) or ('bar', a, b, radius)]; marks: switches a ball has
    to reach, [(x, y, how near, 'number name')]; lanes: rollovers among them, [(x, y, 'number name')]; faces: [(x, y, rot, 'number name')];
    pops: [(x, y, body radius)]; exits: where a ball leaves, [(x, y)]; bats: the lower flippers' pivots; start: a place above them."""
    def __init__(self, width, height, walls, hard, marks, lanes, faces, pops, exits, bats, start):
        self.W, self.H, self.start, self.bats, self.exits = width, height, start, bats, exits
        self.marks, self.lanes, self.faces = marks, lanes, faces
        self.pops = [(x, y, r + BALL + 8) for x, y, r in pops]          # nothing rests on a pop
        self.walls = [dict(w, pts=self.tidy(w['pts'])) for w in walls]
        self.hard = self.paint(hard + [('bar', (x, y), (x, y), r) for x, y, r in pops])
        self.notes, self.gates = [], []
        self.update()

    @staticmethod
    def tidy(pts):
        return [(round(float(x), 1), round(float(y), 1)) for x, y in pts]       # as they are written, so that the next tool sees the same floor

    def paint(self, shapes):
        im = Image.new('1', (self.W, self.H))
        d = ImageDraw.Draw(im)
        for kind, *a in shapes:
            if kind == 'poly':
                d.polygon([tuple(q) for q in a[0]], fill=1, outline=1)
                continue
            (x0, y0), (x1, y1), r = a
            for x, y in ((x0, y0), (x1, y1)):
                d.ellipse((x - r, y - r, x + r, y + r), fill=1)
            n = math.hypot(x1 - x0, y1 - y0)
            if n > 1:
                u, v = -(y1 - y0) / n * r, (x1 - x0) / n * r
                d.polygon([(x0 + u, y0 + v), (x1 + u, y1 + v), (x1 - u, y1 - v), (x0 - u, y0 - v)], fill=1)
        return np.array(im, bool)

    def update(self):
        """Where a ball's middle can be, and which of those places hang together. main: the floor above the flippers."""
        self.solid = self.paint([('poly', w['pts']) for w in self.walls])
        self.fits = FS.distance(np.pad(~(self.solid | self.hard), 1), 26)[1:-1, 1:-1] >= FITS
        self.lab, self.parts = FS.pieces(self.fits, 60)
        x, y = (int(v) for v in self.start)
        near = self.lab[max(0, y - 20):y + 21, max(0, x - 20):x + 21]
        self.main = int(np.bincount(near[near > 0]).argmax()) if near.any() else 0

    def near(self, mask, x, y, r):
        x0, y0 = max(0, int(x - r)), max(0, int(y - r))
        yy, xx = np.nonzero(mask[y0:int(y + r) + 1, x0:int(x + r) + 1])
        return bool(((xx + x0 - x) ** 2 + (yy + y0 - y) ** 2 <= r * r).any())

    def note(self, kind, x, y, what):
        self.notes.append({'kind': kind, 'x': round(float(x)), 'y': round(float(y)), 'what': what})

    # ---- ways ----
    def way(self, a, b, limit):
        """From floor a to floor b (masks), through the least wall and clear of everything that is not a read wall: (points, units of wall) or None."""
        d = np.where(b, FS.distance(~a, int(limit + 2 * FITS) + 2), 1e9)
        k = np.unravel_index(np.argmin(d), d.shape)
        if d[k] > limit + 2 * FITS:
            return None
        clear = FS.distance(np.pad(~self.hard, 1), 26)[1:-1, 1:-1] >= FITS
        y0, y1, x0, x1 = max(0, k[0] - 150), min(self.H, k[0] + 151), max(0, k[1] - 150), min(self.W, k[1] + 151)
        A, B, C, F = (z[y0:y1, x0:x1] for z in (a, b, clear, self.fits))
        cost, prev, heap = np.full(A.shape, 1e9), {}, [(0.0, s) for s in zip(*np.nonzero(A))]
        cost[A] = 0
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
                if 0 <= n[0] < A.shape[0] and 0 <= n[1] < A.shape[1] and C[n] and not (F[n] and not B[n]) and c + w < cost[n]:
                    cost[n] = c + w
                    prev[n] = s
                    heapq.heappush(heap, (c + w, n))
        return None

    def carve(self, way, why, more=None):
        """Takes a way as wide as a ball (and the mask more) out of the read walls. A wall cut in two becomes two."""
        hole = self.paint([('bar', p, p, BALL + 1.5) for p in way[::3] + way[-1:]])
        if more is not None:
            hole |= more
        for w in list(self.walls):
            m = self.paint([('poly', w['pts'])])
            if not (m & hole).any():
                continue
            i = self.walls.index(w)
            self.walls[i:i + 1] = [dict(w, pts=self.tidy(self.back(FS.contour(q) + [x0, y0], w['pts'])), area=int(q.sum()), how=w['how'] + '; ' + why)
                                   for q, x0, y0 in FS.without_holes(m & ~hole) if q.sum() > 150]       # less is a splinter
        self.update()

    @staticmethod
    def back(new, old):
        """An outline cut out of pixels, with its uncut stretches back on the old outline: that one lies on the drawing's lines."""
        p = np.asarray(old, float)
        a, d = p, np.roll(p, -1, 0) - p
        q = resample(np.vstack([new, new[:1]]), 1.0)[:-1]
        out = q.copy()
        for k in range(0, len(q), 400):
            v = q[k:k + 400, None] - a[None]
            t = np.clip((v * d[None]).sum(2) / np.maximum((d * d).sum(1), 1e-9)[None], 0, 1)
            e = v - t[..., None] * d[None]
            i = np.argmin((e * e).sum(2), 1)
            r = np.arange(len(i))
            near = np.hypot(*e[r, i].T) < 2.6                          # the pixels lie up to two units outside it
            out[k:k + 400][near] = (a[i] + t[r, i][:, None] * d[i])[near]
        return FS.simplify(out, 0.7)

    def join(self):
        """Floors that nearly touch, again and again: the next one may hang on the one just joined."""
        again = True
        while again:
            again = False
            for n, x0, y0, x1, y1, a in self.parts:
                if n == self.main:
                    continue
                other, main = self.lab == n, self.lab == self.main
                names = [m[3] for m in self.marks if self.near(other, *m[:3])]
                if not names and a < 2000:
                    continue
                got = self.way(main, other, TOUCH)
                if got and got[1] <= TOUCH:
                    p, wall = got
                    x, y = p[len(p) // 2]
                    e = [FS.distance(~m, int(TOUCH + FITS) + 2) - FITS for m in (main, other)]
                    # the line across the way, but not round the corner: a lane guide that starts there is as thin
                    dx, dy = np.subtract(p[-1], p[0]) / max(1.0, math.hypot(*np.subtract(p[-1], p[0])))
                    yy, xx = np.ogrid[:self.H, :self.W]
                    across = np.abs((xx - x) * dx + (yy - y) * dy) <= 14
                    self.carve(p, 'a line closed the floor at %d, %d: opened' % (x, y), across & (e[0] > 0) & (e[1] > 0) & (e[0] + e[1] <= TOUCH + 3))
                    self.note('joined', x, y, 'way to %s, closed by %.0f units of wall' % (', '.join(names) or 'a floor', max(wall, 0)))
                    again = True
                    break

    def alone(self):
        """A pop or a rollover with no floor of its own that a ball stops just short of: a splinter of a line lies before it."""
        yy, xx = np.ogrid[:self.H, :self.W]
        for x, y, r, name in self.marks:
            main = self.lab == self.main
            if any(abs(x - f[0]) + abs(y - f[1]) < 1 for f in self.faces) or self.near(main, x, y, r):
                continue
            got = self.way(main, (xx - x) ** 2 + (yy - y) ** 2 <= r * r, TOUCH)
            if got and got[1] <= TOUCH:
                self.carve(got[0], 'a line closed the way to %s: opened' % name)
                self.note('joined', *got[0][len(got[0]) // 2], 'way to %s, closed by %.0f units of wall' % (name, max(got[1], 0)))

    def ends(self):
        """Parts of the main floor a ball gets to only over rollovers, and those rollovers. One with a way out of its own (a drain, a hole) doesn't count."""
        m = self.lab == self.main
        yy, xx = np.ogrid[:self.H, :self.W]
        lanes = [q for q in self.lanes if self.near(m, q[0], q[1], 18)]
        cut = m.copy()
        for x, y, _ in lanes:
            cut[(xx - x) ** 2 + (yy - y) ** 2 <= 30 ** 2] = False
        lab, ps = FS.pieces(cut, 150)
        x, y = (int(v) for v in self.start)
        home = lab[y - 20:y + 21, x - 20:x + 21].max()
        for n, *_ in ps:
            q = lab == n
            if n != home and not any(self.near(q, *e, 45) for e in self.exits):
                yield q, [p for p in lanes if self.near(q, p[0], p[1], 34)]

    def plates(self):
        again = True
        while again:
            again = False
            for room, lanes in self.ends():
                rest = self.fits & ~room
                yy, xx = np.ogrid[:self.H, :self.W]
                if any(re.search(r'outlane|inlane|\breturn\b', q[2], re.I) for q in lanes):
                    continue                            # the lanes by the flippers are open above: the thinnest wall there is their own guide
                for x, y, _ in lanes:                   # not back through the lane itself or beside it
                    rest &= (xx - x) ** 2 + (yy - y) ** 2 > 110 ** 2
                got = self.way(room, rest, PLATE) if lanes and rest.any() else None
                if got and TOUCH < got[1] <= PLATE:
                    p, wall = got
                    x, y = p[len(p) // 2]
                    names = ', '.join(q[2] for q in lanes)
                    self.carve(p, 'a plate, a gate?, closed the lane at %d, %d: opened' % (x, y))
                    self.note('plate', x, y, 'closed end of %s: a plate %.0f wide with a floor behind it' % (names, wall))
                    self.gates.append({'what': 'a gate? A plate is drawn across the way at the closed end of %s; the draft leaves it open both ways' % names, 'near': [x, y]})
                    again = True
                    break

    def fronts(self):
        """A target's face just behind a wall's edge: the face wins."""
        yy, xx = np.ogrid[:self.H, :self.W]
        for x, y, rot, name in self.faces:
            m = self.lab == self.main
            if self.near(m, x, y, BALL + 14):
                continue
            a = math.radians(rot)
            for s in (1, -1):
                u, v = x - s * math.sin(a) * (BALL + 4), y + s * math.cos(a) * (BALL + 4)
                got = self.way(m, (xx - u) ** 2 + (yy - v) ** 2 <= 5, FACE) if self.near(m, u, v, FACE) else None
                if got:
                    self.carve(got[0], 'taken away before the target at %.0f, %.0f' % (x, y))
                    self.note('face', x, y, '%s lay just behind a wall' % name)
                    break

    # ---- where a ball would lie ----
    def rests(self):
        """[(x, y, pocket or flat)]: places on the main floor without a way down."""
        m = np.pad(self.lab == self.main, 1)
        low = m[1:-1, 1:-1] & ~m[2:, 1:-1]
        out = []
        for y in np.flatnonzero(low.any(1)):
            if y >= self.H - BALL - 3:
                break
            d = np.diff(np.concatenate([[0], low[y].astype(np.int8), [0]]))
            for a, b in zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)):
                pocket = not (m[y + 2, a] and m[y + 1, a] or m[y + 2, b + 1] and m[y + 1, b + 1])       # the cell beside each end, one lower
                x = (a + b - 1) / 2
                if not pocket and b - a < 1 / FLAT:
                    continue
                if any(math.hypot(x - q[0], y - q[1]) < q[2] for q in self.pops) or any(math.hypot(x - q[0], y - q[1]) < 60 for q in self.exits) or any(math.hypot(x - q[0], y - q[1]) < 130 for q in self.bats):
                    continue
                out.append((float(x), int(y), 'pocket' if pocket else 'flat'))
        return out

    def slope(self):
        """Every level piece a ball can lie on goes up at the end it can't leave by."""
        at, n = [q for q in self.rests() if q[2] == 'flat'], 0
        for w in self.walls if at else ():
            q = [list(p) for p in w['pts']]
            for i in range(len(q)):
                j = (i + 1) % len(q)
                (ax, ay), (bx, by) = q[i], q[j]
                if abs(bx - ax) < 8 or abs(by - ay) > FLAT * abs(bx - ax) or not any(min(ax, bx) - 25 < x < max(ax, bx) + 25 and abs(y + BALL - (ay + by) / 2) < 5 for x, y, _ in at):
                    continue
                falls = [q[i - 1][1] > ay + 1, q[(j + 1) % len(q)][1] > by + 1]
                if falls[0] == falls[1]:
                    continue                                          # a pocket, or a hump: not for this rule
                k = j if falls[0] else i
                q[k][1] = round(min(ay, by) - RISE * abs(bx - ax), 1)
                w['how'] += '; raised at %.0f, %.0f, the floor there had no slope' % tuple(q[k])
                n += 1
            w['pts'] = [tuple(p) for p in q]
        if n:
            self.note('sloped', 0, 0, '%d floors without slope' % n)
            self.update()

    def pockets(self):
        """A way down out of every pocket, if a lower floor is near."""
        tried = set()
        while True:
            at = [(x, y) for x, y, kind in self.rests() if kind == 'pocket' and (round(x), y) not in tried]
            if not at:
                return self.slope()
            x, y = at[0]
            tried.add((round(x), y))
            yy, xx = np.ogrid[:self.H, :self.W]
            got = self.way((self.lab == self.main) & ((xx - x) ** 2 + (yy - y) ** 2 <= 100), self.fits & (yy > y + 12), PLATE)
            if got and got[1] <= PLATE:
                self.carve(got[0], 'a pocket at %d, %d: opened' % (x, y))
                self.note('pocket', x, y, 'a ball lay here, %.0f units of wall above the next floor' % max(got[1], 0))

    def mend(self):
        if self.main:
            self.join()
            self.alone()
            self.plates()
            self.slope()
            self.pockets()
            self.fronts()
            self.pockets()

    def reach(self):
        """What a ball on the main floor covers."""
        return FS.distance(~(self.lab == self.main), 26) <= FITS

    def closed(self, least=250):
        """[(x, y, pixels)]: room for a ball that no ball gets to."""
        out = []
        for n, x0, y0, x1, y1, a in self.parts:
            if n != self.main and a > least:
                ys, xs = np.nonzero(self.lab[y0:y1, x0:x1] == n)
                out.append((float(xs.mean() + x0), float(ys.mean() + y0), a))
        return out
