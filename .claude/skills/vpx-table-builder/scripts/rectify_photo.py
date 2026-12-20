"""Rectify an overhead playfield photo onto the figure frame (1 px = 1 VPX unit), and blend it with the figure.

    python -X utf8 rectify_photo.py <photo> <points.json> <figure.png> <out stem>

points.json: {"width": 952, "height": 2107, "pairs": [[[photo x, photo y], [vpx x, vpx y]], ...]}, at least 4 pairs.
Use points at playfield level: the wood corners and the flipper pivots are good; ramps and toys are not (parallax).
Writes <stem>.png (the photo in VPX units), <stem>_blend.png (with the figure) and <stem>_blend_grid.png (grid every
50, labels every 100), and prints how far each pair lands from its target after the fit.
Elvira LE (2026-12-20): 4 corners + 2 pivots fit within 15 units (pivots 12 and 14); inserts land on their drawn circles.
"""
import json
import sys

import numpy as np
from PIL import Image, ImageDraw


def homography(src, dst):
    a = []
    for (x, y), (u, v) in zip(src, dst):
        a.append([x, y, 1, 0, 0, 0, -u * x, -u * y, -u])
        a.append([0, 0, 0, x, y, 1, -v * x, -v * y, -v])
    _, _, vt = np.linalg.svd(np.array(a, float))
    return vt[-1].reshape(3, 3) / vt[-1][-1]


def main(photo, points, figure, stem):
    cfg = json.load(open(points))
    w, h = int(cfg['width']), int(cfg['height'])
    src = [p[0] for p in cfg['pairs']]
    dst = [p[1] for p in cfg['pairs']]
    hm = homography(src, dst)
    for s, d in zip(src, dst):
        q = hm @ np.array([s[0], s[1], 1.0])
        q = q[:2] / q[2]
        print('pair', d, '-> fit', q.round(1).tolist(), 'off %.1f' % float(np.hypot(*(q - np.array(d)))))
    inv = np.linalg.inv(hm)
    inv = inv / inv[2, 2]
    im = Image.open(photo).convert('RGB')
    out = im.transform((w, h), Image.PERSPECTIVE, tuple(inv.flatten()[:8]), Image.BICUBIC)
    out.save(stem + '.png')
    fig = Image.open(figure).convert('RGB').resize((w, h))
    bl = Image.blend(out, fig, 0.35)
    bl.save(stem + '_blend.png')
    d = ImageDraw.Draw(bl)
    for x in range(0, w, 50):
        d.line([(x, 0), (x, h)], fill=(255, 255, 0) if x % 100 == 0 else (120, 120, 0))
    for y in range(0, h, 50):
        d.line([(0, y), (w, y)], fill=(0, 255, 255) if y % 100 == 0 else (0, 120, 120))
    for x in range(0, w, 100):
        for y in range(0, h, 100):
            d.text((x + 2, y + 2), f'{x},{y}', fill='white')
    bl.save(stem + '_blend_grid.png')


if __name__ == '__main__':
    main(*sys.argv[1:5])
