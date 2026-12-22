"""How well read_figures.py did: its places.json against a finished spec, where every place is known.

    python -I -X utf8 check_figures.py <work>\\manual-read\\places.json titles\\<set>\\spec.json [--lights titles\\<set>\\lights-p22.json] [--list]

Switches, devices, lamps, posts and flippers: the distance between the read place and the spec's. Walls: a ball (radius 25) is rolled over the
floor with the spec's own walls, and every stretch of wall it touches is looked for among the read outlines: how much of it lies
within 4, 8 and 15 units. --list prints every item. 47 units are an inch, a ball is 50 across.
The spec is not the truth everywhere: its own places were partly read by eye ("approx"), some were moved on purpose.
"""
import argparse
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np                       # noqa: E402
from PIL import Image, ImageDraw         # noqa: E402

import figure_solid as FS                # noqa: E402
from figure_lines import resample        # noqa: E402


def stats(d):
    d = np.sort(np.array(d, float))
    if not len(d):
        return 'none'
    return '%d: median %.1f, worst %.1f units; within 5: %d, within 15: %d, within 30: %d' % (len(d), np.median(d), d[-1], (d <= 5).sum(), (d <= 15).sum(), (d <= 30).sum())


def by_way(rows, title, show):
    """rows: [(name, error, conf, how, found (x, y), spec (x, y))]"""
    print('\n%s' % title)
    for name, test in (('  found by its outline (confidence 0.75 up)', lambda r: r[2] >= 0.75), ('  found, but to be looked at (0.4 to 0.75)', lambda r: 0.4 <= r[2] < 0.75), ('  only the number\'s place (below 0.4)', lambda r: r[2] < 0.4)):
        v = [r for r in rows if test(r)]
        if v:
            print('%s  %s' % (name, stats([r[1] for r in v])))
    if show:
        for r in sorted(rows, key=lambda r: -r[1]):
            print('    %-34s off %5.1f  conf %.2f  read %4.0f,%-4.0f spec %4.0f,%-4.0f %s' % (r[0][:34], r[1], r[2], *r[4], *r[5], r[3]))


def switches(pl, spec, show):
    at = {p['switch']: p for p in spec['parts'] if 'switch' in p and 'x' in p}
    rows, gone = [], []
    read = {s['switch']: s for s in pl['switches']}
    for n, p in sorted(at.items()):
        s = read.get(n)
        if s:
            rows.append(('%d %s (%s)' % (n, s['name'], p['type']), math.hypot(s['x'] - p['x'], s['y'] - p['y']), s['conf'], s['how'], (s['x'], s['y']), (p['x'], p['y'])))
        else:
            gone.append(n)
    by_way(rows, 'SWITCHES: %d of the %d with a place of their own in the spec were read%s' % (len(rows), len(at), ', not: %s' % gone if gone else ''), show)


def devices(pl, spec):
    """Spinners, holes, drop targets and gates: how far off, and how many degrees. A gate's direction only counts when both sides have one."""
    print('\nDEVICES')
    turn = lambda a, b, full: abs((a - b + full / 2) % full - full / 2)
    read = {s['switch']: s for s in pl['switches'] if s['part'] in ('spinner', 'kicker', 'droptarget') and s['conf'] >= 0.5}
    lot = [p for p in spec['parts'] if p['type'] in ('spinner', 'droptarget') or p['type'] == 'kicker' and 'switch' in p]
    for p in lot:
        s = read.get(p['switch'])
        a = p.get('rotation', p.get('rot'))
        print('  %-10s %s %s: %s' % (p['type'], p['switch'], p.get('label', p['name'])[:40], 'not read' if s is None else 'off %.1f%s, confidence %.2f' % (
            math.hypot(s['x'] - p['x'], s['y'] - p['y']), '' if a is None or 'rot' not in s else ', turned %.0f degrees off' % turn(s['rot'], a, 180), s['conf'])))
    for n in sorted(set(read) - {p['switch'] for p in lot}):
        print('  %-10s %s %s: read at %.0f, %.0f, the spec has no such part under that number' % (read[n]['part'], n, read[n]['name'], read[n]['x'], read[n]['y']))
    want, have = [p for p in spec['parts'] if p['type'] == 'gate'], [g for g in pl.get('gates_drawn', []) if 'rot' in g and g['conf'] >= 0.5]
    for p in want:
        g = min(have, key=lambda g: math.hypot(g['x'] - p['x'], g['y'] - p['y']), default=None)
        if g is None or math.hypot(g['x'] - p['x'], g['y'] - p['y']) > 60:
            print('  gate       %s: not read' % p['name'])
            continue
        have.remove(g)
        print('  gate       %s: off %.1f, turned %.0f degrees off, confidence %.2f, %s' % (p['name'], math.hypot(g['x'] - p['x'], g['y'] - p['y']), turn(g['rot'], p.get('rotation', 0), 180), g['conf'],
              'no direction read' if g['way'] is None or p.get('two_way') else 'lets the ball through the %s way' % ('right' if turn(g['way'], p['rotation'], 360) < 60 else 'WRONG')))
    for g in have:
        print('  gate       read at %.0f, %.0f, the spec has none there' % (g['x'], g['y']))


