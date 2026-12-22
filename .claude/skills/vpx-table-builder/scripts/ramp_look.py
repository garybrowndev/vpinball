"""Ramps that look real: clear plastic channels, film strips cut from a photo, metal flaps, cups, domes and screws, as toy meshes.

    python -I -X utf8 ramp_look.py <spec.json> <work folder> <pack folder>      add the looks to a generated VPZ pack
    python -I -X utf8 ramp_look.py <spec.json> <work folder> --check            photo points against the model, in VPX units

gen_table.py can call make() instead (see the README of the title). The spec names the data: table.ramps_file, else looks-ramps.json
beside it. Nothing here collides, and nothing in the spec changes: the parts named in "hide" stay as they are and are only not drawn.

The data file (numbers only; the images are made at build time and never go into the repo):
  photos     name -> file (in the work folder) and camera: f, turn (3), shift (3), optical centre (2), as looks_camera.py writes it
  chains     name -> spec ramps in driving order. A chain gives heights and edges, so the look follows the ramp the ball really rolls on
  lines      name -> plan polyline [[x, y], ...], or {"chain": c, "edge": -1 | 1, "out": d}: the left/right edge of a chain, d further out,
             or {"photo": p, "h": rule, "px": [[u, v], ...]}: read in a photo and put on its height, or {"smooth": points},
             or {"wall": spec part, "from": [x, y], "to": [x, y]}: the face of a spec wall from corner to corner, as the ball meets it
  materials  name -> VPX material fields over MATERIAL
  images     name -> {"clear": zones} | {"brushed": ...} | {"screw": ...} | {"strip": ...} | {"flat": ...} | {"seen": ...}   (see the image functions)
  meshes     one VPX primitive each: name, material, image, items [...] (see ITEMS), and optional part fields. An item with "seen": tile takes its
             picture from a "seen" image: every place shows what the photo's camera saw there. For steel, whose look is what it mirrors.
             Where the photographed part differs a little from the drawn one: "seen_h" (its height where ours has "h1", a rule), "seen_at" (see bent)
Heights (h) are a number, [[y, h], ...] (by table y), {"chain": c, "plus": number or [[y, h], ...]} or {"along": [[x, y, h], ...]} (by the
distance along that line: a tilted plate). Units are VPX units, 47.06 to the inch.
"""
import copy
import json
import math
import os
import struct
import sys

os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')   # test tables may be running
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

UNITS_PER_M = 50 / (.0254 * 1.0625)
# image columns of the clear sheet: u of the plain sheet, of a bend (it catches the light), of a cut edge that faces away from the player (light
# comes out of it: white) and of one that faces him (dark blue)
SHEET, BEND, LIT, EDGE = .06, .36, .65, .94
MATERIAL = {'$type': 'material', 'type': 0, 'wrap_lighting': 0.0, 'roughness': 0.75, 'glossy_image_lerp': 1.0, 'thickness': 0.05, 'edge': 1.0,
            'edge_alpha': 1.0, 'opacity': 1.0, 'base_color': 0xffffff, 'glossy_color': 0, 'clearcoat_color': 0, 'refraction_tint': 0xffffff,
            'is_opacity_active': False, 'elasticity': 0.0, 'elasticity_falloff': 0.0, 'friction': 0.0, 'scatter_angle': 0.0}
PART = {'$type': 'primitive', 'ui_locked': True, 'ui_visible': True, 'add_blend': False, 'collidable': False, 'color': 0xffffff,
        'collision_reduction_factor': 0.0, 'disable_lighting_below': 0.0, 'disable_lighting_top': 0.0, 'display_texture': False,
        'draw_textures_inside': False, 'backfaces_enabled': False, 'ui_edge_factor': 0.25, 'elasticity': 0.3, 'elasticity_falloff': 0.0,
        'alpha': 100.0, 'hitEvent': False, 'image': '', 'toy': True, 'lightmap': '', 'mesh_file': '', 'physics_material': '', 'material': '',
        'normal_map': '', 'object_space_normal_map': False, 'overwrite_physics': True, 'depth_bias': 0.0, 'reflection_enabled': True,
        'reflection_probe': '', 'refraction_probe': '', 'friction': 0.0, 'scatter': 0.0, 'reflection_strength': 1.0, 'refraction_thickness': 10.0,
        'prim_rot1_x': 0.0, 'prim_rot1_y': 0.0, 'prim_rot1_z': 0.0, 'prim_trans_x': 0.0, 'prim_trans_y': 0.0, 'prim_trans_z': 0.0,
        'prim_rot2_x': 0.0, 'prim_rot2_y': 0.0, 'prim_rot2_z': 0.0, 'side_color': 9868950, 'sides': 4, 'state_src_link': '',
        'static_rendering': True, 'threshold': 2.0, 'visible': True, 'use_mesh': True, 'use_depth_mask': True,
        'size': {'x': 1.0, 'y': 1.0, 'z': 1.0, 'w': 0.0}}


def load(p):
    with open(p, encoding='utf-8-sig') as f:
        return json.load(f)


def save(p, o):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(o, f, indent=2, ensure_ascii=False)
        f.write('\n')


# ---------------------------------------------------------------- camera (the same nine numbers as looks_camera.py)
def rot(r):
    a = math.sqrt(float(r @ r)) or 1e-12
    k = np.array([[0, -r[2], r[1]], [r[2], 0, -r[0]], [-r[1], r[0], 0]]) / a
    return np.eye(3) + math.sin(a) * k + (1 - math.cos(a)) * k @ k


class Camera:
    def __init__(self, q):
        self.q = np.array(q, float)
        self.R = rot(self.q[1:4])

    def see(self, p):
        """photo pixels and depth of points (x, y, height)"""
        p = np.asarray(p, float)
        v = p * [1, 1, -1] @ self.R.T + self.q[4:7]
        return v[..., :2] / v[..., 2:] * self.q[0] + self.q[7:9], v[..., 2]

    def px(self, p):
        return self.see(p)[0]

    def eye(self):
        return -self.R.T @ self.q[4:7] * [1, 1, -1]

    def at_height(self, uv, h):
        """plan x, y of photo pixels, for things at height h (a number, or one per pixel)"""
        uv = np.atleast_2d(np.asarray(uv, float))
        d = np.c_[(uv - self.q[7:9]) / self.q[0], np.ones(len(uv))] @ self.R * [1, 1, -1]
        e = self.eye()
        return (e + d * ((np.asarray(h, float) - e[2]) / d[:, 2])[:, None])[:, :2]


# ---------------------------------------------------------------- lines and heights
def catmull(p, n=8):
    """VPX's own curve through a ramp's drag points (centripetal Catmull-Rom, src/math/MeshUtils.h), all points smooth"""
    p = np.array(p, float)[:, :2]
    out = []
    for i in range(len(p) - 1):
        v = [p[max(i - 1, 0)], p[i], p[i + 1], p[min(i + 2, len(p) - 1)]]
        d = [math.sqrt(np.hypot(*(v[k + 1] - v[k]))) for k in range(3)]
        d[1] = d[1] if d[1] >= 1e-4 else 1.
        d = [d[0] if d[0] >= 1e-4 else d[1], d[1], d[2] if d[2] >= 1e-4 else d[1]]
        t1 = ((v[1] - v[0]) / d[0] - (v[2] - v[0]) / (d[0] + d[1]) + (v[2] - v[1]) / d[1]) * d[1]
        t2 = ((v[2] - v[1]) / d[1] - (v[3] - v[1]) / (d[1] + d[2]) + (v[3] - v[2]) / d[2]) * d[1]
        s = np.linspace(0, 1, n, endpoint=False)[:, None]
        out.append(v[1] + t1 * s + (-3 * v[1] + 3 * v[2] - 2 * t1 - t2) * s ** 2 + (2 * v[1] - 2 * v[2] + t1 + t2) * s ** 3)
    return np.vstack(out + [p[-1:]])


