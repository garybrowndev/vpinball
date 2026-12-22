"""Toys made of flat printed faces: shapes with sizes in a JSON -> one .glb per moving part + one texture atlas, the artwork
cut out of photos whose camera is known (photo_cam.py), and pictures that hold the result against the photo.

    python -X utf8 plates.py build   <looks.json> <toy>                  .glb files, <toy>.png, <toy>-parts.json, a face list
    python -X utf8 plates.py render  <looks.json> <toy> <photo> [scale]  photo | model from the same camera | edges on the photo
    python -X utf8 plates.py corners <looks.json> <toy>                  model corners against the corners read in each photo
    python -X utf8 plates.py clear   <looks.json> <toy> [balls.csv]      every face closer to a ball than a ball's radius: on
                                                        the "paths" in the JSON, and at the x,y,h (centre) rows of a file

Everything it writes goes below <root>/<toy.out>, outside the repo: the textures come from photos. `build` makes the folder <toy>-<hash> (ready.py):
the hash stands for all that goes in, so other numbers get another folder, and nothing is ever written over. A table build asks for the folder
of its own numbers and makes it when it isn't there: `build` is only for trying. It stops when artwork is missing (no photo reaches any face of
the toy, or a face with its own "corners" gets nothing). <toy>-parts.json has the SHA-256 of every mesh and of the picture.
A photo's "file" may be "made:<name>": a picture drawn by this skill, from the same JSON's "painted" (paint_wall.py), "tinted" (tint_art.py) or "faces" (flat_art.py).

The JSON (titles/<title>/looks-plates.json): "root", "points", "levels", "photos" are photo_cam.py's; the rest is:
  photos.<key>.hide   polygons [[u, v], ...] of things in front of the toy: no artwork is taken there
  photos.<key>.gain   [r, g, b] brings a photo's light to that of the others (measure it on one print seen in both)
  photos.<key>.flat   true: no photo of the toy but a flat picture (a drawing, a print from elsewhere), laid on a face by that
                      face's "corners". Its "cam" is a stand-in, so nothing is asked of it: not if it sees the face, nor what is in front
  photos.<key>.pose   {"Mesh": {"turn": deg, "lift": deg}}: a moving part stood differently in that photo
  toys.<toy>: "frame": {"at": [x, y, h], "turn": deg}   the toy's own axes: s to the right along its front, t to the player, h up
              "out", "atlas" (width, px), "ppu" (texture pixels per VPX unit), "tex" (default artwork), "margin" (gap the
              photo test forgives, units)
              "corners": {"point": [s, t, h]}           for `corners`; the same names as in "points" / photos.see
              "paths": {"name": {"pts": [[x, y, h of the ball's centre], ...]}}   for `clear`
              "meshes": {"Mesh": {"pivot": [s, t, h], "follows": "...", "shapes": [...]}}
              "windows": {"prefix": "HouseWin", "lift": 0.5, "dim": 0.4, "lamps": {"138": {"on": "wall face", "outline": [[s,t,h], ...]}}}
                 lit windows: each becomes its own mesh (prefix + lamp number) just in front of its wall, with the picture as
                 photographed; the wall behind keeps the window dimmed, as with the lamp off. Without "outline": the whole face
                 "through": 3 with "tex": a hole in the sheet behind a print, lit from behind: the drawing is the hole (white on black, from
                 the outline's own corner), the picture is the wall's print that many times as bright; the wall itself stays as it is
                 "faces": ["eye_front.to", ...] instead of "on": a lamp inside a moving mesh. Its lit faces are one mesh with that mesh's
                 pivot; the looks file gives it both, the lamp and the motor: "HouseWin148": [{"lamp": 148}, {"mech": 3, ...}]
              "shade": {"by": [r, g, b], "faces": ["wall face", ...]}
                 factors on the finished picture of these faces, windows left out: a photo taken with its own light in front shows upright
                 walls as bright as the roofs; in the game the light comes from above and they are much darker
Shapes (all numbers in s, t, h; "src" says where they come from, "tex" what is on them, "ppu" another sharpness):
  {"poly": [[s,t,h], ...], "out": [0,1,0], "both": true, "thick": 3, "edge": tex}
      a flat plate. "out": which way it faces. "both": seen from behind too. "thick": goes that far back, with edges
  {"loft": [[s0,s1,t0,t1,h], ...], "top": true, "bottom": false, "sides": "fblr", "tex": tex or {"f":.., "top":..}}
      boxes, towers, flared roofs, chimneys: rectangles stacked from bottom to top
  {"tube": [[a,b], ...], "axis": "s|t|h", "from": 0, "to": 9, "smooth": true, "ends": "both|from|to|none",
   "rim": 3, "deep": 4, "tex": tex or {"side":.., "from":.., "to":.., "rim":..}}
      a closed outline pushed along an axis (outline in the two other axes: s: t,h  t: s,h  h: s,t). "rim" + "deep": the
      "to" end is a ring, with a sunk face inside
Artwork ("tex"): "photo" or ["photo", "photo2"] (first one that sees the spot wins), "#rrggbb", or
  {"photos": [..], "like": "shape.face" (copied to where no photo sees it), "flip": true, "fill": "#rrggbb",
   "crop": [x0,y0,x1,y1] (fractions of the "like" face: a clean piece, laid as tiles at its own size, every second one mirrored),
   "shift": {"photo": [ds,dt,dh]} (that photo's machine has the same print sitting this much further along; [ds,dt,dh, h0,h1]:
      nothing at height h0, growing to all of it at h1, so that an edge stays an edge),
   "paint": [{"rect": [x0,y0,x1,y1] | "circle": [x,y,r] | "poly": [[x,y],..] | "line": [[x,y],..], "wide": 1 | "boards":
      [x0,y0,x1,y1], "high": 8, "gap": "#rrggbb", "seed": 1 (wooden siding), "fill": "#rrggbb"}] (own drawing on top; units
      from the face's top left corner as you look at it: for prints that only a reference shows),
   "rest": [the same] (own drawing, only where no photo sees the face; the seam is soft),
   "corners": {"photo": [[u,v], ...]} (one pixel per corner of a poly: a flat fit through them instead of the camera),
   "match": false (keep a second photo's own colours),
   "tint": [r, g, b] (factors on the result: a photo of another edition brought to this one's colours),
   "detail": "photo" (fine lines from a sharper photo, colours from the first ones: another edition with the same drawing)}
A face's name is shape.face: front f, back b, left l, right r, top, bottom, side, from, to, in, rim, edge (a poly: just the shape).

VPX: .glb in metres, +Y up, winding and V as src/math/MeshGLTF.cpp expects. In the part: position = pivot in x, y, h;
prim_rot2_z (ObjRotZ) = "turn"; a script turns it with .RotZ (turret) or .RotX (+ lifts the player's side: stairs, doors)."""
import hashlib
import importlib
import json
import math
import os
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import photo_cam as pc
import ready

