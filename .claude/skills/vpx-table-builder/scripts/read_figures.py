"""Reads part positions out of a manual's playfield figures: switches, lamps, coils, flippers, posts, walls, each with a confidence.

    python -I -X utf8 read_figures.py --pdf <manual.pdf> --index <work>\\manual\\index.json --devices <set>.csv --out <work>\\manual-read

What it uses (manual_index.py finds the pages; no page number and no title is known here):
  switches  its outlines are the slots, target faces, inserts, pop caps and flippers. In most manuals it is a picture: then the switch, light
            and driver figures are laid over each other without their number boxes and the areas between the lines are followed
  lights, drivers  the numbers on them, lined up with the switch figure even when they are pictures
  rubbers   drawn without ramps and plastics (not in every manual): the posts at the ends of its leader lines, the walls, and what the
            switch figure hides
The numbers on the labels are checked against the device list; the device's name says what kind of part it is, the kind says what
outline to look for near the label. Every place has a confidence from 0 to 1 and says how it was found ("how").
Below 0.75 it needs a look. "label" = only where the number stands: the part is within about 2 inches of it.
Writes <out>\\places.json (draft_spec.py makes a spec of it), walls.png, and the four figures lined up at 1 px per unit beside the index
(pf_switches.png, pf_rubbers.png, ...; one that is there stays). Slow steps are kept in <out>\\cache; --fresh does them again.
Nothing cut from a manual goes into the repo. How well it does: check_figures.py against a finished spec; numbers in references/figures.md.
"""
import argparse
import csv
import json
import math
import os
import pickle
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np                                                                     # noqa: E402
from PIL import Image, ImageDraw                                                       # noqa: E402

import figure_align as FA                                                              # noqa: E402
import figure_devices as FD                                                            # noqa: E402
import figure_floor as FF                                                              # noqa: E402
import figure_labels as FL                                                             # noqa: E402
import figure_lines as FI                                                              # noqa: E402
import figure_parts as FP                                                              # noqa: E402
import figure_solid as FS                                                              # noqa: E402
import figure_trace as FT                                                              # noqa: E402
from new_title import COIL_RULES, SWITCH_RULES, WIDTH, rule                            # noqa: E402

M = 90            # margin round the table in the pictures
INCH = 47.0588    # VPX units
LOOK = 0.75       # below this a place needs a look
BESIDE = 14       # a number this far outside its insert's outline can as well mean something else (three manuals, 2026-12-22: nearer at 195 of 199 right
                  # inserts; 16 to 59 away at 4 of the 5 wrong ones that had looked sure)
BEHIND = 6.3      # a stand-up target's place lies this far behind its face (Elvira's targets, drawn faces against VPX's model)


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


# ---- what the game has ----

def playfield(path):
    """The device list's playfield rows. The cabinet, the CPU board and the topper have boards of their own; a board that has lamps
    but no switches or coils is not under the playfield either (speaker lights)."""
    with open(path, encoding='utf-8-sig', newline='') as f:
        rows = [r for r in csv.DictReader(f) if r['pinmame'].isdigit()]
    node = lambda r: r['address'].split('-')[0]
    boards = {node(r) for r in rows if r['kind'] in ('switch', 'coil')} - {'', '0', '1', '4', '12'}
    return [dict(r, number=int(r['pinmame']), name=r['name'].strip()) for r in rows
            if node(r) in boards and not (r['kind'] == 'lamp' and re.search(r'motor', r['name'], re.I)) and not re.search(r'flipper button', r['name'], re.I)]


COLOUR = re.compile(r'(.*?)[- ]+(R|G|B|RED|GRN|GREEN|BLU|BLUE)$', re.I)


def colours(rows):
    """Three-colour lamps: [[70, 71, 72], ...] from names that end in -R, -G, -B or -RED, -GRN, -BLU, or that a manual's narrow column
    cut off before the colour: three numbers in a row with one name that ends in a dash."""
    by = {}
    for r in rows:
        m = COLOUR.match(r['name'])
        if m:
            by.setdefault(m[1], []).append(r['number'])
        elif r['name'].endswith('-'):
            by.setdefault(r['name'], []).append(r['number'])
    return [sorted(v) for v in by.values() if len(v) == 3 and max(v) - min(v) == 2]


# ---- the pages ----

class Manual:
    def __init__(self, a):
        import fitz
        self.doc = fitz.open(a.pdf)
        self.out = a.out
        self.fresh = a.fresh
        os.makedirs(os.path.join(a.out, 'cache'), exist_ok=True)
        self.key = '%d-%d' % (os.path.getsize(a.pdf), int(os.path.getmtime(a.pdf)))
        self.views = {k: v for k, v in json.load(open(a.index, encoding='utf-8'))['top_views'].items()}
        if a.frame:
            n, x0, y0, x1, y1 = a.frame
            self.ref = {'page': int(n), 'frame_pt': [x0, y0, x1, y1]}
        else:
            order = [self.views[k] for k in ('switches', 'rubbers', 'drivers', 'lights', 'assemblies_top') if self.views.get(k, {}).get('frame_pt')]
            order.sort(key=lambda v: not v['vector'])                    # a drawing if there is one
            if not order:
                raise SystemExit('manual_index.py found no figure''s frame: give one with --frame <page> <x0> <y0> <x1> <y1> (points)')
            self.ref = order[0]
        self.first = self.ref['page']
        for v in [self.ref] if a.frame or len(order) < 2 else order + order[:1]:         # the first again when none will do
            self.size_up(v)
            if any(self.onto(n) for n in ('switches', 'lights', 'drivers', 'rubbers') if n in self.views and self.views[n]['page'] != v['page']):
                break                      # one that no other figure lies over is no reference: the playfield from below, for example

    def size_up(self, ref):
        self.ref, f = ref, ref['frame_pt']
        self.width, self.height = WIDTH, round(WIDTH * (f[3] - f[1]) / (f[2] - f[0]))
        self.drawn = len(self.doc[self.ref['page'] - 1].get_drawings()) > 2000      # else a picture: figure_trace.py

    def keep(self, name, make):
        """The result of a slow step, kept in the work folder."""
        p = os.path.join(self.out, 'cache', name + '.pkl')
        if os.path.exists(p) and not (self.fresh and (name in self.fresh or 'all' in self.fresh)):
            with open(p, 'rb') as f:
                k, v = pickle.load(f)
            if k == self.key:
                return v
        t = time.time()
        v = make()
        with open(p, 'wb') as f:
            pickle.dump((self.key, v), f)
        print('  %s: %.0f s' % (name, time.time() - t), flush=True)
        return v

    def page(self, name):
        return self.doc[self.views[name]['page'] - 1]

    def onto(self, name):
        """The map from a page's points to table units: {'m': 2 x 3, ...}, or None when the figure doesn't fit the reference."""
        v = self.views.get(name)
        if not v:
            return None
        if v['page'] == self.ref['page']:
            x0, y0, x1, y1 = self.ref['frame_pt']
            k = self.width / (x1 - x0)
            return {'m': [[k, 0, -x0 * k], [0, k, -y0 * k]], 'miss': 0.0, 'tiles': None}

        def make():
            ref, off = FL.render(self.doc[self.ref['page'] - 1], self.ref['frame_pt'], self.width, 60)
            try:
                r = FA.align(ref, off, self.page(name), self.ref['frame_pt'])
            except ValueError as e:
                print('  %s: %s' % (name, e))
                return None
            return r if r['tiles'][0] >= 0.4 * r['tiles'][1] else None
        r = self.keep('align-' + name + ('' if self.ref['page'] == self.first else '-p%d' % self.ref['page']), make)
        return r if r and r['miss'] < 3 else None            # good ones miss by 0.4 to 0.8

    def ink(self, name):
        if self.views[name]['page'] == self.ref['page']:
            return FL.render(self.page(name), self.ref['frame_pt'], self.width, M)
        return FA.picture(self.page(name), self.onto(name)['m'], self.width, self.height, M)

    def clean(self, rows):
        """The switch, light and driver figures over each other without their number boxes: (ink, offset, how many show a pixel)."""
        def make():
            inks, labs = [], []
            for name, kind in (('switches', 'switch'), ('lights', 'lamp'), ('drivers', 'coil')):
                if self.onto(name):
                    inks.append(self.ink(name))
                    labs.append(self.labels(name, [r for r in rows if r['kind'] == kind]))
            h, w = (min(i[0].shape[a] for i in inks) for a in (0, 1))
            ink, n = FT.clean([(i[:h, :w], o) for i, o in inks], labs)
            return ink, inks[0][1], n
        return self.keep('clean', make)

    def shapes(self, rows):
        def make():
            if self.drawn:
                s = FI.read(self.doc[self.ref['page'] - 1], self.ref['frame_pt'], self.width)
            else:
                ink, off, _ = self.clean(rows)
                s = FT.trace(ink, off)
                s += FI.arcs(s, need=150)
            return [{k: getattr(s, k) for k in s.__slots__} for s in s]
        out = []
        for d in self.keep('shapes', make):
            s = FI.Shape(d['pts'], d['closed'], d['ids'])
            for k, v in d.items():
                setattr(s, k, v)
            out.append(s)
        return out

    def labels(self, name, rows):
        if not self.onto(name):
            return []

        def make():
            ink, off = self.ink(name)
            many = [r['number'] for r in rows if re.search(r'\bGI\b|flash|\(x\d\)', r['name'], re.I)]
            trough = [r['number'] for r in rows if re.match('trough', r['name'], re.I)]       # "15 21" in one box: those between are not printed
            return [{**l, 'x': l['x'] + off, 'y': l['y'] + off, 'box': [v + off for v in l['box']]} for l in FL.labels(ink, sorted({r['number'] for r in rows}), colours(rows), many, trough)]
        return self.keep('labels-' + name, make)


def callouts(page, m):
    """Coloured number boxes and their leader lines drawn over a figure: ([{'text', 'x', 'y', 'poly'}], [{'text', 'end', 'from', 'poly'}])."""
    T = lambda x, y: (m[0][0] * x + m[0][1] * y + m[0][2], m[1][0] * x + m[1][1] * y + m[1][2])
    words = page.get_text('words')
    box, lead = [], []
    for g in page.get_drawings():
        f, r = g['fill'], g['rect']
        if f and max(f) - min(f) > 0.5 and 8 < r.width < 45 and 6 < r.height < 24:
            t = ''.join(w[4] for w in words if r.x0 - 1 < (w[0] + w[2]) / 2 < r.x1 + 1 and r.y0 - 1 < (w[1] + w[3]) / 2 < r.y1 + 1)
            if re.fullmatch(r'\d{1,2}[A-Z]?', t):
                a, b = T(r.x0 - 1.2, r.y0 - 1.2), T(r.x1 + 1.2, r.y1 + 1.2)
                box.append({'text': t, 'x': (a[0] + b[0]) / 2, 'y': (a[1] + b[1]) / 2, 'rect': r, 'poly': [a, (b[0], a[1]), b, (a[0], b[1])]})
    for g in page.get_drawings():
        if len(g['items']) != 1 or g['items'][0][0] != 'l' or (g['width'] or 0) < 0.4 or g['color'] and max(g['color']) > 0.3:
            continue
        p, q = g['items'][0][1:3]
        for a, b in ((p, q), (q, p)):           # a at the box
            near = [c for c in box if c['rect'].x0 - 4 <= a.x <= c['rect'].x1 + 4 and c['rect'].y0 - 4 <= a.y <= c['rect'].y1 + 4]
            if near:
                A, B = np.array(T(a.x, a.y)), np.array(T(b.x, b.y))
                u = (B - A) / max(1e-6, dist(A, B))
                n = np.array([-u[1], u[0]]) * (g['width'] * 2 + 2.5)
                lead.append({'text': near[0]['text'], 'end': tuple(B), 'from': tuple(A), 'poly': [tuple(v) for v in (A + n, B + u * 3 + n, B + u * 3 - n, A - n)]})
                break
    return box, lead