def run(p):
    return np.r_[0, np.cumsum(np.hypot(*np.diff(np.asarray(p, float)[:, :2], axis=0).T))]


def resample(p, n):
    p = np.asarray(p, float)
    s = run(p)
    t = np.linspace(0, s[-1], n)
    return np.stack([np.interp(t, s, p[:, k]) for k in range(p.shape[1])], 1)


def normals2(p):
    """unit vectors to the right of a plan line, seen in driving direction (VPX: y grows toward the player)"""
    p = np.asarray(p, float)[:, :2]
    d = np.gradient(p, axis=0)
    d /= np.maximum(np.hypot(*d.T), 1e-9)[:, None]
    return np.c_[-d[:, 1], d[:, 0]]


class Chain:
    """spec ramps joined: centre line, floor height, width, as the ball meets them"""

    def __init__(self, parts):
        rows = []
        for p in parts:
            c = catmull(p['points'])
            t = run(c)
            t /= t[-1]
            z = np.zeros(len(c))   # ramp.cpp: height = drag point z + the straight slope along the length
            rows.append(np.c_[c, z + p.get('height_bottom', 0) + t * (p.get('height_top', 0) - p.get('height_bottom', 0)),
                              p['width_bottom'] + t * (p['width_top'] - p['width_bottom'])])
        r = [rows[0]]
        for q in rows[1:]:
            r.append(q[1:] if np.hypot(*(q[0, :2] - r[-1][-1, :2])) < .5 else q)
        self.r = np.vstack(r)

    def edge(self, side, out=0.):
        return self.r[:, :2] + normals2(self.r) * (side * (self.r[:, 3:4] / 2 + out))

    def height(self, xy):
        """floor height at the nearest place of the centre line"""
        xy = np.atleast_2d(np.asarray(xy, float))[:, :2]
        a, b = self.r[:-1], self.r[1:]
        d = b[:, :2] - a[:, :2]
        t = np.clip(((xy[:, None] - a[None, :, :2]) * d).sum(2) / np.maximum((d * d).sum(1), 1e-9), 0, 1)
        q = a[None, :, :2] + t[..., None] * d
        i = np.hypot(*np.moveaxis(xy[:, None] - q, 2, 0)).argmin(1)
        k = np.arange(len(xy))
        return a[i, 2] + t[k, i] * (b[i, 2] - a[i, 2])


class Look:
    """the data file, with its names resolved"""

    def __init__(self, spec, data):
        self.d = data
        by = {p['name']: p for p in spec['parts']}
        self.parts = by
        self.chains = {k: Chain([by[n] for n in v]) for k, v in data.get('chains', {}).items()}
        self.cams = {k: Camera(v['camera']) for k, v in data['photos'].items()}

    def line(self, v):
        if isinstance(v, str):
            v = self.d['lines'][v]
        if isinstance(v, dict) and 'chain' in v:
            p = self.chains[v['chain']].edge(v['edge'], v.get('out', 0.)) if v.get('edge') else self.chains[v['chain']].r[:, :2]
            if 'y' in v:   # only the stretch between two table y values (first crossing to last)
                k = np.where((p[:, 1] >= min(v['y'])) & (p[:, 1] <= max(v['y'])))[0]
                p = p[k[0]:k[-1] + 1]
            return p
        if isinstance(v, dict) and 'px' in v:
            c, h = self.cams[v['photo']], np.full(len(v['px']), 60.)
            for _ in range(20 if isinstance(v['h'], (dict, list)) else 1):      # the height may depend on the place
                h = self.h(v['h'], c.at_height(v['px'], h))
            return c.at_height(v['px'], h) - v.get('moved', [0, 0])
        if isinstance(v, dict) and 'wall' in v:
            p = [list(q[:2]) for q in self.parts[v['wall']]['points']]
            i, j = p.index(v['from']), p.index(v['to'])
            p = np.array(p[i:j + 1] if i < j else p[j:i + 1][::-1], float)
            return np.vstack([np.linspace(a, b, max(1, int(np.hypot(*(b - a)) / v.get('step', 12))), endpoint=False) for a, b in zip(p, p[1:])] + [p[-1:]])
        if isinstance(v, dict):
            return catmull(v['smooth'], v.get('n', 6))
        return np.array(v, float)

    def h(self, v, xy):
        xy = np.atleast_2d(np.asarray(xy, float))
        if isinstance(v, dict) and 'along' in v:
            a = np.array(v['along'], float)
            d = (a[-1, :2] - a[0, :2]) / np.hypot(*(a[-1, :2] - a[0, :2]))
            return np.interp((xy[:, :2] - a[0, :2]) @ d, (a[:, :2] - a[0, :2]) @ d, a[:, 2])
        if isinstance(v, dict):
            return self.chains[v['chain']].height(xy) + self.h(v.get('plus', 0.), xy)
        if isinstance(v, list):
            a = np.array(sorted(v), float)
            return np.interp(xy[:, 1], a[:, 0], a[:, 1])
        return np.full(len(xy), float(v))


# ---------------------------------------------------------------- mesh
class Mesh:
    def __init__(self):
        self.V, self.N, self.UV, self.T, self.n, self.ends = [], [], [], [], 0, {}

    def add(self, V, N, UV, T):
        V, N = np.asarray(V, float).reshape(-1, 3), np.asarray(N, float).reshape(-1, 3)
        T = np.asarray(T, int).reshape(-1, 3)
        l = np.linalg.norm(N, axis=1)
        if (l < 1e-6).any():                       # the tip of a dome, a corner two rows share: no slope of its own there. A normal of
            f = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])    # length 0 is a black hole on the screen, so take the faces round it
            f = f * np.where((f * N[T].sum(1)).sum(1) < 0, -1, 1)[:, None]
            g = np.zeros_like(V)
            for i in range(3):
                np.add.at(g, T[:, i], f)
            g[np.linalg.norm(g, axis=1) < 1e-9] = [0, 0, 1]
            N = np.where((l < 1e-6)[:, None], g, N)
        N = N / np.maximum(np.linalg.norm(N, axis=1), 1e-9)[:, None]
        # winding: glTF is right handed with (x, height, y); there the triangle must face its normals
        g = V[:, [0, 2, 1]]
        c = np.cross(g[T[:, 1]] - g[T[:, 0]], g[T[:, 2]] - g[T[:, 0]])
        k = (c * N[:, [0, 2, 1]][T].sum(1)).sum(1) < 0
        T[k] = T[k][:, [0, 2, 1]]
        T = T[np.linalg.norm(c, axis=1) > 1e-9]
        self.V.append(V), self.N.append(N), self.UV.append(np.asarray(UV, float).reshape(-1, 2)), self.T.append(T + self.n)
        self.n += len(V)

    def grid(self, P, UV, up=None):
        """a sheet of points (rows x columns); normals from its own shape, turned to 'up' (a direction, or one per point)"""
        P = np.asarray(P, float)
        a, b = P.shape[:2]
        n = np.cross(np.gradient(P, axis=0) if a > 1 else np.zeros_like(P), np.gradient(P, axis=1))
        if up is not None:
            n = np.where(((n * np.asarray(up, float)).sum(-1) < 0)[..., None], -n, n)
        i = np.arange(a * b).reshape(a, b)
        q = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4)
        self.add(P, n, UV, np.r_[q[:, [0, 1, 2]], q[:, [0, 2, 3]]])

    def done(self):
        return np.vstack(self.V), np.vstack(self.N), np.vstack(self.UV), np.vstack(self.T)