M_PER_UNIT = .0254 * 1.0625 / 50
BALL = 25.


def save_json(o, path, width=190):
    """one line per entry as long as it fits"""
    def out(o, ind):
        s = json.dumps(o, ensure_ascii=False)
        if len(s) + ind <= width or not isinstance(o, (dict, list)):
            return s
        pad = ' ' * (ind + 1)
        if isinstance(o, dict):
            return '{\n' + ',\n'.join('%s%s: %s' % (pad, json.dumps(k, ensure_ascii=False), out(v, ind + 1)) for k, v in o.items()) + '\n' + ' ' * ind + '}'
        if all(isinstance(v, (int, float)) for v in o):
            return s
        return '[\n' + ',\n'.join(pad + out(v, ind + 1) for v in o) + '\n' + ' ' * ind + ']'
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(out(o, 0) + '\n')


# ---------------------------------------------------------------- shapes -> faces
class Face:
    """a flat face: outline P (n,3), its triangles, unit normal N pointing out, and the raster its picture lives on"""

    def __init__(self, name, P, N, tex, ppu, hole=None, vn=None):
        self.name, self.P, self.tex, self.ppu = name, np.asarray(P, float), tex, ppu
        self.N = np.asarray(N, float) / np.linalg.norm(N)
        self.vn = vn
        # raster axes: e1 to the right as you look at the face, as level as possible, e2 down the face
        up = np.array([0, 0, 1.]) if abs(self.N[2]) < .95 else np.array([0, -1., 0])
        e1 = np.cross(self.N, up)
        if abs(self.N[2]) >= .95:
            e1 = np.array([1., 0, 0]) - self.N[0] * self.N
        # a thin slanted strip (a plate's edge) lies along its longest side instead: a small picture, not a big empty one
        d = max((self.P[i] - self.P[i - 1] for i in range(len(self.P))), key=np.linalg.norm)
        area = {}
        for k, e in (('level', e1), ('long', d)):
            e = e / np.linalg.norm(e)
            e = -e if e @ e1 < 0 else e
            g = np.cross(self.N, e)
            g = -g if g @ up > 0 else g
            a = np.c_[self.P @ e, self.P @ g]
            area[k] = (np.prod(np.maximum(np.ptp(a, 0), 1)), e, g, a)
        _, self.e1, self.e2, a = area['long' if area['long'][0] < .3 * area['level'][0] else 'level']
        self.o = a.min(0)
        if isinstance(tex, str) and tex[:1] == '#':       # one colour: a few texels do
            self.ppu = ppu = min(ppu, 4 / max(np.ptp(a, 0).max(), 1e-6))
        self.q = a - self.o
        self.size = np.maximum(np.ceil((a.max(0) - self.o) * ppu).astype(int) + 1, 2)
        self.tri = triangles(self.q) if hole is None else ring(len(self.P) // 2)
        self.xy = None

    def world(self):
        """3D point of every texel"""
        w, h = self.size
        u, v = np.meshgrid(np.arange(w) / self.ppu, np.arange(h) / self.ppu)
        base = self.N * (self.P[0] @ self.N)
        return base + (u[..., None] + self.o[0]) * self.e1 + (v[..., None] + self.o[1]) * self.e2


def ring(n):
    return np.array([t for i in range(n) for j in [(i + 1) % n] for t in ((i, j, n + j), (i, n + j, n + i))])


def triangles(q):
    """ear clipping of a simple outline"""
    n = len(q)
    area = sum(q[i][0] * q[(i + 1) % n][1] - q[(i + 1) % n][0] * q[i][1] for i in range(n))
    idx = list(range(n)) if area > 0 else list(range(n))[::-1]
    cross = lambda a, b, c: (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    T = []
    while len(idx) > 3:
        for k in range(len(idx)):
            i, j, l = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            if cross(q[i], q[j], q[l]) <= 1e-9:
                continue
            if any(cross(q[i], q[j], q[m]) >= -1e-9 and cross(q[j], q[l], q[m]) >= -1e-9 and cross(q[l], q[i], q[m]) >= -1e-9
                   for m in idx if m not in (i, j, l) and not any(np.allclose(q[m], q[e]) for e in (i, j, l))):
                continue
            T.append((i, j, l))
            idx.pop(k)
            break
        else:
            idx.pop(min(range(len(idx)), key=lambda k: abs(cross(q[idx[k - 1]], q[idx[k]], q[idx[(k + 1) % len(idx)]]))))
    return np.array(T + [tuple(idx)])


def newell(P):
    P = np.asarray(P, float)
    n = sum(np.cross(P[i], P[(i + 1) % len(P)]) for i in range(len(P)))
    return n / np.linalg.norm(n)


def pick(tex, *keys):
    """artwork of one face out of a shape's "tex" (a dict of faces, or one for all)"""
    if isinstance(tex, dict) and not set(tex) <= {'photos', 'like', 'flip', 'fill', 'corners', 'match', 'detail', 'tint', 'crop', 'shift', 'paint', 'rest'}:
        for k in keys + ('*',):
            if k in tex:
                return tex[k]
        return None
    return tex


def shape_faces(s, ppu, default):
    ppu, name, tex, F = s.get('ppu', ppu), s['name'], s.get('tex', default), []

    def add(face, P, N, *keys, vn=None, hole=None):
        t = pick(tex, *(keys or (face,)))
        F.append(Face(name + ('.' + face if face else ''), P, N, default if t is None else t, ppu, hole=hole, vn=vn))
    if 'poly' in s:
        P = np.array(s['poly'], float)
        N = newell(P)
        if N @ np.array(s.get('out', [0, .5, 1]), float) < 0:
            N = -N
        F.append(Face(name, P, N, tex, ppu))
        d = s.get('thick', 0)
        if s.get('both') or d:
            b = s.get('back', tex if not d else s.get('edge', tex))
            F.append(Face(name + '.back', P - N * max(d, .2), -N, {'like': name, 'photos': [], 'flip': True} if b == tex else b, ppu))
        if d:
            c = P.mean(0)
            for i in range(len(P)):
                a, b = P[i], P[(i + 1) % len(P)]
                n = np.cross(b - a, N)
                n = -n if n @ ((a + b) / 2 - c) < 0 else n
                if np.linalg.norm(n) > 1e-6:
                    F.append(Face('%s.edge%d' % (name, i), [a, b, b - N * d, a - N * d], n, s.get('edge', tex), ppu))
    elif 'loft' in s:
        R = s['loft']
        for k, (A, B) in enumerate(zip(R, R[1:])):
            c = lambda r, i, j: [r[i], r[2 + j], r[4]]
            for f, i in (('f', 0), ('r', 1), ('b', 2), ('l', 3)):
                if f not in s.get('sides', 'frbl'):
                    continue
                (p, q), n = {'f': (((0, 1), (1, 1)), (0, 1, 0)), 'r': (((1, 1), (1, 0)), (1, 0, 0)),
                             'b': (((1, 0), (0, 0)), (0, -1, 0)), 'l': (((0, 0), (0, 1)), (-1, 0, 0))}[f]
                P = [c(A, *p), c(A, *q), c(B, *q), c(B, *p)]
                P = [v for m, v in enumerate(P) if not np.allclose(v, P[m - 1])]
                if len(P) < 3:
                    continue
                N = newell(P)
                add(f if len(R) == 2 else '%s%d' % (f, k), P, N if N @ np.array(n) + 1e-6 * N[2] > 0 else -N, '%s%d' % (f, k), f)
        for f, r, n in (('top', R[-1], (0, 0, 1)), ('bottom', R[0], (0, 0, -1))):
            if s.get(f, f == 'top') and r[1] > r[0] and r[3] > r[2]:
                add(f, [[r[0], r[2], r[4]], [r[1], r[2], r[4]], [r[1], r[3], r[4]], [r[0], r[3], r[4]]], n, f)
    elif 'tube' in s:
        A = np.array(s['tube'], float)
        ax = 'sth'.index(s['axis'])
        o = [i for i in range(3) if i != ax]
        at = lambda q, v: np.eye(3)[o[0]] * q[0] + np.eye(3)[o[1]] * q[1] + np.eye(3)[ax] * v
        n, c = len(A), A.mean(0)
        area = sum(A[i][0] * A[(i + 1) % n][1] - A[(i + 1) % n][0] * A[i][1] for i in range(n))
        E = np.array([[A[(i + 1) % n][1] - A[i][1], A[i][0] - A[(i + 1) % n][0]] for i in range(n)]) * (1 if area > 0 else -1)
        E /= np.linalg.norm(E, axis=1)[:, None]
        f, t = s['from'], s['to']
        sharp = math.cos(math.radians(s.get('sharp', 40)))
        for i in range(n):
            j = (i + 1) % n
            vn = None
            if s.get('smooth'):
                a = E[i] + E[i - 1] if E[i] @ E[i - 1] > sharp else E[i]
                b = E[i] + E[j] if E[i] @ E[j] > sharp else E[i]
                vn = [at(a, 0), at(b, 0), at(b, 0), at(a, 0)]
            add('side%d' % i, [at(A[i], f), at(A[j], f), at(A[j], t), at(A[i], t)], at(E[i], 0), 'side%d' % i, 'side', vn=vn)
        d = np.eye(3)[ax] * (1 if t > f else -1)
        ends = s.get('ends', 'to')
        if ends in ('both', 'from'):
            add('from', [at(q, f) for q in A], -d)
        if ends in ('both', 'to'):
            w = s.get('rim', 0)
            if not w:
                add('to', [at(q, t) for q in A], d)
            else:        # a ring w wide, then a face sunk by "deep"
                I = np.array([inset(A[i], E[i - 1], E[i], w) for i in range(n)])
                deep = s.get('deep', 0) * (1 if t > f else -1)
                add('rim', [at(q, t) for q in A] + [at(q, t) for q in I], d, 'rim', hole=True)
                add('to', [at(q, t - deep) for q in I], d)
                if deep:
                    for i in range(n):
                        j = (i + 1) % n
                        add('in%d' % i, [at(I[i], t), at(I[j], t), at(I[j], t - deep), at(I[i], t - deep)], -at(E[i], 0), 'in', 'rim')
    else:
        raise SystemExit('shape %s: no poly, loft or tube' % name)
    return F


def inset(p, n0, n1, w):
    m = n0 + n1
    return p - m / (m @ m) * 2 * w if m @ m > 1e-6 else p - n1 * w


def photo_file(J, file):
    """a photo's file; "made:<name>": one of our own pictures, from this JSON's numbers"""
    if not file.startswith('made:'):
        return ready.check(J['root'], os.path.relpath(pc.photo_path(J['root'], file), J['root']))
    n = file[5:]
    for k, by in (('painted', 'paint_wall'), ('tinted', 'tint_art'), ('faces', 'flat_art')):
        if n in (J.get(k, {}) if k != 'faces' else [f['name'] for f in J.get(k, [])]):
            return importlib.import_module(by).ready_file(J, n)
    raise SystemExit('%s: no such picture in "painted", "tinted" or "faces"' % file)


def ready_folder(J, name):
    """where the files of this toy with these numbers lie"""
    T = J['toys'][name]
    ph = {k: {a: p[a] for a in ('cam', 'hide', 'gain', 'flat', 'pose') if a in p} for k, p in J['photos'].items() if k in ready.words(T)}
    k = ready.key([{a: v for a, v in T.items() if a not in ('out', 'corners', 'paths')}, ph], [photo_file(J, J['photos'][n]['file']) for n in sorted(ph)], ('plates.py', 'photo_cam.py'))
    return ready.folder(J['root'], T['out'], name, k)


def ready_parts(path, name):
    """the toy's parts list; its files are made now if these numbers have none yet"""
    d = ready_folder(json.load(open(path, encoding='utf-8')), name)
    if not ready.there(d):
        build(Toy(path, name))
    ready.USED.append(d)
    return os.path.join(d, name + '-parts.json')


class Toy:
    def __init__(self, path, name):
        self.J = json.load(open(path, encoding='utf-8'))
        self.T = self.J['toys'][name]
        self.name, self.root = name, self.J['root']
        self.out = ready_folder(self.J, name)
        f = self.T['frame']
        a = math.radians(f['turn'])
        self.at = np.array(f['at'], float)
        self.R = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1.]])
        self.mesh = {}
        for m, d in self.T['meshes'].items():
            F = [f for i, s in enumerate(d['shapes']) for f in shape_faces({'name': '%s%d' % (m, i), **s}, self.T.get('ppu', 2), self.T.get('tex'))]
            self.mesh[m] = F
        self.face = {f.name: f for F in self.mesh.values() for f in F}
        self.meshes = dict(self.T['meshes'])
        w = self.T.get('windows', {})
        for n, d in w.get('lamps', {}).items():
            if 'faces' in d:
                m, L = w['prefix'] + n, [self.face[k] for k in d['faces']]
                home = next(k for k, F in self.mesh.items() if L[0] in F)
                self.meshes[m] = {'pivot': self.T['meshes'][home].get('pivot', [0, 0, 0]), 'follows': 'lamp %s, turns with %s' % (n, home), 'home': home}
                self.mesh[m] = []
                for wall in L:
                    P = wall.P + w.get('lift', .5) * wall.N
                    f = Face('window%s.%s' % (n, wall.name), P, wall.N, wall.tex, wall.ppu)
                    f.origin = wall.o - f.o
                    self.mesh[m].append(f)
                    self.face[f.name] = f
                    wall.windows = getattr(wall, 'windows', []) + [P]
                continue
            wall = self.face[d['on']]
            P = np.array(d.get('outline', wall.P), float)
            P = P + ((wall.P[0] - P) @ wall.N + w.get('lift', .5))[:, None] * wall.N      # onto the wall, then a little out
            f = Face('window' + n, P, wall.N, wall.tex, d.get('ppu', wall.ppu))
            f.origin = wall.o - f.o         # own drawing on the wall is measured from the wall's corner
            m = w['prefix'] + n
            home = next(k for k, F in self.mesh.items() if wall in F)
            self.meshes[m] = {'pivot': [round(float(v), 2) for v in P.mean(0)], 'follows': 'lamp ' + n, 'home': home}
            self.mesh[m] = [f]
            self.face[f.name] = f
            if self.T['meshes'][home].get('follows'):
                self.meshes[m].update(pivot=self.T['meshes'][home]['pivot'], follows='lamp %s, moves with %s' % (n, home))
            if 'through' in d:              # light through holes behind a print: the holes are the drawing, the picture is the print
                f.tex, f.origin, f.through = d['tex'], (0, 0), (wall, d['through'])
            else:
                wall.windows = getattr(wall, 'windows', []) + [P]
        self._photo = {}

    def table(self, P):
        """s, t, h -> x, y, h"""
        return np.asarray(P, float) @ self.R.T + self.at

    def posed(self, m, P, photo=None):
        m = self.meshes[m].get('home', m)
        q = self.J['photos'].get(photo, {}).get('pose', {}).get(m) if photo else None
        P = np.asarray(P, float)
        if not q:
            return P
        c = np.array(self.meshes[m].get('pivot', [0, 0, 0]), float)
        z, x = math.radians(q.get('turn', 0)), math.radians(q.get('lift', 0))
        Rz = np.array([[math.cos(z), -math.sin(z), 0], [math.sin(z), math.cos(z), 0], [0, 0, 1]])
        Rx = np.array([[1, 0, 0], [0, math.cos(x), -math.sin(x)], [0, math.sin(x), math.cos(x)]])
        return (P - c) @ Rx.T @ Rz.T + c

    def photo(self, k):
        if k not in self._photo:
            p = self.J['photos'][k]
            im = Image.open(photo_file(self.J, p['file'])).convert('RGB')
            hide = Image.new('L', im.size, 0)
            for poly in p.get('hide', []):
                ImageDraw.Draw(hide).polygon([tuple(v) for v in poly], fill=255)
            a = np.asarray(im, np.float32)
            if p.get('gain'):
                a = np.clip(a * np.array(p['gain'], np.float32), 0, 255)
            self._photo[k] = dict(cam=np.array(p['cam'], float), im=a, hide=np.asarray(hide) > 0, flat=bool(p.get('flat')))
        return self._photo[k]

    def depth(self, k):
        """z-buffer of the whole toy from the photo's camera, at half size"""
        p = self.photo(k)
        if 'z' not in p:
            cam = half(p['cam'])
            h, w = p['im'].shape[0] // 2, p['im'].shape[1] // 2
            p['z'] = raster(cam, [(self.table(self.posed(m, f.P, k)), f.tri) for m, F in self.mesh.items() for f in F], w, h)[0]
        return p['z']