def rings(page):
    """The o-ring table beside the rubber figure: {'1': (inner diameter in units or None, outer diameter or None)}."""
    rows = {}
    for w in page.get_text('words'):
        rows.setdefault(round((w[1] + w[3]) / 6), []).append(w)
    head = {}
    out = {}
    for k in sorted(rows):
        ws = sorted(rows[k])
        for w in ws:
            if w[4].strip('()') in ('ID', 'OD') and w[4].startswith('('):
                head[w[4].strip('()')] = w[0]
        sizes = [(w[0], w[4]) for w in ws if re.fullmatch(r'(\d+-)?\d+(/\d+)?["”]', w[4])]
        if len(ws) >= 4 and re.fullmatch(r'\d{1,2}', ws[0][4]) and sizes and head:
            x, t = sizes[0]
            t = t.rstrip('"”')
            v = sum(int(q.split('/')[0]) / int((q + '/1').split('/')[1]) for q in t.split('-'))
            which = min(head, key=lambda h: abs(head[h] - x))
            out.setdefault(ws[0][4], (v * INCH, None) if which == 'ID' else (None, v * INCH))
    return out


# ---- pairing labels with outlines ----

def pair(labels, things, cost, limit):
    """Which thing each label belongs to, all at once: [(index or None, cost, how much worse its next best is)]."""
    if not labels:
        return []
    c = np.array([[cost(l, t) for t in things] + [limit] * len(labels) for l in labels], float)
    c = np.minimum(c, 1e5)
    got = FP.assign(c)
    out = []
    for i, j in enumerate(got):
        rest = np.sort(np.delete(c[i, :len(things)], j) if j < len(things) else c[i, :len(things)])
        out.append((int(j) if j < len(things) and c[i, j] < limit else None, float(c[i, j]), float(rest[0] - c[i, j]) if len(rest) else 99.0))
    return out


def beside(l, s):
    """How far a number's middle lies outside an outline (0: on it)."""
    x, y = l['x'], l['y']
    if s['form'] == 'circle' or 'pts' not in s:
        if s['form'] == 'circle':
            return max(0.0, dist((x, y), (s['x'], s['y'])) - s['r'])
        return math.hypot(max(0.0, abs(x - s['x']) - s['w'] / 2), max(0.0, abs(y - s['y']) - s['h'] / 2))
    a = np.asarray(s['pts'], float)
    b = np.roll(a, -1, 0)
    d = b - a
    k = np.clip((([x, y] - a) * d).sum(1) / np.maximum((d * d).sum(1), 1e-9), 0, 1)
    over = (a[:, 1] > y) != (b[:, 1] > y)
    cross = a[:, 0] + (y - a[:, 1]) * d[:, 0] / np.where(over, d[:, 1], 1)
    return 0.0 if (over & (x < cross)).sum() % 2 else float(np.hypot(*(a + k[:, None] * d - [x, y]).T).min())


def sure(base, margin, score=1.0):
    """A confidence: what the outline is worth, less when another one is nearly as close or the number was hard to read."""
    v = base - (0.2 if margin < 6 else 0.1 if margin < 14 else 0)
    if score < 0.75:
        v -= 0.15
    return round(max(0.05, v), 2)


class Sheet:
    """A figure in table units, 1 px per unit, and questions to it: is this outline drawn there? gray: the picture; strong: its lines;
    hidden: what a number box covers; grey: the shade of bare wood (paper on a line drawing)."""
    ok = False

    def paint(self, polys):
        im = Image.new('L', self.gray.shape[::-1], 0)
        d = ImageDraw.Draw(im)
        for p in polys:
            d.polygon([(x - self.off, y - self.off) for x, y in p], fill=255)
        return np.asarray(im) > 0

    def at(self, mask, pts):
        q = np.rint(np.asarray(pts, float) - self.off).astype(int)
        ok = (q[:, 0] >= 0) & (q[:, 1] >= 0) & (q[:, 0] < mask.shape[1]) & (q[:, 1] < mask.shape[0])
        out = np.zeros(len(q), mask.dtype)
        out[ok] = mask[q[ok, 1], q[ok, 0]]
        return out

    def drawn(self, pts):
        """Share of an outline's points that are lines on this figure too, or None when a number box covers most of it."""
        h = self.at(self.hidden, pts)
        if h.mean() > 0.6:
            return None
        return float(self.at(self.strong, np.asarray(pts)[~h]).mean())


class Rubber(Sheet):
    """The rubber figure: no number boxes but a few callouts, and on most manuals no ramps and plastics."""
    def __init__(self, man):
        self.ok = bool(man.onto('rubbers'))
        if not self.ok:
            return
        m = man.onto('rubbers')['m']
        self.rgb, self.off = FA.picture(man.page('rubbers'), m, man.width, man.height, 60, True)
        self.box, self.lead = callouts(man.page('rubbers'), m)
        self.gray = np.asarray(Image.fromarray(self.rgb).convert('L'))
        self.hidden = self.paint([c['poly'] for c in self.box + self.lead])
        g = FS.gradient(self.gray)[2]
        self.strong = np.asarray(Image.fromarray((g > 7).astype(np.uint8) * 255).filter(FS.ImageFilter.MaxFilter(3))) > 0
        # three ways Stern draws it: shaded in greys, lines on white paper, or a coloured view on wood grain (with ramps and plastics)
        a = self.rgb[-self.off:-self.off + man.height, -self.off:-self.off + man.width].reshape(-1, 3)
        a = a[~self.hidden[-self.off:-self.off + man.height, -self.off:-self.off + man.width].ravel()].astype(int)
        q = a // 12
        q = q[:, 0] * 484 + q[:, 1] * 22 + q[:, 2]
        self.wood = np.median(a[q == np.bincount(q[(a.min(1) < 250)]).argmax()], 0) if (a.min(1) < 250).any() else np.array([255.0] * 3)
        self.style = 'lines' if (a.min(1) > 247).mean() > 0.5 else 'colour' if self.wood.max() - self.wood.min() > 25 else 'grey'
        self.light = self.rgb.max(2) if self.style == 'colour' else self.gray       # how light a thing is: a blue insert is light, a black post isn't


class Clean(Sheet):
    """The switch figure without its number boxes, when it is a picture (Manual.clean)."""
    def __init__(self, man, rows):
        self.ok = not man.drawn
        if not self.ok:
            return
        self.ink, self.off, n = man.clean(rows)
        self.gray = (255 * (1 - np.clip(self.ink, 0, 1))).astype(np.uint8)
        self.hidden, self.grey = n == 0, 255
        self.strong = np.asarray(Image.fromarray((self.ink > 0.2).astype(np.uint8) * 255).filter(FS.ImageFilter.MaxFilter(3))) > 0


def stadium(x, y, rot, length=FP.SLOT, w=8.8, n=22):
    """Points on a slot's outline."""
    t = math.radians(rot)
    u, v = np.array([math.cos(t), math.sin(t)]), np.array([-math.sin(t), math.cos(t)])
    s = np.linspace(-(length - w) / 2, (length - w) / 2, n)
    a = np.radians(np.arange(-75, 76, 30))
    side = [u * k + v * e * w / 2 for k in s for e in (1, -1)]
    end = [u * e * ((length - w) / 2 + w / 2 * math.cos(k)) + v * w / 2 * math.sin(k) for k in a for e in (1, -1)]
    return np.array(side + end) + [x, y]


def slot_on(rub, x, y, rot):
    """How plainly the rubber figure shows a slot here: its outline is a line, a line's width outside there is none."""
    a, b = rub.drawn(stadium(x, y, rot)), rub.drawn(stadium(x, y, rot, FP.SLOT + 11, 19.8))
    return None if a is None or b is None else a - 0.6 * b


def slots_on(rub, man):
    """Every rollover slot the rubber figure shows: its outline, no line a little outside it, bare wood round it. [{'x', 'y', 'rot', 'proof'}]"""
    st, edge = 3, 56
    o = 39 if rub.off <= -39 else 0                # an outlane's slot lies closer to the side than the search window's half width
    s = rub.strong[-rub.off - o:-rub.off + man.height, -rub.off - o:-rub.off + man.width + o].astype(np.float32)
    H, W = s.shape
    found = []
    for rot in range(0, 180, 6):
        tot = np.zeros((len(range(edge, H - edge, st)), len(range(edge, W - edge, st))), np.float32)
        for pts, k in ((stadium(0, 0, rot, n=12), 1.0), (stadium(0, 0, rot, FP.SLOT + 11, 19.8, n=12), -0.6)):
            for dx, dy in np.rint(pts).astype(int):
                tot += k / len(pts) * s[edge + dy:H - edge + dy:st, edge + dx:W - edge + dx:st]
        top = tot > 0.5                                  # only the best place of its neighbourhood
        big = np.pad(tot, 2, constant_values=-9)
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                if dx or dy:
                    n = big[2 + dy:2 + dy + tot.shape[0], 2 + dx:2 + dx + tot.shape[1]]
                    top &= tot >= n if (dy, dx) > (0, 0) else tot > n
        ys, xs = np.nonzero(top)
        found += [(float(tot[y, x]), int(x * st + edge - o), int(y * st + edge - o), rot) for y, x in zip(ys, xs)]
    move = np.array([[dx, dy] for dx in (-3, -1.5, 0, 1.5, 3) for dy in (-3, -1.5, 0, 1.5, 3)])

    def alone(x, y, rot, wood, on):
        """Bare wood round it, and its long sides don't run on past the ends, as a rail's or a leader line's do."""
        ring = stadium(x, y, rot, FP.SLOT + 18, 26)
        bare = (np.abs(rub.at(rub.gray, ring).astype(int) - rub.grey) < 9)[~rub.at(rub.hidden, ring)]
        c, u = np.array([x, y]), np.array([math.cos(math.radians(rot)), math.sin(math.radians(rot))])
        w = np.array([-u[1], u[0]]) * 4.4
        past = rub.at(rub.strong, [c + e * u * (FP.SLOT / 2 + k) + f * w for e in (1, -1) for f in (1, -1) for k in (4, 5, 6, 7)])
        return len(bare) and bare.mean() > wood and past[:8].mean() < on and past[8:].mean() < on and rub.at(rub.hidden, stadium(x, y, rot)).mean() < 0.3
    out, tried = [], []
    for v, x, y, rot in sorted(found, reverse=True):
        if any(abs(x - q[0]) + abs(y - q[1]) < 7 and rot == q[2] for q in tried) or any(dist((x, y), (q['x'], q['y'])) < 14 for q in out) or not alone(x, y, rot, 0.55, 0.9):
            continue
        tried.append((x, y, rot))
        if len(tried) > 400:         # a slot is among the best
            break
        best = (0.0, x, y, rot)
        for by, turn in ((move, range(-5, 6)), (move / 3, range(-2, 3))):       # then once more, finer, round the best place
            _, x, y, rot = best
            for r in (rot + d for d in turn):
                f = lambda q: rub.at(rub.strong, (by[:, None] + [x, y] + q[None]).reshape(-1, 2)).reshape(len(by), -1).mean(1)
                v = f(stadium(0, 0, r)) - 0.6 * f(stadium(0, 0, r, FP.SLOT + 11, 19.8))
                i = int(np.argmax(v))
                if v[i] > best[0]:
                    best = (float(v[i]), x + by[i, 0], y + by[i, 1], r)
            if best[0] < 0.7:
                break
        v, x, y, rot = best
        if v > 0.85 and alone(x, y, rot, 0.75, 0.7):
            out.append({'x': float(x), 'y': float(y), 'rot': float(rot % 180), 'proof': float(v)})
    return out


