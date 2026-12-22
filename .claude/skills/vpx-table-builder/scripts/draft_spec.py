"""The first draft of a title's spec, from the places read_figures.py read, and a page with a small picture of everything that needs a look.

    python -I -X utf8 draft_spec.py --places <work>\\manual-read\\places.json --pdf <manual.pdf> --index <work>\\manual\\index.json \\
           --devices <set>.csv --work <work folder> --title "<Game> (Stern <year>)" --out <work>\\manual-read\\spec-draft.json

The skeleton is new_title.py's (every number from the device list). Into it go the parts with a confidence of 0.5 or more: flippers,
rollovers, targets, pops, slings, posts, bands, walls, the shooter lane with its plunger, and the drains. The rest stays in "unplaced"
with "near": the place of its number on the figure. Every part's "src" says how it was found and how sure that is.
Then check_floor.py mends the read walls, as with --mend: pockets, level floors, walls just before a target ("opened" lists it). A part no
ball gets to after that is on the page to look at, however sure its place looked: a wall too many, or the wrong place.
Writes the draft, <name>-lights.json beside it (the inserts, in the form gen_table.py reads: table.lights_file) and look.html with its
pictures. All of it in the work folder: the pictures are cut from Stern's manual and never go into the repo. Copy the draft to
titles/<set>/spec.json when it has been looked through.
What it never knows: heights, ramps, toys, which way a hole kicks, one-way gates, the raised flipper angle (72, measured on Elvira).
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
    placed, lane_x = set(), None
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
        elif s['conf'] < BUILD or s['part'] not in ('trigger', 'target', 'bumper'):
            continue
        elif s['part'] == 'trigger':
            put(s, {'type': 'trigger', 'name': 'sw%d' % s['switch'], 'x': s['x'], 'y': s['y'], 'switch': s['switch'], 'label': s['name']}, m)
        elif s['part'] == 'target':
            n = 'sw%d' % s['switch']
            put(s, {'type': 'target', 'name': n + ('' if n not in [p.get('name') for p in parts] else 'b'), 'x': s['x'], 'y': s['y'], 'rot': s['rot'], 'switch': s['switch'], 'label': s['name'], 'size_x': round((s['face'] + (2.9 if s['face'] > 40 else 0)) / 1.35, 1)}, m)
        elif s['part'] == 'bumper':
            put(s, {'type': 'bumper', 'name': camel(s['name']), 'x': s['x'], 'y': s['y'], 'radius': s.get('radius', 28.5), 'switch': s['switch'], 'label': s['name']}, m)
        placed.add(s['switch'])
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
        if e.get('switch') in placed and 'switch' in e:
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
    if pl.get('opened'):
        spec['opened'] = pl['opened']        # walls read_figures.py took for a mere line, and where
    spec['unplaced'] = un
    spec['_about'] = spec['_about'].replace('skeleton made by scripts/new_title.py', 'first draft made by scripts/draft_spec.py (skeleton: new_title.py, places: read_figures.py)')
    return spec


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
