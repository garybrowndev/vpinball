"""The first draft of a title's spec, from the places read_figures.py read, and a page with a small picture of everything that needs a look.

    python -I -X utf8 draft_spec.py --places <work>\\manual-read\\places.json --pdf <manual.pdf> --index <work>\\manual\\index.json \\
           --devices <set>.csv --work <work folder> --title "<Game> (Stern <year>)" --out <work>\\manual-read\\spec-draft.json

The skeleton is new_title.py's (every number from the device list). Into it go the parts with a confidence of 0.5 or more: flippers,
rollovers, targets, pops, slings, posts, bands, walls, the shooter lane with its plunger, the drains, and since 2026-12-22 spinners, holes with their
coil, drop targets with their reset and trip coils, up-posts and gates. The rest stays in "unplaced" with "near": the place of its number on the figure. Every part's "src" says how it was found and how sure that is.
Then check_floor.py mends the read walls, as with --mend: pockets, level floors, walls just before a target ("opened" lists it). A part no
ball gets to after that is on the page to look at, however sure its place looked: a wall too many, or the wrong place.
Writes the draft, <name>-lights.json beside it (the inserts, in the form gen_table.py reads: table.lights_file) and look.html with its
pictures. All of it in the work folder: the pictures are cut from Stern's manual and never go into the repo. Copy the draft to
titles/<set>/spec.json when it has been looked through.
What it never knows: heights, ramps, toys, how hard a hole kicks, the raised flipper angle (72, measured on Elvira). Which way a hole kicks and which way a gate opens are guesses.
"""
import argparse
import html
import json
import math
import os
import re
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np                                    # noqa: E402
from PIL import Image, ImageDraw                      # noqa: E402

import check_floor                                    # noqa: E402
import new_title                                      # noqa: E402
import read_figures as RF                             # noqa: E402
from gen_table import inside_any_wall                 # noqa: E402
from spec_fmt import dump_spec                        # noqa: E402

from read_figures import BUILD, REST                  # noqa: E402


def camel(name):
    return ''.join(w.capitalize() for w in re.findall(r'[A-Za-z0-9]+', name))


