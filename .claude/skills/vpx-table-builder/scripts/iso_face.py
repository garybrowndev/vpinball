"""Unfold a flat part out of a manual's isometric assembly drawing: its true outline and holes, in inches and VPX units.

Stern's exploded views are isometric CAD views without perspective: the three axes are drawn 120 degrees apart and all three at the
same scale. So a face that runs along two of the axes can be laid flat exactly, from the PDF's own lines. A round hole that
comes out round (width = height) proves that the axes were chosen right. The scale comes from a standard part of known size
in the same drawing (a washer, a spacer: the parts list gives its size).

  python -I -X utf8 iso_face.py <manual.pdf> <page> x0,y0,x1,y1 --scale <points>=<inches> [--face right|left|top]
                                [--holes] [--lines <min inches>] [--png <out.png>]
x0,y0,x1,y1: the part's box on the page, in PDF points. --face right: the face's width runs down to the right (30 degrees),
its height straight up; left: down to the left; top: a flat part seen from above.
--scale: so many points (after unfolding, as --holes prints them) are so many inches. Leave it out for the first look: --holes
then prints every circle in points; find the standard part in it.
Prints circles (centre and diameter) and straight edges, from the box's lowest x and highest y. Units: 47.06 VPX = 1 inch.
"""
import argparse
import math
from collections import defaultdict

import fitz
import numpy as np

INCH = 47.06
C, T = math.cos(math.radians(30)), math.tan(math.radians(30))


def unfold(q, face):
    """page point -> (width, height) on the face, in drawn points"""
    if face == 'right':
        return q[0] / C, -(q[1] - q[0] * T)
    if face == 'left':
        return q[0] / C, -(q[1] + q[0] * T)
    a, b = q[0] / (2 * C), q[1]            # top: both axes lie flat, 30 degrees either side of level
    return a + b, a - b


def chains(page):
    """the page's solid lines, joined where exactly two ends meet: [[(x, y), ...], ...]. Dashed lines are left out."""
    seg = []
    for g in page.get_drawings():
        if g.get('dashes') and g['dashes'] != '[] 0':
            continue
        for it in g['items']:
            if it[0] == 'l':
                seg.append([tuple(it[1]), tuple(it[2])])
            elif it[0] == 'c':
                a, b, c, e = (np.array(q) for q in it[1:5])
                seg.append([tuple((1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * b + 3 * (1 - t) * t * t * c + t ** 3 * e) for t in np.linspace(0, 1, 9)])
    key = lambda q: (round(q[0] * 50), round(q[1] * 50))
    ends = defaultdict(list)
    for i, s in enumerate(seg):
        ends[key(s[0])].append(i)
        ends[key(s[-1])].append(i)
    used, out = [False] * len(seg), []
    for i in range(len(seg)):
        if used[i]:
            continue
        used[i], ch = True, list(seg[i])
        for _ in range(2):
            while True:
                k = key(ch[-1])
                n = [j for j in ends[k] if not used[j]]
                if len(n) != 1:
                    break
                used[n[0]] = True
                t = seg[n[0]]
                ch += t[1:] if key(t[0]) == k else t[::-1][1:]
            ch.reverse()
        out.append(ch)
    return out


def circles(X):
    """[(diameter, centre x, centre y)] of the closed chains that came out round"""
    out = []
    for c in X:
        if len(c) < 17 or math.dist(c[0], c[-1]) > .06:
            continue
        a, b = c.min(0), c.max(0)
        w, h = b - a
        if abs(w - h) < .04 * max(w, h):
            out.append((float(w + h) / 2, *((a + b) / 2).tolist()))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('pdf')
    ap.add_argument('page', type=int)
    ap.add_argument('box')
    ap.add_argument('--scale')
    ap.add_argument('--face', default='right', choices=('right', 'left', 'top'))
    ap.add_argument('--holes', action='store_true')
    ap.add_argument('--lines', type=float)
    ap.add_argument('--png')
    a = ap.parse_args()
    x0, y0, x1, y1 = (float(v) for v in a.box.split(','))
    k = 1.0
    if a.scale:
        p, i = a.scale.split('=')
        k = float(i) / float(p)
    X = [np.array([unfold(q, a.face) for q in c]) for c in chains(fitz.open(a.pdf)[a.page - 1])
         if all(x0 <= q[0] <= x1 and y0 <= q[1] <= y1 for q in c)]
    o = np.array([min(c[:, 0].min() for c in X), max(c[:, 1].max() for c in X)])
    X = [(c - o) * k for c in X]
    unit = 'in' if a.scale else 'pt'
    print('%d outlines; lengths in %s from the box\'s left end and top%s' % (len(X), unit, ', then VPX units' if a.scale else ''))
    vpx = lambda *v: '   ' + ' '.join('%8.1f' % (INCH * q) for q in v) if a.scale else ''
    if a.holes:
        for d, x, y in sorted(circles(X), key=lambda r: (-round(r[0], 2), r[1])):
            print('circle  d %.3f  at %8.3f %8.3f%s' % (d, x, y, vpx(d, x, y)))
    if a.lines:
        seen = set()
        for c in X:
            for p, q in zip(c, c[1:]):
                n = math.dist(p, q)
                if n >= a.lines:
                    p, q = sorted((p.tolist(), q.tolist()))
                    r = tuple(round(v, 2) for v in (*p, *q))
                    if r not in seen:
                        seen.add(r)
                        print('edge  %8.3f %8.3f  ->  %8.3f %8.3f  long %.3f%s' % (*p, *q, n, vpx(*p, *q)))
    if a.png:
        from PIL import Image, ImageDraw
        w, h = max(c[:, 0].max() for c in X), -min(c[:, 1].min() for c in X)
        s = 1400 / max(w, h)
        im = Image.new('RGB', (int(w * s) + 20, int(h * s) + 20), 'white')
        d = ImageDraw.Draw(im)
        for c in X:
            d.line([(p[0] * s + 10, -p[1] * s + 10) for p in c], fill='black', width=2)
        im.save(a.png)
        print('wrote', a.png)


if __name__ == '__main__':
    main()
