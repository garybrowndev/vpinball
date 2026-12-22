"""Start a title: a spec skeleton from the game's own device list, and what is still missing from it.

    python -I -X utf8 new_title.py new --devices <set>.csv --work <work_folder> --title "The Munsters Pro (Stern 2019)" \\
           --out titles/<name>/spec.json [--index <work>\\manual\\index.json]
    python -I -X utf8 new_title.py left titles/<name>/spec.json          what has no place yet, per milestone

The device list (Get-DeviceList.ps1) gives every number, so nothing is typed from the manual: trough switches in order, jam,
balls, trough / plunger / flipper / sling / pop coils, end-of-stroke switches. It gives no positions: every playfield device
goes into "unplaced" with a guessed part type and milestone, and moves into "parts" once it has x, y and a "src" from the
manual's figures. gen_table.py ignores "unplaced"; parts_coverage.py counts those devices as MISSING. The size, the playfield
image and the frame come from the switch figure (manual_index.py, --index).
The guesses come from the device's name only. Check each one against the figure and the assembly page.
"""
import argparse
import csv
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from spec_fmt import dump_spec   # noqa: E402

WIDTH = 952   # 20.25 in, Stern's usual playfield width (def.h: 47.06 units per inch); the figure's frame has to confirm it

# the games with a small main display, from VPMU's src/spike2/README.md (read 2026-12-22): Bond 60th and the two Home Editions have an
# 800 x 480 LCD, every other set the 1360 x 768 one (gen_table.py's and Build-Table.ps1's default)
SMALL_LCD = re.compile(r'(jb60_\w+|(swars|jpark)_\d+e)$')

# (name pattern, part type or section, milestone, note): the first match wins. M1 is the flat table that plays a whole game.
SWITCH_RULES = [
    (r'flipper eos', 'flipper', 'M5', 'the "eos" of its flipper part, not a part of its own'),
    (r'outlane|\breturn\b|inlane', 'trigger', 'M1', ''),
    (r'top lane', 'trigger', 'M1', ''),
    (r'^shooter lane$', 'trigger', 'M1', 'where the ball rests on the plunger'),
    (r'shooter lane', 'trigger', 'M2', 'a second switch in the shooter lane'),
    (r'\bsling(shot)?\b', 'wall (sling)', 'M1', ''),
    (r'pop bumper$', 'bumper', 'M1', ''),
    (r'spinner', 'spinner', 'M2', ''),
    (r'drop', 'droptarget', 'M5', 'needs its reset coil: until then leave it out'),
    (r'target|\d.?bank\b', 'target', 'M2', ''),
    (r'eject|vuk|scoop|kicker|saucer', 'kicker (vuk)', 'M2', 'a hole or a kicker: read how the ball gets in and out from its assembly page'),
    (r'lock', 'lock', 'M5', 'a lock switch goes in with its lock'),
    (r'ramp|made', 'trigger on a ramp', 'M4', 'goes in with its ramp'),
    (r'motor|home|away|position|sensor|\bup\b(?! post)|\bdown\b', 'motor toy', 'M5', 'VPMU may move the toy and close this itself: see the details column'),
    (r'opto|magnet', 'trigger (opto)', 'M5', 'which toy or lane it watches: read the figure'),
    (r'orbit|loop|lane|rollover|enter|exit', 'trigger', 'M2', 'reached once the orbits are traced (M3)'),
]
COIL_RULES = [
    (r'\bflip(per)?\b', 'flipper', 'M5', 'an upper or lower extra flipper: its part takes this number as "coil" and its end-of-stroke switch as "eos"'),
    (r'eject|vuk|kicker|scoop', 'kicker (vuk)', 'M2', 'kicks the ball out of its hole'),
    (r'reset|trip|\bdrop\b', 'mech (drop_reset)', 'M5', 'raises its drop targets; DOWN or TRIP drops them (mech drop_trip)'),
    (r'gate', 'mech (gate)', 'M5', ''),
    (r'post', 'mech (post)', 'M5', ''),
    (r'magnet', 'mech (magnet)', 'M5', 'a trigger with role "magnet" and a mech of kind "magnet"'),
    (r'', 'mech', 'M5', 'read what it moves from its assembly page'),
]