def fill(spec, pl):
    """Moves what was read into the skeleton. Returns the list of things to look at."""
    W, H = pl['size']
    page = pl['pages']['switches']['page']
    parts, un = spec['parts'], []
    src = lambda p, more='': '%s (confidence %.2f)%s' % (p['how'], p['conf'], more)
    look = []

    def put(p, part, milestone='M1'):
        part['milestone'] = milestone
        part['src'] = 'read_figures: ' + src(p)
        if p['conf'] < 0.9:
            part['approx'] = True
        parts.append(part)
    # flippers: the lower pair, then any other
    fl = [f for f in pl['flippers'] if f['conf'] >= BUILD]
    low = sorted([f for f in fl if f['y'] > 0.7 * H], key=lambda f: f['x'])
    names = {}
    if len(low) >= 2:
        names = {id(low[0]): 'LeftFlipper', id(low[-1]): 'RightFlipper'}
    for f in sorted(fl, key=lambda f: id(f) not in names):
        n = names.get(id(f), 'UpperFlipper%d' % (len(names) + 1))
        names.setdefault(id(f), n)
        put(f, {'type': 'flipper', 'name': n, 'x': f['x'], 'y': f['y'], 'length': f['length'], 'start': f['angle'], 'end': 72 if f['angle'] > 0 else -72})
        parts[-1]['src'] += '; raised angle 72 as on Elvira, not read'
    extra = [f for f in parts if f['type'] == 'flipper' and f['name'].startswith('Upper')]
    for key, word in (('coil', r'\bflip(per)?\b'), ('switch', r'\bflip(per)? eos')):       # one bat more and one coil more belong together
        e = [e for e in spec['unplaced'] if key in e and re.search(word, e['label'], re.I)]
        if len(extra) == 1 and len(e) == 1:
            extra[0]['coil' if key == 'coil' else 'eos'] = e[0][key]
            extra[0]['src'] += '; %s %d %s' % (key, e[0][key], e[0]['label'])
            spec['unplaced'].remove(e[0])
    mid = (low[0]['x'] + low[-1]['x']) / 2 if len(low) >= 2 else W / 2
    placed, fired, lane_x = set(), set(), None         # switches and coils that have their part
    if pl['lane']:
        lane_x = round((pl['lane']['left'] + pl['lane']['right']) / 2, 1)
    device = {}
    for e in spec['unplaced']:
        if 'switch' in e:
            device[e['switch']] = e
    for s in pl['switches']:
        e = device.get(s['switch'])
        if e is None:
            continue
        m = e['milestone']
        if re.fullmatch(r'shooter lane', s['name'], re.I) and lane_x:
            y = H - REST
            how = {'how': 'the shooter lane\'s middle; height where a ball rests on the plunger tip, %d above the table\'s edge. The machine\'s own slot is at %.0f, %.0f' % (REST, s['x'], s['y']), 'conf': 0.8}
            put(how, {'type': 'trigger', 'name': 'sw%d' % s['switch'], 'x': lane_x, 'y': y, 'switch': s['switch'], 'label': s['name']})
            put(how, {'type': 'trigger', 'name': 'swPlunger', 'x': lane_x, 'y': y, 'role': 'impulse_plunger', 'power': 55, 'time': 0.4})
            put(how, {'type': 'kicker', 'name': 'BallRelease', 'x': lane_x, 'y': y - 55, 'role': 'trough_exit', 'kick_angle': 180, 'kick_force': 1, 'enabled': False})
            put(how, {'type': 'plunger', 'name': 'Plunger', 'x': lane_x, 'y': H, 'stroke': 80, 'speed_fire': 150})
        elif s['conf'] < BUILD or s['part'] not in ('trigger', 'target', 'bumper', 'spinner', 'kicker'):
            continue
        elif s['part'] == 'trigger':
            put(s, {'type': 'trigger', 'name': 'sw%d' % s['switch'], 'x': s['x'], 'y': s['y'], 'switch': s['switch'], 'label': s['name']}, m)
        elif s['part'] == 'target':
            n = 'sw%d' % s['switch']
            put(s, {'type': 'target', 'name': n + ('' if n not in [p.get('name') for p in parts] else 'b'), 'x': s['x'], 'y': s['y'], 'rot': s['rot'], 'switch': s['switch'], 'label': s['name'], 'size_x': round((s['face'] + (2.9 if s['face'] > 40 else 0)) / 1.35, 1)}, m)
        elif s['part'] == 'bumper':
            put(s, {'type': 'bumper', 'name': camel(s['name']), 'x': s['x'], 'y': s['y'], 'radius': s.get('radius', 28.5), 'switch': s['switch'], 'label': s['name']}, m)
        elif s['part'] == 'spinner':
            put(s, {'type': 'spinner', 'name': 'sw%d' % s['switch'], 'x': s['x'], 'y': s['y'], 'rotation': s['rot'], 'length': round(s['length']), 'switch': s['switch'], 'label': s['name']}, m)
        elif s['part'] == 'kicker':
            put(s, {'type': 'kicker', 'name': camel(s['name']), 'x': s['x'], 'y': s['y'], 'role': 'vuk', 'switch': s['switch'], 'coil': s['coil'], 'kick_angle': 180, 'kick_force': KICK, 'label': s['name']}, m)
            fired.add(s['coil'])
        placed.add(s['switch'])
    drops, mechs = [s for s in pl['switches'] if s['part'] == 'droptarget' and s['conf'] >= BUILD and s['switch'] in device], []
    for s, up, down in drop_coils(drops, [e for e in spec['unplaced'] if 'coil' in e]):
        if not up:                              # down for good after the first hit
            continue
        n = 'sw%d' % s['switch']
        put(s, {'type': 'droptarget', 'name': n, 'x': s['x'], 'y': s['y'], 'rot': s['rot'], 'switch': s['switch'], 'label': s['name'], 'size_x': round((s['face'] if s['face'] > 40 else 46) / 1.1, 1)}, 'M5')
        placed.add(s['switch'])
        for e, kind in [(e, 'drop_reset') for e in up] + [(e, 'drop_trip') for e in down]:
            fired.add(e['coil'])
            m = next((m for m in mechs if m['coil'] == e['coil']), None)
            if m is None:
                mechs.append(m := {'coil': e['coil'], 'kind': kind, 'targets': [], 'label': e['label']})
            m['targets'].append(n)
    for c in pl['coils']:                       # a post that comes up out of the wood: a round wall that a coil moves
        if c['how'].startswith('a bold empty ring'):
            up = bool(re.search(r'\bup\b', c['name'], re.I))
            put(c, {'type': 'wall', 'name': camel(c['name']), 'points': [[round(c['x'] + 12 * math.cos(k * math.pi / 6), 1), round(c['y'] + 12 * math.sin(k * math.pi / 6), 1)] for k in range(12)],
                    'height': 50, 'visible': True, 'material': 'Metal', 'mech': True, 'label': c['name']}, 'M5')
            parts[-1]['src'] += '; %s while its coil is on: a guess from its name' % ('up' if up else 'down')
            parts[-1]['approx'] = True
            mechs.append({'coil': c['coil'], 'kind': 'post', 'part': camel(c['name']), 'down_when_on': not up, 'label': c['name']})
            fired.add(c['coil'])
    if mechs:
        spec['mechs'] = spec.get('mechs', []) + mechs
    for s in pl['slings']:
        put(s, {'type': 'wall', 'name': 'LeftSlingShot' if s['side'] == 'left' else 'RightSlingShot', 'points': s['points'], 'sling': [0, 1], 'height': 50, 'visible': True, 'material': 'Plastic White', 'switch': s['switch']})
        placed.add(s['switch'])
    for i, p in enumerate(pl['posts'], 1):
        put(p, {'type': 'post', 'name': 'Post_%02d' % i, 'x': p['x'], 'y': p['y'], 'radius': p['radius'], **({} if 'band' in p['how'] else {'ring': 4})})
    for i, b in enumerate(pl['bands'], 1):
        put(b, {'type': 'rubber', 'name': 'Band_%02d' % i, 'posts': b['posts'], 'post_r': 9, 'thickness': 4})
    n = 0
    for w in pl['walls']:
        if w['what']:
            continue
        n += 1
        put(w, {'type': 'wall', 'name': 'Solid_%02d' % n, 'points': w['points'], 'height': 50, 'visible': True, 'material': 'Metal'})
    d = pl.get('drains') or {}
    if d.get('drain'):
        put({'how': 'the lowest place a ball gets to between the flippers', 'conf': 0.8}, {'type': 'kicker', 'name': 'Drain', 'x': d['drain'][0], 'y': d['drain'][1], 'role': 'drain', 'fit_ok': 'the drain lies in the tip of the apron'})
    for x, y in d.get('out', []):
        put({'how': 'under the outlane, above the apron', 'conf': 0.8}, {'type': 'kicker', 'name': 'LeftOutDrain' if x < mid else 'RightOutDrain', 'x': x, 'y': y, 'role': 'drain'})
    # what is still open
    have = {p.get('name') for p in parts}
    near = {('switch', s['switch']): s for s in pl['switches']}
    near.update({('coil', c['coil']): c for c in pl['coils']})
    for e in spec['unplaced']:
        if e.get('switch') in placed and 'switch' in e or 'coil' in e and e['coil'] in fired:
            continue
        if 'what' in e:
            done = {'flippers': {'LeftFlipper', 'RightFlipper'} <= have, 'outer walls': n > 0, 'lane guides': n > 0, 'shooter lane': 'Plunger' in have and pl['lane'], 'Drain': 'Drain' in have and len(d.get('out', [])) == 2}
            if any(v for k, v in done.items() if e['what'].startswith(k)):
                continue
        k = ('switch', e['switch']) if 'switch' in e else ('coil', e['coil']) if 'coil' in e else None
        s = near.get(k)
        if s:
            e['near'] = [s['x'], s['y']]
            if s['how'] != 'label':
                e['near_src'] = s['how']
        un.append(e)
    un += [{**g, 'milestone': 'M3', 'from': 'the assembly page: which way does it let a ball through?'} for g in pl.get('gates', [])]
    un += [{'what': 'a ramp\'s entry: which ramp is it?', 'near': [r['x'], r['y']], 'width': r['width'], 'up': r['up'], 'plate': r['plate'], 'milestone': 'M4',
            'from': '%s; its path from photos, its heights from the ramp\'s assembly drawing' % r['how']} for r in pl.get('ramps', [])]
    if pl.get('opened'):
        spec['opened'] = pl['opened']        # walls read_figures.py took for a mere line, and where
    spec['unplaced'] = un
    spec['_about'] = spec['_about'].replace('skeleton made by scripts/new_title.py', 'first draft made by scripts/draft_spec.py (skeleton: new_title.py, places: read_figures.py)')
    return spec


