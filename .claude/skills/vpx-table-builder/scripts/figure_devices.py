"""Spinners, holes with an eject coil, drop targets, gates, up-posts and the entries of ramps: where a manual's figures draw them. Used by read_figures.py.

Three things say where one is, and no single one is enough:
  the number   the switch's or the coil's label stands on the part or up to 2 inches beside it
  the list     "Playfield Assemblies, Top" names spinners and gates, and its numbered boxes point at them. Most manuals draw a line from the box
               to the part (its end is within 17 units of the part's middle on two manuals); without a line the box stands beside it
  the form     followed on the switch, light and driver figures laid over each other: a spinner's blade is a bar 56 to 80 long and 15 wide, a drop target's
               slot a box 49 x 23, a gate's frame a plate 40 to 91 long and 18 to 27 wide, a hole a ring or a box a little larger than a ball,
               a post that comes up out of the wood a bold empty ring 24 across
A ramp's entry is a steel plate with two rivets level with each other near its upper edge: all 7 on these three manuals, and nothing else. The ramp behind it
runs under plastics and number boxes, and wire ramps are on one of the three rubber figures only: its path is not read.
A gate's wire flap hangs beside its frame and can only swing away from it: the side it is drawn on is the side a ball leaves by.
Sizes measured on Elvira, Avengers Infinity Quest Pro and Ghostbusters Pro (2026-12-22). No height and no kick direction is read here.
"""
import math
import re

import numpy as np

import figure_lines as FI
import figure_solid as FS
import figure_trace as FT
from new_title import COIL_RULES, SWITCH_RULES, rule

BLADE, SLOT, FRAME, FLAP = ((44, 100), (11, 24)), ((42, 64), (14, 30)), ((38, 98), (16, 29)), ((28, 100), (5, 29))      # (length, width)
RING = range(21, 37)       # a hole's radius; a ball's is 25
ROOM = 27                  # a ball lies in it with this much round its middle


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def fits(s, size):
    return size[0][0] <= s['w'] <= size[0][1] and size[1][0] <= s['h'] <= size[1][1]