def rule(name, rules):
    for pat, *rest in rules:
        if re.search(pat, name, re.I):
            return rest
    return ['?', 'M2', 'no rule for this name']


def find(rows, kind, pattern):
    return [r for r in rows if r['kind'] == kind and r['pinmame'].isdigit() and re.search(pattern, r['name'].strip(), re.I)]


def one(rows, kind, pattern, what):
    hit = find(rows, kind, pattern)
    if len(hit) != 1:                  # null in the spec: left() names it among the missing values
        print('%s: %d devices match "%s" (%s): set it by hand' % (what, len(hit), pattern, ', '.join(r['name'] for r in hit)))
        return None
    return int(hit[0]['pinmame'])


def new(a):
    with open(a.devices, encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))
    rom = os.path.splitext(os.path.basename(a.devices))[0]
    index = json.load(open(a.index, encoding='utf-8')) if a.index else {}
    fig = index.get('top_views', {}).get('switches') or {}
    frame = fig.get('frame_pt')
    trough = sorted(find(rows, 'switch', r'^trough \d+$'), key=lambda r: int(r['name'].split()[-1]))
    if not trough:
        raise SystemExit('no switches named "Trough n" in %s' % a.devices)
    pops = find(rows, 'coil', r'pop bumper|^top sling$')
    spec = {
        '_about': '%s, skeleton made by scripts/new_title.py from VPMU\'s device list of %s. Coordinates are VPX units read off the '
                  'manual\'s switch figure rendered at 1 px per unit. "src" says where a value came from; "approx" marks hand-read '
                  'values. "unplaced" = devices with a number but no position yet: they are not built.' % (a.title, rom),
        'table': {
            'file_stem': '%s Claude M1' % a.title,
            'table_name': '%s (Claude build)' % re.sub(r'\s*\(.*\)$', '', a.title),
            'author': 'Claude (vpx-table-builder)', 'version': '0.1.0-m1', 'rom': rom, 'work_folder': a.work, 'b2s_name': rom,
            'width': WIDTH, 'height': round(WIDTH * fig['aspect']) if frame else None,
            'playfield_image': 'manual/pf_switches.png',
            'figure': {'pdf_page': fig.get('page'), 'frame_pt': frame},
            **({'display': [800, 480]} if SMALL_LCD.match(rom) else {}),
        },
        'parts': [
            {'type': 'timer', 'name': 'PinMAMETimer', 'interval': 1, 'enabled': False},
            {'type': 'timer', 'name': 'PulseTimer', 'interval': 1, 'enabled': False},
        ],
        'trough': {
            'switches': [int(r['pinmame']) for r in trough], 'jam': one(rows, 'switch', r'^trough jam$', 'trough jam'),
            'balls': sum('closed at rest' in r['details'] for r in trough), 'coil': one(rows, 'coil', r'^trough$', 'trough coil'),
            'src': 'device list %s.csv: Trough 1 first; balls = the trough switches closed at rest' % rom,
        },
        'coils': {
            'auto_plunger': one(rows, 'coil', r'^auto ?plunger$', 'auto plunger'),
            'left_flipper': one(rows, 'coil', r'^left flipper$', 'left flipper'), 'right_flipper': one(rows, 'coil', r'^right flipper$', 'right flipper'),
            'left_sling': one(rows, 'coil', r'^left sling(shot)?$', 'left sling'), 'right_sling': one(rows, 'coil', r'^right sling(shot)?$', 'right sling'),
            'pops': [int(r['pinmame']) for r in pops],
        },
        'flipper_eos': {'left': one(rows, 'switch', r'^left flipper eos$', 'left EOS'), 'right': one(rows, 'switch', r'^right flipper eos$', 'right EOS')},
    }
    used = {('switch', n) for n in spec['trough']['switches'] + [spec['trough']['jam']] + list(spec['flipper_eos'].values())}
    used |= {('coil', spec['trough']['coil'])} | {('coil', n) for v in spec['coils'].values() for n in (v if isinstance(v, list) else [v])}
    # what no device list names, but no ball can do without
    trace = [('flippers LeftFlipper and RightFlipper: pivots, length, start and end angle', 'the switch figure\'s bat outlines'),
             ('outer walls, top arch, apron', 'the rubber figure (drawn without ramps) first'),
             ('lane guides: outlane / return lane dividers, return lane to flipper', 'the rubber figure; the guide\'s end is computed from the flipper (retro M3)'),
             ('shooter lane walls; plunger, swPlunger (impulse_plunger), BallRelease (trough_exit)', 'the switch figure; the ball drops onto the plunger from above (lesson 55)'),
             ('Drain, LeftOutDrain, RightOutDrain (role drain)', 'under the apron')]
    un = [{'what': w, 'milestone': 'M1', 'from': s} for w, s in trace]
    for r in rows:
        if r['kind'] not in ('switch', 'coil', 'motor', 'servo') or not r['pinmame']:
            continue
        n = int(re.sub(r'\D', '', r['pinmame']))
        node = r['address'].split('-')[0]
        kind = 'motor' if r['kind'] in ('motor', 'servo') else r['kind']
        if node in ('', '0', '1', '4', '12') or (kind, n) in used or re.search(r'flipper button', r['name'], re.I):
            continue   # the cabinet, the CPU board, the QR scanner and the topper are not on the playfield
        t, m, note = rule(r['name'], SWITCH_RULES if kind == 'switch' else COIL_RULES)
        e = {kind: n, 'label': r['name'].strip(), 'address': r['address'], 'guess': t if kind != 'motor' else 'motor toy', 'milestone': m if kind != 'motor' else 'M5'}
        if note or r['details']:
            e['note'] = '; '.join(x for x in (note, r['details']) if x)
        un.append(e)
    spec['unplaced'] = un
    if os.path.exists(a.out):
        raise SystemExit('%s exists: a skeleton never overwrites a spec' % a.out)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    dump_spec(spec, a.out)
    if not getattr(a, 'quiet', False):       # draft_spec.py goes on filling it in and prints what is left then
        print('skeleton written: %s' % a.out)
        left(a.out)