def ears(P):
    """triangles of a simple polygon (plan points)"""
    P = np.asarray(P, float)
    idx = list(range(len(P)))
    x, y = P.T
    if (x * np.roll(y, -1) - np.roll(x, -1) * y).sum() < 0:
        idx.reverse()
    out = []
    cr = lambda a, b, c: (P[b, 0] - P[a, 0]) * (P[c, 1] - P[a, 1]) - (P[b, 1] - P[a, 1]) * (P[c, 0] - P[a, 0])
    while len(idx) > 3:
        for k in range(len(idx)):
            a, b, c = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            if cr(a, b, c) <= 1e-9:
                continue
            q = P[[i for i in idx if i not in (a, b, c)]]
            s = lambda i, j: (P[j, 0] - P[i, 0]) * (q[:, 1] - P[i, 1]) - (P[j, 1] - P[i, 1]) * (q[:, 0] - P[i, 0])
            if len(q) and ((s(a, b) > 1e-9) & (s(b, c) > 1e-9) & (s(c, a) > 1e-9)).any():
                continue
            out.append((a, b, c))
            idx.pop(k)
            break
        else:           # nothing left but needles
            break
    if len(idx) == 3:
        out.append(tuple(idx))
    return np.array(out)


def with_holes(outline, holes):
    """one outline that runs into every hole and back (a cut from the hole's nearest corner)"""
    o = [tuple(p) for p in outline]
    if signed(o) < 0:
        o.reverse()
    for h in sorted(holes, key=lambda h: -max(p[0] for p in h)):
        h = [tuple(p) for p in h]
        if signed(h) > 0:
            h.reverse()
        d = [(math.dist(p, q), i, j) for i, p in enumerate(o) for j, q in enumerate(h)]
        _, i, j = min(d)
        o = o[:i + 1] + h[j:] + h[:j + 1] + o[i:]
    return np.array(o)


def signed(p):
    p = np.asarray(p, float)
    return float((p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]).sum())


def circle(x, y, r, n=28):
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return np.c_[x + r * np.cos(a), y + r * np.sin(a)]


# ---------------------------------------------------------------- items. Each adds to a Mesh.
def between(L, m, it):
    """sheet between two plan lines (a film strip, a steel floor). u runs across, v along: the image is the strip laid straight"""
    n, k = it.get('n', 40), it.get('across', 2)
    a, b = resample(L.line(it['left']), n), resample(L.line(it['right']), n)
    t = np.linspace(0, 1, k)
    xy = a[:, None] * (1 - t[None, :, None]) + b[:, None] * t[None, :, None]
    h = L.h(it['h'], xy.reshape(-1, 2)).reshape(n, k) + it.get('lift', 0.)
    P = np.dstack([xy, h])
    # where along the sheet each row lies: the mean of both edges, as in strip_image()
    s = (run(a) / run(a)[-1] + run(b) / run(b)[-1]) / 2
    UV = np.dstack([np.tile(t, (n, 1)), np.tile(s[:, None], (1, k))])
    if it.get('tile'):   # brushed metal: a fixed size of picture instead
        UV = xy / it['tile']
    m.grid(P, UV, (0, 0, 1))
    if it.get('thick'):
        m.grid(P - [0, 0, it['thick']], UV, (0, 0, -1))


def cut_u(ny, light=1.):
    """image column of a cut edge of clear plastic; ny: how far its outside faces the player, 1 = straight at him; light: how white it is elsewhere"""
    u = BEND + (LIT - BEND) * light
    return u + (EDGE - u) * np.clip((ny - .6) / .25, 0, 1)


def band(L, m, line, h0, h1, u=(EDGE, EDGE), out=None, closed=False, tile=None, outer=None, light=1., rim=0.):
    """an upright sheet along a plan line from h0 to h1 (each a number, a rule or one per point). A cut edge of clear plastic is dark where it faces
    the player (y grows toward him) and light elsewhere, as far as "light" (0..1) says; outer: the side its outside is on, when that is not "out".
    rim: the cut edge as seen from above, this wide, on top of the sheet. From above the upright sheet is thinner than a pixel and would break into dashes,
    so with a rim it is left out where it does not face the player"""
    p = np.asarray(line, float)[:, :2]
    if closed:
        p = np.vstack([p, p[:1]])
    a, b = (np.asarray(v, float) if isinstance(v, np.ndarray) else L.h(v, p) for v in (h0, h1))
    P = np.dstack([np.repeat(p[:, None], 2, 1), np.c_[a, b]])
    s = run(p)
    UV = np.dstack([np.tile(np.array(u, float), (len(p), 1)), np.repeat((s / 50)[:, None], 2, 1)])
    n = normals2(p)
    if tuple(u) == (EDGE, EDGE):
        UV[..., 0] = cut_u(n[:, 1] * (outer or out or 1), light)[:, None]
    if tile:
        UV = np.dstack([np.repeat((s / tile)[:, None], 2, 1), P[..., 2] / tile])
    up = np.dstack([np.repeat(n[:, None], 2, 1), np.zeros((len(p), 2))]) * (out or 1)
    f = n[:, 1] * (outer or out or 1)
    seen = np.r_[False, np.maximum(f[:-1], f[1:]) > .6 if rim else np.ones(len(p) - 1, bool), False].astype(int)   # per stretch between two points
    for i, j in zip(np.where(np.diff(seen) == 1)[0], np.where(np.diff(seen) == -1)[0]):
        m.grid(P[i:j + 1], UV[i:j + 1], up[i:j + 1])
    if rim:
        q = np.stack([p, p - n * (outer or out or 1) * rim], 1)
        m.grid(np.dstack([q, np.repeat(b[:, None], 2, 1)]), UV, (0, 0, 1))   # at the sheet's own height: clear parts write no depth, so the later one lies on top


def wall(L, m, it):
    """a steel wall: both faces, its bright top edge and its ends"""
    p = L.line(it['line'])
    t, tile = it.get('thick', 2.4), it.get('tile', 60)
    q = p + normals2(p) * t * it.get('side', 1)
    h0, h1 = L.h(it['h0'], p), L.h(it['h1'], p)
    band(L, m, p, h0, h1, out=-it.get('side', 1), tile=tile)
    band(L, m, q, h0, h1, out=it.get('side', 1), tile=tile)
    P = np.dstack([np.stack([p, q], 1), np.c_[h1, h1]])
    m.grid(P, P[..., :2] / tile, (0, 0, 1))
    for i, s in ((0, -1), (-1, 1)):
        e = np.array([[[*p[i], h0[i]], [*q[i], h0[i]]], [[*p[i], h1[i]], [*q[i], h1[i]]]])
        d = p[i] - p[1 if i == 0 else -2]
        m.grid(e, e[..., [0, 2]] / tile, (*d, 0))