def lamps(pl, path, show):
    d = json.load(open(path, encoding='utf-8'))
    m = d['map'] if isinstance(d.get('map'), dict) else None
    rows, gone, other = [], [], []
    for t in d['lamps']:
        a = [int(v) for v in t[0].split('-')]
        n, more = set(range(a[0], a[-1] + 1)), t[4] if len(t) > 4 else {}
        if 'at' not in more:
            continue
        at = more['at']
        c = [l for l in pl['lamps'] if n & set(l['lamps'])]
        if not c:
            gone.append(t[0])
            continue
        l = min(c, key=lambda l: math.hypot(l['x'] - at[0], l['y'] - at[1]))
        r = ('%s %s (%s)' % (t[0], l['name'], t[3]), math.hypot(l['x'] - at[0], l['y'] - at[1]), l['conf'], l['how'], (l['x'], l['y']), at)
        (rows if t[3] == 'insert' else other).append(r)
    by_way(rows, 'INSERTS: %d of %d were read%s' % (len(rows), len(rows) + len([g for g in gone]), ', not: %s' % gone if gone else ''), show)
    if other:
        by_way(other, 'OTHER LAMPS with a place in the lights file: %d' % len(other), show)


def posts(pl, spec, show):
    want = [p for p in spec['parts'] if p['type'] == 'post']
    have = list(pl['posts'])
    c = sorted((math.hypot(p['x'] - q['x'], p['y'] - q['y']), i, j) for i, p in enumerate(want) for j, q in enumerate(have))
    a, b, rows = set(), set(), []
    for d, i, j in c:
        if d < 45 and i not in a and j not in b:
            a.add(i), b.add(j)
            rows.append((want[i]['name'], d, have[j]['conf'], have[j]['how'], (have[j]['x'], have[j]['y']), (want[i]['x'], want[i]['y'])))
    by_way(rows, 'POSTS: %d of %d found%s; %d read that the spec does not have' % (len(rows), len(want), '' if len(rows) == len(want) else ', not: ' + ', '.join(p['name'] for i, p in enumerate(want) if i not in a), len(have) - len(b)), show)


def flippers(pl, spec):
    print('\nFLIPPERS')
    for p in spec['parts']:
        if p['type'] == 'flipper':
            f = min(pl['flippers'], key=lambda f: math.hypot(f['x'] - p['x'], f['y'] - p['y']), default=None)
            if f:
                print('  %s: pivot off %.1f, length %.1f (spec %.1f), rest angle %.1f (spec %.1f)' % (p['name'], math.hypot(f['x'] - p['x'], f['y'] - p['y']), f['length'], p['length'], f['angle'], p['start']))