def fronts(sheet, labels, mid, reach=80):
    """The front of a target on a picture: a straight dark edge as long as a target is wide, ending at both ends, something close behind
    it, bare wood before it. Targets face the player, or at least the middle of the table (mid). [(label, {'x', 'y', 'nx', 'ny' (towards the wood), 'w', 'base', 'more'})], no two labels on one front."""
    ink = np.clip(1 - sheet.gray / 255.0, 0, 1).astype(np.float32)

    def look(cx, cy, deg, w, along):
        """Scores for many centres at one direction and width."""
        t = math.radians(deg)
        n, u = np.array([math.cos(t), math.sin(t)]), np.array([-math.sin(t), math.cos(t)])
        s = np.linspace(-w / 2 + 2, w / 2 - 2, along)

        def band(k, s=s):
            q = np.stack([cx, cy], -1)[:, None] + n * k + u * s[:, None]
            return sheet.at(ink, q.reshape(-1, 2)).reshape(len(cx), -1)
        edge = np.maximum(band(0), 0.9 * band(-1))
        line = np.minimum(edge, 0.5).mean(1) / 0.5
        gaps = (edge < 0.15).mean(1)
        wood = np.mean([(band(k) > 0.2).mean(1) for k in (4, 6, 8, 11)], 0)
        back = np.max([np.minimum(band(k), 0.4).mean(1) for k in (-3, -4, -5, -6, -7, -8)], 0) / 0.4
        past = np.array([-w / 2 - 7, -w / 2 - 5, w / 2 + 5, w / 2 + 7])
        ends = (np.maximum(band(0, past), band(-1, past)) > 0.25).mean(1)
        to = np.stack([mid[0] - cx, mid[1] - cy], -1)
        faces = to @ n / np.maximum(np.hypot(*to.T), 1)
        return line + 0.35 * np.minimum(back, 0.8) - 1.2 * gaps - 1.6 * wood - 0.5 * ends + 0.25 * np.minimum(faces, 0.5)
    found = []
    for i, l in enumerate(labels):
        g = np.arange(-reach, reach + 1, 2.0)
        X, Y = np.meshgrid(l['x'] + g, l['y'] + g)
        cx, cy = X.ravel(), Y.ravel()
        near = np.hypot(cx - l['x'], cy - l['y'])
        dark = sheet.at(np.asarray(Image.fromarray((ink > 0.25).astype(np.uint8) * 255).filter(FS.ImageFilter.MaxFilter(3))) > 0, np.stack([cx, cy], 1))
        ok = dark & (near < reach)
        cx, cy, near = cx[ok], cy[ok], near[ok]
        if not len(cx):
            continue
        best = []
        for w in (30.5, 44, 58):
            for deg in range(-18, 205, 6):          # 90 is down the table
                v = look(cx, cy, deg, w, 13)
                for j in np.argsort(-v)[:3]:
                    if v[j] > 0.45:
                        best.append((float(v[j]) - 0.004 * near[j], float(cx[j]), float(cy[j]), deg, w))
        best.sort(reverse=True)
        fine = []
        for v, x, y, deg, w in best[:12]:
            q = np.array([[x + a, y + b] for a in np.arange(-2, 2.1, 1) for b in np.arange(-2, 2.1, 1)])
            for e in range(deg - 5, deg + 6, 1):
                for ww in (w - 4, w - 2, w, w + 2, w + 4):
                    s = look(q[:, 0], q[:, 1], e, ww, 25) - 0.004 * np.hypot(q[:, 0] - l['x'], q[:, 1] - l['y']) + 0.004 * (ww - 44)
                    j = int(np.argmax(s))
                    fine.append((float(s[j]), float(q[j, 0]), float(q[j, 1]), e, ww))
        fine.sort(reverse=True)
        for v, x, y, deg, w in fine:
            if all(dist((x, y), (f['x'], f['y'])) > 9 for f in found if f['label'] == i):
                t = math.radians(deg)
                found.append({'label': i, 'v': v, 'x': x, 'y': y, 'nx': math.cos(t), 'ny': math.sin(t), 'w': w})
            if sum(f['label'] == i for f in found) >= 4:
                break
    # one front belongs to one label
    spots = []
    for f in sorted(found, key=lambda f: -f['v']):
        s = next((k for k, p in enumerate(spots) if dist((p['x'], p['y']), (f['x'], f['y'])) < 14), None)
        if s is None:
            spots.append(f)
            s = len(spots) - 1
        f['spot'] = s
    cost = lambda l, k: min((2 - f['v'] for f in found if labels[f['label']] is l and f['spot'] == k), default=9.0)
    out = []
    for l, (j, c, more) in zip(labels, pair(labels, range(len(spots)), cost, 1.55)):
        if j is not None:
            f = max((f for f in found if labels[f['label']] is l and f['spot'] == j), key=lambda f: f['v'])
            out.append((l, {**f, 'base': 0.7 if f['v'] > 0.85 else 0.55, 'more': 99 if more > 0.12 else 10 if more > 0.05 else 0}))
    return out


def brackets(rub):
    """Pops on a drawing of the bare playfield: Stern's bumper leaves two round holes 65 apart, its middle between them, and two screws 97
    apart 20 to one side. [(x, y)], the plainest first. (Sizes measured on the figure of Ghostbusters Pro, 2026-12-22.)"""
    maps = FS.rounds(rub.gray, range(7, 12))
    top = np.asarray(Image.fromarray(np.max(list(maps.values()), 0)).filter(FS.ImageFilter.MaxFilter(5)))
    holes = [(s, x + rub.off, y + rub.off) for s, x, y, r in FS.peaks({r: maps[r] for r in (8, 9, 10, 11)}, 0.4, 7)]
    found = []
    for i, (s, x, y) in enumerate(holes):
        for t, u, v in holes[i + 1:]:
            d = dist((x, y), (u, v))
            if abs(d - 65) > 3:
                continue
            m, e = np.array([(x + u) / 2, (y + v) / 2]), np.array([(u - x) / d, (v - y) / d])
            n = np.array([-e[1], e[0]])
            screws = max(float(rub.at(top, [m + 48.5 * e + k * n, m - 48.5 * e + k * n]).min()) for k in (20, -20))
            if screws > 0.3:
                found.append((s + t + 2 * screws, float(m[0]), float(m[1])))
    out = []
    for _, x, y in sorted(found, reverse=True):
        if all(dist((x, y), q) > 60 for q in out):
            out.append((x, y))
    return out


# ---- switches ----