def channel(L, m, it):
    """a formed clear channel along a centre line. "shape" = stations [[place, floor, foot, top, height, flange, fillet, lip], ...]:
    half widths of the flat floor, of the wall's foot and of its top, wall height, half width to the flange's outer edge, and the
    radii of the bend at the floor and at the rim. place: 0..1 along the line, or [x, y]: the nearest place on it.
    "rim": [[place, 0..1], ...] how white the bent rim is there (0: like every bend). "cut_rim": how wide the flange's cut edge is from above"""
    c = np.asarray(L.line(it['line']), float)
    n = it.get('n', max(12, int(run(c)[-1] / 14)))
    c = resample(c[:, :2], n)
    s = run(c)
    h = L.h(it['h'], c)
    nr = normals2(c)
    place = lambda v: float(s[np.hypot(*(c[:, :2] - v).T).argmin()] / s[-1]) if isinstance(v, list) else v
    st = np.array([[place(q[0]), *q[1:]] for q in it['shape']], float)
    at = s / s[-1]
    f, w, tp, H, g, r, lip = (np.interp(at, st[:, 0], st[:, k]) for k in range(1, 8))
    rows, k = [], 5
    rim = np.array([[place(q[0]), q[1]] for q in it.get('rim', [[0, 0]])], float)
    rim = BEND + (LIT - BEND) * np.interp(at, rim[:, 0], rim[:, 1])
    rim = {2: rim, 3: rim if 'rim' in it else SHEET}   # a white rim takes two rows of the bend: about 2.5 wide, as in the photo
    ang = np.linspace(0, np.pi / 2, k)
    prof, us = [], []
    half = []                                       # from the middle of the floor outward
    half.append((f * 0, h * 0, SHEET))
    half.append((f, h * 0, SHEET))
    for j, a in enumerate(ang[1:], 1):              # floor bend: a quarter turn from the floor line to the wall's foot
        half.append((f + (w - f) * np.sin(a), r * (1 - np.cos(a)), BEND if j == 2 else SHEET))
    half.append((tp, H - lip, SHEET))
    for j, a in enumerate(ang[1:], 1):              # rim: a quarter turn outward
        half.append((tp + lip * (1 - np.cos(a)), H - lip + lip * np.sin(a), rim.get(j, SHEET)))
    half.append((g, H, SHEET))
    sides = it.get('sides', [1, 1])                 # [left, right]: 0 leaves that side's wall out, null the floor's half too
    for sg, on in ((-1, sides[0]), (1, sides[1])):
        if on is None:
            continue
        q = half if on else half[:2]
        P = np.dstack([np.stack([c[:, 0] + sg * d * nr[:, 0] for d, _, _ in q], 1), np.stack([c[:, 1] + sg * d * nr[:, 1] for d, _, _ in q], 1),
                       np.stack([h + z for _, z, _ in q], 1)])
        U = np.dstack([np.stack([np.broadcast_to(u, n) for *_, u in q], 1), np.repeat((s / 50)[:, None], len(q), 1)])
        m.grid(P, U, (0, 0, 1))
        if on:
            m.ends[sg] = P[-1]
        if on:                                      # the cut edge of the flange, one sheet thick
            t = it.get('thick', 5.9)
            band(L, m, P[:, -1, :2], P[:, -1, 2] - t, P[:, -1, 2], out=sg, light=it.get('cut_light', .3), rim=it.get('cut_rim', 0.))   # beside the white rim it is only a faint line
        for end, i in zip(it.get('cut', [0, 0]), (0, -1)):   # an open end shows the sheet's cut face all along its shape
            if end:
                d = np.gradient(P[i], axis=0)
                tang = c[1] - c[0] if i == 0 else c[-1] - c[-2]
                nn = np.cross(np.r_[tang, 0.], d)
                nn /= np.maximum(np.linalg.norm(nn, axis=1), 1e-9)[:, None]
                nn *= np.sign(nn[0, 2]) or 1
                Q = np.stack([P[i], P[i] - nn * it.get('thick', 5.9) * .8], 0)
                tang = tang if i else -tang
                m.grid(Q, np.dstack([np.full(Q.shape[:2], cut_u(tang[1] / np.hypot(*tang), .3)), np.zeros(Q.shape[:2])]), np.r_[tang, 0.])


def plate(L, m, it):
    """a flat plate: outline, round holes, height, thickness. "print" = the image's plan box (x0, y0, x1, y1), else clear sheet"""
    o = np.array(L.line(it['outline']), float)
    hs = [circle(*c) for c in it.get('holes', [])]
    p = with_holes(o, hs) if hs else (o if signed(o) > 0 else o[::-1])
    h, t = L.h(it['h'], p), it.get('thick', 0.)
    b = it.get('print')
    uv = lambda q: np.c_[(q[:, 0] - b[0]) / (b[2] - b[0]), (q[:, 1] - b[1]) / (b[3] - b[1])] if b else np.c_[np.full(len(q), SHEET), q[:, 1] / 50]
    if it.get('tile'):
        a = math.radians(it.get('grain', 0))
        uv = lambda q: q @ np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]]) / it['tile']
    T = ears(p)
    V = np.c_[p, h]
    # a bent plate (a flap): its own slope as the normal
    e1, e2 = V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]
    nrm = np.cross(e1, e2)
    N = np.zeros_like(V)
    for i in range(3):
        np.add.at(N, T[:, i], nrm * np.sign(nrm[:, 2:3]))
    m.add(V, N, uv(p), T)
    if t:
        if it.get('under', True):
            m.add(V - [0, 0, t], -N, uv(p), T)
        u = (EDGE, EDGE)
        for q, s in [(o if signed(o) > 0 else o[::-1], 1)] + [(k, -1) for k in hs]:
            band(L, m, q, L.h(it['h'], np.vstack([q, q[:1]])) - t, L.h(it['h'], np.vstack([q, q[:1]])), u, out=-s, closed=True, tile=it.get('tile'))


def cup(L, m, it):
    """the round end of a channel: the wall from the floor's height up, its rim and flange, and the hole's own short collar"""
    x, y, r = it['at']
    a0, a1 = (math.radians(v) for v in it.get('arc', [0, 360]))
    a = np.linspace(a0, a1, it.get('n', 30))
    c, s = np.cos(a), np.sin(a)
    h, H, lip, g, k = it['h'], it['height'], it.get('lip', 9), it['flange'], 5
    fil = it.get('fillet', 8)
    q = [(it['hole'], h, SHEET)] + [(r - fil * (1 - math.sin(b)), h + fil * (1 - math.cos(b)), BEND if j == 2 else SHEET) for j, b in enumerate(np.linspace(0, np.pi / 2, k))]
    q += [(r + lip * (1 - math.cos(b)), h + H - lip + lip * math.sin(b), BEND if j == 2 else SHEET) for j, b in enumerate(np.linspace(0, np.pi / 2, k))] + [(g, h + H, SHEET)]
    P = np.dstack([np.stack([x + d * c for d, _, _ in q], 1), np.stack([y + d * s for d, _, _ in q], 1), np.tile([z for _, z, _ in q], (len(a), 1))])
    m.grid(P, np.dstack([np.tile([u for *_, u in q], (len(a), 1)), np.repeat((a * r / 50)[:, None], len(q), 1)]), (0, 0, 1))
    m.cup = P[[0, -1]]
    t = it.get('thick', 5.9)
    band(L, m, np.c_[x + g * c, y + g * s], h + H - t, h + H, out=1, outer=-1, light=it.get('cut_light', .3), rim=it.get('cut_rim', 0.))
    b = np.linspace(0, 2 * np.pi, 29)
    band(L, m, np.c_[x + it['hole'] * np.cos(b), y + it['hole'] * np.sin(b)], h - it.get('collar', t), h, out=1)


def join(L, m, it):
    """a channel stops a little short of its cup: this closes the walls between them (after both, in the same mesh)"""
    for c in m.cup:
        e = min(m.ends.values(), key=lambda e: np.hypot(*(e[-1] - c[-1])[:2]))
        w = np.linspace(0, 1, 4)[:, None, None]
        P = e[None] * (1 - w) + c[None] * w
        m.grid(P, np.dstack([np.full(P.shape[:2], SHEET), P[..., 1] / 50]), (0, 0, 1))


