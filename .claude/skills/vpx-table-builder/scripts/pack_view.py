"""A table pack seen from a photo's camera, without running VPX: the shapes VPX itself makes for every part (walls, posts, rubbers,
targets, bumpers, flippers, gates, spinners, triggers, ramps, plunger) and the pack's own .glb meshes, drawn beside the photo.

    python -I -X utf8 pack_view.py <pack folder> <looks json with "photos"> <photo> <x0,y0,x1,y1> <out.png>
                                   [--scale 1.5] [--height 60] [--hide name,name*] [--only name,name*] [--count] [--lit]

It answers three questions before any VPX run: is the shape in the right place, does the part look right at all (a white block where
the machine has a black rubber), and how many triangles and draw calls the parts cost. It is not VPX's light: one lamp from above, no
reflections, no ambient occlusion. The built-in meshes are read from the repo (src/meshes/*.h), so they are VPX's own.

--count prints, per part type, the draw calls and triangles, split in "once" (static: VPX draws it into the still picture) and "every
frame" (moving or clear), as src/parts/*.cpp decides it. --lit also draws the lit faces (added on top while a lamp burns).

Photos: {"le": {"file": ..., "P": 3x4 matrix, table x,y,1,height -> photo pixel}} as in looks-plastics.json; files under the "work"
folder (default F:/Spike2/builder/elvira, or --work)."""
import fnmatch
import glob
import json
import math
import os
import re
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), *['..'] * 4))
M_PER_UNIT = .0254 * 1.0625 / 50
_mesh = {}


def builtin(header, verts=None, inds=None):
    """a mesh of src/meshes/<header>.h -> (positions, normals, uv, triangles)"""
    key = (header, verts)
    if key not in _mesh:
        s = open(os.path.join(REPO, 'src', 'meshes', header + '.h'), encoding='utf-8', errors='replace').read()
        s = re.sub(r'//[^\n]*', '', s)
        arrays = {m.group(2): (m.group(1), m.group(3)) for m in re.finditer(r'(Vertex3D_NoTex2|WORD|unsigned short)\s+(\w+)\s*\[[^\]]*\]\s*=\s*\{(.*?)\};', s, re.S)}
        v = [n for n, a in arrays.items() if a[0] == 'Vertex3D_NoTex2' and (not verts or n == verts)][0]
        i = [n for n, a in arrays.items() if a[0] != 'Vertex3D_NoTex2' and (not inds or n == inds)][0]
        V = np.array([float(x) for x in re.findall(r'[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?', arrays[v][1].replace('f', ''))]).reshape(-1, 8)
        I = np.array([int(x) for x in re.findall(r'\d+', arrays[i][1])]).reshape(-1, 3)
        _mesh[key] = V[:, :3], V[:, 3:6], V[:, 6:], I
    return _mesh[key]


def rot(axis, deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array({'z': [[c, -s, 0], [s, c, 0], [0, 0, 1]], 'x': [[1, 0, 0], [0, c, -s], [0, s, c]], 'y': [[c, 0, s], [0, 1, 0], [-s, 0, c]]}[axis])


def load_glb(path):
    b = open(path, 'rb').read()
    n = struct.unpack('<I', b[12:16])[0]
    J, off = json.loads(b[20:20 + n]), 28 + n
    prim = J['meshes'][0]['primitives'][0]

    def acc(i):
        a = J['accessors'][i]
        v = J['bufferViews'][a['bufferView']]
        t = {5126: '<f4', 5123: '<u2', 5125: '<u4', 5121: '<u1'}[a['componentType']]
        w = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3}[a['type']]
        return np.frombuffer(b, t, a['count'] * w, off + v.get('byteOffset', 0) + a.get('byteOffset', 0)).reshape(-1, w)
    at = prim['attributes']
    p, nr = acc(at['POSITION']).astype(float) / M_PER_UNIT, acc(at['NORMAL']).astype(float)
    uv = acc(at['TEXCOORD_0']).astype(float) if 'TEXCOORD_0' in at else np.zeros((len(p), 2))
    uv = np.c_[uv[:, 0], 1 - uv[:, 1]]                    # MeshGLTF.cpp turns V round
    return p[:, [0, 2, 1]], nr[:, [0, 2, 1]], uv, acc(prim['indices']).astype(int).reshape(-1, 3)