KICK = 22         # how fast a hole throws the ball out: a guess, no manual says it. It crosses the table at that speed


def drop_coils(targets, coils):
    """[(target, coils that raise it, coils that drop it)], by the names: 3 BANK DROP, 1-BANK DROP, L 1-BANK DROP UP and DOWN."""
    side = lambda n: (re.search(r'\b(L|R|C|U)(EFT|IGHT|TR|ENTER|PPER)?\b', n, re.I) or ' ')[0][:1].upper().strip()
    of = [e for e in coils if re.search(r'\bdrop\b|\bbank\b.*\breset\b', e['label'], re.I)]
    for t in targets:
        mine = [e for e in of if side(e['label']) in ('', side(t['name']))]
        yield t, [e for e in mine if not re.search(r'\bdown\b|\btrip\b', e['label'], re.I)], [e for e in mine if re.search(r'\bdown\b|\btrip\b', e['label'], re.I)]


def run(floor, x, y, way, most=900):
    """How far a ball rolls from a hole in a VPX direction before it meets something. The first 45 units are the hole's own mouth."""
    u, v = math.sin(math.radians(way)), -math.cos(math.radians(way))
    for k in range(20, most, 3):
        i, j = int(round(y + k * v)), int(round(x + k * u))
        if not (0 <= i < floor.lab.shape[0] and 0 <= j < floor.lab.shape[1]) or floor.lab[i, j] != floor.main and k > 45 or not floor.fits[i, j]:
            return k
    return most


