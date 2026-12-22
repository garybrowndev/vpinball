"""The floor between the walls that were read off a figure: where a ball gets to from the flippers, and which walls are only a drawn line.

figure_solid.py takes every line it sees for a wall. This lays a ball on the finished outlines together with the read posts, bands, slings,
targets and pops, and opens what can't be meant:
  joined     two floors with TOUCH units of wall between them or less, when a switch or a large floor lies behind: only a line of the
             drawing keeps the ball out. It goes straight across the ball's way, 14 units to each side
  plate      the closed end of a rollover lane with another floor behind PLATE units or less: usually a one-way gate drawn from above. It is
             opened both ways and listed in "gates": which way it lets a ball through is on the assembly page
  mouth      an outlane or a return lane closed at its upper end by MOUTH units or less: the lower end of a wire ramp is often drawn just
             there, or a leader line runs across
  hole       a hole with an eject coil that is drawn closed all round: opened where the wall is thinnest, PLATE units or less
Every opened wall says so in its "how". Heights are unknown here: a way under a toy or up a ramp stays a closed wall.
Only the ways are opened here. Pockets, level floors and walls just before a target are check_floor.py's: draft_spec.py has it mend the
whole draft, so that there is one set of rules for where a ball lies still. Used by read_figures.py.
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
TOUCH, PLATE, MOUTH = 13, 48, 90        # 90: the ring at a wire ramp's lower end is 75 across, and a line on each side of it
LANES = re.compile(r'outlane|inlane|\breturn\b', re.I)


class Floor:
    """walls: read outlines ({'pts', 'how', ...}); hard: what is never cut, [('poly', points) or ('bar', a, b, radius)]; marks: switches a ball has
    to reach, [(x, y, how near, 'number name')]; lanes: rollovers among them, [(x, y, 'number name')]; faces: targets among them, [(x, y)];
    pops: [(x, y, body radius)]; exits: where a ball leaves, [(x, y)]; start: a place above the lower flippers."""
    def __init__(self, width, height, walls, hard, marks, lanes, faces, pops, exits, start, holes=(), lane=None):
        self.W, self.H, self.start, self.exits = width, height, start, exits
        self.marks, self.lanes, self.faces, self.holes = marks, lanes, faces, holes
        self.lane = lane                          # the shooter lane's left side: a hole never opens into that lane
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
                if not names and a < 2000 or names and set(names) <= {h[2] for h in self.holes}:
                    continue                                    # a hole alone: pits() finds its open side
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
            if any(abs(x - f[0]) + abs(y - f[1]) < 1 for f in self.faces) or any(name == h[2] for h in self.holes) or self.near(main, x, y, r):
                continue
            got = self.way(main, (xx - x) ** 2 + (yy - y) ** 2 <= r * r, TOUCH)
            if got and got[1] <= TOUCH:
                self.carve(got[0], 'a line closed the way to %s: opened' % name)
                self.note('joined', *got[0][len(got[0]) // 2], 'way to %s, closed by %.0f units of wall' % (name, max(got[1], 0)))

    def pits(self):
        """A hole that kicks the ball out has an open side: the thinnest wall round it, up to PLATE. Its hood or the scoop's rim is drawn all round."""
        yy, xx = np.ogrid[:self.H, :self.W]
        for x, y, name in self.holes:
            main = self.lab == self.main
            if self.near(main, x, y, 20):
                continue
            if self.lane and x < self.lane:
                main &= xx < self.lane
            got = self.way(main, (xx - x) ** 2 + (yy - y) ** 2 <= 9, PLATE)
            if got and got[1] <= PLATE:
                self.carve(got[0], 'the open side of the hole %s: a guess, the thinnest wall round it' % name)
                self.note('hole', *got[0][len(got[0]) // 2], 'way to %s, closed by %.0f units of wall' % (name, max(got[1], 0)))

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

    def mouths(self):
        """An outlane or a return lane is open above: that is how a ball gets into it."""
        yy, xx = np.ogrid[:self.H, :self.W]
        out = lambda q: bool(re.search('outlane', q[2], re.I))
        lanes = sorted((q for q in self.lanes if LANES.search(q[2])), key=out)           # an outlane's mouth lies beside it, a return lane's right above it
        for x, y, name in lanes:
            if self.start[1] > y + 40:
                continue
            lab, _ = FS.pieces(self.fits & (yy < y + 45), 60)
            at = lambda u, v, r: int(np.bincount(lab[max(0, int(v) - r):int(v) + r + 1, max(0, int(u) - r):int(u) + r + 1].ravel(), minlength=2)[1:].argmax()) + 1
            here, home = at(x, y, 18), at(*self.start, 20)
            if here == home or not (lab == here).any() or not (lab == home).any():
                continue
            to = (lab == home) & (yy < y - 100)
            if not out((x, y, name)):                    # not through its guide into the next lane
                for q in lanes:
                    if q[2] != name and abs(q[1] - y) < 120 and abs(q[0] - x) < 150:
                        to &= np.abs(xx - x) < np.abs(xx - q[0])
            got = self.way(lab == here, to, MOUTH) if to.any() else None
            if got and got[1] <= MOUTH:
                p, wall = got
                self.carve(p, 'the upper end of %s was closed: opened' % name)
                self.note('mouth', *p[len(p) // 2], 'upper end of %s, closed by %.0f units of wall' % (name, max(wall, 0)))

    def plates(self):
        again = True
        while again:
            again = False
            for room, lanes in self.ends():
                rest = self.fits & ~room
                yy, xx = np.ogrid[:self.H, :self.W]
                if any(LANES.search(q[2]) for q in lanes):
                    continue                            # mouths() has opened those by the flippers; the thinnest wall there is their own guide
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

    def mend(self):
        if self.main:
            self.join()
            self.alone()
            self.pits()
            self.mouths()
            self.plates()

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
