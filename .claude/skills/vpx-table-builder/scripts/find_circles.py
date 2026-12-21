"""Find the circles in a manual's vector playfield figure (posts, rubber rings, sleeves, screws, rollover outlines).

    python -X utf8 find_circles.py <manual.pdf> <page> <x0> <y0> <x1> <y1> <width VPU> <out.json> [min r] [max r]

Same frame arguments as render_figure.py. A circle is a path of 8+ segments (straight or Bezier) whose points all lie at
the same distance from their centre (within 4 %). Concentric circles (a post with its rubber ring) are grouped: each
group lists its radii in VPX units, inner first. Writes the groups to out.json and prints a radius histogram, so the
post / ring / screw sizes can be told apart (a 7/16" sleeve is ~10.3 VPU radius at 47.06 VPU per inch).
"""
import json
import math
import sys
from collections import Counter

import fitz


def main(pdf, page, x0, y0, x1, y1, width, out, rmin='3', rmax='60'):
    x0, y0, x1, y1, width, rmin, rmax = map(float, (x0, y0, x1, y1, width, rmin, rmax))
    k = width / (x1 - x0)
    circles = []
    for dr in fitz.open(pdf)[int(page) - 1].get_drawings():
        items = dr['items']
        if len(items) < 8 or any(it[0] not in ('c', 'l') for it in items):
            continue
        pts = []
        for it in items:   # Elvira p17 draws circles as ~20 straight segments, other figures use Bezier curves
            pts += [it[1], it[-1]] if it[0] == 'l' else [it[1], it[4]]
        cx = sum(p.x for p in pts) / len(pts)
        cy = sum(p.y for p in pts) / len(pts)
        rs = [math.hypot(p.x - cx, p.y - cy) for p in pts]
        r = sum(rs) / len(rs)
        if r <= 0 or max(abs(q - r) for q in rs) > 0.04 * r:
            continue
        vx, vy, vr = (cx - x0) * k, (cy - y0) * k, r * k
        if rmin <= vr <= rmax and -5 <= vx <= width + 5:
            circles.append((round(vx, 1), round(vy, 1), round(vr, 1)))
    # group concentric circles
    groups = []
    for c in sorted(circles, key=lambda c: c[2]):
        for g in groups:
            if math.hypot(g['x'] - c[0], g['y'] - c[1]) < 2.0:
                if all(abs(r - c[2]) > 0.6 for r in g['r']):
                    g['r'].append(c[2])
                break
        else:
            groups.append({'x': c[0], 'y': c[1], 'r': [c[2]]})
    json.dump(groups, open(out, 'w'), indent=0)
    hist = Counter(round(r) for g in groups for r in g['r'])
    print('%d circles, %d groups' % (len(circles), len(groups)))
    print('radius histogram (VPU):', ' '.join('%d:%d' % kv for kv in sorted(hist.items())))
    sig = Counter(tuple(round(r) for r in g['r']) for g in groups)
    print('most common radius sets:', sig.most_common(15))


if __name__ == '__main__':
    main(*sys.argv[1:])