def half(cam):
    c = np.array(cam, float)
    c[[0, 7, 8]] /= 2
    return c


def raster(cam, items, w, h, want=False):
    """nearest surface per pixel. items: (points x,y,h; triangles). Gives 1/depth, and with want: item number and the
    two triangle weights. Both sides of a face count here; VPX draws only the front."""
    Z = np.zeros((h, w), np.float32)
    ID = np.full((h, w), -1, np.int32) if want else None
    B = np.zeros((h, w, 3), np.float32) if want else None
    TI = np.zeros((h, w), np.int32) if want else None
    for n, (P, T) in enumerate(items):
        p, d = pc.project(cam, P, True)
        if (d < 1).any():
            continue
        for ti, t in enumerate(T):
            a, b, c = p[t]
            x0, y0 = np.maximum(np.floor(np.minimum(np.minimum(a, b), c)).astype(int), 0)
            x1, y1 = np.minimum(np.ceil(np.maximum(np.maximum(a, b), c)).astype(int) + 1, [w, h])
            D = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
            if x1 <= x0 or y1 <= y0 or abs(D) < 1e-6:
                continue
            X, Y = np.meshgrid(np.arange(x0, x1), np.arange(y0, y1))
            v = ((X - a[0]) * (c[1] - a[1]) - (Y - a[1]) * (c[0] - a[0])) / D
            u = ((b[0] - a[0]) * (Y - a[1]) - (b[1] - a[1]) * (X - a[0])) / D
            z = (1 - v - u) / d[t[0]] + v / d[t[1]] + u / d[t[2]]
            m = (v >= -1e-4) & (u >= -1e-4) & (v + u <= 1.0001) & (z > Z[y0:y1, x0:x1])
            Z[y0:y1, x0:x1][m] = z[m]
            if want:
                ID[y0:y1, x0:x1][m] = n
                TI[y0:y1, x0:x1][m] = ti
                B[y0:y1, x0:x1][m] = np.stack([(1 - v - u) / d[t[0]] / z, v / d[t[1]] / z, u / d[t[2]] / z], -1)[m]
    return (Z, ID, TI, B) if want else (Z,)