def dome(L, m, it):
    x, y, r = it['at']
    h, tall = L.h(it['h'], [[x, y]])[0], it.get('tall', r * .8)
    a, e = np.linspace(0, 2 * np.pi, 25), np.linspace(0, np.pi / 2, 8)
    n = np.dstack([np.outer(np.cos(e), np.cos(a)), np.outer(np.cos(e), np.sin(a)), np.outer(np.sin(e), np.ones(25))])
    P = n * [r, r, tall] + [x, y, h]
    m.grid(P, np.dstack([.5 + n[..., 0] / 2, .5 + n[..., 1] / 2]), n / [r, r, tall])


def screw(L, m, it):
    """pan head screws with a washer: [x, y, ...]; the image is one head from above"""
    for x, y in it['at']:
        h, r, w = L.h(it['h'], [[x, y]])[0] + it.get('lift', 0.), it.get('r', 6.6), it.get('washer', 0)
        if w:
            q = circle(x, y, w, 20)
            m.add(np.c_[np.vstack([[x, y], q]), np.full(21, h + 1.2)], np.tile([0, 0, 1], (21, 1)), np.full((21, 2), .02),
                  [[0, i + 1, (i + 1) % 20 + 1] for i in range(20)])
            band(L, m, q, h, h + 1.2, (.02, .02), out=-1, closed=True)
        dome(L, m, {'at': [x, y, r], 'h': h + (1.2 if w else 0), 'tall': it.get('tall', 3.2)})


def post(L, m, it):
    """round or six-sided posts from h0 to h1 at [x, y]"""
    for x, y in it['at']:
        q = circle(x, y, it['r'], it.get('sides', 12))
        h0, h1 = L.h(it['h0'], [[x, y]])[0], L.h(it['h1'], [[x, y]])[0]
        for i in range(len(q)) if it.get('sides', 12) <= 6 else [None]:
            e = q[[i, (i + 1) % len(q)]] if i is not None else q
            band(L, m, e, h0, h1, out=-1, closed=i is None, tile=it.get('tile', 60))
        m.add(np.c_[q, np.full(len(q), h1)], np.tile([0, 0, 1], (len(q), 1)), q / 60, ears(q))


def box(L, m, it):
    """an upright block on a plan outline, h0 to h1"""
    o = np.array(L.line(it['outline']), float)
    o = o if signed(o) > 0 else o[::-1]
    for i in range(len(o)):
        band(L, m, o[[i, (i + 1) % len(o)]], L.h(it['h0'], o[[i, (i + 1) % len(o)]]), L.h(it['h1'], o[[i, (i + 1) % len(o)]]), (.3, .7), out=-1)
    h = L.h(it['h1'], o)
    m.add(np.c_[o, h], np.tile([0, 0, 1], (len(o), 1)), np.tile([.5, .5], (len(o), 1)), ears(o))


def bent(L, m, it):
    """a strip of sheet steel bent along its length (a hood over a target): "at": [x, y], "turn": like a target's rot, "profile": [[out, h], ...] from its
    back over the bend and down its front (out = toward the player at turn 0), "wide". Steel mirrors, so its picture is a photo's ("seen");
    "seen_at": {"moved": [dx, dy], "turn": t, "wide": w} says where that photo has it, when not exactly where it is drawn"""
    q = np.array(it['profile'], float)
    q = resample(q, max(2, int(run(q)[-1] / it.get('step', 1.5))))
    across = np.linspace(-.5, .5, 5) * it['wide']
    a = math.radians(it['turn'])
    P = np.dstack([it['at'][0] + across[None] * math.cos(a) - q[:, :1] * math.sin(a), it['at'][1] + across[None] * math.sin(a) + q[:, :1] * math.cos(a),
                   np.repeat(q[:, 1:], 5, 1)])
    s = run(q)
    out = np.array([-math.sin(a), math.cos(a), 1.])            # up on its top, toward the player on its front
    m.grid(P, np.dstack([np.tile((across / 60)[None], (len(q), 1)), np.repeat((s / 60)[:, None], 5, 1)]), out)


def seen_place(L, it, V):
    """where the photographed part has the places V of the drawn one"""
    if 'seen_h' in it:
        V = np.c_[V[:, :2], V[:, 2] * L.h(it['seen_h'], V[:, :2]) / L.h(it['h1'], V[:, :2])]
    if 'seen_at' in it:
        q, a, b = it['seen_at'], math.radians(it['turn']), math.radians(it['seen_at'].get('turn', it['turn']))
        d = V[:, :2] - it['at']
        c, s = (d[:, 0] * math.cos(a) + d[:, 1] * math.sin(a)) * q.get('wide', it['wide']) / it['wide'], d[:, 1] * math.cos(a) - d[:, 0] * math.sin(a)
        V = np.c_[np.array(it['at'], float) + q.get('moved', [0, 0]) + np.c_[c * math.cos(b) - s * math.sin(b), c * math.sin(b) + s * math.cos(b)], V[:, 2]]
    return V


ITEMS = {'between': between, 'wall': wall, 'channel': channel, 'plate': plate, 'cup': cup, 'join': join, 'dome': dome, 'screw': screw, 'post': post, 'box': box, 'bent': bent,
         'band': lambda L, m, it: band(L, m, L.line(it['line']), it['h0'], it['h1'], closed=it.get('closed', False), light=it.get('cut_light', 1.), rim=it.get('cut_rim', 0.))}


def build(L, me):
    m = Mesh()
    for it in me['items']:
        k = len(m.V)
        ITEMS[it['kind']](L, m, it)
        if 'seen' in it:
            seen_uv(L, m, k, me, it)
    return m.done()


