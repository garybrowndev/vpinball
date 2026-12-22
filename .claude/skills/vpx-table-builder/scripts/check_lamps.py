"""Lamp check of an AUTOTEST play test: every playfield lamp must light, where the drawing puts it, in its colours.

The harness's lamp watch (templates/autotest.vbs ATLampWatch) logs each light part the first time the ROM lights it,
as the running table has it:  AT 12.30s LAMP 138 L138 261,211 s=1
This reads those lines from every run's at.log and checks them against the spec's lights file
(titles/<set>/lights-*.json, the drawing positions mapped to VPX units, the same mapping gen_table.py builds with):
- every light part of every lamp lit at least once (the ROM drives that lamp number, and core.vbs reaches the part);
- the part was lit under the lamp number the lights file gives it;
- the part sits where the lights file puts it (within --tol VPX units);
- with --pack (the build's round-trip pack: the .vpx converted back), the built part has the colours the build must give it:
  the lights file's (color, color2), put through the title's light plan by apply_light.py itself (want_colours).

    python scripts/check_lamps.py <at.log>[;<at.log>...] titles/<set>/spec.json [--pack build/<rev>/roundtrip] [--tol 1] [--need 183,187] [--out report.txt]

Exit 0: all pass. Exit 1: a lamp never lit, or a part is out of place or the wrong colour. Exit 2: no LAMP lines at all
(a build without the lamp watch).
"""
import argparse
import json
import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.dirname(__file__))
from apply_light import apply   # noqa: E402
from gen_table import lamp_channels, lights_from_figure   # noqa: E402
from looks_build import load, move_lamps   # noqa: E402

LINE = re.compile(r'AT ([\d.]+)s LAMP (\d+) (\S+) (-?[\d.]+),(-?[\d.]+) s=([\d.]+)')


def want_colours(parts, pack, plan, lights):
    """{part name: (color, color2)} the build must have. gen_table.py writes the lights file's colours into the parts and lets
    apply_light.py change them. The same here, on copies of the built light parts: no rule and no number of the plan is repeated."""
    out = {}
    with tempfile.TemporaryDirectory() as tmp:
        os.mkdir(os.path.join(tmp, 'parts'))
        path = {p['name']: os.path.join(tmp, 'parts', p['name'] + '.json') for p in parts}
        for p in parts:
            d = load(os.path.join(pack, 'parts', p['name'] + '.json'))
            c = int(p.get('color', 4243711))
            d.update(color=c, color2=int(p.get('color2', c)))
            if 'height' in p:   # how high a flasher hangs decides whether it counts as one on a toy
                d['bulb_halo_height'] = float(p['height'])
            with open(path[p['name']], 'w', encoding='utf-8') as f:
                json.dump(d, f)
        if plan:
            apply(tmp, plan, lights, skip=('table', 'probe', 'materials', 'lights.gi_fill'))
        for name, f in path.items():
            d = load(f)
            out[name] = (d['color'], d['color2'])
    return out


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
    here, looks = os.path.dirname(os.path.abspath(a.spec)), spec['table'].get('looks_file')
    parts = move_lamps(lights_from_figure(os.path.join(here, lf)), a.spec)
    want = {name: dict(p, lamp=n, part=p['name']) for p in parts for n, name in lamp_channels(p)}
    plan = load(os.path.join(here, looks)).get('light') if looks else None
    colours = want_colours(parts, a.pack, os.path.join(here, plan) if plan else None, os.path.join(here, lf)) if a.pack else {}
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
            built = load(os.path.join(a.pack, 'parts', p['part'] + '.json'))
            if (built['color'], built['color2']) != colours[p['part']]:
                why.append('built colours %06x/%06x, must be %06x/%06x (BGR; lights file and light plan)' % (built['color'], built['color2'], *colours[p['part']]))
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