def curve(dps, closed, step=6.):
    """the line VPX draws through drag points: straight between points that are not smooth, a spline where they are"""
    P = np.array([[d['center']['x'], d['center']['y'], d.get('position_z', 0.)] for d in dps])
    sm = [bool(d.get('smooth')) for d in dps]
    n, out = len(P), []
    for i in range(n if closed else n - 1):
        a, b = P[i], P[(i + 1) % n]
        if not (sm[i] or sm[(i + 1) % n]):
            out.append(a)
            continue
        p0 = P[i - 1] if (closed or i) and sm[i] else a
        p3 = P[(i + 2) % n] if (closed or i + 2 < n) and sm[(i + 1) % n] else b
        k = max(2, int(np.linalg.norm(b - a) / step))
        for t in np.arange(k) / k:
            out.append(.5 * (2 * a + (b - p0) * t + (2 * p0 - 5 * a + 4 * b - p3) * t * t + (3 * a - p0 - 3 * b + p3) * t ** 3))
    if not closed:
        out.append(P[-1])
    return np.array(out)


def ears(q):
    """triangles of a simple polygon"""
    q = np.asarray(q, float)[:, :2]
    cr = lambda a, b, c: (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    idx = list(range(len(q)))
    if sum(q[i - 1][0] * q[i][1] - q[i][0] * q[i - 1][1] for i in idx) < 0:
        idx.reverse()
    T, guard = [], 0
    while len(idx) > 3 and guard < 5000:
        guard += 1
        for k in range(len(idx)):
            a, b, c = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            if cr(q[a], q[b], q[c]) <= 1e-9:
                continue
            if any(cr(q[a], q[b], q[p]) > 0 and cr(q[b], q[c], q[p]) > 0 and cr(q[c], q[a], q[p]) > 0 for p in idx if p not in (a, b, c)):
                continue
            T.append((a, b, c))
            idx.pop(k)
            break
        else:
            idx.pop(0)
    return T + [tuple(idx)]


def tube(C, r, h, seg=10):
    """a rubber: a tube of radius r along the closed line C at height h"""
    n = len(C)
    t = np.roll(C[:, :2], -1, 0) - np.roll(C[:, :2], 1, 0)
    t /= np.linalg.norm(t, axis=1)[:, None] + 1e-9
    side = np.c_[t[:, 1], -t[:, 0], np.zeros(n)]
    a = np.arange(seg) * 2 * np.pi / seg
    N = side[:, None] * np.cos(a)[None, :, None] + np.array([0, 0, 1.])[None, None] * np.sin(a)[None, :, None]
    V = np.c_[C[:, :2], np.full(n, h)][:, None] + N * r
    I = []
    for i in range(n):
        for j in range(seg):
            q = [i * seg + j, i * seg + (j + 1) % seg, (i + 1) % n * seg + j, (i + 1) % n * seg + (j + 1) % seg]
            I += [[q[0], q[1], q[2]], [q[3], q[2], q[1]]]
    uv = np.c_[np.repeat(np.arange(n) / n, seg), np.tile(np.arange(seg) / seg, n)]
    return V.reshape(-1, 3), N.reshape(-1, 3), uv, np.array(I)


def flipper(p, rubber):
    """Flipper::GenerateBaseMesh: the bat (or its rubber) at its rest angle"""
    V, N, uv, I = [a.copy() for a in builtin('flipperBase')]
    th, L = p['rubber_thickness'], p['flipper_radius_max']
    rb, re_ = p['base_radius'] - (0 if rubber else th), p['end_radius'] - (0 if rubber else th)
    fix = math.asin(max(-1, min(1, (p['base_radius'] - p['end_radius']) / L))) / (math.pi / 2)
    # the mesh's own arcs: base around (0, y0), tip around (0, y1), both ends of the bat (vertsBaseBottom / vertsTipBottom)
    s = open(os.path.join(REPO, 'src', 'meshes', 'flipperBase.h'), encoding='utf-8').read() + open(os.path.join(REPO, 'src', 'parts', 'flipper.cpp'), encoding='utf-8', errors='replace').read()

    def table(name):
        b = re.search(r'\b%sf\s*\[[^\]]*\]\s*=\s*\{(.*?)\};' % name, s, re.S).group(1)
        return np.array([float(x) for x in re.findall(r'[-+]?\d+\.\d+', b)]).reshape(-1, 3)
    for lo, hi, mid, r, c in (('vertsBaseBottom', 'vertsBaseTop', -math.pi / 2, rb, 0.), ('vertsTipBottom', 'vertsTipTop', math.pi / 2, re_, L)):
        A = table(lo)
        cx, cy = A[6][0], A[0][1]
        for B in (A, table(hi)):
            for i in range(len(V)):
                if (np.abs(B - V[i]).sum(1) < 1e-6).any():
                    va, na = math.atan2(V[i, 1] - cy, V[i, 0] - cx), math.atan2(N[i, 1], N[i, 0])
                    sg = -1 if mid < 0 else 1
                    va, na = [x + (-2 * math.pi if mid < 0 < x else 2 * math.pi if mid > 0 > x else 0) for x in (va, na)]
                    na -= (va - mid) * fix * sg
                    va -= (va - mid) * fix * sg
                    nl = math.hypot(N[i, 0], N[i, 1])
                    V[i, :2] = [math.cos(va) * r, math.sin(va) * r + c]
                    N[i, :2] = [math.cos(na) * nl, math.sin(na) * nl]
    V[:, 2] = V[:, 2] * p['rubber_width'] + p['rubber_height'] if rubber else V[:, 2] * p['height']
    R = rot('z', 180 + p['start_angle'])
    return V @ R.T + [p['center']['x'], p['center']['y'], 0], N @ R.T, uv + [0, .5 * rubber], I


def shapes(p, pack):
    """[(sub name, positions, normals, uv, triangles, material, image, drawn every frame)] of one part as VPX draws it"""
    t = p['$type']
    c = [p['center']['x'], p['center']['y'], 0.] if 'center' in p else None
    out = []
    add = lambda sub, m, mat, img='', live=False: out.append((sub, *m, mat, img, live))
    clear = lambda m: bool(pack['materials'].get(m, {}).get('is_opacity_active'))
    if t == 'surface':
        q = curve(p['dragpoints'], True)[:, :2]
        lo, hi = p['height_bottom'], p['height_top']
        n = len(q)
        live = clear(p['side_material']) or clear(p['top_material']) or p.get('droppable')
        if p['side_visible']:
            if sum(q[i - 1][0] * q[i][1] - q[i][0] * q[i - 1][1] for i in range(n)) > 0:
                q = q[::-1]
            V, N, I, UV = [], [], [], []
            for i in range(n):
                a, b = q[i], q[(i + 1) % n]
                d = (b - a) / (np.linalg.norm(b - a) + 1e-9)
                k = len(V)
                V += [[*a, lo], [*a, hi], [*b, hi], [*b, lo]]
                N += [[-d[1] * -1, d[0] * -1, 0]] * 4
                UV += [[0, 1], [0, 0], [1, 0], [1, 1]]
                I += [[k, k + 1, k + 2], [k, k + 2, k + 3]]
            V, N = np.array(V), np.array(N, float)
            if ((V[:, :2] - q.mean(0)) * N[:, :2]).sum() < 0:
                N = -N
            add('side', (V, N, np.array(UV, float), np.array(I)), p['side_material'], p.get('side_image', ''), live)
        if p['visible']:
            add('top', (np.c_[q, np.full(n, hi)], np.tile([0, 0, 1.], (n, 1)), q / [pack['w'], pack['h']], np.array(ears(q))), p['top_material'], p['image'], live)
    elif t == 'rubber' and p['visible']:
        add('', tube(curve(p['dragpoints'], True), p['thickness'] / 2, p['hit_height']), p['material'], p['image'], clear(p['material']) or not p.get('static_rendering', True))
    elif t == 'flipper' and p['visible']:
        add('bat', flipper(p, False), p['material'], p['image'], True)
        if p['rubber_thickness'] > 0:
            add('rubber', flipper(p, True), p['rubber_material'], p['image'], True)
    elif t == 'hittarget' and p['visible']:
        name = {1: 'dropTargetT3Mesh', 2: 'dropTargetT2Mesh', 3: 'hitTargetRoundMesh', 4: 'hitTargetRectangleMesh', 5: 'hitTargetFatRectangleMesh',
                6: 'hitTargetFatSquareMesh', 7: 'dropTargetT4Mesh', 8: 'hitTargetT1SlimMesh', 9: 'hitTargetT2SlimMesh'}[p['target_type']]
        V, N, uv, I = builtin(name)
        R, s, o = rot('z', p['rot_z']), [p['size'][k] for k in 'xyz'], [p['position'][k] for k in 'xyz']
        add('', (V * s @ R.T + o, N @ R.T, uv, I), p['material'], p['image'], True)
    elif t == 'bumper':
        R = rot('z', p['orientation'])
        for sub, h, on, mat, up, live, img in (('base', 'bumperBaseMesh', p['base_visible'], p['base_material'], 0, False, 'BumperBase'), ('skirt', 'bumperSocketMesh', p['skirt_visible'], p['skirt_material'], 5, True, 'BumperSkirt'),
                                               ('ring', 'bumperRingMesh', p['ring_visible'], p['ring_material'], 0, True, 'BumperRing'), ('cap', 'bumperCapMesh', p['cap_visible'], p['material'], 0, False, 'BumperCap')):
            if on:
                V, N, uv, I = builtin(h)
                add(sub, (V @ R.T * [p['radius'], p['radius'], p['height_scale']] + c + [0, 0, up], N @ R.T, uv, I), mat, '*' + img, live or clear(mat))
    elif t == 'gate' and p['visible']:
        V, N, uv, I = builtin({1: 'gateWireMesh', 2: 'gateWireRectangleMesh', 3: 'gatePlateMesh', 4: 'gateLongPlateMesh'}[p['type']])
        R, L, o = rot('z', p['rotation']), p['length'], np.array(c) + [0, 0, p['height']]
        add('wire', (V * L @ R.T + o, N @ R.T, uv, I), p['material'], '', True)
        if p['show_bracket']:
            V, N, uv, I = builtin('gateBracketMesh')
            add('bracket', (V * L @ R.T + o, N @ R.T, uv, I), p['material'])
    elif t == 'spinner' and p['visible']:
        R, L, o = rot('z', p['rotation']), p['length'], np.array(c) + [0, 0, p['height']]
        for sub, h, img, live in (('plate', 'spinnerPlateMesh', p['image'], True), ('bracket', 'spinnerBracketMesh', '', False)):
            if sub == 'plate' or p['show_bracket']:
                V, N, uv, I = builtin(h)
                add(sub, (V * L @ R.T + o, N @ R.T, uv, I), p['material'], img, live)
    elif t == 'trigger' and p['visible'] and p['shape']:
        h = {1: 'triggerSimpleMesh', 2: 'triggerStarMesh', 3: 'triggerSimpleMesh', 4: 'triggerSimpleMesh', 5: 'triggerButtonMesh', 6: 'triggerWireDMesh', 7: 'triggerInderMesh'}.get(p['shape'], 'triggerSimpleMesh')
        V, N, uv, I = builtin(h)
        base = -19. if p['shape'] in (1, 3, 4) else 0.
        R = rot('z', p['rotation'])
        add('', (V * [p['scale_x'], p['scale_y'], 1] @ R.T + c + [0, 0, base + pack['level'].get(p.get('surface', ''), 0)], N @ R.T, uv, I), p['material'], '', True)
    elif t == 'ramp' and p['visible'] and p['type'] == 0:
        q = curve(p['dragpoints'], False)
        d = np.gradient(q[:, :2], axis=0)
        d /= np.linalg.norm(d, axis=1)[:, None] + 1e-9
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q[:, :2], axis=0), axis=1))]
        s /= s[-1]
        z = q[:, 2] + p['height_bottom'] + s * (p['height_top'] - p['height_bottom'])
        w = (p['width_bottom'] + s * (p['width_top'] - p['width_bottom'])) / 2
        sd = np.c_[-d[:, 1], d[:, 0]]
        A, B = np.c_[q[:, :2] + sd * w[:, None], z], np.c_[q[:, :2] - sd * w[:, None], z]
        n = len(q)
        strip = lambda X, Y, N: (np.vstack([X, Y]), np.vstack([N, N]), np.vstack([np.c_[np.zeros(n), s], np.c_[np.ones(n), s]]),
                                 np.array([t for i in range(n - 1) for t in ((i, i + 1, n + i), (n + i, i + 1, n + i + 1))]))
        add('floor', strip(A, B, np.tile([0, 0, 1.], (n, 1))), p['material'], p['image'], clear(p['material']))
        for sub, X, g in (('left', A, p['left_wall_height_visible']), ('right', B, p['right_wall_height_visible'])):
            if g > 0:
                add(sub, strip(X, X + [0, 0, g], np.c_[sd, np.zeros(n)]), p['material'], '', clear(p['material']))
    elif t == 'plunger' and p['visible']:
        tip = [[float(x) for x in e.split()] for e in p['tip_shape'].split(';') if e.strip()] or [[0, .5]]
        w, y = p['width'], tip[-1][0]
        prof = [(a, b / 2) for a, b in tip] + [(y, p['rod_diam'] / 2), (y + p['ring_gap'], p['rod_diam'] / 2), (y + p['ring_gap'], p['ring_diam'] / 2),
                (y + p['ring_gap'] + p['ring_width'], p['ring_diam'] / 2), (y + p['ring_gap'] + p['ring_width'], p['rod_diam'] / 2), (y + 60, p['rod_diam'] / 2)]
        rest = p['center']['y'] - p['stroke'] * (1 - p['park_position'])
        a = np.arange(16) * np.pi / 8
        V = np.array([[c[0] + r * w * math.sin(k), rest + yy, w + p['z_adjust'] + r * w * math.cos(k)] for yy, r in prof for k in a])
        N = np.tile(np.c_[np.sin(a), np.zeros(16), np.cos(a)], (len(prof), 1))
        I = [t for i in range(len(prof) - 1) for k in range(16) for t in ((i * 16 + k, i * 16 + (k + 1) % 16, i * 16 + 16 + k), (i * 16 + 16 + k, i * 16 + (k + 1) % 16, i * 16 + 16 + (k + 1) % 16))]
        add('', (V, N, np.zeros((len(V), 2)), np.array(I)), p['material'], p['image'], True)
    elif t == 'primitive' and p['visible'] and p.get('mesh'):
        V, N, uv, I = load_glb(os.path.join(pack['dir'], p['mesh']))
        # Primitive::RecalculateMatrices: size, then RotX/Y/Z, translation, ObjRotX/Y/Z, position
        R = rot('z', p['prim_rot2_z']) @ rot('y', p['prim_rot2_y']) @ rot('x', p['prim_rot2_x'])
        r = rot('z', p['prim_rot1_z']) @ rot('y', p['prim_rot1_y']) @ rot('x', p['prim_rot1_x'])
        s, o, tr = [p['size'][k] for k in 'xyz'], [p['position'][k] for k in 'xyz'], [p['prim_trans_' + k] for k in 'xyz']
        add('', (((V * s) @ r.T + tr) @ R.T + o, N @ r.T @ R.T, uv, I), p['material'], p['image'], clear(p['material']) or not p['static_rendering'] or p['add_blend'])
    return out