def seen_tiles(im):
    """a "seen" image's tiles on one sheet, side by side: name -> (left, width, height) in sheet pixels, and the sheet's size"""
    q, x, at = im['seen'], 0, {}
    for n, t in q['tiles'].items():
        w, h = (int(round((b - a) * t.get('scale', q.get('scale', 2)))) for a, b in zip(t['px'][:2], t['px'][2:])) if 'px' in t else t['size']
        at[n], x = (x, w, h), x + w
    return at, (-(-x // 4) * 4, -(-max(h for *_, h in at.values()) // 4) * 4)


def seen_uv(L, m, k, me, it):
    """gives the sheets an item has just added (from the k-th on) their places in the photo's tile. A sheet that turns its back to the
    photo's camera takes the "plain" tile. "seen": tile name, or [name, [dx, dy]]: the photographed part stands that far off its drawn place.
    The name of a brushed tile: steel the photo does not show (something stands on it)"""
    im = L.d['images'][me['image']]
    n, off = it['seen'] if isinstance(it['seen'], list) else (it['seen'], im['seen']['tiles'][it['seen']].get('moved', [0, 0]))
    (at, (W, H)), cam = seen_tiles(im), L.cams[im['seen']['photo']]
    for i in range(k, len(m.V)):
        V = m.V[i]
        if 'px' in im['seen']['tiles'][n] and ((cam.eye() - V) * m.N[i]).sum(1).mean() > 0:
            x, w, h = at[n]
            u0, v0, u1, v1 = im['seen']['tiles'][n]['px']
            q = (cam.px(seen_place(L, it, V) + np.r_[off, 0.]) - [u0, v0]) / [u1 - u0, v1 - v0]
            if q.min() < 0 or q.max() > 1:
                raise SystemExit('%s, %s: the photo tile "%s" is too small: %s to %s of it' % (me['name'], it.get('what', it['kind']), n, q.min(0).round(2), q.max(0).round(2)))
        else:
            x, w, h = at['plain' if 'px' in im['seen']['tiles'][n] else n]
            q = m.UV[i] - m.UV[i].min(0)
            q = .02 + .96 * q / np.maximum(q.max(0), 1.)
        m.UV[i] = np.c_[(x + 1 + q[:, 0] * (w - 2)) / W, (1 + q[:, 1] * (h - 2)) / H]


def write_glb(path, V, N, UV, T):
    """VPX units -> the .glb VPX reads (src/math/MeshGLTF.cpp): meters, (x, height, y), v turned over"""
    p = (V[:, [0, 2, 1]] / UNITS_PER_M).astype('<f4')
    n, t, i = N[:, [0, 2, 1]].astype('<f4'), np.c_[UV[:, 0], 1 - UV[:, 1]].astype('<f4'), T.astype('<u4').ravel()
    if len(V) <= 65535:
        i = i.astype('<u2')
    bufs, views, off = [], [], 0
    for a, target in ((p, 34962), (n, 34962), (t, 34962), (i, 34963)):
        b = a.tobytes()
        b += b'\0' * (-len(b) % 4)
        views.append({'buffer': 0, 'byteOffset': off, 'byteLength': len(a.tobytes()), 'target': target})
        bufs.append(b)
        off += len(b)
    acc = [{'bufferView': 0, 'componentType': 5126, 'count': len(p), 'type': 'VEC3', 'min': p.min(0).tolist(), 'max': p.max(0).tolist()},
           {'bufferView': 1, 'componentType': 5126, 'count': len(n), 'type': 'VEC3'}, {'bufferView': 2, 'componentType': 5126, 'count': len(t), 'type': 'VEC2'},
           {'bufferView': 3, 'componentType': 5123 if i.dtype == '<u2' else 5125, 'count': len(i), 'type': 'SCALAR'}]
    js = json.dumps({'asset': {'version': '2.0', 'generator': 'ramp_look.py'}, 'scene': 0, 'scenes': [{'nodes': [0]}], 'nodes': [{'mesh': 0}],
                     'meshes': [{'primitives': [{'attributes': {'POSITION': 0, 'NORMAL': 1, 'TEXCOORD_0': 2}, 'indices': 3, 'mode': 4}]}],
                     'buffers': [{'byteLength': off}], 'bufferViews': views, 'accessors': acc}).encode()
    js += b' ' * (-len(js) % 4)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f:
        f.write(struct.pack('<4sII', b'glTF', 2, 28 + len(js) + off) + struct.pack('<I4s', len(js), b'JSON') + js + struct.pack('<I4s', off, b'BIN\0') + b''.join(bufs))


# ---------------------------------------------------------------- images
def lin(v):
    v = np.asarray(v, float) / 255
    return np.where(v <= .04045, v / 12.92, ((v + .055) / 1.055) ** 2.4)


def srgb(v):
    v = np.clip(v, 0, 1)
    return np.where(v <= .0031308, v * 12.92, 1.055 * v ** (1 / 2.4) - .055) * 255


def sample(im, uv):
    """colours of a photo (h x w x 3) at pixel places"""
    u = np.clip(uv[..., 0] - .5, 0, im.shape[1] - 1.001)
    v = np.clip(uv[..., 1] - .5, 0, im.shape[0] - 1.001)
    i, j = u.astype(int), v.astype(int)
    a, b = (u - i)[..., None], (v - j)[..., None]
    return im[j, i] * (1 - a) * (1 - b) + im[j, i + 1] * a * (1 - b) + im[j + 1, i] * (1 - a) * b + im[j + 1, i + 1] * a * b


PHOTOS = {}


def photo(L, work, name):
    if name not in PHOTOS:
        PHOTOS[name] = np.asarray(Image.open(os.path.join(work, L.d['photos'][name]['file'])).convert('RGB'))
    return PHOTOS[name]


def inside(poly, xy):
    """which plan points lie in a polygon"""
    x, y = xy[..., 0], xy[..., 1]
    r = np.zeros(x.shape, bool)
    p = np.asarray(poly, float)
    for (x0, y0), (x1, y1) in zip(p, np.roll(p, -1, 0)):
        if y0 != y1:
            r ^= ((y0 > y) != (y1 > y)) & (x < (x1 - x0) * (y - y0) / (y1 - y0) + x0)
    return r


def clear_image(L, work, im):
    """the clear plastic, 128 x 4: plain sheet | bend | cut edge that catches the light ("lit") | cut edge, each [r, g, b, alpha 0..1]; between them they blend"""
    z = im['clear']
    a = np.interp(np.arange(128) / 127, [0, .12, .30, .42, .59, .71, .88, 1], [0, 0, 1, 1, 2, 2, 3, 3])
    c = np.array([z['sheet'], z['bend'], z.get('lit', z['edge']), z['edge']], float) * [1, 1, 1, 255]
    row = np.stack([np.interp(a, range(4), c[:, k]) for k in range(4)], 1)
    return Image.fromarray(np.tile(row.round().astype(np.uint8)[None], (4, 1, 1)), 'RGBA')


def brushed_image(L, work, im):
    """brushed steel: fine lines along v around one grey, the same at both ends so it tiles"""
    b = im['brushed']
    n = b.get('size', 256)
    r = np.random.default_rng(b.get('seed', 1))
    x = np.tile(r.normal(size=n)[None], (n, 1)) + .35 * r.normal(size=(n, n))
    k = np.exp(-.5 * (np.fft.fftfreq(n)[:, None] * n / 3.) ** 2)          # long along v, sharp across u
    x = np.fft.ifft(np.fft.fft(x, axis=0) * k, axis=0).real
    x = x / x.std() * b.get('spread', 9)
    return Image.fromarray(np.clip(np.array(b['grey'], float) + x[..., None], 0, 255).astype(np.uint8), 'RGB')


def screw_top(n, washer=0., recess=.36, colours=None):
    """a chromed screw or nut from above as an n x n array (0..255), our own drawing. Chrome shows its surroundings, and VPX's are dark: so the white glints,
    the dark groove and the blue-green recess are in the picture. `washer`: how much of the radius lies outside the head (0 = no washer);
    `recess`: half length of the cross, 0 = a nut with its bolt. Head and washer dark, only the glints white: with a white washer every screw was a white
    button from the player's place (measured, 26 screws: 0.42 in linear light, the photo 0.24)"""
    c = {k: np.array(v, float) for k, v in {**{'washer': (112, 128, 138), 'head': (72, 98, 110), 'dark': (18, 36, 44), 'recess': (22, 84, 100), 'glint': (255, 255, 255)}, **(colours or {})}.items()}
    k = 4 * n                                                 # drawn four times larger, then made smaller: soft edges
    Y, X = np.mgrid[0:k, 0:k]
    x, y = (X + .5) / k * 2 - 1, (Y + .5) / k * 2 - 1
    r, an = np.hypot(x, y), np.degrees(np.arctan2(y, x))       # 0 = right, 90 = toward the player
    turn = lambda a, w: np.exp(-.5 * (((an - a + 180) % 360 - 180) / w) ** 2)
    R = 1 - washer                                            # the head's radius in the picture
    q = r / R
    a = np.empty((k, k, 3))
    a[:] = c['head']

    def lay(m, col, s=1.):
        a[:] = a + (c[col] - a) * np.clip(m * s, 0, 1)[..., None]
    lay(q > .9, 'dark', .55)                                  # the head falls away to its edge
    if recess:
        lay(np.clip((.8 - q) * 8, 0, 1) * np.clip((q - .2) * 6, 0, 1) * (turn(135, 34) + .9 * turn(20, 26) + .55 * turn(-105, 20)), 'glint', 1.25)
        u, v = x * math.cos(.3) + y * math.sin(.3), y * math.cos(.3) - x * math.sin(.3)
        cross = lambda g: np.minimum(np.maximum(abs(u) - (recess + g) * R, abs(v) - (.1 + g) * R), np.maximum(abs(v) - (recess + g) * R, abs(u) - (.1 + g) * R)) < 0
        lay(cross(.05), 'glint', .5)
        lay(cross(0), 'recess', 1.)
        lay(cross(0) & (y + x < 0), 'dark', .45)
    else:
        lay(np.cos(np.radians(an) * 6) > .8, 'glint', .5)     # the nut's six corners
        lay((q < .62) & (q > .52), 'glint', .8)
        lay(q < .52, 'dark', .7)
        lay(q < .3, 'washer', .8)
    if washer:
        lay(r > R, 'washer')
        lay((r > R) * (turn(110, 50) + .8 * turn(-60, 40)), 'glint', .9)
        lay((r > R) * turn(20, 25), 'dark', .35)
        lay(abs(r - R - .02) < .035, 'dark', .85)
        lay(r > .965, 'dark', .4)
    return np.asarray(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).resize((n, n), Image.BOX), float)


def screw_image(L, work, im):
    """a cross-recess screw head from above, drawn; its corners are the washer's colour (screw() above)"""
    n, s = 128, im['screw']
    a = screw_top(n, 0., s.get('recess', .5), {k: v for k, v in s.items() if k in ('washer', 'head', 'dark', 'recess', 'glint') and isinstance(v, list)})
    Y, X = np.mgrid[0:n, 0:n]
    a[np.hypot(X - n / 2 + .5, Y - n / 2 + .5) > n / 2] = s.get('washer', (214, 226, 228))
    return Image.fromarray(a.astype(np.uint8))


def grab(L, work, sh, xyz, xy):
    """photo colours (linear) for points, with patches from other photos where something hides the print. "photo": the main one,
    "moved": [dx, dy] when the photographed part stands off its drawn place; "patches": [{"photo", "in": plan outline, "moved"}].
    Where no photo shows it: "copy": [{"u": [a, b], "v": [c, d], "along": e}] (parts of the picture, 0..1) takes a repeating border from e units
    further along (v), and
    "heal": [{"px": line in the main photo, "w": half width}] closes a thin line (a cover's edge, a streak of light) from both its sides"""
    def take(q):
        P = xyz + np.r_[q.get('moved', [0, 0]), 0.]
        return lin(sample(photo(L, work, q['photo']), L.cams[q['photo']].px(P)))
    a = take(sh)
    hid = np.zeros(a.shape[:2], bool)
    for p in sh.get('patches', []):
        hid |= inside(L.line(p['in']), xy)
    for p in sh.get('patches', []):
        m = inside(L.line(p['in']), xy)
        b = take(p)
        ref = ~hid & (inside(L.line(p['like']), xy) if 'like' in p else True)    # same print in both photos: match its brightness and contrast
        s = np.array([np.std(a[ref][:, k]) / max(np.std(b[ref][:, k]), 1e-4) for k in range(3)])
        b = np.clip((b - b[ref].mean(0)) * np.clip(s, .5, 2) + a[ref].mean(0), 0, 1)
        w = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(p.get('soft', 3))), float)[..., None] / 255
        a = a * (1 - w) + b * w
    for q in sh.get('copy', []):
        m = np.zeros(a.shape[:2], bool)
        (v0, v1), (u0, u1) = ((np.array(q[c]) * n).round().astype(int) for c, n in zip('vu', a.shape))
        m[v0:v1, u0:u1] = True
        r = np.clip(np.arange(len(a)) + int(round(q['along'] * sh['px_per_unit'])), 0, len(a) - 1)
        w = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(q.get('soft', 1.5))), float)[..., None] / 255
        a = a * (1 - w) + a[r] * w
    return heal(a, L.cams[sh['photo']].px(xyz + np.r_[sh.get('moved', [0, 0]), 0.]), sh['heal']) if sh.get('heal') else a


