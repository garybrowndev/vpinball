"""Lamp check of an AUTOTEST play test: every playfield lamp must light, where the drawing puts it, in its colours.

The harness's lamp watch (templates/autotest.vbs ATLampWatch) logs each light part the first time the ROM lights it,
as the running table has it:  AT 12.30s LAMP 138 L138 261,211 s=1
This reads those lines from every run's at.log and checks them against the spec's lights file
(titles/<set>/lights-*.json, the drawing positions mapped to VPX units, the same mapping gen_table.py builds with):
- every light part of every lamp lit at least once (the ROM drives that lamp number, and core.vbs reaches the part);
- the part was lit under the lamp number the lights file gives it;
- the part sits where the lights file puts it (within --tol VPX units);
- with --pack (the build's round-trip pack: the .vpx converted back), the built part has the lights file's colours
  (color, color2; the light plan's for a dome on a toy). The log can't carry them: VBScript cannot hold an OLE_COLOR.

    python scripts/check_lamps.py <at.log>[;<at.log>...] titles/<set>/spec.json [--pack build/<rev>/roundtrip] [--tol 1] [--need 183,187] [--out report.txt]

Exit 0: all pass. Exit 1: a lamp never lit, or a part is out of place or the wrong colour. Exit 2: no LAMP lines at all
(a build without the lamp watch).
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
from gen_table import lamp_channels, lights_from_figure   # noqa: E402
from looks_build import load, move_lamps, moves   # noqa: E402
from apply_light import RAISED   # noqa: E402

LINE = re.compile(r'AT ([\d.]+)s LAMP (\d+) (\S+) (-?[\d.]+),(-?[\d.]+) s=([\d.]+)')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('logs')
    ap.add_argument('spec')
    ap.add_argument('--tol', type=float, default=1.0)
    ap.add_argument('--pack', help="the round-trip pack folder: check each built light part's colours")
    ap.add_argument('--need', help='a scenario run: only these lamp numbers (comma list, may be empty) must be lit')
    ap.add_argument('--out')
    a = ap.parse_args()
    with open(a.spec, encoding='utf-8') as f:
        spec = json.load(f)
    lf = spec['table'].get('lights_file')
    if not lf:
        print('lamps: the spec has no lights_file, nothing to check')
        return 0
    # one entry per lamp number a part answers to (an RGB LED: three channels, one part)
    want = {name: dict(p, lamp=n, part=p['name']) for p in move_lamps(lights_from_figure(os.path.join(os.path.dirname(a.spec), lf)), a.spec) for n, name in lamp_channels(p)}
    here, looks = os.path.dirname(os.path.abspath(a.spec)), load(a.spec)['table'].get('looks_file')
    plan = load(os.path.join(here, looks)).get('light') if looks else None
    dome = load(os.path.join(here, plan))['lights'].get('dome_on_toy', {}) if plan else {}      # the light plan gives a flasher on a toy its own colours
    up = {n for n, (_, _, h) in moves(a.spec).items() if h > RAISED}
    for p in want.values():
        if p['lamp'] in up:
            p.update({k: dome[k]['value'] for k in ('color', 'color2') if k in dome})
    seen = {}
    for lg in a.logs.split(';'):
        if not lg or not os.path.exists(lg):
            continue
        with open(lg, encoding='utf-8', errors='replace') as f:
            for line in f:
                m = LINE.search(line)
                if m and m.group(3) not in seen:
                    t, n, name, x, y, s = m.groups()
                    seen[name] = dict(t=float(t), lamp=int(n), x=float(x), y=float(y), s=float(s), log=lg)
    out = []
    say = out.append
    if not seen:
        print('lamps: no LAMP lines in the logs (built without the lamp watch?)')
        return 2
    bad, dark = [], []
    for name, p in sorted(want.items(), key=lambda kv: (kv[1]['lamp'], kv[0])):
        g = seen.get(name)
        c = int(p.get('color', 4243711))
        c2 = int(p.get('color2', c))
        why = []
        if not g:
            dark.append(name)
        else:
            if g['lamp'] != p['lamp']:
                why.append('lit as lamp %d, drawn as lamp %d' % (g['lamp'], p['lamp']))
            d = ((g['x'] - p['x']) ** 2 + (g['y'] - p['y']) ** 2) ** 0.5
            if d > a.tol:
                why.append('at %.1f,%.1f, drawn at %d,%d (%.1f off)' % (g['x'], g['y'], p['x'], p['y'], d))
        if a.pack:
            with open(os.path.join(a.pack, 'parts', p['part'] + '.json'), encoding='utf-8') as f:
                built = json.load(f)
            if (built['color'], built['color2']) != (c, c2):
                why.append('built colours %06x/%06x, lights file %06x/%06x (BGR)' % (built['color'], built['color2'], c, c2))
        if why:
            bad.append('%s (lamp %d): %s' % (name, p['lamp'], '; '.join(why)))
    if a.need is not None:   # the other lamps had no reason to light
        need = {int(n) for n in a.need.split(',') if n.strip()}
        dark = [n for n in dark if want[n]['lamp'] in need]
        want = {n: p for n, p in want.items() if n in seen or n in dark}
    lamps_all = sorted({p['lamp'] for p in want.values()})
    lamps_dark = sorted({want[n]['lamp'] for n in dark})
    say('lamps: %d of %d light parts lit by the ROM (%d of %d lamp numbers), %d out of place or wrong colour'
        % (len(want) - len(dark), len(want), len(lamps_all) - len(lamps_dark), len(lamps_all), len(bad)))
    for b in bad:
        say('  FAIL ' + b)
    if dark:
        say('  NEVER LIT: lamps ' + ', '.join(str(n) for n in lamps_dark) + ' (parts ' + ', '.join(dark) + ')')
    verdict = 'PASS' if not bad and not dark else 'FAIL'
    say('lamps: ' + verdict)
    print('\n'.join(out))
    if a.out:
        with open(a.out, 'w', encoding='utf-8') as f:
            f.write('\n'.join(out) + '\n')
    return 0 if verdict == 'PASS' else 1


if __name__ == '__main__':
    sys.exit(main())
