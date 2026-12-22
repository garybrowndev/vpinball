"""Shapes out of figures that are only pictures, in the same form figure_lines.py gives for a drawing.

Most of Stern's manuals print the switch, light and driver figures as 150 dpi pictures. All three show the same drawing with other
number boxes on it, so together they show nearly everything: where a box covers one, another shows the line (clean). Outlines are then
the white areas between the lines, each followed along the middle of the line round it (trace). A line that crosses an insert cuts it
in two; pairs of areas that make one plain form together are put together again. Works at 1 px = 1 VPX unit. Used by read_figures.py.
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from figure_lines import Shape, classify, hull, polygon_area, resample
from figure_solid import contour, pieces

PAPER = 0.13      # ink below this is paper


def boxes(labels, shape, off):
    """Where number boxes lie: the digits and the white round them, with room for a word below."""
    im = Image.new('L', shape[::-1], 0)
    d = ImageDraw.Draw(im)
    for l in labels:
        x0, y0, x1, y1 = [v - off for v in l['box']]
        h = y1 - y0
        d.rectangle([x0 - 0.45 * h, y0 - 0.4 * h, x1 + 0.45 * h, y1 + (0.95 if h > 28 else 0.4) * h], fill=255)
    return np.asarray(im) > 0


def clean(inks, labels):
    """One picture out of several of the same drawing: [(ink, offset)], [labels]. Returns (ink, how many figures show each pixel)."""
    total, n = None, None
    for (ink, off), ls in zip(inks, labels):
        w = (~boxes(ls, ink.shape, off)).astype(np.float32)
        total, n = (ink * w, w) if total is None else (total + ink * w, n + w)
    return total / np.maximum(n, 1), n


def ridge(ink, p, inside):
    """The outline moved onto the middle of the line it runs beside. p: closed points on the edge of the white; inside: the white area."""
    q = resample(np.vstack([p, p[:1]]), 1.0)[:-1]
    k = 5
    a = np.pad(q, ((k, k), (0, 0)), mode='wrap')
    q = np.mean([a[i:i + len(q)] for i in range(2 * k + 1)], 0)            # the pixels' steps smoothed out
    t = np.roll(q, -3, 0) - np.roll(q, 3, 0)
    t /= np.maximum(np.hypot(*t.T), 1e-6)[:, None]
    v = np.stack([-t[:, 1], t[:, 0]], 1)

    def at(m, s):
        x, y = s[..., 0], s[..., 1]
        x0, y0 = np.clip(np.floor(x).astype(int), 0, m.shape[1] - 2), np.clip(np.floor(y).astype(int), 0, m.shape[0] - 2)
        fx, fy = np.clip(x - x0, 0, 1), np.clip(y - y0, 0, 1)
        return (m[y0, x0] * (1 - fx) + m[y0, x0 + 1] * fx) * (1 - fy) + (m[y0 + 1, x0] * (1 - fx) + m[y0 + 1, x0 + 1] * fx) * fy
    side = np.sign((at(inside.astype(np.float32), q + 2.5 * v - 0.5) - at(inside.astype(np.float32), q - 2.5 * v - 0.5)).mean()) or 1
    v = -side * v                                                          # outwards
    s = np.arange(-1.0, 4.01, 0.25)
    g = at(ink, q[None] + s[:, None, None] * v[None] - 0.5)
    g = g * (1 - 0.06 * np.abs(s - 1.0))[:, None]                          # the nearest line, when two run side by side
    i = np.argmax(g, 0)
    d = s[i]
    ok = g[i, np.arange(len(q))] > PAPER
    if not ok.any():
        return q
    d = np.where(ok, d, np.median(d[ok]))
    a = np.pad(d, 6, mode='wrap')
    d = np.median([a[j:j + len(d)] for j in range(13)], 0)
    return q + d[:, None] * v


def shape_of(ink, m, x0, y0, off):
    """A white area (mask, with its place) as a closed Shape in table units."""
    m = np.pad(m, 4)
    y1, x1 = y0 - 4, x0 - 4
    c = contour(m)
    if len(c) < 4:
        return None
    Y0, X0 = max(0, y1), max(0, x1)
    w = np.zeros(m.shape, np.float32)
    sub = ink[Y0:y1 + m.shape[0], X0:x1 + m.shape[1]]
    w[Y0 - y1:Y0 - y1 + sub.shape[0], X0 - x1:X0 - x1 + sub.shape[1]] = sub
    p = ridge(w, c, m) + [x1 + off, y1 + off]
    return classify(Shape(np.vstack([p, p[:1]]), True, []))


def plain(s):
    """Is it one plain form: round, a box, a triangle, a bat? How well (0 to 1)."""
    if s is None or s.kind is None:
        return 0.0
    h = polygon_area(hull(s.pts))
    solid = s.area / h if h else 0
    return solid if s.kind in ('circle', 'box', 'triangle', 'slot', 'bar', 'bat', 'blob') else 0.0


def trace(ink, off, largest=12000, longest=175):
    """Every white area with a line all round it as a closed Shape, and pairs of neighbours that make one plain form together."""
    lab, ps = pieces(ink < PAPER, 14)
    small = [p for p in ps if p[5] <= largest and max(p[3] - p[1], p[4] - p[2]) <= longest]
    out, by = [], {}
    for n, x0, y0, x1, y1, a in small:
        m = lab[y0:y1, x0:x1] == n
        s = shape_of(ink, m, x0, y0, off) if a >= 60 else None
        by[n] = (x0, y0, x1, y1, a, s)
        if s is not None:
            out.append(s)
    # cut in two by a line: neighbours no more than a line apart
    ids = sorted(by, key=lambda n: by[n][0])
    done = set()
    for i, n in enumerate(ids):
        x0, y0, x1, y1, a, s = by[n]
        for k in ids[i + 1:]:
            u0, v0, u1, v1, b, t = by[k]
            if u0 > x1 + 5:
                break
            if v0 > y1 + 5 or v1 < y0 - 5 or max(x1, u1) - min(x0, u0) > 130 or max(y1, v1) - min(y0, v0) > 130 or a + b < 250:
                continue
            X0, Y0, X1, Y1 = min(x0, u0), min(y0, v0), max(x1, u1), max(y1, v1)
            w = np.pad(lab[Y0:Y1, X0:X1], 6)
            one, two = w == n, w == k
            near = np.asarray(Image.fromarray(one).filter(ImageFilter.MaxFilter(9))) & np.asarray(Image.fromarray(two).filter(ImageFilter.MaxFilter(9)))
            if near.sum() < 20:
                continue
            both = one | two | near & np.asarray(Image.fromarray(one | two).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MinFilter(5)))
            jl, jp = pieces(both, 100)
            if len(jp) != 1:
                continue
            r = shape_of(ink, both[6:-6, 6:-6], X0, Y0, off)
            if plain(r) > 0.955 and plain(r) > max(plain(s) if a > b else 0, plain(t) if b > a else 0) - 0.02 and r.kind in ('circle', 'box', 'triangle') and (n, k) not in done:
                done.add((n, k))
                r.ids = ['joined']
                out.append(r)
    return out