def aim(floor, x, y):
    """The way a hole kicks, as far as a drawing tells: the longest free roll, not down the middle between the flippers. (VPX angle, how far)"""
    (ax, ay), (bx, by) = sorted(floor.bats)
    best = (0, 180)
    far = {a: run(floor, x, y, a) for a in range(0, 360, 3)}
    for a in far:
        long = min(far[a], far[(a + 3) % 360], far[(a - 3) % 360])
        u, v = math.sin(math.radians(a)), -math.cos(math.radians(a))
        if v > 0.05:
            at = x + (ay - y) / v * u
            if ax + 60 < at < bx - 60 and (ay - y) / v <= long + 40:
                long *= 0.4                              # straight into the drain
        best = max(best, (long, a))
    same = [a for a in far if min(far[a], far[(a + 3) % 360], far[(a - 3) % 360]) > 0.93 * best[0] and abs((a - best[1] + 180) % 360 - 180) <= 12]
    return round(best[1] + sum((a - best[1] + 180) % 360 - 180 for a in same) / max(1, len(same))) % 360, best[0]


def hang(spec, pl, floor):
    """The drawn gates that hang across a way a ball really has. One-way only when the drawing shows its flap on one side and a ball on that side has a
    way back to the flippers: else it swings both ways."""
    drawn = [g for g in pl.get('gates_drawn', []) if g['conf'] >= BUILD and 'rot' in g]
    out, solid = [], floor.solid | floor.hard
    for g in drawn:
        t = math.radians(g['rot'])
        u, n = np.array([math.cos(t), math.sin(t)]), np.array([-math.sin(t), math.cos(t)])
        c = np.array([g['x'], g['y']])
        if not all(floor.near(floor.lab == floor.main, *(c + e * 34 * n), 14) for e in (1, -1)):
            g['why'] = 'no floor on both sides of it: under a ramp or a plate, or the wrong place'
            continue
        end = []
        for e in (1, -1):
            k = 0
            while k < 75 and 0 <= int((c + e * k * u)[1]) < solid.shape[0] and 0 <= int((c + e * k * u)[0]) < solid.shape[1] and not solid[int((c + e * k * u)[1]), int((c + e * k * u)[0])]:
                k += 1
            end.append(k)
        if max(end) >= 75:                                # one end hangs free: its own length, and the round ears at its ends
            end = [g['length'] / 2 + 18] * 2
        out.append({'g': g, 'at': c + (end[0] - end[1]) / 2 * u, 'long': sum(end), 'n': n, 'u': u, 'way': g['way']})
    while True:                                           # where a ball gets to when every one-way gate is shut from behind
        cut = floor.fits.copy()
        ways = [q for q in out if q['way'] is not None]
        for q in ways:
            cut &= ~floor.paint([('bar', tuple(q['at'] - q['u'] * (q['long'] / 2 + 6)), tuple(q['at'] + q['u'] * (q['long'] / 2 + 6)), 3)])
        lab, _ = check_floor.FS.pieces(cut, 60)
        at = lambda p: int(np.bincount(lab[max(0, int(p[1]) - 16):int(p[1]) + 17, max(0, int(p[0]) - 16):int(p[0]) + 17].ravel(), minlength=2)[1:].argmax()) + 1
        to = lambda q: np.array([math.sin(math.radians(q['way'])), -math.cos(math.radians(q['way']))])
        good, more = {at(floor.start)}, True
        for x, y in floor.exits:
            good.add(at((x, y)))
        while more:
            more = [q for q in ways if at(q['at'] - 34 * to(q)) not in good and at(q['at'] + 34 * to(q)) in good]
            good |= {at(q['at'] - 34 * to(q)) for q in more}
        stuck = [q for q in ways if at(q['at'] + 34 * to(q)) not in good]
        if not stuck:
            break
        q = min(stuck, key=lambda q: q['g']['conf'])
        q['way'] = None
        q['g']['how'] += ', but a ball there would have no way back: both ways'
    for k, q in enumerate(out, 1):
        g = q['g']
        spec['parts'].append({'type': 'gate', 'name': 'Gate_%02d' % k, 'x': round(float(q['at'][0]), 1), 'y': round(float(q['at'][1]), 1), 'rotation': round(g['rot'] if q['way'] is None else q['way'], 1), 'length': round(q['long']),
                              'two_way': q['way'] is None, 'bracket': False, 'label': g['name'].title() or 'Gate', 'milestone': 'M3', 'approx': True,
                              'src': 'read_figures: %s (confidence %.2f); %s' % (g['how'], g['conf'], 'which way is not known: the assembly page or a video' if q['way'] is None else 'one way: a guess from the flap\'s side')})
    for g in pl.get('gates_drawn', []):
        if g['conf'] < BUILD or 'why' in g:
            spec['unplaced'].append({'what': 'gate: %s' % (g['name'] or 'by a plate'), 'near': [g['x'], g['y']], 'milestone': 'M3', 'from': g.get('why') or g['how']})