def left(path):
    spec = json.load(open(path, encoding='utf-8'))
    holes = [k for k in ('width', 'height') if not spec['table'].get(k)] + (['figure.frame_pt'] if not (spec['table'].get('figure') or {}).get('frame_pt') else [])
    holes += ['%s.%s' % (s, k) for s in ('trough', 'coils', 'flipper_eos') for k, v in (spec.get(s) or {}).items() if v is None]
    print('%s: %d parts placed%s' % (spec['table']['rom'], len([p for p in spec['parts'] if p['type'] != 'timer']), ', table values missing: ' + ', '.join(holes) if holes else ''))
    by = {}
    for e in spec.get('unplaced', []):
        by.setdefault(e['milestone'], []).append(e)
    for m in sorted(by):
        print('%s: %d without a place' % (m, len(by[m])))
        for e in by[m]:
            num = ' '.join('%s %s' % (k, e[k]) for k in ('switch', 'coil', 'motor') if k in e)
            print('  %-10s %-34s %s' % (num, e.get('label', e.get('what')), e.get('guess', e.get('from'))))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    n = sub.add_parser('new')
    n.add_argument('--devices', required=True)
    n.add_argument('--work', required=True, help='folder under F:\\Spike2\\builder')
    n.add_argument('--title', required=True, help='file name of the table without the build: "<Game> (Stern <year>)"')
    n.add_argument('--out', required=True)
    n.add_argument('--index', help='index.json of manual_index.py')
    l = sub.add_parser('left')
    l.add_argument('spec')
    a = ap.parse_args()
    new(a) if a.cmd == 'new' else left(a.spec)


if __name__ == '__main__':
    main()