def switches(man, rows, labels, shapes, rub, sheet, report):
    ink, seg = FP.Ink(shapes), FP.segments(shapes)
    names = {r['number']: r['name'] for r in rows}
    mid = (man.width / 2, 0.6 * man.height)
    slots = FP.slots(shapes, ink, seg)
    for s in slots:
        s['proof'] = slot_on(rub, s['x'], s['y'], s['rot']) if rub.ok else None
        # a half hidden slot: which way it goes on is a guess until the other figure shows it
        s['base'] = 0.95 if s['proof'] is not None and s['proof'] > 0.5 or s['whole'] else 0.6 if s['seen'] > 34 else 0.35
    if sheet.ok:                      # the switch figure is a picture: its slots by their look, both ends and the wood round them
        for q in slots_on(sheet, man):
            q['proof'] = slot_on(rub, q['x'], q['y'], q['rot']) if rub.ok else None
            slots.append({**q, 'length': FP.SLOT, 'whole': True, 'seen': FP.SLOT, 'base': 0.95 if q['proof'] is not None and q['proof'] > 0.5 else 0.8})
    if rub.ok:
        for q in slots_on(rub, man):
            if all(dist((q['x'], q['y']), (s['x'], s['y'])) > 12 for s in slots if s['base'] > 0.75):
                slots.append({**q, 'length': FP.SLOT, 'whole': True, 'seen': FP.SLOT, 'base': 0.7, 'rubber': True})       # a rail can look like one
    best = sorted(slots, key=lambda s: (-s['base'], -(s['proof'] or 0), -s['seen']))

    def same(s, o):
        """One slot found twice, shifted along itself. Two lanes side by side are 32 apart (Ghostbusters)."""
        t = math.radians(o['rot'])
        dx, dy = s['x'] - o['x'], s['y'] - o['y']
        return abs((s['rot'] - o['rot'] + 90) % 180 - 90) <= 6 and abs(dx * math.cos(t) + dy * math.sin(t)) < 70 and abs(dy * math.cos(t) - dx * math.sin(t)) < 16
    slots = [s for i, s in enumerate(best) if not any(same(s, o) for o in best[:i])]
    faces = FP.faces(seg)
    caps = [dict(c, src='switch figure') for c in FP.caps(shapes)]
    if rub.ok:
        for s, x, y, r in FS.peaks(FS.rounds(rub.gray, range(50, 63)), 0.45, 60):
            x, y = x + rub.off, y + rub.off
            if all(dist((x, y), (c['x'], c['y'])) > 12 for c in caps):
                caps.append({'x': float(x), 'y': float(y), 'r': float(r), 'span': 360 * min(1.0, s), 'src': 'rubber figure'})
    if sheet.ok:
        for s, x, y, r in FS.peaks(FS.rounds(sheet.gray, range(50, 63)), 0.45, 60):
            x, y = x + sheet.off, y + sheet.off
            if all(dist((x, y), (c['x'], c['y'])) > 12 for c in caps):
                caps.append({'x': float(x), 'y': float(y), 'r': float(r), 'span': 360 * min(1.0, s), 'src': 'switch figure'})
    single = [l for l in labels if len(l['numbers']) == 1]
    out, used = [], set()

    def add(l, n, part, x, y, conf, how, **more):
        out.append({'switch': n, 'name': names[n], 'part': part, 'x': round(x, 1), 'y': round(y, 1), 'conf': conf, 'how': how, 'label': [round(l['x'], 1), round(l['y'], 1)], 'read': l['score'], **more})
        used.add(n)
    kind = {}
    for l in single:
        n = l['numbers'][0]
        t, m, note = rule(names[n], SWITCH_RULES)
        kind[n] = 'light beam' if re.search(r'\bopto\b', names[n], re.I) and t.startswith('trigger') else t
    of = lambda *k: [l for l in single if kind[l['numbers'][0]] in k]

    # rollovers: the slot. Its number stands beside it or at one end
    def to_slot(l, s):
        u = np.array([math.cos(math.radians(s['rot'])), math.sin(math.radians(s['rot']))])
        v = np.array([l['x'] - s['x'], l['y'] - s['y']])
        end = v - u * np.clip(v @ u, -FP.SLOT / 2, FP.SLOT / 2)
        return min(math.hypot(*v), math.hypot(*end) + 30) + 60 * (0.95 - s['base'])
    ls = of('trigger') + [l for l in of('?') if not re.match('trough', names[l['numbers'][0]], re.I)]       # a name that says nothing, (P)KE: a slot close by does
    for l, (j, c, more) in zip(ls, pair(ls, slots, lambda l, s: to_slot(l, s) + (35 if kind[l['numbers'][0]] == '?' else 0), 105)):
        n = l['numbers'][0]
        s = slots[j] if j is not None else None
        if s:
            how = 'slot, on the rubber figure only' if s.get('rubber') else 'slot, whole' if s['whole'] and s['length'] > 74 else 'slot, one end hidden%s' % (', whole on the rubber figure' if s['base'] > 0.9 else '')
            add(l, n, 'trigger', s['x'], s['y'], sure(s['base'], more, l['score']), how, rot=round(s['rot'], 1))
    # stand-up targets: the face
    ls = of('target')
    if sheet.ok:
        for l, f in fronts(sheet, of('target', 'droptarget'), mid):
            add(l, l['numbers'][0], kind[l['numbers'][0]], f['x'] - f['nx'] * BEHIND, f['y'] - f['ny'] * BEHIND, sure(f['base'], f['more'], l['score']), 'front, a straight edge with bare wood before it',
                rot=round(math.degrees(math.atan2(-f['nx'], f['ny'])), 1), face=float(f['w']))
        ls = []
    for l, (j, c, more) in zip(ls, pair(ls, faces, lambda l, f: dist((l['x'], l['y']), (f['x'], f['y'])) + (0 if f['w'] < 50 else 12), 80)):
        if j is None:
            continue
        f = faces[j]
        t = math.radians(f['rot'])
        nx, ny = -math.sin(t), math.cos(t)
        if nx * (mid[0] - f['x']) + ny * (mid[1] - f['y']) < 0:
            nx, ny = -nx, -ny
        back = BEHIND - f['thick'] / 2
        add(l, l['numbers'][0], 'target', f['x'] - nx * back, f['y'] - ny * back, sure(0.9, more, l['score']), 'face, a thin double line', rot=round(math.degrees(math.atan2(-nx, ny)), 1), face=round(f['w'], 1))
    # pop bumpers: the cap
    ls = of('bumper')
    if ls and rub.ok and rub.style == 'lines':
        for x, y in brackets(rub):
            if any(dist((l['x'], l['y']), (x, y)) < 75 for l in ls) and all(dist((x, y), (c['x'], c['y'])) > 60 for c in caps):
                caps.append({'x': x, 'y': y, 'r': 57.0, 'span': 360, 'src': 'by its bracket\'s four holes on the rubber figure'})
    for fig, what in ((sheet, 'switch figure'), (rub, 'rubber figure')) if ls else ():         # one that is half under a plate: the best round thing near its number
        if fig.ok:
            size = [round(c['r']) for c in caps if c['span'] > 200]
            maps = FS.rounds(fig.gray, range(min(size) - 2, max(size) + 3) if size else range(50, 63))
            weak = [(s, x + fig.off, y + fig.off, r) for s, x, y, r in FS.peaks(maps, 0.2, 12)]
            free = [l for l in ls if all(dist((l['x'], l['y']), (c['x'], c['y'])) > 75 for c in caps)]
            for s, x, y, r in weak:                                         # the best first; two bumpers are never closer than their skirts
                l = next((l for l in free if dist((l['x'], l['y']), (x, y)) < 75), None)
                if l and all(dist((x, y), (c['x'], c['y'])) > 110 for c in caps):
                    free.remove(l)
                    caps.append({'x': float(x), 'y': float(y), 'r': float(r), 'span': 360 * s, 'src': what + ', the part of it that shows'})
    for l, (j, c, more) in zip(ls, pair(ls, caps, lambda l, q: dist((l['x'], l['y']), (q['x'], q['y'])), 150)):
        if j is not None:
            q = caps[j]
            add(l, l['numbers'][0], 'bumper', q['x'], q['y'], sure(0.95 if q['span'] > 200 else 0.75 if q['span'] > 160 else 0.6, 99, l['score']), 'round cap, %s' % q['src'], radius=round(q['r'] / 2, 1))
    # the rest: where the number stands
    for l in labels:
        for n in l['numbers']:
            if n in used or n not in names:
                continue
            t = kind.get(n) or rule(names[n], SWITCH_RULES)[0]
            part = {'wall (sling)': 'wall'}.get(t, t.split(' ')[0] if t.startswith(('trigger', 'kicker')) else t)
            many = len(l['numbers']) > 1
            add(l, n, part, l['x'], l['y'], 0.2 if many else 0.35, 'label%s' % (' %s, shared' % l['text'] if many else ''))
    report['slots'], report['faces'] = [{k: v for k, v in s.items() if k != 'proof'} for s in slots if s['base'] > 0.9], len(faces)
    lost = [r for r in rows if r['number'] not in used and not re.search(r'^trough', r['name'], re.I)]
    return out, slots, lost


# ---- lamps ----

def rim(s):
    if s['form'] == 'circle':
        a = np.arange(0, 2 * math.pi, 0.2)
        return np.stack([s['x'] + s['r'] * np.cos(a), s['y'] + s['r'] * np.sin(a)], 1)
    return FI.resample(s['pts'], 3)


def insert_places(man, shapes, rub, solid, slabels):
    """Every outline that can be an insert: from the switch figure, checked on the rubber figure, and the ones only that one shows."""
    out = []
    for s in FP.inserts(shapes, [(l['x'], l['y']) for l in slabels]):
        if not (0 <= s['x'] <= man.width and 0 <= s['y'] <= man.height) or not man.drawn and s['area'] < 530:
            continue                                       # on a picture the smallest round things are screws and studs (an insert's radius is 13 and up)
        s['on'] = None
        if rub.ok:
            p = rim(s)
            d = rub.drawn(p)
            if d is not None:
                c = np.array([s['x'], s['y']])
                inside = np.concatenate([c + (p - c) * k for k in (0.2, 0.45, 0.7)])
                v = rub.at(rub.light, inside)[~rub.at(rub.hidden, inside)]
                s['on'] = bool(d > (0.7 if rub.style != 'lines' else 0.6) and len(v) and np.percentile(v, 5) > 120)
                if rub.style == 'lines' and d > 0.4 and not s['on']:
                    s['on'] = None                         # thin lines get lost: half an outline is no proof against it
        if s['on'] is False and rub.style == 'colour' and s['whole']:
            s['on'] = None                                 # a coloured view has its ramps and plastics on: they hide inserts
        s['base'] = 0.95 if s['on'] else (0.7 if rub.ok else 0.8) if s['on'] is None and s['whole'] else 0.35 if s['on'] is None else 0.1    # 0.1: not in the wood
        s['from'] = 'switch figure' + (', and on the rubber figure' if s['on'] else '')
        out.append(s)
    if rub.ok:
        near = lambda s, k: dist((s['x'], s['y']), (k['x'], k['y'])) < max(9, 0.3 * min(s['w'], s['h'], k['w'], k['h']))
        better = [s for s in out if s['on'] or s['on'] is None and s['whole']]     # the drawing's own outline is exact: keep it
        disc = np.array([[k * math.cos(t), k * math.sin(t)] for k in (0, 0.3, 0.55, 0.75) for t in np.arange(0, 6.2, 0.5)])
        for s, x, y, r in FS.peaks(FS.rounds(rub.gray, range(12, 31)), 0.42, 12):
            x, y = float(x + rub.off), float(y + rub.off)
            v = rub.at(rub.light, disc * r + [x, y])[~rub.at(rub.hidden, disc * r + [x, y])].astype(float)
            if len(v) > 12 and np.percentile(v, 15) > 128 and np.abs(v - np.median(v)).mean() < 14:       # light and even inside: an insert. A post is dark, a screw has a cross
                n = {'x': x, 'y': y, 'form': 'circle', 'w': 2.0 * r, 'h': 2.0 * r, 'rot': 0.0, 'r': float(r), 'area': math.pi * r * r, 'base': 0.8 if s > 0.48 else 0.65, 'on': True, 'from': 'round, rubber figure only'}
                if not any(near(n, k) for k in better):
                    better.append(n)
                    out.append(n)
        for x, y, w, h, a, cx, cy in rub.items:
            f = a / (w * h)
            even = abs(w - h) < 6
            if rub.hidden[int(y - h / 2) - 2:int(y + h / 2) + 3, int(x - w / 2) - 2:int(x + w / 2) + 3].mean() > 0.02:
                continue                                                                  # cut in two by a leader line
            if min(w, h) >= 22 and f > 0.4 and (even or rub.style == 'colour' or not 0.68 < f < 0.88):             # round, a triangle or a square; an arrow at any angle when its colour tells it from a plate
                form = 'circle' if even and f < 0.88 else 'shape'
                n = {'x': cx + rub.off, 'y': cy + rub.off, 'form': form, 'w': w, 'h': h, 'rot': 0.0, 'r': (w + h) / 4 - 1.5, 'area': a, 'base': 0.8 if f < 0.88 else 0.45, 'on': True, 'from': 'rubber figure only'}     # a square may be a mere cut-out
                if not any(near(n, k) for k in better):
                    better.append(n)
                    out.append(n)
    return out