def devices(spec, pl):
    """What needs the finished floor: gates, and which way the holes kick."""
    try:
        f = check_floor.Floor(spec)
    except SystemExit:
        return
    hang(spec, pl, f)
    for p in spec['parts']:
        if p.get('role') == 'vuk':
            p['kick_angle'], far = aim(f, p['x'], p['y'])
            p['src'] += '; kicks where the ball has the longest free way, %d units; angle and force are guesses' % far


def mend(spec):
    """check_floor.py's mending on the draft. Returns the switches no ball gets to afterwards."""
    try:
        check_floor.mend(check_floor.Floor(spec))
        spec['opened'] = spec.get('opened', []) + spec.pop('mended')
        f = check_floor.Floor(spec)
        shut = f.no_way()
    except SystemExit as e:           # no two flippers, or no room above them: nothing to roll a ball on
        print('the floor was not looked at: %s' % e)
        return set()
    for p in [p for p in spec['parts'] if p.get('role') == 'drain' and not p.get('fit_ok')]:         # gen_table.py builds no hole a ball can't lie in
        rest = dict(spec, parts=[q for q in spec['parts'] if q is not p])
        if inside_any_wall(rest, p['x'], p['y'], 25.5):
            near = sorted((math.hypot(dx, dy), p['x'] + dx, p['y'] + dy) for dx in range(-60, 61, 3) for dy in range(-60, 61, 3))
            at = next((q[1:] for q in near if f.lab[int(q[2]), int(q[1])] == f.main and not inside_any_wall(rest, *q[1:], 26.5)), None)
            if at:
                p.update(x=at[0], y=at[1])
                p['src'] += '; moved to the nearest place with room for a ball'
    for p in shut:
        p['approx'] = True
        p['src'] += '; no ball gets to it: a wall too many, or the wrong place'
    return {p['switch'] for p in shut}


