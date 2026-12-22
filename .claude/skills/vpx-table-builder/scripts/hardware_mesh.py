"""Small hardware as meshes: domes, posts, rubber rings, screws, brackets, bumper bodies. Blender runs this file; hardware_look.py calls it.

    blender.exe --background --factory-startup --threads 4 --python hardware_mesh.py -- <job.json> <out folder> [<render.png> <render job>]

The job is what hardware_look.py resolved out of looks-hardware.json: {"cells": {...}, "kit": {...}, "meshes": [...]}, all numbers in VPX
units (x right, y toward the player, h up). One .glb per mesh, everything of one material in one mesh: a mesh is one draw call, and a
static one is drawn once and kept, so many small parts together cost nothing per frame.

Items of a mesh: {"kit": name | "shape": {...}, "at": [[x, y, h, turn], ...]}. A kit entry is a list of shapes. Shapes:
  {"lathe": [[r, h, cell?], ...], "seg": 16, "flat": false}   a turned part; the cell name holds from that point on. seg 6 + flat = a nut
  {"slab": [[x, y], ...], "h": [h0, h1], "bevel": 1, "cell": side, "top": cell, "hole": [x, y, r]}   a plate or block with an outline
  {"sheet": [[s, h], ...], "wide": w, "thick": t, "cell": c}  bent sheet steel: the side view s (toward the player), h; w across
  {"band": [[x, y], ...], "R": R, "tube": r, "h": h, "cell": c}   a rubber stretched round posts, centre line at R from their middles
  {"tube": [[x, y, h], ...], "r": r, "cell": c}               a wire along points
  {"print": [[x, y], ...], "h": h, "size": [w, h]}            a flat face that takes a table-wide picture by its place on the table
  {"bat": [r0, r1, length], "rings": [[inset, h, cell?], ...]}  a flipper bat round its pivot, tip away from the player (angle 0): the outline of
                                                              two circles, `inset` smaller at each height; the last ring is closed by a flat top
A cell is a part of the shared image: {"cell": [u0, v0, u1, v1]}, 0..1 from its top left; "flat": one colour all over. "map": "top" lays it flat from above instead
of round the part."""
import json
import math
import os
import sys

import bpy
import numpy as np

M_PER_UNIT = .0254 * 1.0625 / 50


