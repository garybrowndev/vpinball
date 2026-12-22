"""Looks parts in the build: plates, toys, their pictures and materials, from the files the looks workers make. gen_table.py calls this.

The title's looks file (spec table.looks_file) names them:
  "add": [{"file": "looks-plastics.json", "by": "plastics_image"},                       walls with a top image (plastics_image.make)
          {"file": "looks-plates.json", "by": "plates", "toys": ["house"],                .glb meshes with an atlas (plates.py build)
           "material": "PlasticPrint",
           "follow": {"HouseTurret": {"mech": 3, "axis": "RotZ", "from": [0, 360], "to": [0, 360]}}}]
  "hide": ["RightBankBlock", ...]      parts of the spec that a plate covers: not drawn, still solid
  "material": {"Apron": "ApronSide"}   another material for a part of the spec (looks only: its physics stay)
"follow": the part turns or moves with a motor of the game: Controller.GetMech(mech) between "from" gives the axis a value between "to".
Axis: RotX, RotY, RotZ, ObjRotZ, TransX, TransY, TransZ, X, Y, Z (a primitive's script properties).

Looks never touch play, by construction:
- these parts are not in spec["parts"]: the geometry checks, the drop sweep, the test script and the shots never see them;
- a wall gets no collision and no hit event, a mesh is a toy;
- the player's view stays: in the Legacy view the camera backs off until the tallest wall fits (legacy_view.py), so a looks wall that is
  taller than every wall of the spec is built as a mesh of the same shape. Meshes don't count there;
- hiding a part or changing its material is done on the finished part, after its physics are set;
- the script part only reads a motor's position, on a timer of its own, and only if something follows a motor.
"""
import copy
import importlib
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LIT = .25                                                  # how much of a print's own colour shows without light: a plate is over the lamps, not under them
TIMER = 'BldLooksTimer'


def load(p):
    with open(p, encoding='utf-8-sig') as f:
        return json.load(f)