def body(p):
    """A floor part's outline(s) as polygons."""
    if p['type'] == 'wall':
        if p.get('height_bottom') or p.get('mech'):
            return []
        if 'guide' in p:
            g, t = np.array(p['guide'], float), p.get('thick', 6) / 2
            out = []
            for a, b in zip(g, g[1:]):
                u = (b - a) / max(1e-6, math.hypot(*(b - a)))
                n = np.array([-u[1], u[0]]) * t
                out.append(np.array([a + n, b + n, b - n, a - n]))
            return out
        return [np.array(p['points'], float)]
    ring = lambda x, y, r: np.array([[x + r * math.cos(k * math.pi / 12), y + r * math.sin(k * math.pi / 12)] for k in range(24)])
    if p['type'] == 'post':
        return [ring(p['x'], p['y'], p['radius'] + p.get('ring', 0))]
    if p['type'] == 'bumper':
        return [ring(p['x'], p['y'], p.get('radius', 28.5))]          # the body: a ball rolls under the cap, twice as wide
    if p['type'] == 'rubber' and 'posts' in p:
        (a, b), r = np.array(p['posts'], float)[:2], p.get('post_r', 9) + p.get('thickness', 4)
        u = (b - a) / math.hypot(*(b - a))
        n = np.array([-u[1], u[0]]) * r
        return [ring(*a, r), ring(*b, r), np.array([a + n, b + n, b - n, a - n])]
    if p['type'] in ('target', 'droptarget'):
        t = math.radians(p.get('rot', 0))
        n, u = np.array([-math.sin(t), math.cos(t)]), np.array([math.cos(t), math.sin(t)])
        c, w = np.array([p['x'], p['y']]), p.get('size_x', 32) * 1.35 / 2
        return [np.array([c + n * 6 + u * w, c + n * 6 - u * w, c - n * 6 - u * w, c - n * 6 + u * w])]
    return []