def lamps(man, rows, labels, inserts, sw):
    names = {r['number']: r['name'] for r in rows}
    out, used = [], set()
    pops = lambda n: rule(names[n], SWITCH_RULES)[0] == 'bumper' and len(names[n].split()) <= 4      # named like the bumper itself: the lamp in it
    kind = lambda l: 'gi' if re.search(r'\bG\.?I\b', names[l['numbers'][0]], re.I) else 'flash' if re.search(r'flash', names[l['numbers'][0]], re.I) or pops(l['numbers'][0]) else 'flood' if re.search(r'flood|spot', names[l['numbers'][0]], re.I) else 'insert'
    three = {tuple(g) for g in colours(rows)}
    ls = [l for l in labels if kind(l) == 'insert' and (len(l['numbers']) == 1 or tuple(l['numbers']) in three)]
    ink, off = man.ink('lights') if labels else (None, 0)
    flash = {id(l) for l in ls if FL.below(ink, [v - off for v in l['box']], 'FLASH')}       # printed under the number, though the name doesn't say so

    def far(l, s):
        d = dist((l['x'], l['y']), (s['x'], s['y']))
        if id(l) in flash and not (s['on'] and s['area'] > 1200 and d < 45):                   # a flasher under a dome or a plate has no outline in the wood
            return 1e4
        return d + 90 * (0.95 - s['base'])
    for l, (j, c, more) in zip(ls, pair(ls, inserts, far, 78)):
        if j is None:
            continue
        s = inserts[j]
        e = {'lamps': l['numbers'], 'name': COLOUR.sub(r'\1', names[l['numbers'][0]]).rstrip('- ') if len(l['numbers']) > 1 else names[l['numbers'][0]], 'part': 'insert', 'x': round(s['x'], 1), 'y': round(s['y'], 1), 'form': s['form'], 'size': [round(s['w'], 1), round(s['h'], 1)],
             'conf': sure(s['base'], more, l['score']), 'how': 'outline, ' + s['from'], 'label': [round(l['x'], 1), round(l['y'], 1)], 'read': l['score']}
        if s['form'] == 'circle':
            e['r'] = round(s['r'], 1)
        elif 'pts' in s:
            e['outline'] = [[round(float(v), 1) for v in q] for q in FS.simplify(np.asarray(s['pts'])[:-1], 0.6)]
        k = beside(l, s)
        if k > BESIDE:
            e['doubt'] = 0.25                                     # mirrored() takes it back when the other side is its mirror image
            e['conf'], e['how'] = round(max(0.05, e['conf'] - 0.25), 2), e['how'] + '; its number stands %.0f beside it' % k
        if id(l) in flash and e['conf'] > 0.6:
            e['conf'], e['how'] = 0.6, e['how'] + '; FLASH under its number: the lamp may stand on a plate above it'
        out.append(e)
        used |= {id(l)}
    for l in labels:
        if id(l) not in used:
            k = 'flash' if id(l) in flash else kind(l)
            many = len(l['numbers']) > 1 and tuple(l['numbers']) not in three
            out.append({'lamps': l['numbers'], 'name': names[l['numbers'][0]], 'part': k, 'x': round(l['x'], 1), 'y': round(l['y'], 1), 'conf': 0.2 if many else 0.6 if k == 'gi' else 0.35,
                        'how': 'label%s' % (' %s, shared' % l['text'] if many else ''), 'label': [round(l['x'], 1), round(l['y'], 1)], 'read': l['score']})
    for e in out:                      # a lamp in a pop bumper: the bumper's place
        s = next((s for s in sw if s['part'] == 'bumper' and s['name'].lower() == e['name'].lower() and s['conf'] > e['conf']), None)
        if s and e['part'] == 'flash':
            e.update(x=s['x'], y=s['y'], conf=s['conf'], how='the bumper of switch %d, same name' % s['switch'])
    one = {}                           # one lamp in three colours has one place, also when each colour has a number box of its own
    for e in out:
        m = COLOUR.match(names[e['lamps'][0]])
        if m and len(e['lamps']) == 1:
            one.setdefault(m[1], []).append(e)
    for v in one.values():
        if max(dist((a['x'], a['y']), (b['x'], b['y'])) for a in v for b in v) > 20:
            for e in v:
                if e['conf'] > 0.4:
                    e['conf'], e['how'] = 0.4, e['how'] + '; the same lamp\'s other colour was read elsewhere'
    seen = {n for l in labels for n in l['numbers']}
    return out, [r for r in rows if r['number'] not in seen]


# ---- left and right ----

def mirrored(man, places, mid, choices):
    """The lowest part of a playfield is its own mirror image: outlanes, return lanes and what lies in them. Where a LEFT and a RIGHT one
    are not, the doubtful one goes to a choice that is, or both are marked to look at. places: with 'name', 'x', 'y', 'conf'."""
    by = {}
    for p in places:
        m = re.match(r'(LEFT|RIGHT) (OUTLANE|INLANE|RETURN\b.*)$', p['name'], re.I)
        if m and p['conf'] >= 0.4:
            by.setdefault(m[2].upper(), {})[m[1].upper()] = p
    for pair_ in by.values():
        if len(pair_) < 2:
            continue
        a, b = pair_['LEFT'], pair_['RIGHT']
        off = dist((2 * mid - a['x'], a['y']), (b['x'], b['y']))
        if off < 14:
            for p in (a, b):
                if p.get('doubt'):
                    p['conf'], p['how'] = round(p['conf'] + p.pop('doubt'), 2), p['how'] + ', but it is the mirror image of the other side\'s'
            continue
        way = lambda p, c: dist(p['label'], (c['x'], c['y']))       # from its number
        best = None
        for p, q in ((a, b), (b, a)):              # p stays, q moves
            for c in choices:
                if dist((2 * mid - p['x'], p['y']), (c['x'], c['y'])) < 14:
                    v = way(p, p) + way(q, c) + 40 * (1 - p['conf']) + 40 * (0.95 - c['base'])
                    if best is None or v < best[0]:
                        best = (v, p, q, c)
        if best and best[1]['conf'] >= best[2]['conf'] - 0.2:
            _, p, q, c = best
            q.update(x=round(c['x'], 1), y=round(c['y'], 1), conf=round(min(p['conf'], 0.8), 2), how=q['how'] + '; moved to the mirror image of %s' % p['name'])
            for k in ('r', 'form', 'outline', 'size'):
                if k in q and k not in c:
                    q.pop(k)
            q.update({k: round(c[k], 1) for k in ('r',) if c.get(k)})
        else:
            for p in (a, b):
                p['conf'] = min(p['conf'], 0.6)
                p['how'] += '; not the mirror image of the other side'


# ---- coils ----

def coils(rows, labels, sw):
    names = {r['number']: r['name'] for r in rows}
    flat = lambda t: re.sub(r'[^a-z]', '', t.lower())
    by = {flat(s['name']): s for s in sw}
    out = []
    for l in labels:
        for n in l['numbers']:
            if n not in names:             # inside a range, but the game has no such coil
                continue
            e = {'coil': n, 'name': names[n], 'part': rule(names[n], COIL_RULES)[0], 'label': [round(l['x'], 1), round(l['y'], 1)], 'read': l['score']}
            s = by.get(flat(names[n]))
            if s and s['conf'] >= 0.5:
                e.update(x=s['x'], y=s['y'], conf=s['conf'], how='the part of switch %d, same name' % s['switch'])
            else:
                e.update(x=e['label'][0], y=e['label'][1], conf=0.35, how='label')
            out.append(e)
    seen = {e['coil'] for e in out}
    return out, [r for r in rows if r['number'] not in seen]


# ---- posts and rubbers ----

def discs(rub, least=6.3):
    """Posts on a line drawing: the only filled round things there, with their sleeves. Their middles, the darkest and thickest first: [(how thick, x, y)]."""
    g = np.where(rub.hidden, 255, rub.gray).astype(np.uint8)
    im = Image.fromarray(((g < 232) * 255).astype(np.uint8))
    d = FS.distance(np.asarray(im.filter(FS.ImageFilter.MaxFilter(5)).filter(FS.ImageFilter.MinFilter(5))) > 0, 22)       # the screw's cross and hole filled
    b = (255.0 - np.asarray(Image.fromarray(g).filter(FS.ImageFilter.GaussianBlur(4)))) / 130 + d / 12
    at = lambda x, y: d[np.clip(np.rint(y).astype(int), 0, d.shape[0] - 1), np.clip(np.rint(x).astype(int), 0, d.shape[1] - 1)]
    ys, xs = np.nonzero((d >= least) & (d <= 19))
    out = []
    turn = np.stack([np.cos(np.arange(0, math.pi, math.pi / 12)), np.sin(np.arange(0, math.pi, math.pi / 12))]) * 10
    for i in np.argsort(-b[ys, xs], kind='stable'):
        x, y = int(xs[i]), int(ys[i])
        if all(dist((x, y), (u, v)) > max(r, 8) + 8 for r, u, v in out) and (np.minimum(at(x + turn[0], y + turn[1]), at(x - turn[0], y - turn[1])) < d[y, x] - 2).all():
            # not beside a post, where its band's two lines run together, nor on a rail: that one goes on as thick to both sides
            out.append((float(d[max(0, y - 2):y + 3, max(0, x - 2):x + 3].max()), x, y))
    return [(r, x + rub.off, y + rub.off) for r, x, y in out]


