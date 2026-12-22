"""Outlines of flat parts (plastics, an apron) from a manual's vector top view, exact to the drawn line.

    python -I -X utf8 trace_outline.py <waypoints.json> [--out <json>] [--sheet <png>]

You read a few rough waypoints per part off a picture of the figure (3 units of error is fine); this follows the drawn lines
between them, so curves come out as drawn. waypoints.json:
  {"pdf": "<manual.pdf>", "page": 17, "frame_pt": [x0, y0, x1, y1], "width": 952,
   "parts": {"<name>": [[x, y], [x, y], "-", [x, y], ...]}}
frame_pt and width are the spec's table.figure.frame_pt and table.width (points on the page -> VPX units).
"-" between two waypoints = the drawing hides or lacks that edge: a straight line. A waypoint with a third value 1 is taken as it
is, not snapped ([x, y, 1]: read elsewhere, e.g. from a raster page).
Prints one JSON line per part (its outline, thinned to 0.3 units), how far the waypoints were moved, and which stretches had no
drawn line. The figure's switch labels only cover the lines on paper: the lines are still in the file.
"""
import heapq
import json
import math
import sys

import numpy as np

SNAP = 4.0        # a waypoint moves to the nearest drawn vertex within this
DETOUR = 1.35     # a drawn path this much longer than the straight line is another part's outline


def figure_lines(pdf, page, frame, width):
    """every stroked line of a page as polylines in VPX units"""
    import fitz
    k = width / (frame[2] - frame[0])
    out = []
    for g in fitz.open(pdf)[page - 1].get_drawings():
        if g['type'] != 's':
            continue
        cur = []
        for it in g['items']:
            if it[0] == 'l':
                q = [(it[1].x, it[1].y), (it[2].x, it[2].y)]
            elif it[0] == 'c':
                P = [np.array((p.x, p.y)) for p in it[1:5]]
                q = [tuple((1 - t) ** 3 * P[0] + 3 * (1 - t) ** 2 * t * P[1] + 3 * (1 - t) * t * t * P[2] + t ** 3 * P[3]) for t in np.linspace(0, 1, 9)]
            else:
                continue
            if cur and math.dist(cur[-1], q[0]) > .01:
                out.append(cur)
                cur = []
            cur = cur + (q if not cur else q[1:])
        if cur:
            out.append(cur)
    return [(np.array(c, float) - (frame[0], frame[1])) * k for c in out]


class Lines:
    """the figure as a graph: a node per drawn vertex (merged within 0.6 units), an edge per drawn segment"""

    def __init__(self, polys, cell=.6):
        self.key, self.xy, self.nb = {}, [], []
        self.cell = cell
        for c in polys:
            last = None
            for p in c:
                n = self.node(p)
                if last is not None and n != last:
                    d = math.dist(self.xy[n], self.xy[last])
                    self.nb[n].append((last, d))
                    self.nb[last].append((n, d))
                last = n
        self.A = np.array(self.xy)

    def node(self, p):
        i, j = int(round(p[0] / self.cell)), int(round(p[1] / self.cell))
        for a in (i, i - 1, i + 1):
            for b in (j, j - 1, j + 1):
                n = self.key.get((a, b))
                if n is not None and math.dist(self.xy[n], p) < self.cell:
                    return n
        self.key[(i, j)] = n = len(self.xy)
        self.xy.append((float(p[0]), float(p[1])))
        self.nb.append([])
        return n

    def near(self, p, r=SNAP):
        d = np.hypot(*(self.A - np.array(p[:2], float)).T)
        i = np.where(d < r)[0]
        return [int(k) for k in i[np.argsort(d[i])]][:12]

    def walk(self, a, b):
        """shortest drawn way from node a to node b, or None"""
        goal, lim = self.xy[b], DETOUR * math.dist(self.xy[a], self.xy[b]) + 3
        best, back, heap = {a: 0.}, {}, [(0., a)]
        while heap:
            d, n = heapq.heappop(heap)
            if n == b:
                w = [b]
                while w[-1] != a:
                    w.append(back[w[-1]])
                return w[::-1], d
            if d > best[n]:
                continue
            for m, e in self.nb[n]:
                t = d + e
                if t < best.get(m, 1e9) and t + math.dist(self.xy[m], goal) < lim:
                    best[m], back[m] = t, n
                    heapq.heappush(heap, (t, m))
        return None