def lights(pl):
    """The lamps in lights_file form, already in table units."""
    out = []
    for l in pl['lamps']:
        k = l['part']
        n = l['lamps']
        e = [str(n[0]) if len(n) == 1 else '%d-%d' % (n[0], n[-1]), l['x'], l['y'], k]
        if k == 'insert' and l['conf'] >= BUILD:
            x = {'at': [l['x'], l['y']], 'src': '%s (confidence %.2f)' % (l['how'], l['conf'])}
            if 'r' in l:
                x['r'] = l['r']
            elif 'outline' in l:
                x['outline'] = l['outline']
            else:
                x['r'] = round(min(l['size']) / 2, 1)
            e.append(x)
        out.append(e)
    return {'_about': 'Lamps read from the manual by read_figures.py, in VPX units. Inserts with "at" have their outline; the others stand at their number. No colours yet.',
            'map': {'cx': 0, 'cx_fig': 0, 'cy': 0, 'cy_fig': 0, 'scale': 1}, 'lamps': out}


WHY = [
    (lambda p: p['how'].startswith('label') and 'shared' in p['how'], 'one number box for several parts: tell them apart'),
    (lambda p: p['how'].startswith('label') and p.get('part') == 'light beam', 'a light beam has no outline: find its two brackets and the lane between them'),
    (lambda p: p['how'].startswith('label'), 'only the number\'s place is known: which part is it?'),
    (lambda p: 'hidden' in p['how'], 'a slot of which one end is covered'),
    (lambda p: p['how'].startswith('half a ring'), 'only half a ring is drawn: is the hole there, or just the lip a ball rolls out over?'),
    (lambda p: p['how'].startswith('not drawn'), 'the figure doesn\'t show it: does it hang across this lane?'),
    (lambda p: p['how'].startswith('half its slot'), 'only half its slot shows'),
    (lambda p: 'reduced to three corners' in p['how'], 'the plastic\'s outline, not the rubber: set the three posts'),
    (lambda p: True, 'another outline is nearly as close, or the number was hard to read'),
]