def heal(a, uv, lines):
    """closes thin lines in a picture (rows x columns x 3) from both sides, along its columns; uv: the photo pixel of every place"""
    for q in lines:
        d = np.full(a.shape[:2], 1e9)
        for p0, p1 in zip(np.array(q['px'][:-1], float), np.array(q['px'][1:], float)):
            t = np.clip(((uv - p0) * (p1 - p0)).sum(-1) / ((p1 - p0) ** 2).sum(), 0, 1)
            d = np.minimum(d, np.hypot(*np.moveaxis(uv - p0 - t[..., None] * (p1 - p0), -1, 0)))
        m = d < q['w']
        soft = (a + np.roll(a, 1, 0) + np.roll(a, -1, 0)) / 3
        rows = np.arange(len(a))
        for j in np.where(m.any(0))[0]:
            ok = ~m[:, j]
            if ok.any():
                for k in range(3):
                    a[m[:, j], j, k] = np.interp(rows[m[:, j]], rows[ok], soft[ok, j, k])
    return a


def strip_image(L, work, im):
    """a print along a curve, laid straight: the same points as between() makes, so mesh and image fit by construction"""
    st = im['strip']
    a, b = L.line(st['left']), L.line(st['right'])
    k = st.get('px_per_unit', 3)
    n = int(max(run(a)[-1], run(b)[-1]) * k) // 4 * 4
    w = int(max(np.hypot(*(resample(a, 60) - resample(b, 60)).T)) * k) // 4 * 4
    ra, rb = resample(a, 1200), resample(b, 1200)
    s = (run(ra) / run(ra)[-1] + run(rb) / run(rb)[-1]) / 2
    v = (np.arange(n) + .5) / n
    ea, eb = (np.stack([np.interp(v, s, r[:, j]) for j in (0, 1)], 1) for r in (ra, rb))
    u = ((np.arange(w) + .5) / w)[None, :, None]
    xy = ea[:, None] * (1 - u) + eb[:, None] * u
    h = L.h(st['h'], xy.reshape(-1, 2)).reshape(n, w)
    return Image.fromarray(srgb(grab(L, work, st, np.dstack([xy, h]), xy)).round().astype(np.uint8), 'RGB')