def walls(pl, spec, show, png):
    W, H = pl['size']
    off = -60
    bodies = [(p, b) for p in spec['parts'] for b in [body(p)] if b]
    im = Image.new('L', (W + 120, H + 120), 255)
    d = ImageDraw.Draw(im)
    d.rectangle([-off, -off, W - off, H - off], fill=0)
    for p, bs in bodies:
        for b in bs:
            d.polygon([(x - off, y - off) for x, y in b], fill=255)
    # flippers bar the way too; the read outlines have them as parts of their own
    for p in spec['parts']:
        if p['type'] == 'flipper':
            t = math.radians(p['start'])
            a, b = np.array([p['x'], p['y']]) - off, np.array([p['x'] + p['length'] * math.sin(t), p['y'] - p['length'] * math.cos(t)]) - off
            d.line([tuple(a), tuple(b)], fill=255, width=26)
    solid = np.asarray(im) > 0
    room = FS.distance(~solid)
    lab, _ = FS.pieces(room >= FS.BALL, 1)
    hit = set()
    for p in spec['parts']:
        if p['type'] == 'trigger' and 'switch' in p and 'surface' not in p:
            x, y = int(p['x'] - off), int(p['y'] - off)
            v = lab[max(0, y - 6):y + 7, max(0, x - 6):x + 7]
            hit |= set(np.unique(v[v > 0]).tolist())
    reach = FS.distance(~np.isin(lab, list(hit))) <= FS.BALL + 0.5
    # what the ball touches: points on the bodies' outlines with reachable floor within 1.5 units
    touch = FS.distance(~reach)
    drawn = [np.array(o['points'], float) for o in pl['walls']]
    P = np.concatenate([resample(np.vstack([q, q[:1]]), 1.5) for q in drawn])
    for k in pl['posts']:
        P = np.vstack([P, [[k['x'] + (k['radius'] + 4) * math.cos(a), k['y'] + (k['radius'] + 4) * math.sin(a)] for a in np.arange(0, 6.3, 0.2)]])
    far = np.ones((H + 120, W + 120), bool)
    q = np.rint(P - off).astype(int)
    q = q[(q[:, 0] >= 0) & (q[:, 1] >= 0) & (q[:, 0] < W + 120) & (q[:, 1] < H + 120)]
    far[q[:, 1], q[:, 0]] = False
    far = FS.distance(far)
    total, low, rows = np.zeros(4), np.zeros(4), []
    for p, bs in bodies:
        if p['type'] != 'wall':
            continue
        pts = np.concatenate([resample(np.vstack([b, b[:1]]), 2) for b in bs])
        i = np.rint(pts - off).astype(int)
        ok = (i[:, 0] >= 0) & (i[:, 1] >= 0) & (i[:, 0] < W + 120) & (i[:, 1] < H + 120)
        i = i[ok]
        i = i[touch[i[:, 1], i[:, 0]] <= 2.5]
        if len(i) < 4:
            rows.append((p['name'], 0, None))
            continue
        e = far[i[:, 1], i[:, 0]]
        for t, v in ((total, e), (low, e[i[:, 1] + off > H / 3])):
            t += [len(v) * 2, (v <= 4).sum() * 2, (v <= 8).sum() * 2, (v <= 15).sum() * 2]
        rows.append((p['name'], len(e) * 2, [float((e <= k).mean()) for k in (4, 8, 15)] + [float(np.median(e))]))
    seen = [r for r in rows if r[2]]
    print('\nWALLS: %d floor walls in the spec, a ball touches %d of them, %d units of outline' % (len(rows), len(seen), total[0]))
    print('  of that length a read outline lies within 4 units: %.0f %%, within 8: %.0f %%, within 15: %.0f %%' % tuple(100 * total[1:] / max(1, total[0])))
    print('  in the lower two thirds of the table alone (%d units): %.0f, %.0f and %.0f %%' % (low[0], *(100 * low[1:] / max(1, low[0]))))
    good = [r for r in seen if r[2][1] >= 0.7]
    print('  walls with 70 %% or more of what the ball touches within 8 units: %d of %d' % (len(good), len(seen)))
    # the other way round: read edges that border on floor in the reading and have no wall in the spec
    mine = np.zeros_like(solid)
    m = Image.fromarray(mine.astype(np.uint8))
    dm = ImageDraw.Draw(m)
    for o in drawn:
        dm.polygon([tuple(v) for v in o - off], fill=1)
    edge = FS.distance(~solid)
    ex = []
    for o, w in zip(drawn, pl['walls']):
        if w['what']:
            continue
        r = resample(np.vstack([o, o[:1]]), 2)
        r = r[(r[:, 0] > 3) & (r[:, 0] < W - 3) & (r[:, 1] > 3) & (r[:, 1] < H - 3)]
        i = np.rint(r - off).astype(int)
        ex.append(edge[i[:, 1], i[:, 0]])
    ex = np.concatenate(ex)
    print('  read outlines: %.0f units, of which %.0f %% are more than 15 units from any solid part of the spec' % (2 * len(ex), 100 * (ex > 15).mean()))
    if show:
        for r in sorted(seen, key=lambda r: r[2][1]):
            print('    %-22s %5d units touched, within 4/8/15: %3.0f/%3.0f/%3.0f %%, median %.1f off' % (r[0], r[1], *(100 * v for v in r[2][:3]), r[2][3]))
    if png:
        c = np.full((H + 120, W + 120, 3), 255, np.uint8)
        c[reach] = (225, 245, 230)
        c[solid] = (235, 190, 190)
        i = Image.fromarray(c)
        dd = ImageDraw.Draw(i)
        for o, w in zip(drawn, pl['walls']):
            dd.line([tuple(v) for v in np.vstack([o, o[:1]]) - off], fill=(0, 0, 255) if not w['what'] else (220, 120, 0), width=2)
        i.save(png)
        print('  picture: %s (red = the spec\'s solid parts, green = where its ball gets, blue = read outlines)' % png)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('places')
    ap.add_argument('spec')
    ap.add_argument('--lights')
    ap.add_argument('--list', action='store_true')
    ap.add_argument('--png', help='draw the walls over each other')
    a = ap.parse_args()
    pl, spec = json.load(open(a.places, encoding='utf-8')), json.load(open(a.spec, encoding='utf-8'))
    switches(pl, spec, a.list)
    devices(pl, spec)
    if a.lights:
        lamps(pl, a.lights, a.list)
    posts(pl, spec, a.list)
    flippers(pl, spec)
    if pl['walls']:
        walls(pl, spec, a.list, a.png)
    else:
        print('\nWALLS: none read')


if __name__ == '__main__':
    main()
