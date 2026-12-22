"""The light plan (titles/<set>/looks-light.json). gen_table.py puts it into the finished pack with apply(), when the title's looks file
names it ("light"). As a program: into a copy of a built pack, to try other values. Never for a real build.

    python -X utf8 apply_light.py --pack <build>/<rev>/pack --looks titles/<set>/looks-light.json --lights titles/<set>/lights-*.json
                                  --out <build>/<new rev>/pack [--skip table.exposure lights.gi_fill ...]

Applies 'table', 'probe', 'materials' (named ones) and 'lights' by kind (gi, gi_fill, insert, flash_insert, flash_dome,
dome_on_toy = a flasher that a looks step hung on its toy, flood, pop).
"lamp_white" moves a kind's own lamp colours that far to "white_is"; an RGB lamp ('62-64') keeps its colours, the ROM mixes them.
Not applied: 'parts' and '_art_parts' (looks_build.py), lights.window (the looks file hides these lights, their faces glow instead)
and lights.insert.art_dim_linear (it is in the playfield image: playfield.inserts.dim). 'ini' goes beside the table (Build-Table.ps1).
Prints every value it changed, and stops when a key of the plan is not in the pack.
"""
import argparse, copy, glob, json, math, os, re, shutil, sys

FIELDS = {'falloff': 'radius', 'falloff_factor': None, 'art_dim_linear': None, 'light_radius': None, 'drawn': None, 'radius': None, 'lamp_white': None, 'white_is': None}   # plan name -> key in the pack (None: not a plain key)
RAISED = 100   # a flasher glow hanging higher than this was put on a toy by a looks step: it stays there and follows 'dome_on_toy'


def main():
    p = argparse.ArgumentParser(); p.add_argument('--pack', required=True); p.add_argument('--looks', required=True); p.add_argument('--lights', required=True)
    p.add_argument('--out', required=True); p.add_argument('--skip', nargs='*', default=[]); a = p.parse_args()
    if os.path.exists(a.out): sys.exit(f'exists (new folders only): {a.out}')
    shutil.copytree(a.pack, a.out)
    log, n = apply(a.out, a.looks, a.lights, a.skip)
    for x in log: print(x)
    print('lights changed:', n)


def whiter(c, share, white):
    """c (0x00BBGGRR, as in the pack) moved this share of the way to white ('#rrggbb')"""
    w = [int(white[i:i + 2], 16) for i in (1, 3, 5)]
    return sum(round((c >> 8 * i & 255) * (1 - share) + w[i] * share) << 8 * i for i in range(3))


def apply(pack, looks, lights, skip=()):
    """changes the pack; returns what it changed and how many lights of each kind"""
    a = argparse.Namespace(pack=pack, out=pack, looks=looks, lights=lights, skip=list(skip))
    k = json.load(open(a.looks, encoding='utf-8')); log = []
    read = lambda f: json.load(open(f, encoding='utf-8'))
    def write(f, d): json.dump(d, open(f, 'w', encoding='utf-8'), indent=2)
    def put(d, key, v, where):
        if key not in d: sys.exit(f'{where}: no "{key}" in the pack')
        if d[key] != v or type(d[key]) is not type(v) and not isinstance(v, int): log.append(f'{where}.{key}: {d[key]} -> {v}'); d[key] = v

    def section(name, f, items):
        if name in a.skip: return
        d = read(f)
        for key, v in items.items():
            if isinstance(v, dict) and f'{name}.{key}' not in a.skip: put(d, key, v['value'], name)
        write(f, d)
    tf = os.path.join(a.out, 'table.json')
    section('table', tf, k['table'])
    for f in glob.glob(os.path.join(a.out, 'renderprobes', '*.json')): section('probe', f, k['probe'])
    for m, items in k['materials'].items():
        if not m.startswith('_'): section('materials', os.path.join(a.out, 'materials', m + '.json'), items)

    seen, n = {}, {}
    for e in read(a.lights)['lamps']:
        x = e[4] if len(e) > 4 else {}
        lamp = e[0].split('-')[0]; i = seen.get(lamp, 0); seen[lamp] = i + 1
        kind = {'flash': 'flash_insert' if 'r' in x else 'flash_dome'}.get(e[3], e[3])
        if kind == 'window' or f'lights.{kind}' in a.skip: continue
        f = os.path.join(a.out, 'parts', f'L{lamp}' + (f'_{i}' if i else '') + '.json'); d = read(f); before = copy.deepcopy(d)
        if kind == 'flash_dome' and d['bulb_halo_height'] > RAISED and 'dome_on_toy' in k['lights']:
            kind = 'dome_on_toy'; r, z = k['lights'][kind]['radius']['value'], d['center']
            d['dragpoints'] = [dict(d['dragpoints'][0], center=dict(x=z['x'] + r * math.cos(math.pi * q / 8), y=z['y'] - r * math.sin(math.pi * q / 8)), smooth=True) for q in range(16)]
        for key, v in k['lights'][kind].items():
            if isinstance(v, dict) and FIELDS.get(key, key): put(d, FIELDS.get(key, key), v['value'], kind)
        if 'lamp_white' in k['lights'][kind] and '-' not in e[0]:
            w, z = k['lights'][kind]['lamp_white']['value'], k['lights'][kind]['white_is']['value']
            for key in ('color', 'color2'): put(d, key, whiter(d[key], w, z), kind)
        if d != before: write(f, d); n[kind] = n.get(kind, 0) + 1

    if 'lights.gi_fill' not in a.skip:
        g = k['lights']['gi_fill']; t = read(tf); sf = os.path.join(a.out, 'script.vbs'); s = open(sf, encoding='utf-8', newline='').read()
        for z in g['list']:
            d = read(os.path.join(a.pack, 'parts', f'L{z["lamp"]}.json')); pt = d['dragpoints'][0]
            d['center'] = dict(x=float(z['at'][0]), y=float(z['at'][1])); d['intensity'] = z['intensity']; d['color2'] = g['color']['value']
            d['dragpoints'] = [dict(pt, center=dict(x=float(x), y=float(y))) for x, y in z['outline']]
            for key, v in g.items():
                if isinstance(v, dict): d[FIELDS.get(key, key)] = v['value']
            write(os.path.join(a.out, 'parts', z['name'] + '.json'), d)
            t['parts'].insert(t['parts'].index(f'L{z["lamp"]}'), z['name'])   # before the string's bulbs
            s, c = re.subn(rf'(Lights\({z["lamp"]}\) = Array\()', rf'\g<1>{z["name"]}, ', s)
            if c != 1: sys.exit(f'script.vbs: {c} lines for Lights({z["lamp"]})')
            n['gi_fill'] = n.get('gi_fill', 0) + 1
        write(tf, t); open(sf, 'w', encoding='utf-8', newline='').write(s)
    return sorted(set(log)), n


if __name__ == '__main__':
    main()