def rubbers(man, rub, shapes):
    """Posts at the ends of the leader lines: single rings, and bands round two posts."""
    size = rings(man.page('rubbers'))
    maps, under = FS.rounds(rub.bare, range(5, 18), dark=True), FS.rounds(rub.gray, range(5, 18), dark=True)
    exact = np.max([np.maximum(maps[r], 0.9 * under[r]) for r in maps], 0)      # a post a leader line ends on
    top = np.max([maps[r] for r in maps], 0)
    big = np.argmax([maps[r] for r in maps], 0) + 5
    disc = np.array([[k * math.cos(t), k * math.sin(t)] for k in (6, 9, 12) for t in np.arange(0, 6.2, 0.4)])
    dark = rub.strong if rub.style == 'lines' else rub.bare < 135       # the band's own edge: thin and pale on a line drawing
    black = lambda x, y: 0.5 * float((rub.at(rub.bare, disc + [x, y]) < 125).mean())      # rubber is drawn black
    cand = []
    for q in FP.posts(shapes):          # the drawing's circles, exact, where the picture has something dark and round
        x, y = int(round(q['x'] - rub.off)), int(round(q['y'] - rub.off))
        if 3 <= x < top.shape[1] - 3 and 3 <= y < top.shape[0] - 3 and any(4.5 <= r <= 13 for r in q['r']):
            w = exact[y - 2:y + 3, x - 2:x + 3]
            i = np.unravel_index(int(np.argmax(w)), w.shape)
            if w.max() > 0.3:
                cand.append({'x': q['x'], 'y': q['y'], 'exact': True, 'score': float(w.max()) + black(q['x'], q['y']), 'r': int(big[y - 2 + i[0], x - 2 + i[1]]), 'from': 'circle on the switch figure'})
    for s, x, y, r in FS.peaks(maps, 0.36, 5):
        x, y = float(x + rub.off), float(y + rub.off)
        if all(dist((x, y), (c['x'], c['y'])) > 5 for c in cand):
            cand.append({'x': x, 'y': y, 'exact': False, 'score': s + black(x, y), 'r': r, 'from': 'round on the rubber figure'})
    if rub.style == 'lines':
        cand = [{'x': float(x), 'y': float(y), 'exact': False, 'score': min(1.0, r / 11), 'r': int(round(r)), 'from': 'filled disc on the rubber figure'} for r, x, y in discs(rub)]
    posts, bands, lost = [], [], []
    for l in rub.lead:
        if l['text'] not in size:
            continue
        inner, outer = size[l['text']]
        e, u = np.array(l['end']), np.subtract(l['end'], l['from'])
        u = u / math.hypot(*u)
        aim = e + u * 6
        if (inner or 0) < 0.6 * INCH:       # a small ring, or a sleeve given by its outside: one post
            c = sorted((dist(aim, (q['x'], q['y'])) - 6 * min(1, q['score']) + (0 if q['exact'] else 7), i) for i, q in enumerate(cand))
            c = [k for k in c if k[0] < 20]
            if not c:
                lost.append(l)
                continue
            q = cand[c[0][1]]
            margin = next((k[0] - c[0][0] for k in c[1:] if dist((q['x'], q['y']), (cand[k[1]]['x'], cand[k[1]]['y'])) > 9), 99)
            posts.append({'ring': l['text'], 'x': round(q['x'], 1), 'y': round(q['y'], 1), 'radius': round(max(5.5, q['r'] - 4.0), 1), 'conf': sure(0.9 if q['from'].startswith('circle') else 0.8, margin * 2), 'how': 'end of leader line %s, %s' % (l['text'], q['from'])})
            continue
        want = (1.45 * math.pi * inner - 2 * math.pi * 10.7) / 2      # a ring is stretched to about 1.45 times its length (Elvira: 1.4 to 1.55)
        best = []
        for i, a in enumerate(cand):
            if dist(e, (a['x'], a['y'])) > want + 25:
                continue
            for b in cand[i + 1:]:
                D = dist((a['x'], a['y']), (b['x'], b['y']))
                if abs(D - want) > 0.34 * want + 4:
                    continue
                w = np.array([b['x'] - a['x'], b['y'] - a['y']]) / D
                v = e - [a['x'], a['y']]
                along, side = float(v @ w), abs(float(v[0] * w[1] - v[1] * w[0]))
                if rub.style == 'lines':                    # the line may end at the band's round end: the posts are few and certain here
                    side = math.hypot(side, max(0.0, -along, along - D))
                    along = min(max(along, 0.0), D)
                if not -4 < along < D + 4 or side > 19:
                    continue
                # the band itself: a black line along one side at least (the other may lie under a plate)
                n, t = np.array([-w[1], w[0]]), np.linspace(0.15, 0.85, 15)[:, None] * D * w + [a['x'], a['y']]
                line = sorted(float(np.max([rub.at(dark, t + s * o * n) for o in range(8, 16)], 0).mean()) for s in (1, -1))
                best.append((min(1, a['score']) + min(1, b['score']) - 1.2 * abs(D - want) / want - 0.02 * abs(side - 10) + 1.2 * line[1] + 0.6 * line[0] + sum(0.4 if q['exact'] else -0.3 if q['r'] < 8 else 0 for q in (a, b)), a, b))
        if not best:
            lost.append(l)
            continue
        best.sort(key=lambda t: -t[0])
        s, a, b = best[0]
        other = next((t[0] for t in best[1:] if max(dist((p['x'], p['y']), (q['x'], q['y'])) for p, q in ((t[1], a), (t[2], b))) > 9), -9)
        conf = sure(0.7 if rub.style == 'lines' else 0.85, 99 if s - other > 0.25 else 10 if s - other > 0.1 else 0)
        for q in (a, b):
            posts.append({'ring': l['text'], 'x': round(q['x'], 1), 'y': round(q['y'], 1), 'radius': round(max(5.5, min(q['r'], 13) - 4.0), 1), 'conf': conf, 'how': 'one of two posts in band %s, %s' % (l['text'], q['from'])})
        bands.append({'ring': l['text'], 'posts': [[round(q['x'], 1), round(q['y'], 1)] for q in (a, b)], 'conf': conf, 'how': 'leader line %s' % l['text']})
    for i, b in enumerate(bands):                # a post carries one band: where two meet, one of them is on the wrong post
        if any(dist(p, q) < 9 for k, o in enumerate(bands) if k != i for p in b['posts'] for q in o['posts']):
            for q in [b] + [p for p in posts if 'band' in p['how'] and any(dist((p['x'], p['y']), e) < 1 for e in b['posts'])]:
                q['conf'] = min(q['conf'], 0.6)
    keep = []
    for p in sorted(posts, key=lambda p: -p['conf']):
        if all(dist((p['x'], p['y']), (k['x'], k['y'])) > 4 for k in keep):
            keep.append(p)
    return keep, bands, lost


# ---- walls ----

def base_solid(man, rub, sheet=Sheet()):
    """What stands on the rubber figure's wood, before the flat things are taken out. Nothing under its number boxes."""
    inner = np.zeros(rub.gray.shape, bool)
    inner[-rub.off:-rub.off + man.height, -rub.off:-rub.off + man.width] = True
    if rub.style == 'colour':
        grey = int(np.dot(rub.wood, (0.299, 0.587, 0.114)))
        far = np.sqrt(((rub.rgb.astype(np.float32) - rub.wood.astype(np.float32)) ** 2).sum(2))
        s = FS.standing(255 - np.minimum(far, 255), 255, line=90, darker=48) & ~rub.hidden
        if sheet.ok:                   # wire ramps cross over the lanes: thin things count only where the switch figure has a line too
            m = Image.fromarray(s.astype(np.uint8) * 255)
            wide = np.asarray(m.filter(FS.ImageFilter.MinFilter(13)).filter(FS.ImageFilter.MaxFilter(17))) > 0
            line = np.zeros(s.shape, bool)
            dy, dx = rub.off - sheet.off, rub.off - sheet.off
            v = np.asarray(Image.fromarray((sheet.ink > 0.2).astype(np.uint8) * 255).filter(FS.ImageFilter.MaxFilter(7))) > 0
            v = v[max(0, dy):, max(0, dx):][:s.shape[0], :s.shape[1]]
            line[:v.shape[0], :v.shape[1]] = v
            s &= wide | line
    else:
        grey = 255 if rub.style == 'lines' else FS.wood(rub.gray, inner & ~rub.hidden)
        s = FS.standing(rub.gray, grey) & ~rub.hidden
    s[~inner] = True
    rub.grey = grey
    rub.flat, rub.items = FS.flat_things(rub.light, s)
    more, items = FS.windows(rub.gray, grey) if rub.style != 'lines' else (np.zeros_like(s), [])
    rub.flat |= more & inner
    rub.items += items
    # the same picture without what is drawn over it, to look for posts
    rub.bare = np.where(rub.hidden, grey, rub.gray).astype(np.uint8)
    return s, inner, grey


def apron(rub, sheet, flips, ln):
    """A line drawing of the bare playfield has no apron: its upper edge from the switch figure, and everything below it solid. The edge is
    its own mirror image, so what a number box hides on one side is taken from the other."""
    m = sheet.ink > 0.2
    thick = Image.fromarray((sheet.ink > 0.25).astype(np.uint8) * 255).filter(FS.ImageFilter.MinFilter(5)).filter(FS.ImageFilter.MaxFilter(13))
    m &= ~(np.asarray(thick) > 0)              # the heavy frame round the trough's numbers
    if ln:                                     # the plunger's groove is no edge
        m[:, int(ln[0] - 3 - sheet.off):] = False
    piv = max(f['y'] for f in flips)
    lab, ps = FS.pieces(m, 40)
    wide = {n for n, a, b, c, d, _ in ps if c - a > 250}
    mid = lab[int(piv + 60 - sheet.off):, int((flips[0]['x'] + flips[-1]['x']) / 2 - sheet.off)]
    first = next((n for n in mid if n in wide), None)       # the first long line below the drain: the lowest stretch of the edge, and what hangs on it
    if first is None:
        return np.zeros(rub.gray.shape, bool)
    m = lab == first
    x = np.arange(m.shape[1]) + sheet.off
    from_ = np.where((x > flips[0]['x'] - 50) & (x < flips[-1]['x'] + 50), piv + 15, piv - 70)      # the guides end at the pivots
    m &= np.arange(m.shape[0])[:, None] + sheet.off >= from_[None]
    top = np.where(m.any(0), m.argmax(0) + sheet.off, 9e9)
    mirror = np.rint(flips[0]['x'] + flips[-1]['x'] - x - sheet.off).astype(int)
    ok = (mirror >= 0) & (mirror < len(top))
    top = np.minimum(top, np.where(ok, top[np.clip(mirror, 0, len(top) - 1)], 9e9))
    inside = (x >= 2) & (x <= (ln[0] if ln else 2 * flips[-1]['x']))
    known = inside & (top < 9e9)
    if known.sum() < 200:
        return np.zeros(rub.gray.shape, bool)
    top = np.interp(x, x[known], top[known])
    top = np.median([np.roll(top, k) for k in range(-9, 10)], 0)
    y, u = np.arange(rub.gray.shape[0])[:, None] + rub.off, np.arange(rub.gray.shape[1]) + rub.off
    return (y >= np.interp(u, x, top)[None]) & (u >= 0) & (u <= x[inside][-1])


def lane(man, shapes, sheet, x, y):
    """The shooter lane: the nearest long upright line on each side of the place where the ball rests: (left, right, how far up)."""
    if sheet.ok:
        a, b = int(max(0, y - 600) - sheet.off), int(y - 40 - sheet.off)
        c = (np.asarray(Image.fromarray((sheet.ink > 0.18).astype(np.uint8) * 255).filter(FS.ImageFilter.MaxFilter(3))) > 0)[a:b].mean(0)
        out = []
        for sign in (-1, 1):
            k = [int(x - sheet.off) + sign * d for d in range(4, 60)]
            out.append([i + 0.5 * sign + sheet.off for i in k if 1 <= i < len(c) - 1 and c[i] > 0.62 and c[i] >= c[i - 1:i + 2].max()])
        wide = [(abs(r - l - 55), l, r) for l in out[0] for r in out[1] if 50 <= r - l <= 66]       # a ball is 50 across
        return (float(min(wide)[1]), float(min(wide)[2]), float(max(0, y - 600))) if wide else None
    seg = FP.segments(shapes, 40)
    up = seg[np.abs(seg[:, 0] - seg[:, 2]) < 0.8]
    top, low, at = np.minimum(up[:, 1], up[:, 3]), np.maximum(up[:, 1], up[:, 3]), (up[:, 0] + up[:, 2]) / 2
    sides = []
    for sign in (-1, 1):
        by = {}
        for a, t, b in zip(at, top, low):
            if 20 < sign * (a - x) < 48 and b > y - 700 and t < y:
                k = round(a)
                by.setdefault(k, []).append((t, b, a))
        long = [(sign * (np.mean([q[2] for q in v]) - x), float(np.mean([q[2] for q in v])), min(q[0] for q in v)) for v in by.values() if sum(q[1] - q[0] for q in v) > 250]
        sides.append(min(long) if long else None)
    return None if None in sides else (sides[0][1], sides[1][1], max(sides[0][2], sides[1][2]))


