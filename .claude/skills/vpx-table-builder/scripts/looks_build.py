"""Looks parts in the build: plates, toys, their pictures and materials, from the files the looks workers make. gen_table.py calls this.

The title's looks file (spec table.looks_file) names them:
  "add": [{"file": "looks-plastics.json", "by": "plastics_image", "skip": ["LeftWing34"]},    walls with a top image; skip: plates another file draws
          {"file": "looks-ramps.json", "by": "ramp_look"},                                    clear ramps, strips, domes, screws (ramp_look.make)
          {"by": "wire_look"}, or with "file": "looks-wires.json"                             wire ramps: rails, cross wires, uprights, end ring (wire_look.make)
          {"file": "looks-plates.json", "by": "plates", "toys": ["house"],                    .glb meshes with an atlas (plates.py build)
           "material": "PlasticPrint", "follow": {"HouseTurret": {"mech": 3, "axis": "RotZ", "at": [[0, 0], [360, 360]]}}}]
          {"file": "looks-models.json", "by": "models"},                                      3D figures, on a hinge or standing (place_models.py)
          {"file": "looks-hardware.json", "by": "hardware"}                                   domes, target faces, other small parts (hardware_look.py)
          "skip" works for ramp_look too: parts another file draws better
  "raise": {"HouseBracketL": 66.7}     a wall of the spec looks this high: a block without collision on top of it. [66.7, [[x, y], ...]]: only there
  "no_top": ["ShooterLaneWall", ...]   a block whose flat top lies over something better: only its sides are drawn
  "insert_print": {}                   dark print stays dark on lit inserts: their lights come after GI, their letters get more ink (insert_print.py)
  "hide": ["RightBankBlock", ...]      parts of the spec that a plate covers: not drawn, still solid
  "material": {"Apron": "ApronSide"}   another material for a part of the spec (looks only: its physics stay)
"follow": what moves or lights a part. Axis: a primitive's script property (RotX, RotZ, TransZ ...).
  {"mech": 3, "axis": "RotZ", "at": [[position, value], ...]}     a motor of the game, straight lines between the points
  {"mech": 3, "axis": "RotZ", "stops": [[position, value], ...], "speed": 140, "turn_s": 4}     a motor that only turns one way and stops at
      switches, where the library passes them in another order than the machine does (its places are a guess): the value in degrees belongs to
      the stop, not to the way there. "stops" starts with home, where the motor rests; "turn_s" is the library's time for one turn. The part
      turns upward, and its own next value is in front when the motor gets to the next stop. In a spin (it starts after a rest of 2 s, or runs
      past a stop) it turns steadily in a fixed ratio to the motor, with as many whole turns on the way as come nearest to "speed" degrees a
      second; on the first way from home in a faster ratio with which every stop is right, because the game may make for any of them first. After
      a shorter stand it turns only to the next value and waits for the motor. If the game stops the motor at another one, it
      turns on to that one's value and shows it for half a second at least. Several parts with the same "stops" turn as one. A library with
      other places one day: change the positions and the time here
  {"coil": 10, "axis": "RotX", "off": 0, "on": -21.2, "ms": 100}  a coil the game holds, "ms" for the way
  {"spinner": "sw81", "axis": "RotX", "times": -1}                the angle of a spinner
  {"lamp": 138}                                                   a face that glows with a lamp: add_blend + lightmap on its light part, so VPX
      draws it on top of what is there, as bright as the lamp is. A part whose own data says "lamp 138" or "light part L138" needs no "follow"
"take": true (plates): the toy's finished .glb files and picture from the folder its file names, instead of drawing them again.

Looks never touch play, by construction:
- these parts are not in spec["parts"]: the geometry checks, the drop sweep, the test script and the shots never see them;
- a wall gets no collision and no hit event, a mesh is a toy;
- "insert_print" stands the insert lights on a wall like that; a stand-in keeps each one's place for VPX's Cupped Inserts;
- the player's view stays: in the Legacy view the camera backs off until the tallest wall fits (legacy_view.py), so a looks wall that is
  taller than every wall of the spec is built as a mesh of the same shape. Meshes don't count there;
- hiding a part or changing its material is done on the finished part, after its physics are set;
- the script part only reads what the game did (BldMechPos, BldCoil<n>, a spinner's angle), on a timer of its own, and only if something moves.
"""
import copy
import glob
import hashlib
import importlib
import json
import os
import re
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
LIT = .25                                                  # how much of a print's own colour shows without light: a plate is over the lamps, not under them
TIMER = 'BldLooksTimer'
EVERY = 20                                                 # its interval, ms