def load_pack(folder):
    L = lambda f: json.load(open(f, encoding='utf-8'))
    T = L(os.path.join(folder, 'table.json'))
    pack = {'dir': folder, 'w': T.get('right', 952.), 'h': T.get('bottom', 2107.), 'table': T, 'images': {}, 'level': {},
            'materials': {os.path.splitext(os.path.basename(f))[0]: L(f) for f in glob.glob(os.path.join(folder, 'materials', '*.json'))},
            'parts': {os.path.splitext(os.path.basename(f))[0]: L(f) for f in glob.glob(os.path.join(folder, 'parts', '*.json'))}}
    for n, p in pack['parts'].items():
        if p['$type'] == 'surface':
            pack['level'][n] = p['height_top']
        if p['$type'] == 'ramp':
            pack['level'][n] = (p['height_top'] + p['height_bottom']) / 2
    return pack


def image(pack, name):
    if name not in pack['images']:
        f = [os.path.join(REPO, 'src', 'assets', name[1:] + '.webp')] if name.startswith('*') else [x for x in glob.glob(os.path.join(pack['dir'], 'images', glob.escape(name) + '.*')) if not x.endswith('.json')]
        f = [x for x in f if os.path.exists(x)]
        pack['images'][name] = np.asarray(Image.open(f[0]).convert('RGBA'), np.float32) / 255 if f else None
    return pack['images'][name]