def walls(man, rub, solid, inner, shapes, sheet, slots, lit, seeds, flips, posts, bands, lanes, pops, devices=()):
    """Closed outlines of everything a ball can't cover, from the rubber figure, moved onto the switch figure's lines."""
    clear = []
    for s in lit:
        if s['form'] == 'circle' or 'pts' in s:
            p, c = rim(s), np.array([s['x'], s['y']])
            v = p - c
            clear.append([tuple(q) for q in c + v * (1 + 3.5 / np.maximum(np.hypot(*v.T), 1))[:, None]])
    clear += [[tuple(q) for q in FI.hull(stadium(s['x'], s['y'], s['rot'], FP.SLOT + 11, 20))] for s in slots]
    clear += devices                   # spinners, holes, drop targets, gates: a ball gets through, in or on them
    way = lambda f: np.array([math.sin(math.radians(f['angle'])), -math.cos(math.radians(f['angle']))])
    for f in flips:                     # a part of its own, not a wall
        c, u = np.array([f['x'], f['y']]), way(f)
        clear.append([tuple(q) for q in FI.hull(np.array([c + r * np.array([math.cos(t), math.sin(t)]) + u * k for k, r in ((0, f['r1'] + 10), (f['length'], f['r2'] + 9)) for t in np.arange(0, 6.3, 0.3)]))])
    flat = rub.paint(clear) | rub.flat
    solid = FS.beside(solid & ~flat, rub.hidden & ~flat)
    solid[~inner] = True
    r = FS.walls(solid, inner, rub.light, rub.off, seeds, lanes, pops)
    lines = FS.Lines([] if sheet.ok else shapes, man.width, man.height, {id(s) for s in shapes if FP.label_box(s)}, (sheet.ink, sheet.off) if sheet.ok else None)
    inside = lambda q: ~rub.at(r['reach'], q)
    out = []
    for o in r['outlines']:
        p, share = FS.snap(o['pts'], lines, inside)
        p = np.clip(p, [0, 0], [man.width, man.height])
        q = FI.resample(np.vstack([p, p[:1]]), 4)
        what = None
        for b in bands:
            a, e = np.array(b['posts'])
            t = np.clip((q - a) @ (e - a) / max(1.0, float((e - a) @ (e - a))), 0, 1)
            if np.hypot(*(q - (a + t[:, None] * (e - a))).T).max() < 21:
                what = 'rubber band'
        if any(np.hypot(*(q - [k['x'], k['y']]).T).max() < k['radius'] + 16 for k in posts):
            what = 'post'
        out.append({**o, 'pts': p.tolist(), 'what': what, 'conf': round(0.45 + 0.4 * share, 2), 'drawn': round(share, 2), 'how': 'what a ball can\'t cover on the rubber figure'})
    return out, r


REST = 92         # a ball on the plunger's tip lies this far above the table's lower edge (stroke 80, gen_table.py's plunger; Elvira M6)
BUILD = 0.5       # from this confidence on draft_spec.py builds a part


def floor(man, outl, sw, posts, bands, sl, flips, ln, drains):
    """figure_floor.Floor with everything draft_spec.py will build round the read walls, so that both see the same table."""
    sw = [s for s in sw if s['conf'] >= BUILD and s['part'] in ('trigger', 'target', 'droptarget', 'bumper', 'spinner', 'kicker') and not (ln and re.fullmatch('shooter lane', s['name'], re.I))]
    name = lambda s: '%d (%s)' % (s['switch'], s['name'])
    hard = [('poly', s['points']) for s in sl]
    hard += [('bar', (p['x'], p['y']), (p['x'], p['y']), p['radius'] + (0 if 'band' in p['how'] else 4)) for p in posts]
    hard += [('bar', *b['posts'], 13) for b in bands]
    for s in sw:
        if s['part'] in ('target', 'droptarget'):
            a, w = math.radians(s['rot']), (s['face'] + (2.9 if s['face'] > 40 else 0)) / 2
            hard.append(('bar', (s['x'] - w * math.cos(a), s['y'] - w * math.sin(a)), (s['x'] + w * math.cos(a), s['y'] + w * math.sin(a)), 3))
    near = {'trigger': lambda s: 18, 'spinner': lambda s: 30, 'kicker': lambda s: 20, 'target': lambda s: 39, 'droptarget': lambda s: 39, 'bumper': lambda s: 33 + s.get('radius', 28.5)}
    marks = [(s['x'], s['y'], near[s['part']](s), name(s)) for s in sw]
    exits = [tuple(p) for p in [drains.get('drain')] + drains.get('out', []) if p] + [(s['x'], s['y']) for s in sw if s['part'] == 'kicker']
    if ln:
        x, y = (ln[0] + ln[1]) / 2, man.height - REST
        marks.append((x, y, 18, 'the shooter lane'))
        exits += [(x, y), (x, y - 55)]
    a, b = flips[0], flips[-1]
    return FF.Floor(man.width, man.height, outl, hard, marks, [(s['x'], s['y'], name(s)) for s in sw if s['part'] == 'trigger'],
                    [(s['x'], s['y']) for s in sw if s['part'] in ('target', 'droptarget')], [(s['x'], s['y'], s.get('radius', 28.5)) for s in sw if s['part'] == 'bumper'],
                    exits, ((a['x'] + b['x']) / 2, a['y'] - 276), [(s['x'], s['y'], name(s)) for s in sw if s['part'] == 'kicker'], ln[0] if ln else None)


def plate_at(sheet, l):
    """The plate a number stands on, on a picture: the white area with a line all round it that fills most of the number's box."""
    q = [int(v - sheet.off) for v in l]
    X0, Y0 = max(0, q[0] - 200), max(0, q[1] - 340)
    lab, ps = FS.pieces(sheet.ink[Y0:q[1] + 340, X0:q[0] + 200] < FT.PAPER, 2000)
    n = np.bincount(lab[max(0, q[1] - Y0 - 20):q[1] - Y0 + 20, max(0, q[0] - X0 - 20):q[0] - X0 + 20].ravel(), minlength=len(ps) + 1)
    n[0] = 0
    p = next((p for p in ps if p[0] == int(np.argmax(n)) and n.max() > 300), None)
    if p is None or not 60 < p[4] - p[2] < 330 or p[3] - p[1] > 190:
        return None
    c = FS.contour(lab[p[2]:p[4], p[1]:p[3]] == p[0]) + [p[1] + X0 + sheet.off, p[2] + Y0 + sheet.off]
    return {'pts': c.tolist(), 'box': (c[:, 0].min(), c[:, 1].min(), c[:, 0].max(), c[:, 1].max()), 'what': None}


def slings(man, outlines, sw, flips, screws, sheet):
    """The two slingshots: three corners of the solid that stands by each sling's number, each moved to the screw nearest to it: the
    plastic is larger than the rubber round its three posts."""
    out = []
    mid = man.width / 2 if len(flips) < 2 else sum(f['x'] for f in flips[:2]) / 2
    for s in sw:
        if not re.match(r'(LEFT|RIGHT) SLING', s['name'], re.I):
            continue
        left = s['label'][0] < mid
        c = []
        for o in outlines:
            x0, y0, x1, y1 = o['box']
            if o['what'] or not 60 < y1 - y0 < 330 or x1 - x0 > 190:
                continue
            k = dist(s['label'], ((x0 + x1) / 2, (y0 + y1) / 2))
            if k < 110:
                c.append((k, o))
        plate = plate_at(sheet, s['label']) if sheet.ok else None          # on a picture the plate has the cleaner outline
        o = plate or (min(c, key=lambda t: t[0])[1] if c else None)
        if o is None:
            continue
        h = FI.hull(np.array(o['pts']))
        best = None
        for i in range(len(h)):
            for j in range(i + 1, len(h)):
                for k in range(j + 1, len(h)):
                    a = abs((h[j][0] - h[i][0]) * (h[k][1] - h[i][1]) - (h[k][0] - h[i][0]) * (h[j][1] - h[i][1]))
                    if best is None or a > best[0]:
                        best = (a, [h[i], h[j], h[k]])
        t, n = [], 0
        c = np.mean(best[1], 0)
        for q in best[1]:
            near = [k for k in screws if dist(q, (k['x'], k['y'])) < 42 and dist(c, (k['x'], k['y'])) < dist(c, q) + 4]
            if near:
                k = min(near, key=lambda k: dist(q, (k['x'], k['y'])))
                p = np.array([k['x'], k['y']])
                n += 1
            else:
                p = q + (c - q) / dist(c, q) * 20
            t.append(p + (p - c) / dist(p, c) * 8)          # the rubber runs round the post
        t.sort(key=lambda q: q[1])                          # the top corner first
        rest = sorted(t[1:], key=lambda q: -q[0] if left else q[0])   # then the one toward the middle: these two carry the rubber face
        out.append({'switch': s['switch'], 'side': 'left' if left else 'right', 'points': [[round(float(v), 1) for v in q] for q in (t[0], rest[0], rest[1])], 'conf': round(0.55 + 0.05 * n, 2), 'how': 'the %s by the number, reduced to three corners, %d of them at a screw' % ('plate' if plate else 'solid', n)})
    both = {('left' if s['label'][0] < mid else 'right'): s for s in sw if re.match(r'(LEFT|RIGHT) SLING', s['name'], re.I)}
    if len(out) == 1 and len(both) == 2 and len(flips) >= 2:       # only one of the two could be read
        o, side = out[0], 'left' if out[0]['side'] == 'right' else 'right'
        m = (flips[0]['x'] + flips[-1]['x']) / 2
        out.append({'switch': both[side]['switch'], 'side': side, 'points': [[round(2 * m - x, 1), y] for x, y in o['points']], 'conf': round(o['conf'] - 0.05, 2), 'how': 'the mirror image of the other one, reduced to three corners'})
    return out


def where_it_drains(man, rub, reach, sw, flips):
    """The lowest place a ball gets to between the flippers, and under each outlane: {'drain': [x, y], 'out': [[x, y], ...]}."""
    out = {'out': []}
    if len(flips) >= 2:
        a, b = sorted(f['x'] for f in (flips[0], flips[-1]))
        part = reach[:, int(a + 0.25 * (b - a) - rub.off):int(b - 0.25 * (b - a) - rub.off)]
        y = int(np.nonzero(part.any(1))[0][-1])
        x = float(np.mean(np.nonzero(part[y])[0])) + a + 0.25 * (b - a)
        out['drain'] = [round(x, 1), y + rub.off - 28]
    for s in sw:
        if s['part'] == 'trigger' and re.search(r'outlane', s['name'], re.I):
            col = reach[int(s['y'] - rub.off):, int(s['x'] - rub.off)]
            if col.any() and not col.all():
                k = int(np.argmax(col))
                out['out'].append([s['x'], round(s['y'] + k + int(np.argmin(col[k:])) - 40, 1)])
    return out