class Build:
    def __init__(self, cells):
        self.V, self.F, self.UV, self.sharp, self.cells = [], [], [], [], cells

    def face(self, idx, uv):
        self.F.append(tuple(idx))
        self.UV.append(uv)

    def verts(self, P):
        k = len(self.V)
        self.V += [tuple(p) for p in P]
        return k

    def uv(self, cell, a, b):
        c = self.cells[cell]
        q = c['cell']
        if c.get('flat'):                       # one colour: a single point of the picture. A narrow face over a whole cell would make VPX take a small
            a = b = .5                          # copy of it, where the neighbours run in: black dots along an edge (first seen on the bats)
        i = .5 / 512
        return (q[0] + i + a * (q[2] - q[0] - 2 * i), q[1] + i + b * (q[3] - q[1] - 2 * i))

    def lathe(self, s, T):
        n, prof = s.get('seg', 16), s['lathe']
        a0 = math.pi / n if s.get('flat') else 0
        cell, rows = s.get('cell', 'steel'), []
        cells = []
        for p in prof:
            if len(p) > 2:
                cell = p[2]
            cells.append(cell)
        rmax = max(p[0] for p in prof)
        for p in prof:
            rows.append(self.verts(T([[p[0] * math.cos(a0 + 2 * math.pi * k / n), p[0] * math.sin(a0 + 2 * math.pi * k / n), p[1]] for k in range(n)]) if p[0] > 1e-6 else T([[0, 0, p[1]]])))
        L = np.cumsum([0] + [math.hypot(prof[i + 1][0] - prof[i][0], prof[i + 1][1] - prof[i][1]) for i in range(len(prof) - 1)])
        for i in range(len(prof) - 1):
            c = cells[i]
            top = self.cells[c].get('map') == 'top'
            i0 = min(j for j in range(i + 1) if all(cells[k] == c for k in range(j, i + 1)))
            i1 = max(j for j in range(i, len(prof) - 1) if all(cells[k] == c for k in range(i, j + 1))) + 1
            rm = max(prof[j][0] for j in range(i0, i1 + 1))

            def uv(j, k):
                if top:
                    r = prof[j][0] / rm * .5
                    return self.uv(c, .5 + r * math.cos(a0 + 2 * math.pi * k / n), .5 + r * math.sin(a0 + 2 * math.pi * k / n))
                return self.uv(c, k / n, 1 - (L[j] - L[i0]) / max(1e-6, L[i1] - L[i0]))
            for k in range(n):
                k2 = (k + 1) % n
                A = [(rows[i] + (k if prof[i][0] > 1e-6 else 0), uv(i, k)), (rows[i] + (k2 if prof[i][0] > 1e-6 else 0), uv(i, k + 1)),
                     (rows[i + 1] + (k2 if prof[i + 1][0] > 1e-6 else 0), uv(i + 1, k + 1)), (rows[i + 1] + (k if prof[i + 1][0] > 1e-6 else 0), uv(i + 1, k))]
                B = []
                for q in A:
                    if q[0] not in [b[0] for b in B]:
                        B.append(q)
                if len(B) > 2:
                    self.face([b[0] for b in B], [b[1] for b in B])

    def slab(self, s, T):
        q = np.array(s['slab'], float)
        if sum(q[i - 1][0] * q[i][1] - q[i][0] * q[i - 1][1] for i in range(len(q))) < 0:
            q = q[::-1]
        n, (h0, h1) = len(q), s['h']
        b = s.get('bevel', 0)
        lev = [(0, h0), (0, h1 - b), (b, h1)] if b else [(0, h0), (0, h1)]
        d = np.roll(q, -1, 0) - q
        d /= np.linalg.norm(d, axis=1)[:, None]
        nn = np.c_[d[:, 1], -d[:, 0]]
        m = nn + np.roll(nn, 1, 0)
        m = m / np.maximum((m * nn).sum(1), .35)[:, None]
        rows = [self.verts(T(np.c_[q - m * i, np.full(n, h)])) for i, h in lev]
        L = np.r_[0, np.cumsum(np.linalg.norm(np.roll(q, -1, 0) - q, axis=1))]
        L /= L[-1]
        side, top = s.get('cell', 'steel'), s.get('top', s.get('cell', 'steel'))
        for r in range(len(rows) - 1):
            c = side if r == 0 else top
            for i in range(n):
                j = (i + 1) % n
                y0, y1 = (1, 0) if r == 0 else (.02, .02)
                self.face([rows[r] + i, rows[r] + j, rows[r + 1] + j, rows[r + 1] + i], [self.uv(c, L[i], y0), self.uv(c, L[i + 1], y0), self.uv(c, L[i + 1], y1), self.uv(c, L[i], y1)])
        lo, hi = q.min(0), q.max(0)
        if s.get('axis'):                                   # the top picture runs along this direction (degrees)
            a = math.radians(s['axis'])
            R = np.array([[math.cos(a), math.sin(a)], [-math.sin(a), math.cos(a)]])
            p = q @ R.T
            lo, hi = p.min(0), p.max(0)
        else:
            p = q
        self.face([rows[-1] + i for i in range(n)], [self.uv(top, *((p[i] - lo) / (hi - lo))) for i in range(n)])

    def sheet(self, s, T):
        q, w, t = np.array(s['sheet'], float), s['wide'] / 2, s.get('thick', 2)
        d = np.gradient(q, axis=0)
        d /= np.linalg.norm(d, axis=1)[:, None]
        nn = np.c_[-d[:, 1], d[:, 0]]
        A, B = q, q + nn * t
        L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
        L /= L[-1]
        c, n = s.get('cell', 'steel'), len(q)
        r = [self.verts(T(np.c_[np.full(n, x), P])) for P in (A, B) for x in (-w, w)]
        for i in range(n - 1):
            for (a, b), flip in (((r[0], r[1]), True), ((r[2], r[3]), False)):
                f, u = [a + i, b + i, b + i + 1, a + i + 1], [self.uv(c, 0, L[i]), self.uv(c, 1, L[i]), self.uv(c, 1, L[i + 1]), self.uv(c, 0, L[i + 1])]
                self.face(f[::-1] if flip else f, u[::-1] if flip else u)
            for a, b, flip in ((r[0], r[2], True), (r[1], r[3], False)):
                f, u = [a + i, a + i + 1, b + i + 1, b + i], [self.uv(c, .0, L[i]), self.uv(c, .0, L[i + 1]), self.uv(c, .05, L[i + 1]), self.uv(c, .05, L[i])]
                self.face(f[::-1] if flip else f, u[::-1] if flip else u)
        for i, flip in ((0, False), (n - 1, True)):
            f = [r[0] + i, r[1] + i, r[3] + i, r[2] + i]
            self.face(f[::-1] if flip else f, [self.uv(c, .5, .5)] * 4)

    def ring(self, C, r, cell, T, seg=8, closed=True):
        """a tube of radius r along the points C (x, y, h)"""
        C = np.array(C, float)
        n = len(C)
        t = np.roll(C, -1, 0) - np.roll(C, 1, 0) if closed else np.gradient(C, axis=0)
        t /= np.linalg.norm(t, axis=1)[:, None]
        up = np.array([0, 0, 1.])
        side = np.cross(t, up)
        side /= np.maximum(np.linalg.norm(side, axis=1), 1e-6)[:, None]
        up2 = np.cross(side, t)
        rows = [self.verts(T([C[i] + r * (math.cos(2 * math.pi * k / seg) * side[i] + math.sin(2 * math.pi * k / seg) * up2[i]) for k in range(seg)])) for i in range(n)]
        for i in range(n if closed else n - 1):
            a, b = rows[i], rows[(i + 1) % n]
            for k in range(seg):
                k2 = (k + 1) % seg
                self.face([a + k, b + k, b + k2, a + k2], [self.uv(cell, i % 2, k / seg), self.uv(cell, 1 - i % 2, k / seg), self.uv(cell, 1 - i % 2, (k + 1) / seg), self.uv(cell, i % 2, (k + 1) / seg)])
        if not closed:
            for a, f in ((rows[0], True), (rows[-1], False)):
                q = [a + k for k in range(seg)]
                self.face(q if f else q[::-1], [self.uv(cell, .5, .5)] * seg)

    def bat(self, s, T):
        r0, r1, L = s['bat']
        al = math.asin((r0 - r1) / L)
        n = s.get('seg', 12)
        tip = [(-(math.pi / 2 - al) + (math.pi - 2 * al) * i / n, r1, L) for i in range(n + 1)]
        pivot = [(math.pi / 2 - al + (math.pi + 2 * al) * i / (n + 4), r0, 0) for i in range(n + 5)]
        P, rows, cell, cells = tip + pivot, [], s.get('cell', 'steel'), []
        for q in s['rings']:
            if len(q) > 2:
                cell = q[2]
            cells.append(cell)
            rows.append(self.verts(T([[(r - q[0]) * math.sin(a), -c - (r - q[0]) * math.cos(a), q[1]] for a, r, c in P])))
        m = len(P)
        for i in range(len(rows) - 1):
            for k in range(m):
                k2, c = (k + 1) % m, cells[i]
                self.face([rows[i] + k, rows[i] + k2, rows[i + 1] + k2, rows[i + 1] + k], [self.uv(c, k / m, .95), self.uv(c, (k + 1) / m, .95), self.uv(c, (k + 1) / m, .05), self.uv(c, k / m, .05)])
        self.face([rows[-1] + k for k in range(m)], [self.uv(cell, .5, .5)] * m)

    def print(self, s, T):
        q = np.array(s['print'], float)
        if sum(q[i - 1][0] * q[i][1] - q[i][0] * q[i - 1][1] for i in range(len(q))) < 0:
            q = q[::-1]
        a = self.verts(T(np.c_[q, np.full(len(q), s['h'])]))
        self.face([a + i for i in range(len(q))], [(x / s['size'][0], y / s['size'][1]) for x, y in q])

    def band(self, s, T):
        P = [tuple(p) for p in s['band']]
        P = sorted(set(P))
        cr = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

        def half(q):
            o = []
            for p in q:
                while len(o) > 1 and cr(o[-2], o[-1], p) <= 0:
                    o.pop()
                o.append(p)
            return o[:-1]
        H = half(P) + half(P[::-1]) if len(P) > 2 else P
        out, n = [], len(H)
        for i in range(n):
            a, b, c = np.array(H[i - 1]), np.array(H[i]), np.array(H[(i + 1) % n])
            a0, a1 = math.atan2(*(b - a)[::-1]) - math.pi / 2, math.atan2(*(c - b)[::-1]) - math.pi / 2
            sw = (a1 - a0) % (2 * math.pi)
            m = max(2, int(math.ceil(sw / (math.pi / 8))))
            out += [(b[0] + s['R'] * math.cos(a0 + sw * k / m), b[1] + s['R'] * math.sin(a0 + sw * k / m), s['h']) for k in range(m + 1)]
        self.ring(out, s['tube'], s.get('cell', 'rubber'), T, s.get('seg', 8))

    def add(self, s, at):
        x, y, h, turn = (list(at) + [0, 0, 0, 0])[:4]
        c, d = math.cos(math.radians(turn)), math.sin(math.radians(turn))
        sc = s.get('scale', 1)

        def T(P):
            P = np.asarray(P, float) * sc
            return np.c_[P[:, 0] * c - P[:, 1] * d + x, P[:, 0] * d + P[:, 1] * c + y, P[:, 2] + h]
        k = [k for k in ('lathe', 'slab', 'sheet', 'bat', 'print', 'band', 'tube') if k in s and not (k == 'tube' and 'band' in s)][0]
        if k == 'tube':
            self.ring(s['tube'], s['r'], s.get('cell', 'steel'), T, s.get('seg', 6), s.get('closed', False))
        else:
            getattr(self, k)(s, T)