def seen_image(L, work, im):
    """steel as the photo's camera saw it, one tile for each part, side by side, "scale" times the photo: "tiles": name -> {"px": [u0, v0, u1, v1], "gain": light times
    this, "heal": as in grab(), "copy": [{"in": [[u, v], ...], "from": [du, dv]}] what hides the steel, covered from beside it}, or
    {"size": [w, h], "brushed": ...} for sheets the camera did not see. The pictures only fit from about the photo's own direction.
    Clear plastic shows its light only at bends, walls and gleams, so with "clear": [r, g, b, alpha 0..1] (the plain sheet) a tile has the photo only in
    "cut": [{"in": [[u, v], ...], "alpha": a, "soft": pixels}], and {"size": [w, h], "clear": [...]} is the sheet the camera did not see"""
    q, (at, (W, H)) = im['seen'], seen_tiles(im)
    A, out = lin(photo(L, work, q['photo'])), np.dstack([np.zeros((H, W, 3)), np.full((H, W), 255.)])
    for n, t in q['tiles'].items():
        x, w, h = at[n]
        if 'px' in t:
            u0, v0, u1, v1 = t['px']
            uv = np.dstack(np.meshgrid(u0 + (np.arange(w) + .5) * (u1 - u0) / w, v0 + (np.arange(h) + .5) * (v1 - v0) / h))
            a = sample(A, uv)
            for c in t.get('copy', []):
                k = np.asarray(Image.fromarray((inside(c['in'], uv) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(c.get('soft', 4))), float)[..., None] / 255
                a = a * (1 - k) + sample(A, uv + c['from']) * k
            a = srgb(heal(a, uv, t.get('heal', [])) * np.array(t.get('gain', 1.), float))
        if 'clear' in t:
            c, z = (a, uv) if 'px' in t else (np.zeros((h, w, 3)), None), t['clear']
            a = np.tile(np.array([*z[:3], z[3] * 255], float), (h, w, 1))
            for k in t.get('cut', []):
                m = np.asarray(Image.fromarray((inside(k['in'], c[1]) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(k.get('soft', 2))), float)[..., None] / 255
                a = a * (1 - m) + np.dstack([c[0], np.full((h, w), k['alpha'] * 255.)]) * m
        elif 'px' not in t:
            a = np.asarray(brushed_image(L, work, {'brushed': {**t['brushed'], 'size': max(w, h)}}), float)[:h, :w]
        out[:h, x:x + w, :a.shape[2]] = a
    out = np.clip(out, 0, 255).round().astype(np.uint8)
    return Image.fromarray(out, 'RGBA') if any('clear' in t for t in q['tiles'].values()) else Image.fromarray(out[..., :3], 'RGB')


def flat_image(L, work, im):
    """a flat printed plate from above, over its plan box. "cut": [{"in": outline, "alpha": a}]: what is print; the rest is clear sheet"""
    fl = im['flat']
    x0, y0, x1, y1 = fl['box']
    k = fl.get('px_per_unit', 3)
    w, n = (int((b - a) * k) // 4 * 4 for a, b in ((x0, x1), (y0, y1)))
    xy = np.dstack(np.meshgrid(x0 + (np.arange(w) + .5) * (x1 - x0) / w, y0 + (np.arange(n) + .5) * (y1 - y0) / n))
    c = srgb(grab(L, work, fl, np.dstack([xy, np.full((n, w), float(fl['h']))]), xy))
    if 'cut' not in fl:
        return Image.fromarray(c.round().astype(np.uint8), 'RGB')
    bg = np.array(fl['clear'], float)
    A, C = np.full((n, w), bg[3] * 255), np.tile(bg[:3], (n, w, 1))
    for q in fl['cut']:
        m = np.asarray(Image.fromarray((inside(L.line(q['in']), xy) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(q.get('soft', 1.2))), float) / 255
        A = A * (1 - m) + q.get('alpha', 1.) * 255 * m
        C = C * (1 - m[..., None]) + c * m[..., None]
    return Image.fromarray(np.dstack([C, A]).round().astype(np.uint8), 'RGBA')


IMAGES = {'clear': clear_image, 'brushed': brushed_image, 'screw': screw_image, 'strip': strip_image, 'flat': flat_image, 'seen': seen_image}


def image(L, work, name):
    im = L.d['images'][name]
    return IMAGES[next(k for k in im if k in IMAGES)](L, work, im)


# ---------------------------------------------------------------- into the pack
def make(spec_path, work, pack, group='Layout', spec=None):
    """writes meshes, images, materials and parts into a VPZ folder pack; returns {"parts", "materials", "hide"} for table.json"""
    spec = spec or load(spec_path)
    L = Look(spec, load(os.path.join(os.path.dirname(os.path.abspath(spec_path)), spec['table'].get('ramps_file', 'looks-ramps.json'))))
    d = L.d
    for n, m in d['materials'].items():
        save(os.path.join(pack, 'materials', n + '.json'), {**MATERIAL, **{k: v for k, v in m.items() if not k.startswith('_')}})
    for n in d['images']:
        im = image(L, work, n)
        os.makedirs(os.path.join(pack, 'images'), exist_ok=True)
        im.save(os.path.join(pack, 'images', n + '.png'))
        save(os.path.join(pack, 'images', n + '.json'), {'$type': 'image', 'import_path': n + '.png', 'width': im.width, 'height': im.height, 'alpha_test': -1.0, 'opaque': im.mode == 'RGB'})
    tris = 0
    for me in d['meshes']:
        V, N, UV, T = build(L, me)
        tris += len(T)
        lo, hi = V.min(0), V.max(0)
        at = np.r_[(lo + hi)[:2] / 2, me.get('sort_h', (lo + hi)[2] / 2)]    # transparent parts are drawn lowest position first (RenderDevice::DrawMesh)
        write_glb(os.path.join(pack, 'meshes', me['name'] + '.glb'), V - at, N, UV, T)
        clear = {**MATERIAL, **d['materials'].get(me['material'], {})}['is_opacity_active']
        p = {**PART, 'part_group': group, 'named_layer': group, 'material': me['material'], 'image': me.get('image', ''), 'mesh': 'meshes/%s.glb' % me['name'],
             'position': dict(zip('xyzw', [*(round(float(v), 3) for v in at), 0.0])), 'static_rendering': not clear, 'use_depth_mask': not clear}
        p.update(me.get('part', {}))
        save(os.path.join(pack, 'parts', me['name'] + '.json'), p)
    for n in d['hide']:
        f = os.path.join(pack, 'parts', n + '.json')
        p = load(f)
        p['visible'] = False
        if 'side_visible' in p:
            p['side_visible'] = False
        save(f, p)
    return {'parts': [me['name'] for me in d['meshes']], 'materials': list(d['materials']), 'hide': d['hide'], 'triangles': tris}


def off_line(xy, line):
    """the nearest point of a plan line"""
    a, b = line[:-1], line[1:]
    d = b - a
    t = np.clip(((xy - a) * d).sum(1) / np.maximum((d * d).sum(1), 1e-9), 0, 1)
    q = a + t[:, None] * d
    return q[np.hypot(*(q - xy).T).argmin()]


def check(L):
    """known places: where the model (or the manual's plan) has them against where the photo shows them, in VPX units on the part's own
    height. "points": [[x, y, u, v], ...] = a corner and its photo pixel; "on" + "px": photo pixels that must lie on a plan line"""
    out = []
    for p in L.d['checks']:
        cam = L.cams[p['photo']]
        if 'on' in p:
            line = np.asarray(L.line(p['on']), float)[:, :2]
            for uv in p['px']:
                g = L.line({'photo': p['photo'], 'h': p['h'], 'px': [uv]})[0]
                n = off_line(g, line)
                out.append((p['what'], p['photo'], n.round(1).tolist(), round(float(L.h(p['h'], [g])[0]), 1), (g - n).round(1).tolist(), round(float(np.hypot(*(g - n))), 1), p.get('limit', 8)))
            continue
        for q in p['points']:
            xy = np.array(q[:2], float)
            h = L.h(p['h'], [xy])[0]
            g = cam.at_height([q[2:4]], h)[0]
            out.append((p['what'], p['photo'], q[:2], round(float(h), 1), (g - xy).round(1).tolist(), round(float(np.hypot(*(g - xy))), 1), p.get('limit', 8)))
    return out


def add_to_pack(spec_path, work, pack):
    r = make(spec_path, work, pack)
    f = os.path.join(pack, 'table.json')
    t = load(f)
    t['parts'] += [n for n in r['parts'] if n not in t['parts']]
    t['materials'] = sorted(set(t['materials']) | set(r['materials']))
    save(f, t)
    print('%d meshes, %d triangles, %d images; %d spec parts not drawn any more' % (len(r['parts']), r['triangles'], len(load_data(spec_path)['images']), len(r['hide'])))


def load_data(spec_path):
    s = load(spec_path)
    return load(os.path.join(os.path.dirname(os.path.abspath(spec_path)), s['table'].get('ramps_file', 'looks-ramps.json')))


if __name__ == '__main__':
    if sys.argv[3] == '--check':
        bad = 0
        for w, ph, xy, h, d, e, lim in check(Look(load(sys.argv[1]), load_data(sys.argv[1]))):
            bad += e > lim
            print('%-46s %-3s %s h %5.1f  off %s = %.1f%s' % (w, ph, xy, h, d, e, '' if e <= lim else '   OVER %g' % lim))
        print('%d over the limit' % bad)
        sys.exit(bool(bad))
    add_to_pack(*sys.argv[1:4])