def rgb(v):
    return np.array([v & 255, v >> 8 & 255, v >> 16 & 255], float) / 255


def draw(pack, P, size, items, back=None, light=(-.25, -.45, .85)):
    """items: shapes() rows with a name in front. Solid faces first, then the clear ones from far to near, over `back`"""
    W, H = size
    Z = np.full((H, W), 1e9)
    img = np.zeros((H, W, 3)) if back is None else back.astype(float).copy()
    hit = np.zeros((H, W), bool)
    lamp = np.array(light) / np.linalg.norm(light)
    eye = np.linalg.solve(P[:, [0, 1, 3]], -P[:, 2])
    done = []
    for it in items:
        name, sub, V, N, uv, I, mat, tex, live = it
        q = np.c_[V[:, :2], np.ones(len(V)), V[:, 2]] @ P.T
        done.append((it, q[:, :2] / q[:, 2:], q[:, 2], bool(pack['materials'].get(mat, {}).get('is_opacity_active'))))
    order = [d for d in done if not d[3]] + sorted([d for d in done if d[3]], key=lambda d: -d[2].mean())
    for (name, sub, V, N, uv, I, mat, tex, live), p, d, clear in order:
        m = pack['materials'].get(mat, {'base_color': 0xffffff, 'glossy_color': 0, 'opacity': 1, 'type': 0, 'roughness': .5})
        base, gloss, op = rgb(m['base_color']), rgb(m['glossy_color']), m['opacity'] if clear else 1.
        T = image(pack, tex) if tex else None
        nn = N / (np.linalg.norm(N, axis=1)[:, None] + 1e-9)
        face = np.cross(V[I[:, 1]] - V[I[:, 0]], V[I[:, 2]] - V[I[:, 0]])
        out = (face * nn[I].mean(1)).sum(1)
        for k, t in enumerate(I):
            g = nn[t].mean(0) if out[k] else face[k]
            if g @ (eye - V[t].mean(0)) <= 0 and not clear:
                continue                                     # VPX draws the front of a face only
            a, b, c = p[t]
            x0, y0 = np.maximum(np.floor(p[t].min(0)).astype(int), 0)
            x1, y1 = np.minimum(np.ceil(p[t].max(0)).astype(int) + 1, [W, H])
            D = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
            if x1 <= x0 or y1 <= y0 or abs(D) < 1e-7:
                continue
            X, Y = np.meshgrid(np.arange(x0, x1), np.arange(y0, y1))
            v = ((X - a[0]) * (c[1] - a[1]) - (Y - a[1]) * (c[0] - a[0])) / D
            u = ((b[0] - a[0]) * (Y - a[1]) - (b[1] - a[1]) * (X - a[0])) / D
            iz = (1 - v - u) / d[t[0]] + v / d[t[1]] + u / d[t[2]]
            z = 1 / iz
            ok = (v >= -1e-4) & (u >= -1e-4) & (v + u <= 1.0001) & (z < Z[y0:y1, x0:x1] - (1e-6 if clear else 0))
            if not ok.any():
                continue
            w = np.stack([(1 - v - u) / d[t[0]] * z, v / d[t[1]] * z, u / d[t[2]] * z], -1)[ok]
            n = w @ nn[t]
            n /= np.linalg.norm(n, axis=1)[:, None] + 1e-9
            col, al = np.tile(base, (len(w), 1)), np.full(len(w), op)
            if T is not None:
                q = w @ uv[t]
                s = T[(np.clip(q[:, 1] % 1.0001, 0, 1) * (T.shape[0] - 1)).astype(int), (np.clip(q[:, 0] % 1.0001, 0, 1) * (T.shape[1] - 1)).astype(int)]
                col, al = col * s[:, :3], al * (s[:, 3] if clear else 1)
            see = eye - w @ V[t]
            see /= np.linalg.norm(see, axis=1)[:, None]
            dif = .55 + .5 * np.clip(n @ lamp, 0, 1)
            h = see + lamp
            h /= np.linalg.norm(h, axis=1)[:, None]
            sp = np.clip((n * h).sum(1), 0, 1) ** (8 + 120 * m.get('roughness', .5) ** 2)
            if m.get('type') == 1:                            # metal: a grey sky above, dark below
                r = 2 * (n * see).sum(1)[:, None] * n - see
                col = col * (.35 + .75 * np.clip(r[:, 2] * .5 + .5, 0, 1) ** 1.5)[:, None] + .5 * sp[:, None] * gloss
            else:
                col = col * dif[:, None] + sp[:, None] * gloss * .6
            R = img[y0:y1, x0:x1]
            R[ok] = R[ok] * (1 - al[:, None]) + np.clip(col, 0, 1) * al[:, None]
            hit[y0:y1, x0:x1] |= ok
            if not clear:
                Z[y0:y1, x0:x1][ok] = z[ok]
    return img, hit