def to_mesh(name, b, pivot, angle):
    """Blender: x, -y, h in metres; normals smooth where the bend is under `angle`"""
    V = (np.array(b.V) - pivot) * [1, -1, 1] * M_PER_UNIT
    m = bpy.data.meshes.new(name)
    m.from_pydata(V.tolist(), [], [f[::-1] for f in b.F])   # y turned round, so the winding turns too
    uv = m.uv_layers.new(name='UVMap')
    # MeshGLTF.cpp reads V as 1 - file, and Blender's exporter writes 1 - v: v from the image's top goes in as it is
    uv.data.foreach_set('uv', [c for q in b.UV for p in q[::-1] for c in p])
    m.validate()
    m.shade_smooth()
    m.set_sharp_from_angle(angle=math.radians(angle))
    o = bpy.data.objects.new(name, m)
    bpy.context.scene.collection.objects.link(o)
    return o


def build(job, out):
    done = {}
    for d in job['meshes']:
        b = Build(job['cells'])
        for it in d['items']:
            for s in (job['kit'][it['kit']] if 'kit' in it else [it['shape']]):
                for at in it.get('at', [[0, 0, 0]]):
                    b.add(s, at)
        o = to_mesh(d['name'], b, np.array(d.get('pivot', [0, 0, 0]), float), d.get('smooth', 40))
        for x in bpy.context.selected_objects:
            x.select_set(False)
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        mod = o.modifiers.new('tri', 'TRIANGULATE')
        mod.keep_custom_normals = True
        path = os.path.join(out, d['name'] + '.glb')
        bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True, export_yup=True, export_apply=True, export_materials='NONE', export_texcoords=True,
                                  export_normals=True, export_animations=False, export_attributes=False, export_morph=False)
        t = sum(len(f) - 2 for f in b.F)
        done[d['name']] = {'triangles': t}
        print('MESH %s %d triangles' % (d['name'], t))
    json.dump(done, open(os.path.join(out, 'meshes.json'), 'w'), indent=1)


