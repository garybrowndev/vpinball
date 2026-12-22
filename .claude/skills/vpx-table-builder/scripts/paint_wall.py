"""Paints a brick wall with brush lettering, or a sheet of prism film, for a side of a toy that no photo we may use as artwork shows. Everything is drawn here:
sizes, tones and letter places are numbers read off a reference; no pixel of the reference gets in.

    python -X utf8 paint_wall.py <looks.json> [name]        one or all entries of "painted", into <root>/<out>/<name>-<hash> (ready.py)

  "painted": {"<name>": {
     "out": "models/crypt", "size": [w, h] (VPX units), "ppu": 4, "seed": 1,
     "tones": [[v, dark, mid, light], ...]      v = 0 top .. 1 bottom, "#rrggbb" each; blended between the rows
     "brick": [length, course] (units), "mortar": .45, "moss": .6 (v where dark growth starts; 1 = none),
     "band": {"colour": "#..", "lines": [[[x, y], [x, y]], ...], "width": 8}      dark edge under a roof
     "brush": {"colour": "#..", "width": 2.4}, "letters": [["D", x0, y0, x1, y1], ...], "hearts": [[x0, y0, x1, y1, "#.."], ...],
     "screws": [[x, y], ...]}}      black screw heads
  Places are in units from the wall's top left corner, seen from outside.
Prism film (dark foil with glints in all colours) instead of a wall: "film": {"base": "#..", "glints": number, "size": units}, with "out", "size", "ppu", "seed".
Then name the picture in "photos" ("file": "made:<name>") and tie it to the poly with "corners" (plates.py): a build draws it by itself."""
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ready   # noqa: E402

# strokes in a 0..1 box, y down
LETTERS = {
    'A': [[(0, 1), (.45, 0), (1, 1)], [(.2, .62), (.82, .6)]],
    'D': [[(.1, 0), (.05, 1)], [(.0, .05), (.6, .08), (1, .45), (.7, .9), (.05, 1)]],
    'E': [[(.1, .02), (.05, 1)], [(.05, .05), (.95, 0)], [(.08, .5), (.75, .46)], [(.05, 1), (1, .93)]],
    'I': [[(.5, 0), (.5, 1)], [(.1, .03), (.95, 0)], [(.05, 1), (.95, .95)]],
    'L': [[(.15, 0), (.08, 1)], [(.08, 1), (1, .9)]],
    'N': [[(.05, 1), (.1, 0)], [(.1, .02), (.9, 1)], [(.9, 1), (.95, 0)]],
    'O': [[(.5, 0), (.08, .35), (.12, .8), (.5, 1), (.9, .7), (.92, .25), (.5, 0)]],
    'R': [[(.12, 0), (.05, 1)], [(.05, .05), (.75, .05), (.95, .28), (.6, .52), (.08, .55)], [(.4, .54), (1, 1)]],
    'S': [[(.95, .1), (.4, 0), (.08, .25), (.5, .5), (.95, .72), (.6, 1), (.05, .9)]],
    'T': [[(0, .08), (1, 0)], [(.52, .05), (.45, 1)]],
    'V': [[(0, 0), (.45, 1), (1, 0)]],
    'W': [[(0, 0), (.25, 1), (.5, .35), (.72, 1), (1, 0)]],
    'Y': [[(0, 0), (.4, .55)], [(1, 0), (.05, 1)]],
    '!': [[(.95, 0), (.35, .72)], [(.15, .93), (.12, .96)]],
}


def rgb(c):
    return np.array([int(c[i:i + 2], 16) for i in (1, 3, 5)], float)


def cloud(rng, shape, cell):
    """soft noise, 0..1"""
    h, w = shape
    n = rng.random((max(2, round(h / cell) + 2), max(2, round(w / cell) + 2)))
    a = np.asarray(Image.fromarray((n * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), float) / 255
    return (a - a.min()) / max(1e-6, a.max() - a.min())


def film(d):
    """dark foil: soft folds, a grain, and glints of pure colour, few of them bright"""
    rng = np.random.default_rng(d.get('seed', 1))
    k = d.get('ppu', 4)
    w, h = (round(v * k) for v in d['size'])
    q = d['film']
    img = rgb(q['base']) * (.55 + .9 * cloud(rng, (h, w), 9 * k) * cloud(rng, (h, w), 2 * k))[..., None] * rng.uniform(.75, 1.25, (h, w, 1))
    Y, X = np.mgrid[0:h, 0:w]
    for _ in range(q['glints']):
        x, y, r = rng.random() * w, rng.random() * h, q['size'] * k * rng.uniform(.5, 1.2)
        a, b, c, e = max(0, int(x - 3 * r)), int(x + 3 * r) + 1, max(0, int(y - 3 * r)), int(y + 3 * r) + 1
        t = 2 * math.pi * rng.random()
        col = 127 + 128 * np.cos(t + np.array([0, 2.1, 4.2]))
        g = np.exp(-((X[c:e, a:b] - x) ** 2 + (Y[c:e, a:b] - y) ** 2) / (r * r))[..., None] * rng.random() ** 1.6
        img[c:e, a:b] += (col - img[c:e, a:b]) * g
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))