def pick(names, pat):
    pats = [x for x in pat.split(',') if x]
    return [n for n in names if any(fnmatch.fnmatchcase(n, x) for x in pats)]


def items_of(pack, only='', hide='', lit=False):
    n = sorted(pack['parts'])
    n = pick(n, only) if only else n
    off = set(pick(n, hide)) if hide else set()
    glow = lambda p: p['$type'] == 'primitive' and p['add_blend'] and p['lightmap']      # drawn on top while its lamp burns
    return [(k, *s) for k in n if k not in off and (lit or not glow(pack['parts'][k])) for s in shapes(pack['parts'][k], pack)]


def view(pack, photo, box, items, work, scale=1.5, height=60., grey=True):
    """(photo crop, the pack over the greyed photo) as arrays"""
    P = np.array(photo['P'], float)
    x0, y0, x1, y1 = box
    q = np.array([[x, y, 1, h] for x in (x0, x1) for y in (y0, y1) for h in (0, height)], float) @ P.T
    q = q[:, :2] / q[:, 2:]
    lo, hi = np.floor(q.min(0)).astype(int) - 6, np.ceil(q.max(0)).astype(int) + 6
    im = Image.open(os.path.join(work, photo['file'])).convert('RGB').crop((*lo, *hi))
    im = im.resize((round(im.width * scale), round(im.height * scale)), Image.LANCZOS)
    M = np.array([[scale, 0, -lo[0] * scale], [0, scale, -lo[1] * scale], [0, 0, 1.]]) @ P
    a = np.asarray(im, float) / 255
    b = a.mean(2, keepdims=True).repeat(3, 2) * .45 + .08 if grey else a
    return a, draw(pack, M, im.size, items, b)[0]