def thin(pts, tol=.3):
    """Douglas-Peucker on an open polyline"""
    if len(pts) < 3:
        return pts
    a, b = np.array(pts[0]), np.array(pts[-1])
    v = b - a
    length = math.hypot(*v)
    P = np.array(pts[1:-1]) - a
    d = np.abs(P[:, 0] * v[1] - P[:, 1] * v[0]) / length if length > 1e-9 else np.hypot(*P.T)
    i = int(d.argmax())
    if d[i] < tol:
        return [pts[0], pts[-1]]
    return thin(pts[:i + 2], tol)[:-1] + thin(pts[i + 1:], tol)


def outline(g, way):
    """closed outline through the waypoints; returns points, notes and the longest move of a waypoint"""
    pts, gaps = [], set()
    for w in way:
        if w == '-':
            gaps.add(len(pts) - 1)
        else:
            pts.append(w)
    note, spots = [], []
    for p in pts:
        spots.append([] if len(p) > 2 and p[2] == 1 else g.near(p))
        if not spots[-1] and len(p) < 3:
            note.append('no drawn vertex near %s,%s' % tuple(p[:2]))
    at = [s[0] if s else None for s in spots]
    out, n = [], len(pts)
    for i in range(n):
        j = (i + 1) % n
        first = [at[i]] if i and at[i] is not None else spots[i][:4]
        last = [at[j]] if j == 0 and at[j] is not None else spots[j][:6]
        best = None
        if i not in gaps:
            for a in first:
                for b in last:
                    w = g.walk(a, b) if a != b else None
                    if w:
                        c = w[1] + 3 * math.dist(g.xy[a], pts[i][:2]) + 3 * math.dist(g.xy[b], pts[j][:2])
                        if best is None or c < best[0]:
                            best = (c, w[0], a, b)
        if best:
            at[i], at[j] = best[2], best[3]
            out += thin([g.xy[k] for k in best[1]])[:-1]
        else:
            if i not in gaps:
                note.append('no drawn line from %s to %s: straight' % (pts[i][:2], pts[j][:2]))
            out.append(g.xy[at[i]] if at[i] is not None else tuple(map(float, pts[i][:2])))
    moved = [math.dist(g.xy[a], p[:2]) for a, p in zip(at, pts) if a is not None]
    clean = [out[0]]
    for p in out[1:]:
        if math.dist(p, clean[-1]) <= .4:
            continue
        while len(clean) > 1 and math.dist(p, clean[-2]) < 1:      # a drawn spur: there and back
            clean.pop()
        clean.append(p)
    if math.dist(clean[0], clean[-1]) <= .4:
        clean.pop()
    return [[round(x, 1), round(y, 1)] for x, y in clean], note, max(moved, default=0.)


def sheet(polys, done, width, path, k=2):
    from PIL import Image, ImageDraw
    im = Image.new('RGB', (int(width * k), int(max(p[1] for o in done.values() for p in o) * k) + 40), 'white')
    d = ImageDraw.Draw(im)
    for c in polys:
        d.line([(x * k, y * k) for x, y in c], fill=(170, 170, 170))
    col = ['red', 'blue', 'green', 'magenta', 'darkorange', 'teal', 'purple']
    for i, (n, o) in enumerate(done.items()):
        q = [(x * k, y * k) for x, y in o]
        d.line(q + q[:1], fill=col[i % len(col)], width=3)
        d.text((sum(p[0] for p in q) / len(q), sum(p[1] for p in q) / len(q)), n, fill=col[i % len(col)])
    im.save(path)


def main():
    with open(sys.argv[1], encoding='utf-8-sig') as f:
        job = json.load(f)
    polys = figure_lines(job['pdf'], job['page'], job['frame_pt'], job['width'])
    g = Lines(polys)
    done = {}
    for name, way in job['parts'].items():
        o, note, moved = outline(g, way)
        done[name] = o
        print(json.dumps({name: o}))
        print('   %d points, waypoints moved up to %.1f units%s' % (len(o), moved, ''.join('\n   ' + n for n in note)))
    if '--out' in sys.argv:
        with open(sys.argv[sys.argv.index('--out') + 1], 'w', encoding='utf-8') as f:
            json.dump(done, f)
    if '--sheet' in sys.argv:
        sheet(polys, done, job['width'], sys.argv[sys.argv.index('--sheet') + 1])


if __name__ == '__main__':
    main()