class Looks:
    """everything to add: walls, meshes, images {name: (file, opaque)}, materials {name: values}, lamps to move"""

    def __init__(self, spec_path, work, out):
        """makes the pictures (into `out`, beside the pack)"""
        here = os.path.dirname(os.path.abspath(spec_path))
        name = load(spec_path)['table'].get('looks_file')
        self.doc = load(os.path.join(here, name)) if name else {}
        self.walls, self.meshes, self.images, self.materials, self.lamps = [], [], {}, {}, moves(spec_path)
        for a in self.doc.get('add', []):
            path = os.path.join(here, a['file'])
            {'plastics_image': self.plastics, 'plates': self.plates}[a['by']](a, path, work, out)
        if name:
            self.low_enough(load(spec_path), out)
        names = [p['name'] for p in self.walls + self.meshes]
        if len(set(names)) != len(names):
            raise SystemExit('looks: two parts with one name: %s' % sorted({n for n in names if names.count(n) > 1}))

    def low_enough(self, spec, out):
        """looks walls taller than the table's own tallest become meshes"""
        top = max(float(p.get('height', 50)) for p in spec['parts'] if p['type'] in ('wall', 'post'))
        for p in [p for p in self.walls if float(p['height']) > top]:
            self.walls.remove(p)
            f = os.path.join(out, 'looks', p['name'] + '.glb')
            wall_mesh(p, f, float(spec['table']['width']), float(spec['table']['height']))
            self.meshes.append(dict(name=p['name'], mesh=f, image=p.get('image', ''), position=[0, 0, 0], turn=0, material=p['material'], follow=None, lit=p.get('lit', LIT)))
            print('looks: %s is %g high, taller than the tallest wall of the table (%g): built as a mesh, so the view stays' % (p['name'], p['height'], top))

    def plastics(self, a, path, work, out):
        L, _, files, parts = importlib.import_module('plastics_image').make(path, work, os.path.join(out, 'looks'))
        self.materials.update(L.d['materials'])
        self.walls += parts
        for image, f in files.items():   # opaque, unless a see-through plate is printed on this sheet
            self.images[image] = (f, not any(self.materials[p['material']].get('is_opacity_active') for p in parts if p.get('image') == image))

    def plates(self, a, path, work, out):
        """toys of flat printed faces. plates.py writes into its own folder in the work folder"""
        d = load(path)
        for toy in a['toys']:
            r = subprocess.run([sys.executable, '-X', 'utf8', os.path.join(HERE, 'plates.py'), 'build', path, toy], capture_output=True, text=True, encoding='utf-8')
            if r.returncode:
                raise SystemExit('plates.py build %s failed:\n%s' % (toy, (r.stdout + r.stderr)[-1500:]))
            image = 'Toy_' + toy
            for name, p in load(os.path.join(d['root'], d['toys'][toy]['out'], toy + '-parts.json')).items():
                self.images[image] = (p['image'], True)
                self.meshes.append(dict(name=name, mesh=p['mesh'], image=image, position=p['position'], turn=p['prim_rot2_z'],
                                        material=a.get('material', 'PlasticPrint'), follow=a.get('follow', {}).get(name)))
            unknown = set(a.get('follow', {})) - {m['name'] for m in self.meshes}
            if unknown:
                raise SystemExit('looks: "follow" names no mesh of %s: %s' % (toy, sorted(unknown)))

    # ---- what gen_table.py asks for
    def dress(self, name, part):
        """hide or repaint a finished part of the spec. Its physics stay as they are"""
        if name in self.doc.get('hide', []):
            part['visible'] = False
            if 'side_visible' in part:
                part['side_visible'] = False
        m = self.doc.get('material', {}).get(name)
        if m:
            for k in ('top_material', 'side_material', 'material'):
                if k in part:
                    part[k] = m

    def check(self, names):
        """names that no part of the spec has, and names used twice"""
        bad = ['looks file: "%s" is no part of the spec' % n for n in list(self.doc.get('hide', [])) + list(self.doc.get('material', {})) if n not in names]
        return bad + ['looks part %s has the name of a part of the spec' % n for n in self.names() if n in names]

    def names(self):
        return [p['name'] for p in self.walls + self.meshes]

    def followers(self):
        return [m for m in self.meshes if m.get('follow')]

    def write(self, tpl, group, dragpoints, save, out):
        """parts, images, meshes and materials into the pack folder `out`"""
        from PIL import Image
        wall, prim = load(os.path.join(tpl, 'parts', 'LeftSlingShot.json')), load(os.path.join(tpl, 'parts', 'Apron.json'))
        for p in self.walls:
            w = copy.deepcopy(wall)
            w.update(part_group=group, named_layer=group, ui_locked=False, dragpoints=dragpoints(wall['dragpoints'][0], p['points']),
                     height_bottom=float(p['height_bottom']), height_top=float(p['height']), collidable=False, hitEvent=False, is_bottom_solid=False,
                     droppable=False, slingshot_animation=False, visible=True, side_visible=True, image=p.get('image', ''), side_image='',
                     top_material=p['material'], side_material=p.get('side_material', p['material']), disable_lighting_top=float(p.get('lit', LIT)))
            save(os.path.join(out, 'parts', p['name'] + '.json'), w)
        for p in self.meshes:
            w = copy.deepcopy(prim)
            x, y, z = p['position']
            w.update(part_group=group, named_layer=group, ui_locked=False, collidable=False, toy=True, hitEvent=False, image=p['image'], material=p['material'],
                     mesh='meshes/%s.glb' % p['name'], static_rendering=not p.get('follow'), prim_rot2_z=float(p['turn']), disable_lighting_top=float(p.get('lit', LIT)),
                     position={'x': float(x), 'y': float(y), 'z': float(z), 'w': 0.0})
            save(os.path.join(out, 'parts', p['name'] + '.json'), w)
            os.makedirs(os.path.join(out, 'meshes'), exist_ok=True)
            shutil.copy2(p['mesh'], os.path.join(out, 'meshes', p['name'] + '.glb'))
        for name, (f, opaque) in self.images.items():
            ext = os.path.splitext(f)[1]
            shutil.copy2(f, os.path.join(out, 'images', name + ext))
            with Image.open(f) as im:
                w, h = im.size
            save(os.path.join(out, 'images', name + '.json'), {'$type': 'image', 'import_path': name + ext, 'width': w, 'height': h, 'alpha_test': -1.0, 'opaque': opaque})
        for name, m in self.materials.items():
            save(os.path.join(out, 'materials', name + '.json'), {'$type': 'material', **m})

    def timers(self):
        """the timer part for gen_table's make_part, if something follows a motor"""
        return [{'type': 'timer', 'name': TIMER, 'interval': 20, 'enabled': True}] if self.followers() else []

    def script(self, text):
        f = self.followers()
        if not f:
            return text
        say = ['', "' looks: parts that follow a motor of the game. Reads its position, changes nothing in play", 'Sub %s_Timer' % TIMER]
        for m in f:
            w = m['follow']
            (a, b), (c, d) = w['from'], w['to']
            say.append('\t%s.%s = %g + (Controller.GetMech(%d) - %g) * %g' % (m['name'], w['axis'], c, w['mech'], a, (d - c) / (b - a)))
        return text.rstrip('\n') + '\n' + '\n'.join(say + ['End Sub', ''])