def count(pack, items):
    C = {}
    for name, sub, V, N, uv, I, mat, tex, live in items:
        k = pack['parts'][name]['$type']
        c = C.setdefault(k, [0, 0, 0, 0])
        c[2 * live] += 1
        c[2 * live + 1] += len(I)
    print('%-12s %22s %22s' % ('', 'once: calls triangles', 'every frame: calls tri.'))
    for k, c in sorted(C.items()) + [('all', [sum(c[i] for c in C.values()) for i in range(4)])]:
        print('%-12s %12d %9d %12d %9d' % (k, *c))


def main(a):
    def opt(n, d=None):
        if n in a:
            i = a.index(n)
            v = a[i + 1]
            del a[i:i + 2]
            return v
        return d
    scale, height, hide, only, work = float(opt('--scale', 1.5)), float(opt('--height', 60)), opt('--hide', ''), opt('--only', ''), opt('--work', 'F:/Spike2/builder/elvira')
    cnt, lit = '--count' in a, '--lit' in a
    a = [x for x in a if x not in ('--count', '--lit')]
    pack = load_pack(a[0])
    items = items_of(pack, only, hide, lit)
    if cnt:
        count(pack, items)
    if len(a) >= 5:
        ph = json.load(open(a[1], encoding='utf-8'))['photos'][a[2]]
        l, r = view(pack, ph, [float(v) for v in a[3].split(',')], items, work, scale, height)
        Image.fromarray((np.clip(np.hstack([l, np.ones((len(l), 6, 3)), r]), 0, 1) * 255).astype(np.uint8)).save(a[4])
        print(a[4])


if __name__ == '__main__':
    main(sys.argv[1:])