# ---------------------------------------------------------------- artwork
def sample(im, uv):
    h, w = im.shape[:2]
    x, y = np.clip(uv[..., 0], 0, w - 1.001), np.clip(uv[..., 1], 0, h - 1.001)
    i, j = x.astype(int), y.astype(int)
    a, b = (x - i)[..., None], (y - j)[..., None]
    return (im[j, i] * (1 - a) + im[j, i + 1] * a) * (1 - b) + (im[j + 1, i] * (1 - a) + im[j + 1, i + 1] * a) * b


def homography(q, uv):
    A = []
    for (x, y), (u, v) in zip(q, uv):
        A += [[x, y, 1, 0, 0, 0, -u * x, -u * y, -u], [0, 0, 0, x, y, 1, -v * x, -v * y, -v]]
    return np.linalg.svd(np.array(A))[2][-1].reshape(3, 3)


def fill(img, ok):
    """empty texels from their nearest filled neighbours, coarse to fine"""
    if ok.all():
        return img
    if not ok.any():
        return img * 0 + 60
    h, w = ok.shape
    if min(h, w) == 1 or max(h, w) <= 2:
        return np.where(ok[..., None], img, img[ok].mean(0))
    H, W = (h + 1) // 2, (w + 1) // 2
    s, c = np.zeros((H, W, 3), np.float32), np.zeros((H, W, 1), np.float32)
    y, x = np.nonzero(ok)
    np.add.at(s, (y // 2, x // 2), img[y, x])
    np.add.at(c, (y // 2, x // 2), 1)
    small = fill(s / np.maximum(c, 1), c[..., 0] > 0)
    up = np.asarray(Image.fromarray(np.clip(small, 0, 255).astype(np.uint8)).resize((W * 2, H * 2), Image.BILINEAR), np.float32)[:h, :w]
    return np.where(ok[..., None], img, up)


def rgb(c):
    return np.array([int(c[i:i + 2], 16) for i in (1, 3, 5)], np.float32)


def bake(toy, m, f):
    """picture of a face, and what it is made of: {photo: share}"""
    tex = f.tex
    if isinstance(tex, str):
        tex = {'fill': tex} if tex[0] == '#' else {'photos': [tex]}
    elif isinstance(tex, list):
        tex = {'photos': tex}
    elif tex is None:
        tex = {'fill': '#808080'}
    w, h = f.size
    img, ok, how = np.zeros((h, w, 3), np.float32), np.zeros((h, w), bool), {}
    W = f.world()
    inside = Image.new('L', (w, h), 0)
    for t in f.tri:
        ImageDraw.Draw(inside).polygon([tuple(v) for v in (f.q[t] * f.ppu)], fill=255, outline=255)
    inside = np.asarray(inside) > 0
    for k in tex.get('photos', []):
        if (ok | ~inside).all():
            break
        p = toy.photo(k)
        d0, *grow = np.split(np.array(tex.get('shift', {}).get(k, [0, 0, 0]), float), [3])
        X = W.reshape(-1, 3)
        if len(grow[0]):
            d0 = d0 * np.clip((X[:, 2:] - grow[0][0]) / (grow[0][1] - grow[0][0]), 0, 1)
        X = toy.table(toy.posed(m, X + d0, k))
        N = toy.R @ (toy.posed(m, f.P[0] + f.N, k) - toy.posed(m, f.P[0], k))
        uv, d = pc.project(p['cam'], X, True)
        see = ((pc.eye(p['cam']) - X) @ N) / np.linalg.norm(pc.eye(p['cam']) - X, axis=1) > .17
        c = tex.get('corners', {}).get(k)
        flat = p['flat'] and c
        if flat:
            see[:] = True
        if c:
            H = homography(f.q, c)
            u, v = np.meshgrid(np.arange(w) / f.ppu, np.arange(h) / f.ppu)
            q = np.c_[u.ravel(), v.ravel(), np.ones(w * h)] @ H.T
            uv = q[:, :2] / q[:, 2:]
        ph, pw = p['im'].shape[:2]
        see &= (uv[:, 0] >= 0) & (uv[:, 0] < pw - 1) & (uv[:, 1] >= 0) & (uv[:, 1] < ph - 1)
        i = np.clip(uv, 0, [pw - 1, ph - 1]).astype(int)
        see &= ~p['hide'][i[:, 1], i[:, 0]]
        if not flat:
            z = toy.depth(k)
            zy, zx = np.minimum(i[:, 1] // 2, z.shape[0] - 1), np.minimum(i[:, 0] // 2, z.shape[1] - 1)
            see &= 1 / np.maximum(z[zy, zx], 1e-9) > d - toy.T.get('margin', 6) - np.abs(d0).sum(-1)
            for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)):        # not right at the toy's outline: the background would bleed in
                see &= z[np.clip(zy + a, 0, z.shape[0] - 1), np.clip(zx + b, 0, z.shape[1] - 1)] > 0
        see = see.reshape(h, w) & inside
        if not see.any():
            continue
        s = sample(p['im'], uv.reshape(h, w, 2))
        both = see & ok
        if ok.any() and tex.get('match', True):        # the second photo in the first one's colours
            if both.sum() > 200:
                g = img[both].mean(0) / np.maximum(s[both].mean(0), 1)
            else:
                g = img[ok].mean(0) / np.maximum(s[see].mean(0), 1)
            s = np.clip(s * g, 0, 255)
        new = see & ~ok
        img[new], ok = s[new], ok | new
        if new.any():
            how[k] = new.sum() / inside.sum()
    if tex.get('like') and not (ok | ~inside).all():
        g = toy.face[tex['like']]
        c = like(toy, g, f, tex)
        if ok.sum() > 50 and tex.get('match', True):      # in the colours of the part that is seen
            c = np.clip(c * (img[ok].mean(0) / np.maximum(c[ok].mean(0), 1)), 0, 255)
        img, ok = seam(img, c, ok, inside, f.ppu), ok | True
        how['copy of ' + g.name] = max(0., 1 - sum(how.values()))
    if tex.get('rest') and not (ok | ~inside).all():
        img, ok = seam(img, draw(img + rgb(tex.get('fill', '#404040')) * ~ok[..., None], f.ppu, tex['rest'], getattr(f, 'origin', (0, 0))), ok, inside, f.ppu), ok | True
        how['own drawing'] = max(0., 1 - sum(how.values()))
    if ok.any():
        img = fill(img, ok)
        if tex.get('detail'):
            img = sharpen(toy, m, f, img, inside, tex['detail'])
            how['lines from ' + tex['detail']] = 0.
        if tex.get('tint'):
            img = np.clip(img * np.array(tex['tint'], np.float32), 0, 255)
        if how and sum(how.values()) < .995:
            how['filled in'] = 1 - sum(how.values())
    else:
        img[:] = rgb(tex.get('fill', '#404040'))
        how['plain ' + tex.get('fill', '#404040')] = 1.
    if tex.get('paint'):
        img = draw(img, f.ppu, tex['paint'], getattr(f, 'origin', (0, 0)))
        how['own drawing on top'] = 0.
    return img, how


def seam(img, c, ok, inside, ppu, units=2.):
    """c where nothing is seen, running softly into what is"""
    if not (ok & inside).any():
        return c
    a = blur(np.repeat((ok | ~inside)[..., None] * 255., 3, 2), units * ppu)[..., :1] / 255
    a = np.clip(a * 2 - 1, 0, 1) * ok[..., None]
    return img * a + c * (1 - a)


def boards(w, h, u, o):
    """weathered wooden siding: rows with gaps, joints at random places, grain"""
    r = np.random.default_rng(o.get('seed', 1))
    high, y = o.get('high', 8.) * u, np.arange(h)[:, None]
    noise = lambda sx, sy: np.asarray(Image.fromarray(r.integers(0, 256, (max(2, int(h / sy)), max(2, int(w / sx))), np.uint8)).resize((w, h), Image.BICUBIC), np.float32) / 127.5 - 1
    row = ((y + noise(18 * u, 3 * u) * .5 * u) / high).clip(0)
    n = row.astype(int)
    light = r.uniform(.88, 1.08, n.max() + 1)[n] * (1 + .10 * noise(9 * u, .5 * u) + .07 * noise(2.5 * u, 1.2 * u))
    near = np.minimum(row - n, n + 1 - row) * high           # distance to a gap
    for i in range(n.max() + 1):
        x = r.uniform(5, 110) * u
        while x < w:
            q = abs(np.arange(w)[None] - x) + .3 * u
            near = np.where((n == i) & (q < near), q, near)
            x += r.uniform(60, 150) * u
    light *= 1 - .45 * np.clip(noise(3.5 * u, 1.1 * u) * noise(14 * u, 5 * u) * 4 - .9, 0, 1)          # weathered spots
    a = np.clip(near / u * 1.25 - .1 - .3 * noise(6 * u, 6 * u), 0, 1)[..., None]
    return rgb(o['fill']) * light[..., None] * a + rgb(o.get('gap', '#2a262d')) * (1 - a)


def draw(img, ppu, L, origin=(0, 0)):
    """own drawing over a picture, at double sharpness; origin: where the drawing's corner lies on the picture (units)"""
    h, w = img.shape[:2]
    im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).resize((w * 2, h * 2), Image.BILINEAR)
    d, u = ImageDraw.Draw(im), 2 * ppu
    at = lambda x, y: ((x + origin[0]) * u, (y + origin[1]) * u)
    for o in L:
        if 'boards' in o:
            (x0, y0), (x1, y1) = (tuple(int(v) for v in at(*o['boards'][i:i + 2])) for i in (0, 2))
            im.paste(Image.fromarray(np.clip(boards(x1 - x0, y1 - y0, u, o), 0, 255).astype(np.uint8)), (x0, y0))
        elif 'rect' in o:
            d.rectangle([*at(*o['rect'][:2]), *at(*o['rect'][2:])], fill=o['fill'])
        elif 'circle' in o:
            x, y, r = o['circle']
            d.ellipse([*at(x - r, y - r), *at(x + r, y + r)], fill=o['fill'])
        elif 'line' in o:
            d.line([at(*p) for p in o['line']], fill=o['fill'], width=max(1, round(o.get('wide', 1) * u)), joint='curve')
        else:
            d.polygon([at(*p) for p in o['poly']], fill=o['fill'])
    return np.asarray(im.resize((w, h), Image.LANCZOS), np.float32)


def like(toy, g, f, tex):
    """another face's picture for this one: stretched over it, or a clean piece of it as tiles"""
    w, h = (int(v) for v in f.size)
    im = Image.fromarray(np.clip(picture(toy, g), 0, 255).astype(np.uint8))
    if tex.get('crop'):
        x0, y0, x1, y1 = tex['crop']
        k = f.ppu / g.ppu
        im = im.crop((int(x0 * im.width), int(y0 * im.height), int(x1 * im.width), int(y1 * im.height)))
        a = np.asarray(im.resize((max(2, round(im.width * k)), max(2, round(im.height * k))), Image.LANCZOS), np.float32)
        a = np.concatenate([a, a[:, ::-1]], 1)
        a = np.concatenate([a, a[::-1]], 0)
        a = np.tile(a, (h // a.shape[0] + 1, w // a.shape[1] + 1, 1))[:h, :w]
    else:
        a = np.asarray(im.resize((w, h), Image.LANCZOS), np.float32)
    return a[:, ::-1] if tex.get('flip') else a


def blur(a, r):
    h, w = a.shape[:2]
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    return np.asarray(im.filter(ImageFilter.GaussianBlur(r)), np.float32).reshape(a.shape)


def sharpen(toy, m, f, img, inside, k, units=2.):
    """light and dark of a sharper photo over the soft colours"""
    p, (w, h) = toy.photo(k), f.size
    uv = pc.project(p['cam'], toy.table(toy.posed(m, f.world().reshape(-1, 3), k)))
    i = np.clip(uv, 0, [p['im'].shape[1] - 1, p['im'].shape[0] - 1]).astype(int)
    see = (~p['hide'][i[:, 1], i[:, 0]]).reshape(h, w) & inside
    g = sample(p['im'], uv.reshape(h, w, 2)).mean(-1)
    g = np.where(see, g, g[see].mean() if see.any() else 0)
    gain = np.clip((g + 10) / (blur(g, units * f.ppu) + 10), .35, 2.2)
    return np.where(see[..., None], blur(img, units * f.ppu * .5) * gain[..., None], img)


def picture(toy, f):
    if not hasattr(f, 'img'):
        m = next(m for m, F in toy.mesh.items() if f in F)
        f.img, f.how = bake(toy, m, f)
        if getattr(f, 'through', None):         # lit from behind through its drawing's holes
            wall, k = f.through
            P = f.world()
            uv = np.stack([P @ wall.e1 - wall.o[0], P @ wall.e2 - wall.o[1]], -1) * wall.ppu
            f.img = np.clip(f.img / 255 * sample(np.asarray(picture(toy, wall), np.float32), uv) * k, 0, 255)
        if getattr(f, 'windows', None):         # the wall with its lamps off
            a = Image.new('L', tuple(int(v) for v in f.size), 0)
            for P in f.windows:
                q = np.c_[P @ f.e1, P @ f.e2] - f.o
                ImageDraw.Draw(a).polygon([tuple(v) for v in q * f.ppu], fill=255)
            a = np.asarray(a.filter(ImageFilter.GaussianBlur(.7)), np.float32)[..., None] / 255
            dark = (f.img * .75 + f.img.mean(-1, keepdims=True) * .25) * toy.T['windows'].get('dim', .4)
            f.img = f.img * (1 - a) + dark * a
        s = toy.T.get('shade', {})
        if f.name in s.get('faces', []):        # upright walls get less of the light from above; their lit windows are pictures of their own
            a = a if getattr(f, 'windows', None) else 0.
            f.img = f.img * (np.array(s['by'], np.float32) * (1 - a) + a)
    return f.img


def atlas(toy, pad=3):
    F = sorted(toy.face.values(), key=lambda f: -f.size[1])
    W = toy.T.get('atlas', 2048)
    x = y = row = 0
    for f in F:
        w, h = f.size + 2 * pad
        if w > W:
            raise SystemExit('%s is %d px wide, wider than the atlas: lower its ppu' % (f.name, w))
        if x + w > W:
            x, y, row = 0, y + row, 0
        f.xy, x, row = np.array([x + pad, y + pad]), x + w, max(row, h)
    H = -(-(y + row) // 64) * 64
    A = np.zeros((H, W, 3), np.uint8)
    for f in F:
        i = np.pad(np.clip(picture(toy, f), 0, 255).astype(np.uint8), ((pad, pad), (pad, pad), (0, 0)), 'edge')
        A[f.xy[1] - pad:f.xy[1] - pad + i.shape[0], f.xy[0] - pad:f.xy[0] - pad + i.shape[1]] = i
    for f in F:
        f.uv = (f.xy + f.q * f.ppu + .5) / [W, H]        # from the top left corner
    return A


# ---------------------------------------------------------------- .glb
def write_glb(path, V, N, UV, I):
    """V in units (s right, t to the player, h up). gltf = (s, h, t) metres; V texture coordinate counted from the bottom
    (MeshGLTF.cpp flips it back); counter-clockwise = outside in glTF's right-handed axes"""
    g = lambda a: np.asarray(a, np.float32)[:, [0, 2, 1]]
    p, n = g(np.asarray(V) * M_PER_UNIT), g(N)
    uv = np.c_[np.asarray(UV)[:, 0], 1 - np.asarray(UV)[:, 1]].astype(np.float32)
    I = np.asarray(I)
    c = np.cross(p[I[:, 1]] - p[I[:, 0]], p[I[:, 2]] - p[I[:, 0]])
    bad = (c * n[I].mean(1)).sum(1) < 0
    I = np.where(bad[:, None], I[:, [0, 2, 1]], I)
    idx = I.astype(np.uint16 if len(p) < 65536 else np.uint32).ravel()
    blobs, views = b'', []
    for b in (p.tobytes(), n.tobytes(), uv.tobytes(), idx.tobytes()):
        views.append({'buffer': 0, 'byteOffset': len(blobs), 'byteLength': len(b)})
        blobs += b + b'\0' * (-len(b) % 4)
    acc = lambda i, t, k, c, **e: {'bufferView': i, 'componentType': t, 'count': c, 'type': k, **e}
    J = {'asset': {'version': '2.0', 'generator': 'plates.py'}, 'buffers': [{'byteLength': len(blobs)}], 'bufferViews': views,
         'accessors': [acc(0, 5126, 'VEC3', len(p), min=p.min(0).tolist(), max=p.max(0).tolist()), acc(1, 5126, 'VEC3', len(p)),
                       acc(2, 5126, 'VEC2', len(p)), acc(3, 5123 if idx.dtype == np.uint16 else 5125, 'SCALAR', len(idx))],
         'meshes': [{'name': 'mesh', 'primitives': [{'attributes': {'POSITION': 0, 'NORMAL': 1, 'TEXCOORD_0': 2}, 'indices': 3, 'mode': 4}]}],
         'nodes': [{'mesh': 0}], 'scenes': [{'nodes': [0]}], 'scene': 0}
    j = json.dumps(J).encode()
    j += b' ' * (-len(j) % 4)
    with open(path, 'wb') as f:
        f.write(struct.pack('<4sII', b'glTF', 2, 28 + len(j) + len(blobs)) + struct.pack('<I4s', len(j), b'JSON') + j
                + struct.pack('<I4s', len(blobs), b'BIN\0') + blobs)


def check_artwork(toy):
    """after atlas(): stop when a photo that should be on the toy is on none of it"""
    want, laid, plain = [], [], []
    for f in toy.face.values():
        t = f.tex if isinstance(f.tex, dict) else {'photos': f.tex} if isinstance(f.tex, list) else {'photos': [f.tex]} if f.tex and f.tex[0] != '#' else {}
        if t.get('photos'):
            want.append(f)
            if not any(k in f.how for k in t['photos']):
                (laid if any(k in t.get('corners', {}) for k in t['photos']) else plain).append(f.name)
    if want and len(laid) + len(plain) == len(want):
        raise SystemExit('%s: NO ARTWORK: %d faces should carry a photo, no pixel of any photo reaches one. Nothing is written' % (toy.name, len(want)))
    if laid:
        raise SystemExit('%s: NO ARTWORK on %s: its photo is laid on by "corners", but not a pixel arrives. Nothing is written' % (toy.name, ', '.join(laid)))
    if plain:
        print('%s: no photo sees %d of the %d faces that ask for one: %s%s' % (toy.name, len(plain), len(want), ', '.join(plain[:8]), ' ...' if len(plain) > 8 else ''))


def build(toy):
    """the toy's folder, made if it isn't there"""
    def make(new):
        A = atlas(toy)
        check_artwork(toy)
        write_all(toy, A, new)
    return ready.get(toy.out, make)


def write_all(toy, A, new):
    """every file of the toy into the folder new; the parts list names them as they lie beside it (ready.parts)"""
    sha = lambda n: hashlib.sha256(open(os.path.join(new, n), 'rb').read()).hexdigest()
    Image.fromarray(A).save(os.path.join(new, toy.name + '.png'))
    parts = {}
    for m, F in toy.mesh.items():
        d = toy.meshes[m]
        c = np.array(d.get('pivot', [0, 0, 0]), float)
        V, N, UV, I, k = [], [], [], [], 0
        for f in F:
            V.append(f.P - c)
            N.append(np.array(f.vn) / np.linalg.norm(f.vn, axis=1)[:, None] if f.vn is not None else np.repeat(f.N[None], len(f.P), 0))
            UV.append(f.uv)
            I.append(f.tri + k)
            k += len(f.P)
        I = np.vstack(I)
        write_glb(os.path.join(new, m + '.glb'), np.vstack(V), np.vstack(N), np.vstack(UV), I)
        x, y, h = toy.table(c)
        parts[m] = {'mesh': m + '.glb', 'image': toy.name + '.png', 'position': [round(v, 2) for v in (x, y, h)],
                    'prim_rot2_z': toy.T['frame']['turn'], 'follows': d.get('follows', ''), 'triangles': len(I), 'vertices': k,
                    'mesh_sha256': sha(m + '.glb'), 'image_sha256': sha(toy.name + '.png')}
        print('%-16s %5d triangles %5d vertices  position %.1f,%.1f,%.1f  %s' % (m, len(I), k, x, y, h, d.get('follows', '')))
    save_json(parts, os.path.join(new, toy.name + '-parts.json'))
    print('texture %s.png %dx%d' % (toy.name, A.shape[1], A.shape[0]))
    with open(os.path.join(new, toy.name + '-faces.txt'), 'w', encoding='utf-8') as o:
        for m, F in toy.mesh.items():
            for f in F:
                o.write('%-14s %-28s %5.0f x %-5.0f %s\n' % (m, f.name, *(f.size / f.ppu), ', '.join('%s %.0f%%' % (a, 100 * b) for a, b in f.how.items())))


# ---------------------------------------------------------------- checks
def corners(toy, quiet=False):
    """model corner -> where the photo shows it, in VPX units at that depth"""
    out = []
    for k, p in toy.J['photos'].items():
        if 'cam' not in p:
            continue
        for n, c in toy.T.get('corners', {}).items():
            if n not in p.get('see', {}):
                continue
            m = c[3] if len(c) > 3 else None
            X = toy.table(toy.posed(m, np.array(c[:3], float), k) if m else np.array(c[:3], float))
            uv, d = pc.project(p['cam'], X, True)
            e = uv[0] - np.array(p['see'][n][:2])
            out.append((k, n, *e, math.hypot(*e), math.hypot(*e) * d[0] / p['cam'][0]))
    if not quiet:
        for k in dict.fromkeys(o[0] for o in out):
            r = [o for o in out if o[0] == k]
            print('%s: %d corners, mean %.1f, worst %.1f units' % (k, len(r), np.mean([o[5] for o in r]), max(o[5] for o in r)))
            for o in sorted(r, key=lambda o: -o[5]):
                print('   %-10s %5.1f units  (%.1f, %.1f px)' % (o[1], o[5], o[2], o[3]))
    return out


def render(toy, k, scale=1.):
    """photo, model from the same camera (lit only by its own artwork), model outlines over the photo"""
    A = np.asarray(Image.open(os.path.join(toy.out, toy.name + '.png')).convert('RGB'), np.float32)
    if not hasattr(next(iter(toy.face.values())), 'uv'):
        atlas(toy)
    p = toy.photo(k)
    H, W = p['im'].shape[:2]
    cam = np.array(p['cam'], float)
    items, faces = [], []
    e = pc.eye(cam)
    for m, F in toy.mesh.items():
        for f in F:
            P = toy.table(toy.posed(m, f.P, k))
            n = toy.R @ (toy.posed(m, f.P[0] + f.N, k) - toy.posed(m, f.P[0], k))
            if (e - P[0]) @ n > 0:          # VPX draws the outside only
                items.append((P, f.tri))
                faces.append(f)
    allp = np.vstack([pc.project(cam, P) for P, _ in items])
    x0, y0 = np.maximum(allp.min(0) - 40, 0).astype(int)
    x1, y1 = np.minimum(allp.max(0) + 40, [W, H]).astype(int)
    c = cam.copy()
    c[0] *= scale
    c[7], c[8] = (c[7] - x0) * scale, (c[8] - y0) * scale
    w, h = int((x1 - x0) * scale), int((y1 - y0) * scale)
    Z, ID, TI, B = raster(c, items, w, h, True)
    photo = np.asarray(Image.fromarray(p['im'][y0:y1, x0:x1].astype(np.uint8)).resize((w, h), Image.LANCZOS), np.float32)
    img = photo * .22
    for n, f in enumerate(faces):
        s = ID == n
        if s.any():
            t = f.tri[TI[s]]
            uv = (f.uv[t] * B[s][..., None]).sum(1)
            img[s] = sample(A, uv * [A.shape[1], A.shape[0]] - .5)
    line = photo.copy()
    ed = np.zeros((h, w), bool)
    ed[:, 1:] |= ID[:, 1:] != ID[:, :-1]
    ed[1:] |= ID[1:] != ID[:-1]
    line[ed] = [255, 230, 0]
    sheet = Image.new('RGB', (3 * w + 20, h + 26), 'white')
    for i, (a, t) in enumerate(((photo, 'photo %s' % k), (img, 'model, same camera'), (line, 'model edges on the photo'))):
        sheet.paste(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)), (i * (w + 10), 26))
        ImageDraw.Draw(sheet).text((i * (w + 10) + 4, 5), t, fill='black', font=ImageFont.load_default(14))
    out = os.path.join(os.path.dirname(toy.out), '%s-vs-%s.png' % (toy.name, k))      # to look at: not part of the set
    sheet.save(out)
    print(out, sheet.size)
    return out


def point_triangle(p, a, b, c):
    """distances of points p (n,3) to a triangle, and the nearest spots"""
    ab, ac, n = b - a, c - a, np.cross(b - a, c - a)
    best, spot = np.full(len(p), np.inf), np.zeros((len(p), 3))
    nn = n @ n
    if nn > 1e-9:
        q = p - ((p - a) @ n / nn)[:, None] * n
        v, w = np.cross(q - a, ac) @ n / nn, np.cross(ab, q - a) @ n / nn
        i = (v >= 0) & (w >= 0) & (v + w <= 1)
        best[i], spot[i] = np.linalg.norm(p - q, axis=1)[i], q[i]
    for u, v in ((a, b), (b, c), (c, a)):
        d = v - u
        t = np.clip((p - u) @ d / max(d @ d, 1e-9), 0, 1)
        q = u + t[:, None] * d
        e = np.linalg.norm(p - q, axis=1)
        i = e < best
        best[i], spot[i] = e[i], q[i]
    return best, spot


def clear(toy, seen=None, limit=BALL):
    out, paths = [], {}
    for n, path in toy.T.get('paths', {}).items():
        P = np.array(path['pts'], float)
        paths[n] = np.concatenate([np.linspace(a, b, max(2, int(np.linalg.norm(b - a) / 3) + 1)) for a, b in zip(P, P[1:])])
    if seen:
        paths['ball in the logs'] = np.loadtxt(seen, delimiter=',')
    for n, L in paths.items():
        for m, F in toy.mesh.items():
            for f in F:
                X = toy.table(f.P)
                if (X.min(0) - limit > L.max(0)).any() or (X.max(0) + limit < L.min(0)).any():
                    continue
                r = [point_triangle(L, *X[t]) for t in f.tri]
                D = np.min([a for a, _ in r], 0)
                i = int(D.argmin())
                if D[i] < limit:
                    s = r[int(np.argmin([a[i] for a, _ in r]))][1][i]
                    out.append((n, m, f.name, D[i], *L[i], *s))
    print('%d faces closer than %.0f to the centre of a ball on its path' % (len(out), limit))
    for o in sorted(out, key=lambda o: (o[0], o[3])):
        print('   %-26s %-14s %-24s %5.1f   ball at %.0f,%.0f,%.0f  face at %.0f,%.0f,%.0f' % o)
    return out


if __name__ == '__main__':
    if len(sys.argv) < 4:
        raise SystemExit(__doc__)
    t = Toy(sys.argv[2], sys.argv[3])
    if sys.argv[1] == 'build':
        build(t)
        corners(t)
    elif sys.argv[1] == 'render':
        build(t)
        render(t, sys.argv[4], float(sys.argv[5]) if len(sys.argv) > 5 else 1.)
    elif sys.argv[1] == 'corners':
        corners(t)
    elif sys.argv[1] == 'clear':
        clear(t, sys.argv[4] if len(sys.argv) > 4 else None)
    else:
        raise SystemExit(__doc__)
