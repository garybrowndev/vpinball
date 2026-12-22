"""Exact outlines of flat parts from a manual's exploded view, laid flat: also when the view is not isometric.

    python -X utf8 unfold_part.py <job.json> [--out <json>] [--sheet <png>]

Needs iso_face.py (isometric axes, line chains) and trace_outline.py (follows drawn lines between rough waypoints) beside it.
job: {"pdf": "<manual.pdf>", "page": 55, "scale": 3.635,            VPX units per drawn point, once laid flat (1 = leave in points)
      "parts": {"<name>": {"box": [x0, y0, x1, y1],                 the part on the page, in PDF points
                           "face": "right" | "left" | "top" | "holes",
                           "way": [[x, y], [x, y], "-", ...]}}}     waypoints round it, page points; "-": no line drawn there
face right / left / top: an isometric view (lines at 30 degrees); see iso_face.py.
face "holes": any other view. Every round hole in a flat plate is drawn as an ellipse, all with the same squash in the same
direction: that alone gives the plate's true shape. It needs two or more holes in the box; the script prints each one's squash
and direction, and leaves out those that disagree (screw heads and holes of other plates). What stays open is the plate's turn in
its own plane: the outline comes out turned by some angle, so tie it to two points you know.
Scale: from a part of known size in the same drawing, or from a length the plan (top view) gives. Elvira 2026-12-22: the crypt's
roof is 55.31 points long and 201.0 units on p17: 3.635; the photos, solved without it, said 3.65 +-0.02.
Prints each part's size and holes (centre, diameter); --out writes the outlines, --sheet a picture to check them.
"""
import json
import math
import sys

import fitz
import numpy as np

import iso_face
import trace_outline

WORK = 3.6      # trace_outline's limits (merge, snap) are made for about this many units per point


def ellipse(P):
    """centre, squash (short / long axis), direction of the short axis in degrees, long half axis; None if it is no ellipse"""
    m = P.mean(0)
    d = P - m
    q, r, *_ = np.linalg.lstsq(np.c_[d[:, 0] ** 2, 2 * d[:, 0] * d[:, 1], d[:, 1] ** 2, d], np.ones(len(d)), rcond=None)
    M = np.array([[q[0], q[1]], [q[1], q[2]]])
    if np.linalg.det(M) <= 0:
        return None
    c = -.5 * np.linalg.solve(M, q[3:])
    k = 1 + c @ M @ c
    w, V = np.linalg.eigh(np.linalg.inv(M / k))
    e = d - c
    off = np.abs(np.sqrt(np.einsum('ij,jk,ik->i', e, M / k, e)) - 1).max()
    if w[0] <= 0 or off > .06:
        return None
    return c + m, math.sqrt(w[0] / w[1]), math.degrees(math.atan2(V[1, 0], V[0, 0])) % 180, math.sqrt(w[1])


def closed(X):
    return [c for c in X if len(c) > 12 and math.dist(c[0], c[-1]) < .1]


def from_holes(X):
    """page point -> flat point for a plate whose holes are drawn as ellipses"""
    E = [e for e in (ellipse(c) for c in closed(X)) if e and e[1] < .985]
    if len(E) < 2:
        raise SystemExit('fewer than two ellipses in the box')
    turn = lambda a, b: abs((a - b + 90) % 180 - 90)
    best = max(E, key=lambda e: sum(abs(e[1] - f[1]) < .02 and turn(e[2], f[2]) < 6 for f in E))
    use = [f for f in E if abs(best[1] - f[1]) < .02 and turn(best[2], f[2]) < 6]
    for e in E:
        print('   hole at %.1f,%.1f: squash %.3f, short axis %.0f deg%s' % (*e[0], e[1], e[2], '' if any(e is f for f in use) else '   (left out)'))
    k = float(np.median([f[1] for f in use]))
    a = math.radians(best[2] + float(np.median([(f[2] - best[2] + 90) % 180 - 90 for f in use])))
    print('   plate: squash %.3f, short axis %.1f deg, from %d holes' % (k, math.degrees(a), len(use)))
    s, l = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
    if l[0] < 0:
        l = -l
    if s[1] < 0:
        s = -s
    return lambda q: (float(np.dot(q, l)), -float(np.dot(q, s)) / k)


def main():
    with open(sys.argv[1], encoding='utf-8-sig') as f:
        job = json.load(f)
    page = fitz.open(job['pdf'])[job['page'] - 1]
    chains, scale, done = iso_face.chains(page), float(job.get('scale', 1)), {}
    for name, p in job['parts'].items():
        x0, y0, x1, y1 = p['box']
        X = [np.array(c) for c in chains if all(x0 <= q[0] <= x1 and y0 <= q[1] <= y1 for q in c)]
        print(name)
        flat = from_holes(X) if p['face'] == 'holes' else (lambda q, face=p['face']: iso_face.unfold(q, face))
        F = [np.array([flat(q) for q in c]) for c in X]
        way = [w if w == '-' else [v * WORK for v in flat(w)] for w in p['way']]
        o, note, moved = trace_outline.outline(trace_outline.Lines([c * WORK for c in F]), way)
        o = np.array(o) / WORK
        org = np.array([o[:, 0].min(), o[:, 1].min()])
        done[name] = [[round(float(v), 2) for v in q] for q in (o - org) * scale]
        print('   %d corners, %.1f x %.1f, waypoints moved up to %.2f points%s' % (len(o), *(np.ptp(o, 0) * scale), moved / WORK, ''.join('\n   ' + n for n in note)))
        for d, x, y in sorted(iso_face.circles(F), key=lambda r: -r[0]):
            print('   hole d %.1f at %.1f, %.1f' % (d * scale, (x - org[0]) * scale, (y - org[1]) * scale))
    if '--out' in sys.argv:
        with open(sys.argv[sys.argv.index('--out') + 1], 'w', encoding='utf-8') as f:
            json.dump(done, f)
    if '--sheet' in sys.argv:
        from PIL import Image, ImageDraw
        k = 700 / max(max(q[1] for q in o) for o in done.values())
        im = Image.new('RGB', (int(sum(max(q[0] for q in o) * k + 40 for o in done.values())) + 20, 760), 'white')
        d, x = ImageDraw.Draw(im), 20
        for n, o in done.items():
            q = [(x + a * k, 740 - b * k) for a, b in o]
            d.line(q + q[:1], fill='black', width=2)
            d.text((x, 5), n, fill='blue')
            x += int(max(a for a, _ in o) * k + 40)
        im.save(sys.argv[sys.argv.index('--sheet') + 1])


if __name__ == '__main__':
    main()