def digest(p):
    with open(p, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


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
        self.walls, self.meshes, self.images, self.materials, self.late, self.more, self.last, self.group = [], [], {}, {}, [], [], [], 'Layout'
        self.spec_path, self.work, self.sums = spec_path, work, {}
        for a in self.doc.get('add', []):
            path = os.path.join(here, a['file']) if a['by'] != 'wire_look' or 'file' in a else None
            {'plastics_image': self.plastics, 'plates': self.plates, 'ramp_look': self.ramps, 'wire_look': self.wires, 'models': self.at_end, 'hardware': self.at_end}[a['by']](a, path, work, out)
        if name:
            spec = load(spec_path)
            for n, h in self.doc.get('raise', {}).items():
                h, o = h if isinstance(h, list) else (h, None)
                w = next((p for p in spec['parts'] if p['name'] == n and p['type'] == 'wall' and 'points' in p), None)
                if not w or h <= w['height']:
                    raise SystemExit('looks: "raise": %s is no wall with an outline that is lower than %g' % (n, h))
                self.walls.append({'name': n + 'Top', 'points': o or w['points'], 'height_bottom': w['height'], 'height': h, 'material': w.get('material', 'Metal'), 'lit': 0})
            self.low_enough(spec, out)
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
        skip = {'Pl_' + n for n in a.get('skip', [])}
        if skip - {p['name'] for p in parts}:
            raise SystemExit('looks: no such plate to skip: %s' % sorted(skip - {p['name'] for p in parts}))
        parts = [p for p in parts if p['name'] not in skip]
        self.walls += parts
        for image, f in files.items():   # opaque, unless a see-through plate is printed on this sheet
            self.images[image] = (f, not any(self.materials[p['material']].get('is_opacity_active') for p in parts if p.get('image') == image))

    def ramps(self, a, path, work, out):
        """ramp_look.py writes into the finished pack itself"""
        self.late.append((os.path.basename(path), a.get('skip', [])))

    def wires(self, a, path, work, out):
        """wire_look.py writes into the finished pack itself, like ramp_look.py"""
        self.late.append((path, None))

    def at_end(self, a, path, work, out):
        """place_models.py and hardware_look.py want the finished table.json"""
        self.last.append((a['by'], path))

    def plates(self, a, path, work, out):
        """toys of flat printed faces: the files of these numbers, made now if there are none yet (ready.py)"""
        import plates
        import ready
        for toy in a['toys']:
            image, f = 'Toy_' + toy, plates.ready_parts(path, toy)
            for name, p in ready.parts(f).items():
                self.images[image] = (p['image'], True)
                for k in ('mesh', 'image'):
                    self.sums[p[k]] = p[k + '_sha256']
                w = a.get('follow', {}).get(name)
                lamp = re.match(r'(?:lamp |light part L)(\d+)\b', p.get('follows') or '')
                if lamp and not w:
                    w = {'lamp': int(lamp[1])}
                if p.get('follows') and not w:
                    raise SystemExit('looks: %s follows "%s", but %s gives it no "follow"' % (name, p['follows'], self.doc and 'the looks file'))
                self.meshes.append(dict(name=name, mesh=p['mesh'], image=image, position=p['position'], turn=p['prim_rot2_z'], material=a.get('material', 'PlasticPrint'), follow=w))
            print('looks: %s: %s' % (toy, os.path.basename(os.path.dirname(f))))
        unknown = set(a.get('follow', {})) - {m['name'] for m in self.meshes}
        if unknown:
            raise SystemExit('looks: "follow" names no mesh of %s: %s' % (', '.join(a['toys']), sorted(unknown)))

    def copy(self, src, dst):
        """a toy's mesh and picture are one set (an old mesh with a new picture shows mirrored prints): stop when somebody changed a finished set by hand"""
        shutil.copy2(src, dst)
        if src in self.sums and digest(dst) != self.sums[src]:
            raise SystemExit('looks: %s is not the file its parts list names: a finished set was changed by hand. Remove its folder; the next build makes it again' % src)

    # ---- what gen_table.py asks for
    def dress(self, name, part):
        """hide or repaint a finished part of the spec. Its physics stay as they are"""
        if name in self.doc.get('hide', []):
            part['visible'] = False
            if 'side_visible' in part:
                part['side_visible'] = False
            if 'show_bracket' in part:                     # a spinner's wire
                part['show_bracket'] = False
        if name in self.doc.get('no_top', []):
            part['visible'] = False                        # a wall's top; side_visible stays
        m = self.doc.get('material', {}).get(name)
        if m:
            for k in ('top_material', 'side_material', 'material'):
                if k in part:
                    part[k] = m

    def check(self, names):
        """names that no part of the spec has, and names used twice"""
        bad = ['looks file: "%s" is no part of the spec' % n for n in [*self.doc.get('hide', []), *self.doc.get('no_top', []), *self.doc.get('material', {})] if n not in names]
        return bad + ['looks part %s has the name of a part of the spec' % n for n in self.names() if n in names]

    def names(self):
        return [p['name'] for p in self.walls + self.meshes] + self.more

    def followers(self):
        """the parts the script moves"""
        return [dict(m, follow=w) for m in self.meshes for w in (m['follow'] if isinstance(m.get('follow'), list) else [m.get('follow')]) if w and 'lamp' not in w]

    def write(self, tpl, group, dragpoints, save, out):
        """parts, images, meshes and materials into the pack folder `out`"""
        from PIL import Image
        wall, prim = load(os.path.join(tpl, 'parts', 'LeftSlingShot.json')), load(os.path.join(tpl, 'parts', 'Apron.json'))
        for p in self.walls:
            p['points'] = [q for i, q in enumerate(p['points']) if i == 0 or list(q) != list(p['points'][i - 1])]   # the same corner twice is a side without a direction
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
                     disable_lighting_below=1.0, position={'x': float(x), 'y': float(y), 'z': float(z), 'w': 0.0})
            for w1 in p['follow'] if isinstance(p.get('follow'), list) else [p['follow']] if p.get('follow') else []:   # as the script will find it: at its first position
                key = {'Rot': 'prim_rot1_', 'Tra': 'prim_trans_'}.get(w1.get('axis', '')[:3])
                if key and 'mech' in w1:
                    w[key + w1['axis'][-1].lower()] = float(sorted(w1.get('at') or w1['stops'])[0][1])
            lamp = next((w1['lamp'] for w1 in (p['follow'] if isinstance(p.get('follow'), list) else [p.get('follow') or {}]) if 'lamp' in w1), None)
            if lamp is not None:                           # VPX scales it with the lamp's brightness (primitive.cpp, lightmap); it needs no script
                light = 'L%d' % lamp
                if not os.path.exists(os.path.join(out, 'parts', light + '.json')):
                    raise SystemExit('looks: %s glows with lamp %d, but there is no light %s' % (p['name'], lamp, light))
                w.update(add_blend=True, lightmap=light, use_depth_mask=False, reflection_enabled=False, disable_lighting_top=1.0)
            save(os.path.join(out, 'parts', p['name'] + '.json'), w)
            os.makedirs(os.path.join(out, 'meshes'), exist_ok=True)
            self.copy(p['mesh'], os.path.join(out, 'meshes', p['name'] + '.glb'))
        for name, (f, opaque) in self.images.items():
            ext = os.path.splitext(f)[1]
            self.copy(f, os.path.join(out, 'images', name + ext))
            with Image.open(f) as im:
                w, h = im.size
            save(os.path.join(out, 'images', name + '.json'), {'$type': 'image', 'import_path': name + ext, 'width': w, 'height': h, 'alpha_test': -1.0, 'opaque': opaque})
        for name, m in self.materials.items():
            save(os.path.join(out, 'materials', name + '.json'), {'$type': 'material', **m})
        self.group = group
        if 'insert_print' in self.doc:
            self.insert_print(tpl, wall, group, dragpoints, save, out)
        for f, skip in self.late:
            spec = load(self.spec_path)
            if skip is None:                               # wire ramps
                r, skip = importlib.import_module('wire_look').make(spec, load(f) if f else None, out, group), []
            else:
                spec['table']['ramps_file'] = f
                r = importlib.import_module('ramp_look').make(self.spec_path, self.work, out, group, spec)
            clash = set(r['parts']) & set(self.names())
            if clash:
                raise SystemExit('looks: two parts with one name: %s' % sorted(clash))
            for n in skip:                                 # drawn by another file
                os.remove(os.path.join(out, 'parts', n + '.json'))
                os.remove(os.path.join(out, 'meshes', n + '.glb'))
            self.more += [n for n in r['parts'] if n not in skip]

    def insert_print(self, tpl, wall, group, dragpoints, save, out):
        """dark print stays dark on lit inserts (insert_print.py): the playfield picture, one wall and the insert lights"""
        from PIL import Image
        import insert_print as ip
        cfg, spec, here = self.doc['insert_print'], load(self.spec_path), os.path.dirname(os.path.abspath(self.spec_path))
        tb, playfield = spec['table'], load(os.path.join(tpl, 'table.json')).get('playfield_material') or 'Playfield'
        size, say = (float(tb['width']), float(tb['height'])), 'the picture stays as it is'
        names = ip.after_gi(os.path.join(out, 'parts'), 'Playfield', save)
        if not names:
            return print('looks: insert_print: no insert light shows the playfield picture: nothing to do')
        if cfg.get('ink', .6):
            f = next(p for p in glob.glob(os.path.join(out, 'images', 'Playfield.*')) if not p.endswith('.json'))
            if self.doc.get('playfield'):                  # from the picture before it was packed: gen_table.py just made it, so this is quick
                img = importlib.import_module('playfield_image').make(self.spec_path, self.work)[0]
            else:
                with Image.open(f) as im:
                    img = im.convert('RGB')
            P, plain = ip.pieces(img, load(os.path.join(here, tb['lights_file'])), size, cfg)
            ip.paint(img, P, size, cfg.get('ink', .6)).save(f, quality=95, method=4)     # as gen_table.py packs it
            say = 'more ink on %d inserts, no print on %s' % (len(P), ', '.join(plain) or 'none')
        plan = load(os.path.join(here, self.doc['light'])).get('materials', {}).get(playfield) if self.doc.get('light') else None
        save(os.path.join(out, 'materials', ip.DECK + '.json'), {'$type': 'material', **ip.material(load(os.path.join(out, 'materials', playfield + '.json')), plan)})
        save(os.path.join(out, 'parts', ip.DECK + '.json'), ip.deck(wall, dragpoints, size, group, 'Playfield'))
        self.more += [ip.DECK] + names
        print('looks: insert_print: %d insert lights come after GI, %s' % (len(names), say))

    def finish(self, save, out):
        """what needs table.json: 3D figures and hardware. Returns how many parts they add"""
        n = 0
        for by, path in self.last:
            if by == 'models':
                n += len(importlib.import_module('place_models').place(out, load(path), self.work, self.group))
                continue
            hw = importlib.import_module('hardware_look')
            J = load(path)
            r = hw.put(J, os.path.dirname(path), out, self.group)
            if r['missing']:
                raise SystemExit('looks: %s: %s' % (os.path.basename(path), '; '.join(r['missing'])))
            f = os.path.join(out, 'table.json')
            t = load(f)
            twice = set(r['parts']) & set(t['parts'])
            if twice:
                raise SystemExit('looks: %s: the pack has these already: %s' % (os.path.basename(path), sorted(twice)))
            t['parts'] += r['parts']
            t['materials'] = sorted(set(t['materials']) | {m for m in J['materials'] if not m.startswith('_')})
            save(f, t)
            n += len(r['parts'])
        d = os.path.join(out, 'meshes')
        mended = {f: k for f in (sorted(os.listdir(d)) if os.path.isdir(d) else []) for k in [mend_normals(os.path.join(d, f))] if k}
        if mended:
            print('looks: normals of length 0 mended (black dots on the screen): %s' % ', '.join('%s %d' % (f[:-4], k) for f, k in mended.items()))
        return n

    def figures(self):
        """{motor: script lines} of the 3D figures on a hinge"""
        out = {}
        for by, path in self.last:
            if by == 'models':
                for m, lines in importlib.import_module('place_models').script_lines(load(path), 'v').items():
                    out.setdefault(m, []).extend(lines)
        return out

    def timers(self):
        """the timer part for gen_table's make_part, if something follows a motor"""
        return [{'type': 'timer', 'name': TIMER, 'interval': EVERY, 'enabled': True}] if self.followers() or self.figures() or any(by == 'hardware' and importlib.import_module('hardware_look').ticks(p) for by, p in self.last) else []

    @staticmethod
    def one_way(i, w):
        """a motor that only turns one way ("stops"): the Sub that keeps the angle of its parts in BldTurnA<i>"""
        home, q = w['stops'][0], sorted(w['stops'])
        up = sorted({float(b) % 360 for _, b in q})
        still, long, stay = 240 // EVERY, 2000 // EVERY, 500 // EVERY           # gen_table reads the motors every 50 ms
        at = {float(b) % 360: a for a, b in q}
        leg = {((at[y] - at[x]) % 360 or 360, (y - x) % 360 or 360) for x, y in zip(up, up[1:] + up[:1])}      # one stop on: the motor's way, the part's way
        if len(leg) != 1:
            raise SystemExit('looks: "stops" must lie evenly: from one value to the next up the motor always has the same way to go')
        run, turn = leg.pop()
        gear = min(((turn + 360 * n) / run for n in range(9)), key=lambda g: abs(g * 360. / w['turn_s'] - w['speed']))      # whole turns on top, as near to "speed" as they come
        step = gear * 360. / w['turn_s'] * EVERY / 1000.

        def pick(rows, last, tab, var='v'):
            out = ['%s%s %s < %g Then\n%s\t%s' % (tab, 'If' if j == 0 else 'ElseIf', var, a, tab, do) for j, (a, do) in enumerate(rows)]
            return out + ['%sElse' % tab, '%s\t%s' % (tab, last), '%sEnd If' % tab]
        near = [((a + c) / 2., 'BldTurnB%d = %g' % (i, q[k][1])) for k, ((a, _), (c, _)) in enumerate(zip(q, q[1:] + [[q[0][0] + 360, 0]]))]
        # after a rest the game may make for any stop first: until then a ratio with which every stop gets its value, counted from home
        sure = next(g for g in ((turn + 360 * n) / run for n in range(99)) if all(abs((b - home[1] - g * (a - home[0]) + 180) % 360 - 180) < .01 for a, b in q))
        tick = 360. / w['turn_s'] * EVERY / 1000.
        first = '' if sure == gear else '\t\tIf BldTurnF%d And BldTurnT%d < %g Then g = BldTurnB%d + BldTurnT%d * %.6g : w = %.6g   \' the first way from home: right at any stop\n' % (i, i, run, i, i, sure, sure * tick)
        say = """' looks: a motor that turns one way and stops at switches (looks_build.py, "stops")
Dim BldTurnA%, BldTurnB%, BldTurnT%, BldTurnP%, BldTurnN%   ' the angle, the angle at the motor's last stop, how far it ran since, where it was, for how many ticks
Dim BldTurnW%, BldTurnS%, BldTurnH%, BldTurnC%   ' is it on its way, in a spin, the angle of a stop that is still to be shown, shown for so many ticks
Dim BldTurnF% : BldTurnF% = False   ' standing: it was sent straight home from a stop, not one stop on; running: a spin that began at home
BldTurnA% = @a : BldTurnB% = @a : BldTurnT% = 0 : BldTurnP% = @p : BldTurnN% = @l : BldTurnW% = False : BldTurnS% = False : BldTurnH% = @a : BldTurnC% = 0
Sub BldTurn%
	Dim v, g, w
	v = BldMechPos(@m)
	If IsEmpty(v) Then v = @p
	If v = BldTurnP% Then
		If BldTurnN% < @l Then
			BldTurnN% = BldTurnN% + 1
			' it stands: at a stop (the library stops a little short of it), or for 2 s anywhere. A shorter stand elsewhere is the PC, not the game
			If BldTurnW% And ((BldTurnN% >= @n And (@here)) Or BldTurnN% = @l) Then
@near
				BldTurnF% = (BldTurnB% = @a And BldTurnT% < @near1) : BldTurnW% = False : BldTurnT% = 0 : BldTurnH% = BldTurnB% : BldTurnC% = 0
			End If
		End If
	Else
		' it starts. After a rest of 2 s, or sent home before: a spin. After a shorter stand: only on to the next stop, unless it runs past that one
		If Not BldTurnW% Then BldTurnW% = True : BldTurnS% = (BldTurnN% >= @l Or BldTurnF%) : BldTurnF% = (BldTurnS% And BldTurnB% = @a)
		g = v - BldTurnP% : If g < 0 Then g = g + 360
		If g < 300 Then BldTurnT% = BldTurnT% + g
		If BldTurnT% > @far Then BldTurnS% = True
		BldTurnP% = v : BldTurnN% = 0
	End If
	If BldTurnH% >= 0 Then
		g = BldTurnH%
	ElseIf BldTurnS% Then
		g = BldTurnB% + BldTurnT% * @gear : w = @s   ' in step with the motor: at each stop its own value is in front
@first	Else
		g = BldTurnB% + @next
	End If
	v = g - BldTurnA% : v = v - 360 * Int(v / 360)   ' how far on to there
	If BldTurnS% And BldTurnN% < 3 And BldTurnH% < 0 Then
		If v > 180 Then v = v - 360
		v = v / 60 : If v > 0.7 Then v = 0.7
		If v < -0.7 Then v = -0.7
		BldTurnA% = BldTurnA% + w * (1 + v)
	ElseIf v > 330 Then   ' a little too far: back, once the motor stands
		If Not BldTurnW% Then BldTurnA% = BldTurnA% - 1 : If v > 359 Then BldTurnA% = g
	ElseIf v > @q Then
		BldTurnA% = BldTurnA% + @q
	Else
		BldTurnA% = g
	End If
	If BldTurnH% >= 0 And v <= @q Then BldTurnC% = BldTurnC% + 1 : If BldTurnC% >= @c Then BldTurnH% = -1 : If Not BldTurnW% Then BldTurnH% = BldTurnB%
	BldTurnA% = BldTurnA% - 360 * Int(BldTurnA% / 360)
End Sub"""
        for a, b in (('@near\n', '\n'.join(pick(near, 'BldTurnB%d = %g' % (i, home[1]), '\t\t\t\t')) + '\n'), ('@first', first), ('@next', '%g' % turn), ('@gear', '%.6g' % gear), ('@far', '%g' % (run + 20)), ('@near1', '%g' % (run - 20)), ('@a', '%g' % home[1]),
                     ('@p', '%g' % home[0]), ('@here', ' Or '.join('Abs(v - %g) <= 14' % a for a in [a for a, _ in q] + [q[0][0] + 360])), ('@n', str(still)), ('@l', str(long)), ('@m', str(w['mech'])),
                     ('@s', '%.6g' % step), ('@q', '%.6g' % (1.6 * step)), ('@c', str(stay)), ('%', str(i))):
            say = say.replace(a, b)
        return say.split('\n')
    def script(self, text):
        for n in self.doc.get('hide', []):                 # a part that comes and goes with a motor: still solid or not as before, never drawn
            text = re.sub(r' : %s\.Visible = [^:\n]*?(?= :|\n)' % re.escape(n), '', text)
            if re.search(r'\b%s\.Visible\s*=' % re.escape(n), text):
                raise SystemExit('looks: the script shows %s, which is hidden' % n)
        tick = []
        for by, path in self.last:                         # bumper rings, sling rubbers, bats: they follow play's own events ("moves")
            if by == 'hardware':
                text = importlib.import_module('hardware_look').script(path, text, tick)
        f, figures = self.followers(), self.figures()
        if not f and not figures and not tick:
            return text
        say = ['', "' looks: parts that move with the game. Reads what the game did, changes nothing in play"]
        coils = [m for m in f if 'coil' in m['follow']]
        if coils:
            say.append('Dim BldLooksPos(%d)' % (len(coils) - 1))
        turns = []
        for w in (m['follow'] for m in f if 'stops' in m['follow']):
            k = (w['mech'], json.dumps(sorted(w['stops'])), w['speed'])
            if k not in turns:
                turns.append(k)
                say += self.one_way(len(turns) - 1, w)
        say += ['Sub %s_Timer' % TIMER, '\tDim v'] + ['\tBldTurn%d' % i for i in range(len(turns))]
        for m in f:
            w, n = m['follow'], m['name']
            if 'stops' in w:
                say.append('\t%s.%s = BldTurnA%d' % (n, w['axis'], turns.index((w['mech'], json.dumps(sorted(w['stops'])), w['speed']))))
            elif 'mech' in w:
                q = sorted(w['at'])
                say.append('\tv = BldMechPos(%d) : If IsEmpty(v) Then v = %g' % (w['mech'], w.get('rest', q[0][0])))
                say.append('\tIf v <= %g Then' % q[0][0])
                say.append('\t\t%s.%s = %g' % (n, w['axis'], q[0][1]))
                for (a, c), (b, d) in zip(q, q[1:]):
                    say.append('\tElseIf v <= %g Then' % b)
                    say.append('\t\t%s.%s = %g + (v - %g) * %.6g' % (n, w['axis'], c, a, (d - c) / (b - a)))
                say += ['\tElse', '\t\t%s.%s = %g' % (n, w['axis'], q[-1][1]), '\tEnd If']
            elif 'coil' in w:
                k, lo, hi = coils.index(m), min(w['off'], w['on']), max(w['off'], w['on'])
                step = (hi - lo) * EVERY / float(w.get('ms', EVERY))
                say.append('\tIf BldCoil%d Then v = %g Else v = %g' % (w['coil'], w['on'], w['off']))
                say.append('\tIf Abs(v - BldLooksPos(%d)) <= %g Then' % (k, step))
                say.append('\t\tBldLooksPos(%d) = v' % k)
                say.append('\tElse')
                say.append('\t\tBldLooksPos(%d) = BldLooksPos(%d) + Sgn(v - BldLooksPos(%d)) * %g' % (k, k, k, step))
                say.append('\tEnd If')
                say.append('\t%s.%s = BldLooksPos(%d)' % (n, w['axis'], k))
                if 'Dim BldCoil%d ' % w['coil'] not in text:
                    raise SystemExit('looks: %s follows coil %d, but the script does not keep its state' % (n, w['coil']))
            elif 'spinner' in w:
                say.append('\t%s.%s = %s.CurrentAngle * %g' % (n, w['axis'], w['spinner'], w.get('times', 1)))
            else:
                raise SystemExit('looks: %s: follow what? %s' % (n, w))
        say += ['\t' + l for l in tick]
        for m, lines in figures.items():
            say += ['\tv = BldMechPos(%d) : If IsEmpty(v) Then v = 0' % m] + ['\t' + l for l in lines]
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