# ---- all of it ----

def read(a):
    man = Manual(a)
    rows = playfield(a.devices)
    of = lambda k: [r for r in rows if r['kind'] == k]
    print('reference: page %d, table %d x %d units' % (man.ref['page'], man.width, man.height), flush=True)
    report = {'pages': {}}
    for n in ('switches', 'lights', 'drivers', 'rubbers'):
        m = man.onto(n)
        report['pages'][n] = {'page': man.views[n]['page'], 'lined_up': None if m is None else 'reference' if m['tiles'] is None else '%d of %d tiles agree, median miss %.2f units' % (*m['tiles'], m['miss'])} if n in man.views else None
    print(json.dumps(report['pages'], indent=1), flush=True)
    for n, m in ((n, man.onto(n)) for n in report['pages']):           # each figure at 1 px per unit beside the index, for the scripts that want one
        f = os.path.join(os.path.dirname(os.path.abspath(a.index)), 'pf_%s.png' % n)
        if m and not os.path.exists(f):
            Image.fromarray(FA.picture(man.page(n), m['m'], man.width, man.height, 0, True)[0]).save(f)
    lab = {n: man.labels(n, of(k)) for n, k in (('switches', 'switch'), ('lights', 'lamp'), ('drivers', 'coil'))}
    shapes, sheet = man.shapes(rows), Clean(man, rows)
    rub = Rubber(man)
    solid = inner = ln = None
    if rub.ok:
        solid, inner, report['wood_grey'] = base_solid(man, rub, sheet)
    sw, slots, lost_sw = switches(man, of('switch'), lab['switches'], shapes, rub, sheet, report)
    flips = sorted(FP.bats(shapes), key=lambda f: (-f['y'], f['x']))
    low = [f for f in flips if f['y'] > 0.7 * man.height]
    many = max(2, sum(bool(re.search(r'\bflip(per)?\b', r['name'], re.I)) for r in of('coil')))      # no more bats than the game has coils for
    if len(flips) > many:
        size = float(np.median([f['length'] for f in low or flips]))
        flips = sorted(flips, key=lambda f: (all(f is not g for g in low), abs(f['length'] - size)))[:many]
        flips.sort(key=lambda f: (-f['y'], f['x']))
    for s in sw:
        if re.search(r'^shooter lane$', s['name'], re.I) and lane(man, shapes, sheet, s['x'], s['y']):
            ln = (*lane(man, shapes, sheet, s['x'], s['y']), s['y'])
    ins = insert_places(man, shapes, rub, solid, lab['switches'])
    la, lost_la = lamps(man, of('lamp'), lab['lights'], ins, sw)
    if len(low) >= 2:
        mid = (low[0]['x'] + low[-1]['x']) / 2
        mirrored(man, sw, mid, [s for s in slots if s['base'] > 0.5])
        mirrored(man, la, mid, [s for s in ins if s['base'] > 0.4])
    for p in la:
        p.pop('doubt', None)
    co, lost_co = coils(of('coil'), lab['drivers'], sw)
    dev = FD.Devices(man, rows, sw, co, la, slots, rub, callouts)
    posts, bands, lost_po, outl, sl, cut, drains, opened, gates = [], [], [], [], [], [], {}, [], []
    if rub.ok:
        if rub.style == 'lines' and sheet.ok and len(low) >= 2:
            solid |= apron(rub, sheet, low, ln) & inner
        posts, bands, lost_po = rubbers(man, rub, shapes)
        sure_ = [p for p in la if p['part'] == 'insert' and p['conf'] >= 0.7] + [p for p in sw if p['part'] == 'trigger' and p['conf'] >= 0.75]
        seeds = [(p['x'], p['y']) for p in sure_] + [(p['x'] + (p['radius'] + 27) * math.cos(t), p['y'] + (p['radius'] + 27) * math.sin(t)) for p in sw if p['part'] == 'bumper' and 'radius' in p for t in np.arange(0, 6.2, 0.4)]
        # a long tapered outline without a number can be a lane guide as well: it stays a wall
        lit = [s for s in ins if s['on'] and s['base'] > 0.7 and s['form'] != 'bat' or any(dist((s['x'], s['y']), (p['x'], p['y'])) < 1 for p in la if p['part'] == 'insert' and p['conf'] >= 0.5)]
        outl, w = walls(man, rub, solid, inner, shapes, sheet, [s for s in sw if s['how'].startswith('slot') and s['conf'] >= 0.6], lit, seeds, low, posts, bands, [] if ln is None else [(ln[0], ln[1], ln[3])],
                        [(p['x'], p['y'], p['radius'], 2 * p['radius']) for p in sw if p['part'] == 'bumper' and p['conf'] >= BUILD and 'radius' in p], dev.clear)
        sl = slings(man, outl, sw, low, [q for q in FP.posts(shapes) if min(q['r']) < 9], sheet)
        for s in sl:         # a part of its own, not a wall
            for o in outl:
                if o['pts'] and all(o['box'][0] - 5 < x < o['box'][2] + 5 and o['box'][1] - 5 < y < o['box'][3] + 5 for x, y in s['points']) and o['box'][3] - o['box'][1] < 330 and o['box'][2] - o['box'][0] < 190:
                    o['what'] = 'sling'
        cut = w['cut_off']
        drains = where_it_drains(man, rub, w['reach'], sw, low)
        reach = w['reach']
        if len(low) >= 2:
            fl = floor(man, [o for o in outl if not o['what']], sw, posts, bands, sl, low, ln, drains)
            fl.mend()
            if fl.main:
                outl = [o for o in outl if o['what']] + fl.walls
                cut, opened, gates = fl.closed(), fl.notes, dev.plates(fl.gates)
                reach = np.pad(fl.reach(), -rub.off)[:reach.shape[0], :reach.shape[1]]
            for s in sw:                     # nobody drew it, but the lane it hangs across is there
                if FD.rule(s['name'], SWITCH_RULES)[0] == 'spinner' and s['conf'] < BUILD:
                    q = FD.across(fl.reach(), *s['label'])
                    if q:
                        s.update(part='spinner', x=round(q[0], 1), y=round(q[1], 1), rot=float(q[2]), length=float(q[3]), conf=0.5, how='not drawn: across the lane beside its number, where that is narrowest')
            for n in fl.notes:
                print('  floor: %s at %d, %d: %s' % (n['kind'], n['x'], n['y'], n['what']))
        cut = [[round(float(x), 1), round(float(y), 1), a] for x, y, a in cut]
        a_ = rub.rgb.astype(float).copy()
        a_[reach] = a_[reach] * 0.65 + np.array([80, 200, 120]) * 0.35
        im = Image.fromarray(a_.astype(np.uint8))
        d = ImageDraw.Draw(im)
        for o in outl:
            p = [(x - rub.off, y - rub.off) for x, y in o['pts']]
            d.line(p + p[:1], fill={None: (0, 0, 255), 'flipper': (200, 0, 200)}.get(o['what'], (220, 120, 0)), width=2)
        im.save(os.path.join(a.out, 'walls.png'))

    res = {
        '_about': 'Places read from %s by read_figures.py, in VPX units. conf: 0 to 1; below %.2f it needs a look. how: "label" = only the number\'s own place.' % (os.path.basename(a.pdf), LOOK),
        'size': [man.width, man.height], 'pages': report['pages'],
        'flippers': bats(flips, low),
        'switches': sorted(sw, key=lambda s: s['switch']), 'lamps': sorted(la, key=lambda l: l['lamps'][0]), 'coils': sorted(co, key=lambda c: c['coil']),
        'posts': posts, 'bands': bands, 'slings': sl,
        'lane': None if ln is None else {'left': round(ln[0], 1), 'right': round(ln[1], 1), 'top': round(ln[2], 1), 'conf': 0.8, 'how': 'the long upright lines beside the shooter lane switch'},
        'drains': drains, 'cut_off': cut, 'opened': opened, 'gates': gates, 'gates_drawn': dev.gates, 'ramps': dev.ramps,
        'walls': [{'points': [[round(float(v), 1) for v in q] for q in o['pts']], 'what': o['what'], 'area': o['area'], 'conf': o.get('conf', 0.7), 'how': o['how']} for o in outl],
        'not_found': {'switches': [[r['number'], r['name']] for r in lost_sw], 'lamps': [[r['number'], r['name']] for r in lost_la], 'coils': [[r['number'], r['name']] for r in lost_co],
                      'rubbers': [[l['text'], [round(float(v), 1) for v in l['end']]] for l in lost_po]},
    }
    with open(os.path.join(a.out, 'places.json'), 'w', encoding='utf-8') as f:
        json.dump(res, f, indent=1, ensure_ascii=False)
    summary(res)
    return res


def bats(flips, low):
    """The flippers with how sure they are: the lower two are each other's mirror image, and any other is about as long as they are."""
    a, b = (low[0], low[-1]) if len(low) >= 2 else (None, None)
    pair_ = a is not None and abs(a['y'] - b['y']) < 8 and abs(a['angle'] + b['angle']) < 5 and abs(a['length'] - b['length']) < 6
    out = []
    for f in flips:
        ok = pair_ and abs(f['length'] - a['length']) < 0.35 * a['length']
        out.append({**{k: round(v, 1) for k, v in f.items() if k != 'w'}, 'conf': 0.9 if ok else 0.3,
                    'how': 'outline, tapered with two round ends' + ('' if ok else ', but not one of a pair at the lower end: hardly a flipper')})
    return out


def summary(res):
    for k in ('flippers', 'switches', 'lamps', 'coils', 'posts', 'slings', 'walls'):
        v = [p for p in res[k] if not p.get('what')]
        print('%-9s %3d, %3d sure enough, %3d need a look' % (k, len(v), sum(p['conf'] >= LOOK for p in v), sum(p['conf'] < LOOK for p in v)))
    for k, v in res['not_found'].items():
        if v:
            print('not found, %s: %s' % (k, ', '.join('%s %s' % tuple(q) for q in v)))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--pdf', required=True)
    ap.add_argument('--index', required=True, help='index.json of manual_index.py')
    ap.add_argument('--devices', required=True, help='VPMU\'s device list of the set (Get-DeviceList.ps1)')
    ap.add_argument('--out', required=True, help='a folder in the title\'s work folder, never in the repo')
    ap.add_argument('--frame', nargs=5, type=float, help='page x0 y0 x1 y1: the wood frame in points, when manual_index.py did not find it')
    ap.add_argument('--fresh', nargs='*', help='do these kept steps again (names as printed), or "all"')
    read(ap.parse_args())


if __name__ == '__main__':
    main()