def render(job, out, png, r):
    """a picture of the finished .glb files with their image: {"eye": [x,y,h], "look": [x,y,h], "lens": mm, "size": [w,h], "materials": {mesh: {...}}}"""
    s = bpy.context.scene
    for o in list(s.collection.objects):
        bpy.data.objects.remove(o)
    try:
        s.render.engine = 'CYCLES'
    except TypeError:
        bpy.ops.preferences.addon_enable(module='cycles')
        s.render.engine = 'CYCLES'
    s.cycles.samples, s.cycles.device = r.get('samples', 32), 'CPU'
    s.view_settings.view_transform = 'Standard'
    w = bpy.data.worlds.new('w')
    s.world = w
    w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (.55, .6, .7, 1)
    w.node_tree.nodes['Background'].inputs[1].default_value = .6
    P = lambda p: tuple(np.array(p, float) * [1, -1, 1] * M_PER_UNIT)
    ims = {}
    for name, m in r['show'].items():
        bpy.ops.import_scene.gltf(filepath=m['glb'])
        o = [x for x in bpy.context.selected_objects if x.type == 'MESH'][0]
        o.location = P(m.get('at', [0, 0, 0]))
        o.rotation_mode = 'XYZ'
        o.rotation_euler = (0, 0, -math.radians(m.get('turn', 0)))
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        N = mat.node_tree
        bs = [n for n in N.nodes if n.type == 'BSDF_PRINCIPLED'][0]
        bs.inputs['Metallic'].default_value, bs.inputs['Roughness'].default_value = m.get('metal', 0), m.get('rough', .35)
        if m.get('image'):
            t = N.nodes.new('ShaderNodeTexImage')
            t.image = ims.setdefault(m['image'], bpy.data.images.load(m['image'], check_existing=True))
            # the file holds VPX's direction of V: turn it back for the picture
            u, mp = N.nodes.new('ShaderNodeUVMap'), N.nodes.new('ShaderNodeMapping')
            mp.inputs['Scale'].default_value, mp.inputs['Location'].default_value = (1, -1, 1), (0, 1, 0)
            N.links.new(u.outputs[0], mp.inputs[0])
            N.links.new(mp.outputs[0], t.inputs[0])
            N.links.new(t.outputs[0], bs.inputs['Base Color'])
        elif 'color' in m:
            bs.inputs['Base Color'].default_value = (*m['color'], 1)
        o.data.materials.clear()
        o.data.materials.append(mat)
    if r.get('floor'):
        bpy.ops.mesh.primitive_plane_add(size=3, location=(0, 0, 0))
        f = bpy.data.materials.new('floor')
        f.use_nodes = True
        f.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (*r['floor'], 1)
        bpy.context.object.data.materials.append(f)
    L = bpy.data.lights.new('l', 'AREA')
    L.energy, L.size = r.get('light', 3), .5
    lo = bpy.data.objects.new('l', L)
    s.collection.objects.link(lo)
    lo.location = P(r.get('lamp', [r['look'][0] - 300, r['look'][1] + 400, 900]))
    from mathutils import Vector
    lo.rotation_euler = (Vector(P(r['look'])) - lo.location).to_track_quat('-Z', 'Y').to_euler()
    c = bpy.data.cameras.new('c')
    c.lens, c.clip_start = r.get('lens', 50), .001
    co = bpy.data.objects.new('c', c)
    s.collection.objects.link(co)
    co.location = P(r['eye'])
    co.rotation_euler = (Vector(P(r['look'])) - co.location).to_track_quat('-Z', 'Y').to_euler()
    s.camera = co
    s.render.resolution_x, s.render.resolution_y = r.get('size', [1000, 700])
    s.render.filepath = png
    bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--') + 1:]
    job, out = json.load(open(a[0], encoding='utf-8')), a[1]
    os.makedirs(out, exist_ok=True)
    for o in list(bpy.context.scene.collection.objects):
        bpy.data.objects.remove(o)
    if len(a) > 3:
        render(job, out, a[2], json.load(open(a[3], encoding='utf-8')))
    else:
        build(job, out)