def wall_mesh(p, path, width, height):
    """a plate as a .glb: its top (the picture placed by table position, as on a wall), its underside and its edge"""
    import numpy as np
    import plates
    o = np.array(p['points'], float)[:, :2]
    tri = plates.triangles(o)
    n, uv = len(o), o / [width, height]
    V, N, UV, F = [], [], [], []

    def add(v, nrm, t, f):
        F.append(f + sum(len(q) for q in V))
        V.append(v)
        N.append(np.tile(nrm, (len(v), 1)))
        UV.append(t)
    lo, hi = float(p['height_bottom']), float(p['height'])
    add(np.c_[o, np.full(n, hi)], [0, 0, 1.], uv, tri)
    add(np.c_[o, np.full(n, lo)], [0, 0, -1.], uv, tri)
    turn = 1 if (o[:, 0] * np.roll(o[:, 1], -1) - np.roll(o[:, 0], -1) * o[:, 1]).sum() > 0 else -1
    for i in range(n):
        j = (i + 1) % n
        d = (o[j] - o[i]) / max(np.hypot(*(o[j] - o[i])), 1e-9)
        add(np.array([[*o[i], lo], [*o[j], lo], [*o[j], hi], [*o[i], hi]]), [d[1] * turn, -d[0] * turn, 0], uv[[i, j, j, i]], np.array([[0, 1, 2], [0, 2, 3]]))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    plates.write_glb(path, np.vstack(V), np.vstack(N), np.vstack(UV), np.vstack(F))


def moves(spec_path):
    """{lamp number: (x, y, height)} from the "lamps" lists of the added files: lamps a plate would hide otherwise"""
    here = os.path.dirname(os.path.abspath(spec_path))
    name = load(spec_path)['table'].get('looks_file')
    out = {}
    for a in (load(os.path.join(here, name)).get('add', []) if name else []):
        for v in load(os.path.join(here, a['file'])).get('lamps', []):
            out[v['lamp']] = (float(v['at'][0]), float(v['at'][1]), float(v['height']))
    return out


def move_lamps(parts, spec_path):
    """gen_table.py and check_lamps.py both place the lamps with this"""
    m = moves(spec_path)
    for n, (x, y, h) in m.items():
        mine = [p for p in parts if p['type'] == 'light' and p.get('lamp') == n]
        if len(mine) != 1:
            raise SystemExit('looks: lamp %d is to be moved, but it has %d light parts' % (n, len(mine)))
        mine[0].update(x=x, y=y, height=h)
    return parts