def mend_normals(path):
    """a normal of length 0 is a black dot in VPX: it gets the direction of the faces round its point. Returns how many there were"""
    import struct
    import numpy as np
    d = bytearray(open(path, 'rb').read())
    n = struct.unpack('<I', d[12:16])[0]
    J, base = json.loads(d[20:20 + n]), 28 + n

    def array(i):
        a = J['accessors'][i]
        v = J['bufferViews'][a['bufferView']]
        k = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3}[a['type']]
        if v.get('byteStride') not in (None, 4 * k):
            raise SystemExit('%s: normals between other data: not read' % path)
        at = base + v.get('byteOffset', 0) + a.get('byteOffset', 0)
        return np.frombuffer(d, {5126: '<f4', 5123: '<u2', 5125: '<u4', 5121: 'u1'}[a['componentType']], a['count'] * k, at).reshape(-1, k), at
    count = 0
    for m in J['meshes']:
        for q in m['primitives']:
            if 'NORMAL' not in q['attributes'] or 'indices' not in q:
                continue
            (N, at), (V, _), (I, _) = array(q['attributes']['NORMAL']), array(q['attributes']['POSITION']), array(q['indices'])
            bad = ~(np.linalg.norm(N, axis=1) > 1e-3)
            if bad.any():
                T, N = I.reshape(-1, 3).astype(int), np.where(bad[:, None], 0, N).astype(float)
                f = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]).astype(float)
                f = f / np.maximum(np.linalg.norm(f, axis=1), 1e-30)[:, None]
                g = np.zeros_like(N)
                for i in range(3):
                    np.add.at(g, T[:, i], f)
                l = np.linalg.norm(g, axis=1)
                N[bad] = np.where((l > 1e-6)[:, None], g / np.maximum(l, 1e-30)[:, None], [0, 1, 0])[bad]
                b = N.astype('<f4').tobytes()
                d[at:at + len(b)] = b
                count += int(bad.sum())
    if count:
        with open(path, 'wb') as o:
            o.write(d)
    return count


def moves(spec_path):
    """{lamp number: (x, y, height)} from the "lamps" lists of the added files: lamps a plate would hide otherwise"""
    here = os.path.dirname(os.path.abspath(spec_path))
    name = load(spec_path)['table'].get('looks_file')
    out = {}
    for a in (load(os.path.join(here, name)).get('add', []) if name else []):
        v = load(os.path.join(here, a['file'])).get('lamps', []) if 'file' in a else []
        if isinstance(v, dict):                            # ramp_look.py: {"191": [x, y, height]}
            out.update({int(n): tuple(float(q) for q in p) for n, p in v.items() if n.isdigit()})
        else:                                              # plastics_image.py: [{"lamp", "at", "height"}]
            out.update({p['lamp']: (float(p['at'][0]), float(p['at'][1]), float(p['height'])) for p in v if 'lamp' in p and 'at' in p})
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