def paint(d):
    if 'film' in d:
        return film(d)
    rng = np.random.default_rng(d.get('seed', 1))
    k = d.get('ppu', 4)
    w, h = (round(v * k) for v in d['size'])
    v = np.arange(h) / h
    at = [r[0] for r in d['tones']]
    tone = [np.stack([np.interp(v, at, [rgb(r[j])[c] for r in d['tones']]) for c in range(3)], 1)[:, None] for j in (1, 2, 3)]
    # bricks: one lightness each, -1 dark .. 1 light
    L, C = (q * k for q in d['brick'])
    light, joint = np.zeros((h, w)), np.zeros((h, w))
    m = max(1, round(d.get('mortar', .45) * k))
    y = -rng.random() * C
    while y < h:
        c = C * rng.uniform(.8, 1.2)
        x = -rng.random() * L
        y0, y1 = max(0, round(y)), max(0, round(y + c))
        while x < w:
            q = L * rng.uniform(.55, 1.4)
            x0, x1 = max(0, round(x)), max(0, round(x + q))
            light[y0:y1, x0:x1] = np.clip(rng.normal(0, .5), -1, 1)
            joint[y0:y1, x0:x0 + m] = 1
            x += q
        joint[y0:y0 + m] = 1
        y += c
    rough = cloud(rng, (h, w), 1.2 * k) - .5
    plaster = np.clip((cloud(rng, (h, w), 14 * k) - .55) * 5, 0, 1)                     # smooth patches where the bricks are plastered over
    light = light * (1 - .8 * plaster) + .45 * plaster + .9 * rough
    joint = joint * (1 - .85 * plaster) * (cloud(rng, (h, w), 6 * k) > .35)
    light = np.where(joint > .5, np.where(cloud(rng, (h, w), 9 * k) > .45, 1., -1.), light)
    g = np.clip(light, -1, 1)[..., None]
    img = np.where(g < 0, tone[1] + (tone[1] - tone[0]) * g, tone[1] + (tone[2] - tone[1]) * g)
    ms = d.get('moss', 1.)
    if ms < 1:
        a = np.clip((v[:, None] - ms) / (1 - ms), 0, 1) ** .7 * np.clip((cloud(rng, (h, w), 9 * k) - .35) * 3, 0, 1) * (.6 + .8 * cloud(rng, (h, w), 1.5 * k))
        img += (tone[0] * .55 - img) * np.clip(a, 0, .9)[..., None]
    # brush work at four times the size
    s = 4
    ink = Image.new('L', (w * s, h * s))
    D = ImageDraw.Draw(ink)
    b = d.get('brush', {'colour': '#ff0000', 'width': 2})
    z = k * s

    def dab(p, r):
        D.ellipse((p[0] - r, p[1] - r, p[0] + r, p[1] + r), fill=255)

    for c, x0, y0, x1, y1 in d.get('letters', []):
        low = []
        for st in LETTERS[c]:
            P = [(np.array([x0 + (x1 - x0) * a, y0 + (y1 - y0) * e]) + rng.normal(0, .02 * (y1 - y0), 2)) * z for a, e in st]
            for p, q in zip(P, P[1:]):
                n = max(2, int(np.hypot(*(q - p)) / (.12 * b['width'] * z)))
                for t in range(n + 1):
                    dab(p + (q - p) * t / n, b['width'] * z / 2 * (1 + .18 * math.sin(3 * math.pi * t / n + p[0])) + rng.normal(0, .03 * z))
            low.append(max(P, key=lambda p: p[1]))
        for p in low:                                                                       # runs of paint
            if rng.random() < .75:
                e = rng.uniform(.15, .4) * (y1 - y0) * z
                for t in np.linspace(0, 1, 40):
                    dab(p + [0, e * t], b['width'] * z * (.2 - .1 * t))
    a = np.asarray(ink.resize((w, h), Image.LANCZOS), float)[..., None] / 255
    img += (rgb(b['colour']) * (1 + .5 * rough[..., None]) - img) * a
    for x0, y0, x1, y1, col in d.get('hearts', []):
        q = Image.new('L', (w * s, h * s))
        t = np.linspace(0, 2 * math.pi, 90)
        X, Y = 16 * np.sin(t) ** 3, -(13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t))
        X, Y = (X - X.min()) / np.ptp(X), (Y - Y.min()) / np.ptp(Y)
        ImageDraw.Draw(q).polygon([((x0 + (x1 - x0) * e) * z, (y0 + (y1 - y0) * f) * z) for e, f in zip(X, Y)], fill=235)
        a = np.asarray(q.resize((w, h), Image.LANCZOS), float)[..., None] / 255
        img += (rgb(col) * (1 + .5 * rough[..., None]) - img) * a
    if d.get('band'):
        q = Image.new('L', (w, h))
        for p in d['band']['lines']:
            ImageDraw.Draw(q).line([(a * k, e * k) for a, e in p], fill=255, width=round(d['band']['width'] * k), joint='curve')
        a = np.asarray(q.filter(ImageFilter.GaussianBlur(.3 * k)), float)[..., None] / 255
        img += (rgb(d['band']['colour']) - img) * a
    Y, X = np.mgrid[0:h, 0:w] / k
    for x, y in d.get('screws', []):
        r = np.hypot(X - x, Y - y)
        a = np.clip((2.9 - r) * k, 0, 1)[..., None]
        shine = np.exp(-((X - x + .9) ** 2 + (Y - y + 1.1) ** 2) / .6)[..., None]
        img += (np.array([15., 14, 18]) + 90 * shine - img) * a
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))


def ready_file(J, n):
    """the picture n of "painted", drawn now if these numbers have none yet"""
    d = J['painted'][n]
    k = ready.key({a: v for a, v in d.items() if a != 'out'}, (), ('paint_wall.py',))
    return os.path.join(ready.get(ready.folder(J['root'], d['out'], n, k), lambda new: paint(d).save(os.path.join(new, n + '.png'))), n + '.png')


if __name__ == '__main__':
    J = json.load(open(sys.argv[1], encoding='utf-8'))
    for n in J['painted']:
        if len(sys.argv) < 3 or n == sys.argv[2]:
            print(n, ready_file(J, n))