def bar(x, y, rot, w, h):
    """A box's four corners."""
    t = math.radians(rot)
    u, v = np.array([math.cos(t), math.sin(t)]) * w / 2, np.array([-math.sin(t), math.cos(t)]) * h / 2
    return [tuple(float(k) for k in np.array([x, y]) + a * u + b * v) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def rim(q):
    """Points along a box's outline."""
    c = bar(q['x'], q['y'], q['rot'], q['w'], q['h'])
    return FI.resample(np.array(c + c[:1]), 3)


def flat(name):
    return re.sub(r'[^a-z0-9]', '', name.lower())


# ---- the list of assemblies ----

def parts_list(page):
    """The table beside an assembly figure: {'7': [(part number, 'Spinner Bracket'), ...]}. A row without an ID belongs to the one above it."""
    rows = {}
    for w in page.get_text('words'):
        y = (w[1] + w[3]) / 2
        rows.setdefault(next((k for k in rows if abs(k - y) < 3), y), []).append(w)
    out, head, last = {}, None, None
    for y in sorted(rows):
        ws = sorted(rows[y])
        names = {w[4]: w[0] for w in reversed(ws)}
        if {'ID', 'Part', 'Description', 'Qty'} <= set(names):
            head = names
        elif head:
            text = ' '.join(w[4] for w in ws if head['Description'] - 3 <= w[0] < head['Qty'] - 3)
            number = next((w[4] for w in ws if abs(w[0] - head['Part']) < 10 and re.fullmatch(r'\d{3}-[\w-]+', w[4])), None)
            last = next((w[4] for w in ws if abs(w[0] - head['ID']) < 10 and re.fullmatch(r'\d{1,2}', w[4])), last)
            if text and last and (number or last not in out):
                out.setdefault(last, []).append((number, text))
    return out


def assemblies_with(doc, number, but):
    """Headings of the assemblies this part number stands under: (its own, "5.41 RAMP GATE ASSEMBLY", or '', and those that use it as a part)."""
    own, users = '', []
    for n, page in enumerate(doc, 1):
        if n == but or number not in page.get_text():
            continue
        ws, half = page.get_text('words'), page.rect.width / 2 - 15
        lines = {}
        for w in ws:
            lines.setdefault((w[0] > half, round(w[1])), []).append(w)
        heads = [(side, y, sorted(v)) for (side, y), v in lines.items() if re.match(r'\d\.\d+', min(v)[4]) and min(v)[3] - min(v)[1] > 14]
        for p in (w for w in ws if w[4] == number):
            up = [(y, v) for side, y, v in heads if side == (p[0] > half) and y < p[1]]
            if not up:
                continue
            y, v = max(up, key=lambda q: q[0])
            t = ' '.join(w[4] for k in sorted(k for k in lines if k[0] == (p[0] > half) and y <= k[1] < min(y + 30, p[1] - 3)) for w in sorted(lines[k]) if w[3] - w[1] > 14)
            if p[1] - y < 60:                    # right under its heading: that is the assembly itself
                own = t
            else:
                users.append(t)
    return own, users


def pointed(man, callouts):
    """Where the top assembly figure's boxes point: [{'kind': 'spinner' or 'gate', 'x', 'y', 'line': at the end of a line, 'id', 'name'}]."""
    on = man.onto('assemblies_top')
    if not on:
        return []
    page = man.page('assemblies_top')
    names = parts_list(page)
    box, lead = callouts(page, on['m'])
    out = []
    for b in box:
        rows = names.get(b['text'], [])
        n = ' / '.join(t for _, t in rows)
        kind = 'spinner' if re.search(r'\bspinner\b', n, re.I) else 'gate' if re.search(r'\bgate\b', n, re.I) else None
        if kind:
            found = [assemblies_with(man.doc, number, man.views['assemblies_top']['page']) for number, _ in rows if number]
            n = next((h for h, _ in found if h), n)
            users = sorted({u for _, us in found for u in us})
            ends = [l['end'] for l in lead if l['text'] == b['text'] and dist(l['from'], (b['x'], b['y'])) < 75]
            out += [{'kind': kind, 'x': float(x), 'y': float(y), 'line': bool(ends), 'id': b['text'], 'name': n, 'in': users} for x, y in ends or [(b['x'], b['y'])]]
    return out


# ---- the forms ----

class Forms:
    """Outlines near a place, followed between the lines of the figures laid over each other."""
    def __init__(self, man, rows):
        self.ink, self.off, _ = man.clean(rows)
        self.kept = {}

    def near(self, x, y, reach=110):
        k = (round(x / 8), round(y / 8), reach)
        if k not in self.kept:
            x0, y0 = int(max(0, x - reach - self.off)), int(max(0, y - reach - self.off))
            sub = self.ink[y0:int(y + reach - self.off), x0:int(x + reach - self.off)]
            out, traced = [], FT.trace(sub, 0)
            for s in [a for a in FI.arcs(traced, RING[0], RING[-1], need=120) if a.span >= 120] + traced:
                q = {'x': s.x + x0 + self.off, 'y': s.y + y0 + self.off, 'w': s.w, 'h': s.h, 'rot': s.rot, 'area': s.area, 'kind': s.kind, 'joined': bool(s.ids), 'span': s.span, 'rim': s.pts + [x0 + self.off, y0 + self.off]}
                if s.kind and max(abs(q['x'] - x), abs(q['y'] - y)) < reach - s.w / 2 - 3:      # one the window cuts isn't whole
                    out.append(q)
            self.kept[k] = out
        return self.kept[k]


def ring(gray, off, x, y, reach):
    """Circles a hole's size by their rims: [(how much of the rim is there, x, y, r)], the plainest first."""
    x0, y0 = int(max(0, x - reach - 40 - off)), int(max(0, y - reach - 40 - off))
    sub = gray[y0:int(y + reach + 40 - off), x0:int(x + reach + 40 - off)]
    if min(sub.shape) < 90:
        return []
    return [(float(s), float(u + x0 + off), float(v + y0 + off), float(r)) for s, u, v, r in FS.peaks(FS.rounds(sub, RING), 0.42, 14)]


# ---- the parts ----

def spinners(labels, points, forms, taken):
    """The blade: [(label, {'x', 'y', 'rot', 'length', 'conf', 'how'})]."""
    points = [p for p in points if p['kind'] == 'spinner']
    found = []
    for x, y in [(l['x'], l['y']) for l in labels] + [(p['x'], p['y']) for p in points]:
        for s in forms.near(x, y):
            if fits(s, BLADE) and s['w'] > 2.8 * s['h'] and s['area'] > 0.75 * s['w'] * s['h'] and not taken(s['x'], s['y'], 12):
                line = min((dist((s['x'], s['y']), (p['x'], p['y'])) for p in points if p['line']), default=99)
                if all(dist((s['x'], s['y']), (o['x'], o['y'])) > 14 for o in found):
                    found.append({**s, 'line': line})
    out = []
    pairs = sorted((dist((l['x'], l['y']), (s['x'], s['y'])) + (0 if s['line'] < 30 else 45), i, j) for i, l in enumerate(labels) for j, s in enumerate(found))
    used, had = set(), set()
    for d, i, j in pairs:
        if i in had or j in used or d > 105:
            continue
        had.add(i)
        used.add(j)
        s = found[j]
        sure = s['line'] < 30
        out.append((labels[i], {'x': s['x'], 'y': s['y'], 'rot': s['rot'], 'length': s['w'], 'conf': 0.85 if sure else 0.6,
                                'how': 'spinner\'s blade, a bar %.0f x %.0f%s' % (s['w'], s['h'], ' at the end of the assembly figure\'s line' if sure else ' near its number')}))
    return out


def across(floor, x, y, reach=62):
    """The narrowest way across a lane near a place, for a spinner nobody drew: (x, y, rot, length) or None. floor: what a ball covers."""
    best = None
    H, W = floor.shape
    for cy in range(int(y - reach), int(y + reach) + 1, 6):
        for cx in range(int(x - reach), int(x + reach) + 1, 6):
            if not (0 <= cx < W and 0 <= cy < H and floor[cy, cx]):
                continue
            for rot in range(-60, 61, 6):                     # a ball comes up or down the table through it
                u, v = math.cos(math.radians(rot)), math.sin(math.radians(rot))
                end = []
                for s in (1, -1):
                    k = 0
                    while k < 60 and 0 <= int(cy + s * k * v) < H and 0 <= int(cx + s * k * u) < W and floor[int(cy + s * k * v), int(cx + s * k * u)]:
                        k += 1
                    end.append(k)
                long = sum(end)
                if 50 <= long <= 84 and max(end) < 60:
                    c = (cx + (end[0] - end[1]) / 2 * u, cy + (end[0] - end[1]) / 2 * v)
                    cost = long + 0.5 * dist(c, (x, y))
                    if best is None or cost < best[0]:
                        best = (cost, c[0], c[1], rot, long)
    return best[1:] if best else None


def holes(sw, co, forms, sheet, drawn, taken):
    """Holes that have a switch and a coil of the same name: [(switch place, coil place, {'x', 'y', 'size', 'conf', 'how'} or None)]."""
    out = []
    for s in sw:
        if not rule(s['name'], SWITCH_RULES)[0].startswith('kicker'):
            continue
        c = next((c for c in co if rule(c['name'], COIL_RULES)[0].startswith('kicker') and flat(c['name']) == flat(s['name'])), None)
        if c is None:
            continue
        a, b = s['label'], c['label']
        cost = lambda x, y: dist(a, (x, y)) + 0.6 * dist(b, (x, y))
        ok = lambda x, y: dist(a, (x, y)) < 95 and dist(b, (x, y)) < 125 and not taken(x, y, 14)
        cand = []

        def add(x, y, size, conf, how, edge, gain=0.0):
            """In the wood: the rubber figure has the outline too. A dome or a sign over the playfield isn't on it."""
            seen = drawn(edge) if ok(x, y) else 0
            if seen is None or seen > 0.6:
                cand.append((cost(x, y) - gain, x, y, size, conf if seen else conf - 0.15, how))
        circle = lambda x, y, r: np.array([[x + r * math.cos(t), y + r * math.sin(t)] for t in np.arange(0, 6.28, 0.1)])
        for q in forms.near(*a, 130):
            if q['kind'] in ('box', 'circle', 'blob') and 34 <= q['h'] and q['w'] <= 72:
                add(q['x'], q['y'], (q['w'], q['h']), 0.75, 'a hole or its hood, %.0f x %.0f' % (q['w'], q['h']), rim(q), 0.004 * q['area'])
            elif q['kind'] == 'arc':
                add(q['x'], q['y'], (q['w'], q['h']), 0.55, 'half a ring, radius %.0f' % (q['w'] / 2), q['rim'], -15)
        for v, x, y, r in ring(*sheet, *a, 95):
            if v > 0.55:
                add(x, y, (2 * r, 2 * r), 0.75, 'a round hole, radius %.0f' % r, circle(x, y, r), 40 * v)
        cand.sort()
        got = None
        if cand:
            k = cand[0]
            near = next((q for q in cand[1:] if dist(k[1:3], q[1:3]) > 25), None)
            got = {'x': k[1], 'y': k[2], 'size': [round(v, 1) for v in k[3]], 'conf': k[4] - (0.1 if near and near[0] - k[0] < 12 else 0), 'how': k[5] + ' by the numbers of switch %d and coil %d' % (s['switch'], c['coil'])}
        out.append((s, c, got))
    return out


def drops(sw, forms, mid):
    """Drop targets: the slot in the wood by each one's number. It says more than the straight edge read_figures.fronts found, which can be the slot's back. Changes sw."""
    ts = [s for s in sw if rule(s['name'], SWITCH_RULES)[0].startswith('drop')]
    found = []
    for s in ts:
        for q in sorted(forms.near(*s['label'], 110), key=lambda q: -q['area']):         # the whole slot before its front half
            if q['kind'] != 'arc' and fits(q, SLOT) and 1.7 < q['w'] / q['h'] < 3.6 and all(dist((q['x'], q['y']), (o['x'], o['y'])) > 22 for o in found):
                found.append(q)
    had, used = set(), set()
    for d, i, j in sorted((dist(s['label'], (q['x'], q['y'])), i, j) for i, s in enumerate(ts) for j, q in enumerate(found)):
        if i in had or j in used or d > 75:
            continue
        had.add(i)
        used.add(j)
        s, q = ts[i], found[j]
        t = math.radians(q['rot'])
        nx, ny = -math.sin(t), math.cos(t)
        if nx * (mid[0] - q['x']) + ny * (mid[1] - q['y']) < 0:
            nx, ny = -nx, -ny
        front = s['conf'] >= 0.5 and dist((s['x'], s['y']), (q['x'], q['y'])) < 30
        whole = q['h'] > 19
        s.update(part='droptarget', x=round(q['x'], 1), y=round(q['y'], 1), rot=round(math.degrees(math.atan2(-nx, ny)), 1), face=round(q['w'], 1), conf=0.85 if front and whole else 0.7,
                 how='%s in the wood, %.0f x %.0f%s' % ('slot' if whole else 'half its slot', q['w'], q['h'], ', a straight front seen too' if front else ''))


def posts(co, forms, drawn):
    """Posts a coil moves (UP POST, LOCK POST): the bold ring in the wood, empty inside, within 2 inches of the coil's number. A screw or a stud has a
    middle, a lane's lamp a thin rim. [(coil place, x, y)]"""
    out = []
    turn = np.stack([np.cos(np.arange(0, 6.28, 0.1)), np.sin(np.arange(0, 6.28, 0.1))])
    for c in co:
        if not re.search(r'\bpost\b', c['name'], re.I):
            continue
        X, Y = c['label']
        x0, y0 = int(max(0, X - 130 - forms.off)), int(max(0, Y - 130 - forms.off))
        ink = forms.ink[y0:int(Y + 130 - forms.off), x0:int(X + 130 - forms.off)]
        at = lambda x, y, r: float(np.mean(ink[np.clip(np.rint(y + r * turn[1]).astype(int), 0, ink.shape[0] - 1), np.clip(np.rint(x + r * turn[0]).astype(int), 0, ink.shape[1] - 1)]))
        best = None
        for s, x, y, r in FS.peaks(FS.rounds((255 * (1 - np.clip(ink, 0, 1))).astype(np.uint8), range(8, 15)), 0.5, 8):
            u, v = x + x0 + forms.off, y + y0 + forms.off
            bold = max(at(x, y, k) for k in (10, 11, 12, 13))
            seen = drawn(np.stack([u + 11.5 * turn[0], v + 11.5 * turn[1]], 1))
            if bold > 0.4 and max(at(x, y, k) for k in (1, 3, 5)) < 0.12 and dist((u, v), (X, Y)) < 95 and (seen is None or seen > 0.8) and (best is None or bold > best[0]):
                best = (bold, float(u), float(v))
        if best:
            out.append((c, best[1], best[2]))
    return out


def ramps(forms, taken, height):
    """Where a ball drives onto a ramp: [{'x', 'y' (the middle of the plate's lower edge), 'width', 'up' (VPX angle), 'plate': its corners, 'conf', 'how'}]."""
    gray = (255 * (1 - np.clip(forms.ink, 0, 1))).astype(np.uint8)
    out = []
    for s in sorted(FT.trace(forms.ink, 0, largest=16000), key=lambda s: -s.area):
        x, y = s.x + forms.off, s.y + forms.off
        if s.ids or not (55 <= s.w <= 150 and 30 <= s.h <= 125) or s.area < 0.7 * s.w * s.h or not 0.04 * height < y < 0.65 * height or taken(x, y, 14):
            continue
        t = math.radians(s.rot)
        u, n = np.array([math.cos(t), math.sin(t)]), np.array([-math.sin(t), math.cos(t)])
        if n[1] < 0:
            u, n = -u, -n                                     # n: down the table, toward the ball
        if n[1] < 0.7:
            continue
        r = int(s.w / 2 + 30)
        x0, y0 = max(0, int(s.x) - r), max(0, int(s.y) - r)
        spots = [np.array([a + x0 - s.x, b + y0 - s.y]) for v, a, b, _ in FS.peaks(FS.rounds(gray[y0:int(s.y) + r, x0:int(s.x) + r], range(4, 8)), 0.7, 8)]
        spots = [(float(q @ u), float(q @ n)) for q in spots]
        two = [(a, b) for a in spots for b in spots if b[0] - a[0] > 0.55 * s.w and abs(a[0] + b[0]) < 9 and abs(a[1] - b[1]) <= 4 and -s.h / 2 - 15 < a[1] < -0.2 * s.h and abs(a[0]) < s.w / 2]
        if not two or any(dist((x, y), (o['cx'], o['cy'])) < 70 for o in out):
            continue
        c = np.array([x, y])
        top = min(-s.h / 2, two[0][0][1] - 8)
        plate = [c + a * s.w / 2 * u + b * n for a, b in ((-1, s.h / 2), (1, s.h / 2), (1, top), (-1, top))]
        low = c + s.h / 2 * n
        out.append({'x': r1(low[0]), 'y': r1(low[1]), 'width': r1(s.w), 'up': r1(math.degrees(math.atan2(-n[0], n[1])) % 360), 'plate': [[r1(v) for v in q] for q in plate], 'conf': 0.8, 'cx': x, 'cy': y,
                    'how': 'an entry plate %.0f wide with its two rivets' % s.w})
    return [{k: v for k, v in o.items() if k not in ('cx', 'cy')} for o in out]


def gates(points, forms, taken, blades):
    """The frame of each gate in the list: [{'x', 'y', 'rot', 'length', 'way' (VPX angle a ball leaves by) or None, 'conf', 'how', 'id', 'name'}]."""
    out, used = [], []
    for p in sorted((p for p in points if p['kind'] == 'gate'), key=lambda p: not p['line']):
        reach = 32 if p['line'] else 40 if p.get('plate') else 74
        shapes = forms.near(p['x'], p['y'], 140)
        c = []
        high = next((u for u in [p['name']] + p['in'] if re.search(r'\bramp\b|back ?panel|\bramps\b', u, re.I)), None)
        for q in shapes:
            d = dist((q['x'], q['y']), (p['x'], p['y']))
            if q['kind'] != 'arc' and not q['joined'] and fits(q, FRAME) and q['w'] > 1.5 * q['h'] and q['area'] > 0.6 * q['w'] * q['h'] and d < reach and not taken(q['x'], q['y'], 12) and all(dist((q['x'], q['y']), u) > 20 for u in used + blades):
                c.append((d - (25 if flap(q, shapes) else 0), d, q))
        if not c:
            out.append({'x': p['x'], 'y': p['y'], 'conf': 0.35, 'how': 'where %s' % ('the assembly figure\'s line ends' if p['line'] else 'a plate closed the way' if p.get('plate') else 'the assembly figure\'s box stands'), 'id': p['id'], 'name': p['name'], 'in': p['in'], 'way': None})
            continue
        c.sort(key=lambda t: t[0])
        q = c[0][2]
        used.append((q['x'], q['y']))
        side = flap(q, shapes)
        way = None
        if side:
            t = math.radians(q['rot'])
            n = np.array([-math.sin(t), math.cos(t)]) * side
            way = round(math.degrees(math.atan2(n[0], -n[1])) % 360, 1)
        far = len(c) == 1 or c[1][0] - c[0][0] > 12
        out.append({'x': q['x'], 'y': q['y'], 'rot': q['rot'], 'length': q['w'], 'width': q['h'], 'way': way, 'conf': (0.85 if p['line'] else 0.75 if p.get('plate') else 0.65) - (0 if far else 0.1),
                    'how': 'a gate\'s frame, %.0f x %.0f, %s' % (q['w'], q['h'], 'across a way that was closed' if p.get('plate') else 'by the assembly figure\'s %s %s' % ('line' if p['line'] else 'box', p['id'])) + ('; its flap hangs on one side: the ball leaves there' if way is not None else ''),
                    'id': p['id'], 'name': p['name'], 'in': p['in']})
        if high:                                                       # not on the playfield: it goes in with that assembly
            out[-1].update(conf=min(out[-1]['conf'], 0.35), how=out[-1]['how'] + '; it belongs to %s' % high)
    return out


def flap(q, shapes):
    """The side of a frame its flap is drawn on: 1 or -1 along the frame's normal, 0 when it isn't seen or seen on both sides."""
    t = math.radians(q['rot'])
    u, n = np.array([math.cos(t), math.sin(t)]), np.array([-math.sin(t), math.cos(t)])
    side = set()
    for s in shapes:
        d = np.array([s['x'] - q['x'], s['y'] - q['y']])
        turn = abs((s['rot'] - q['rot'] + 90) % 180 - 90)
        if s is not q and s['kind'] != 'arc' and not s['joined'] and fits(s, FLAP) and 0.6 * q['w'] < s['w'] < 1.35 * q['w'] and abs(d @ u) < 0.3 * q['w'] and 9 < abs(d @ n) < 23 and turn < 32 and s['area'] < 0.85 * q['area']:
            side.add(1 if d @ n > 0 else -1)
    return side.pop() if len(side) == 1 else 0


class Devices:
    """All of it: found(...) changes sw (places of the switch figure) and co; gates; holes; clear: outlines that are no wall."""
    def __init__(self, man, rows, sw, co, la, slots, rub, callouts):
        self.forms = Forms(man, rows)
        lit = [(p['x'], p['y']) for p in la if p['part'] == 'insert' and p['conf'] >= 0.5] + [(s['x'], s['y']) for s in slots if s['base'] > 0.7]
        self.taken = lambda x, y, r: any(dist((x, y), q) < r for q in lit)
        points = pointed(man, callouts)
        self.clear, self.holes, self.blades = [], [], []
        drops(sw, self.forms, (man.width / 2, 0.6 * man.height))
        for s in sw:
            if s['part'] == 'droptarget' and s['conf'] >= 0.5:
                self.clear.append(bar(s['x'], s['y'], s['rot'], s['face'] + 8, 34))
        lab = [{'x': s['label'][0], 'y': s['label'][1], 's': s} for s in sw if rule(s['name'], SWITCH_RULES)[0] == 'spinner']
        for l, q in spinners(lab, points, self.forms, self.taken):
            l['s'].update(part='spinner', x=r1(q['x']), y=r1(q['y']), rot=r1(q['rot']), length=r1(q['length']), conf=q['conf'], how=q['how'])
            self.blades.append((q['x'], q['y']))
            self.clear.append(bar(q['x'], q['y'], q['rot'], q['length'] + 10, 40))          # the blade with its frame over it
        sheet = ((255 * (1 - np.clip(self.forms.ink, 0, 1))).astype(np.uint8), self.forms.off)
        for s, c, q in holes(sw, co, self.forms, sheet, rub.drawn if rub.ok else lambda rim: None, self.taken):
            if q:
                s.update(part='kicker', x=r1(q['x']), y=r1(q['y']), size=q['size'], coil=c['coil'], conf=round(q['conf'], 2), how=q['how'])
                c.update(x=s['x'], y=s['y'], conf=s['conf'], how='the hole of switch %d' % s['switch'])
                self.holes.append(s)
                self.clear.append([(q['x'] + ROOM * math.cos(a), q['y'] + ROOM * math.sin(a)) for a in np.arange(0, 6.2, 0.3)])
        self.ramps = ramps(self.forms, self.taken, man.height)
        self.posts = []
        for c, x, y in posts(co, self.forms, rub.drawn if rub.ok else lambda edge: None):
            c.update(x=r1(x), y=r1(y), conf=0.75, how='a bold empty ring in the wood')
            self.posts.append(c)
            self.clear.append([(x + 17 * math.cos(a), y + 17 * math.sin(a)) for a in np.arange(0, 6.2, 0.3)])           # down it is no wall
        self.gates = [self.tidy(q) for q in gates(points, self.forms, self.taken, self.blades)]
        for q in self.gates:
            if 'rot' in q:
                self.clear.append(bar(q['x'], q['y'], q['rot'], q['length'] + 4, q['width'] + 36))      # the frame is above the ball, and so is its flap's axle

    @staticmethod
    def tidy(q):
        q.update({k: r1(q[k]) for k in ('x', 'y', 'rot', 'length', 'width') if k in q}, conf=round(q['conf'], 2))
        return q

    def plates(self, notes):
        """The ways the floor was opened through a plate: a gate's frame there makes it a gate. notes: figure_floor's [{'what', 'near'}]. Returns the ones left."""
        left = []
        for n in notes:
            p = {'kind': 'gate', 'x': n['near'][0], 'y': n['near'][1], 'line': False, 'plate': True, 'id': '', 'name': '', 'in': []}
            q = gates([p], self.forms, self.taken, self.blades + [(g['x'], g['y']) for g in self.gates if 'rot' in g])[0]
            if 'rot' in q:
                self.gates.append(self.tidy(q))
            else:
                left.append(n)
        return left


def r1(v):
    return round(float(v), 1)