def looks(man, pl, folder, spec, shut=()):
    """look.html: one small picture per thing below the confidence that needs no look, by milestone. On top what milestone 1 still lacks."""
    when = {(k, e[k]): e['milestone'] for e in spec['parts'] + spec['unplaced'] for k in ('switch', 'coil') if isinstance(e.get(k), int) and 'milestone' in e}
    items = []
    for kind, page, name in (('switches', 'switches', lambda p: 'switch %d %s' % (p['switch'], p['name'])), ('slings', 'rubbers', lambda p: 'switch %d, %s sling' % (p['switch'], p['side'])),
                             ('coils', 'drivers', lambda p: 'coil %d %s' % (p['coil'], p['name'])), ('posts', 'rubbers', lambda p: 'post, ring %s' % p['ring']),
                             ('lamps', 'lights', lambda p: 'lamp %s %s' % ('-'.join(str(v) for v in sorted({p['lamps'][0], p['lamps'][-1]})), p['name']))):
        boxes = {}
        for p in pl[kind]:
            if kind == 'switches' and p['switch'] in shut:
                items.append((kind, page, [name(p)], p, 'no ball gets to it: a wall too many, or the wrong place'))
                continue
            if p['conf'] >= RF.LOOK or kind == 'coils' and p['how'] != 'label' or p.get('part') == 'gi':
                continue                      # a bulb under a plastic: its number stands about where it is, and nothing plays against it
            if kind == 'switches' and (p['part'] in ('flipper', 'wall') or re.match('trough', p['name'], re.I)):
                continue                      # no place of its own: the flipper, the sling and the trough have it
            if 'shared' in p['how']:          # one box, one picture
                b = tuple(p['label'])
                if b in boxes:
                    boxes[b].append(name(p))
                    continue
                boxes[b] = [name(p)]
            items.append((kind, page, boxes[tuple(p['label'])] if 'shared' in p['how'] else [name(p)], p, next(t for f, t in WHY if f(p))))
    items = [(k, g, n[0] if len(n) == 1 else '%s and %d more' % (n[0], len(n) - 1), p, w) for k, g, n, p, w in items]
    low = (pl.get('drains') or {}).get('drain', [0, pl['size'][1]])[1]
    for x, y, a in pl.get('cut_off', []):
        if y > low - 60 or any(math.hypot(x - s['x'], y - s['y']) < 60 for s in pl['switches'] if s['part'] == 'bumper'):
            continue                          # under the apron, or a pop's cap
        items.append(('floor', 'rubbers', 'floor at %.0f, %.0f' % (x, y), {'x': x, 'y': y, 'conf': 0.5, 'how': 'room for a ball that no ball gets to'}, 'a gate, a ramp\'s flap or a toy: is there a way in?'))
    for t, e in pl['not_found']['rubbers']:
        items.append(('posts', 'rubbers', 'rubber %s' % t, {'x': e[0], 'y': e[1], 'conf': 0.0, 'how': 'no round thing at the end of this leader line'}, 'where is its post?'))
    pics = os.path.join(folder, 'look')
    os.makedirs(pics, exist_ok=True)
    for f in os.listdir(pics):
        if re.fullmatch(r'\d{3}\.png', f):
            os.remove(os.path.join(pics, f))
    sheets = {}
    z, R = 2, 80
    for page in {i[1] for i in items}:
        if page in man.views and man.onto(page):
            m = [[v * z for v in r] for r in man.onto(page)['m']]
            sheets[page] = Image.fromarray(RF.FA.picture(man.page(page), m, man.width * z, man.height * z, RF.M * z, True)[0])
    rows = []
    for i, (kind, page, name, p, why) in enumerate(items):
        if page not in sheets:
            continue
        im, o = sheets[page], RF.M
        pts = p.get('points') or [[p['x'], p['y']]]
        cx, cy = np.mean([q[0] for q in pts]), np.mean([q[1] for q in pts])
        r = R if len(pts) == 1 else 150
        c = im.crop(tuple(int((v + o) * z) for v in (cx - r, cy - r, cx + r, cy + r))).resize((320, 320), Image.LANCZOS)
        d = ImageDraw.Draw(c)
        k = 160 / r
        T = lambda x, y: ((x - cx + r) * k, (y - cy + r) * k)
        if len(pts) > 1:
            q = [T(*v) for v in pts]
            d.line(q + q[:1], fill=(220, 0, 0), width=2)
        else:
            x, y = T(p['x'], p['y'])
            d.line([(x - 9, y), (x + 9, y)], fill=(220, 0, 0), width=2)
            d.line([(x, y - 9), (x, y + 9)], fill=(220, 0, 0), width=2)
        f = '%03d.png' % i
        c.save(os.path.join(pics, f))
        rows.append((kind, name, p, why, f))
    stage = lambda kind, p: {'posts': 'M3', 'floor': 'M3', 'lamps': 'lamps', 'slings': 'M1'}.get(kind) or when.get((kind[:-1] if kind == 'coils' else 'switch', p.get('coil', p.get('switch'))), 'M2')
    rows = [(stage(kind, p), *r) for r in rows for kind, p in [(r[0], r[2])]]
    lack = [e.get('label', e.get('what')) for e in spec['unplaced'] if e['milestone'] == 'M1'] + ['%s.%s' % (s, k) for s in ('trough', 'coils', 'flipper_eos') for k, v in spec[s].items() if v is None]
    title = {'M1': 'Milestone 1: the flat table', 'M2': 'Milestone 2: switches', 'M3': 'Milestone 3: posts and lanes', 'M4': 'Milestone 4: ramps', 'M5': 'Milestone 5: mechs', 'lamps': 'Lamps: nothing plays against them'}
    out = ['<!DOCTYPE html><html lang="en"><meta charset="utf-8"><title>What needs a look</title><style>body{font:15px system-ui;margin:24px;background:#fff;color:#111}'
           '.g{display:flex;flex-wrap:wrap;gap:14px}.c{width:320px}.c img{display:block;border:1px solid #bbb}.c b{display:block;margin-top:6px}.w{color:#555}</style>',
           '<h1>What needs a look: %d</h1><p><b>%s</b> The red cross is the place that was read. The small numbers are table units; 47 are an inch.</p>'
           % (len(rows), 'Milestone 1 still lacks: %s.' % html.escape('; '.join(lack)) if lack else 'Nothing here stands in the way of milestone 1: build it now, look through this list afterwards.')]
    for k, t in title.items():
        v = [r for r in rows if r[0] == k]
        if v:
            out.append('<h2>%s (%d)</h2><div class="g">' % (t, len(v)))
            for _, _, name, p, why, f in sorted(v, key=lambda r: r[3]['conf']):
                out.append('<div class="c"><img src="look/%s" width="320" height="320" alt=""><b>%s</b><div>%s</div><div class="w">%.0f, %.0f, confidence %.2f, %s</div></div>'
                           % (f, html.escape(name), html.escape(why), p.get('x', 0), p.get('y', 0), p['conf'], html.escape(p['how'])))
            out.append('</div>')
    out.append('<h2>Walls</h2><p>Green: where a ball gets to. Blue: the outlines in the draft.</p><img src="walls.png" alt=""></html>')
    with open(os.path.join(folder, 'look.html'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(out))
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    for n in ('places', 'pdf', 'index', 'devices', 'work', 'title', 'out'):
        ap.add_argument('--' + n, required=True)
    ap.add_argument('--frame', nargs=5, type=float)
    a = ap.parse_args()
    pl = json.load(open(a.places, encoding='utf-8'))
    folder = os.path.dirname(os.path.abspath(a.places))
    if os.path.exists(a.out):
        raise SystemExit('%s exists: a draft never overwrites a spec' % a.out)
    new_title.new(SimpleNamespace(devices=a.devices, index=a.index, title=a.title, work=a.work, out=a.out, quiet=True))
    spec = json.load(open(a.out, encoding='utf-8'))
    if not spec['table'].get('height'):
        spec['table']['height'] = pl['size'][1]
    fill(spec, pl)
    shut = mend(spec)
    devices(spec, pl)
    name = os.path.splitext(os.path.basename(a.out))[0] + '-lights.json'
    spec['table']['lights_file'] = name
    dump_spec(spec, a.out)
    with open(os.path.join(os.path.dirname(os.path.abspath(a.out)), name), 'w', encoding='utf-8') as f:
        json.dump(lights(pl), f, indent=1, ensure_ascii=False)
    print('\ndraft: %s' % a.out)
    new_title.left(a.out)
    man = RF.Manual(SimpleNamespace(pdf=a.pdf, index=a.index, out=folder, fresh=None, frame=a.frame))
    rows = looks(man, pl, folder, spec, shut)
    by = {}
    for r in rows:
        by[r[1]] = by.get(r[1], 0) + 1
    print('to look at: %s\n  %s' % (', '.join('%s %d' % kv for kv in by.items()), os.path.join(folder, 'look.html')))


if __name__ == '__main__':
    main()
