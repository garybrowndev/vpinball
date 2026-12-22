"""What a player sees: VPX's Legacy view worked out in Python, without starting VPX.

The same matrices as ViewSetup::ComputeMVP and ViewSetup::FitCameraToVertices (src/renderer/ViewSetup.cpp), for a spec plus
the view values of an ini's [TableOverride]. Use it to find out which part of a wall, panel or toy is on the player's screen
and how many pixels it gets, before drawing any detail.

  python -X utf8 legacy_view.py <spec.json> [--view view.json] [--size 3840x2160] x,y,z [x,y,z ...]
prints each point's place on the screen as the player sees it (upright: 0,0 = top left) and whether it is inside.

  python -X utf8 legacy_view.py <spec.json> --picture <out.png> [--parts <toy>-parts.json ...] [--playfield <image>] [--scale 0.25]
draws the player's picture: the playfield image, the spec's visible walls and ramps as plain grey blocks (they show what hides
what), and the .glb parts plates.py made, with their textures. No light, no shine: only place, size and what is in front.

  python -X utf8 legacy_view.py <spec.json> [--view-ini VPinballX.ini] --still-ini <base.ini> <out.ini>
writes the settings file for stills in the player's view (Looks-Step.ps1 uses it). A still is taken upright, the player's screen lies on its
side: upright VPX needs another lens and swapped scales (wrong lens: parts up to 307 px off, 2026-12-22). Stops if the two differ by 0.1 px.
--view-ini reads the view from an ini's [TableOverride] and says where it differs from CABINET below: do this first for every title.

Things to know (read in the source, 2026-12-22):
- The Legacy view moves its camera until the whole table fits, up to the TALLEST WALL. Surface::GetBoundingVertices gives the
  table's full rectangle at every wall's top and bottom height, also for invisible walls. So one tall wall (a back panel or a
  cabinet side made as a wall) makes the whole table smaller on the player's screen. Primitives and flashers don't count
  (Primitive::GetBoundingVertices leaves legacy_bounds alone): tall looks parts must be primitives.
- Ramps count with their own box, 50 above their floor.
- Checked 2026-12-22 against a 4K screenshot of another table on this cabinet (11 inserts read off the picture): 5 px rms, 9 at
  worst, of 3840, with nothing fitted.
"""
import argparse
import json
import math
import re
import struct

import numpy as np

# Gary's cabinet: [TableOverride] and [Player] of the live VPinballX.ini, read 2026-12-22. Re-read it before relying on it.
CABINET = {'rotation': 270.0, 'lookat': 3.0, 'fov': 30.0, 'layback': 50.0, 'scale': [1.05, 1.2, 1.0],
           'pos': [0.0, 0.0, 0.0], 'size': [3840, 2160]}


INI = {'ViewCabRotation': 'rotation', 'ViewCabLookAt': 'lookat', 'ViewCabFOV': 'fov', 'ViewCabLayback': 'layback', 'ViewCabScaleX': ('scale', 0),
       'ViewCabScaleY': ('scale', 1), 'ViewCabScaleZ': ('scale', 2), 'ViewCabPlayerX': ('pos', 0), 'ViewCabPlayerY': ('pos', 1), 'ViewCabPlayerZ': ('pos', 2)}


def read_ini(path):
    """the Legacy view in an ini's [TableOverride]; a blank value (the table's own counts then) is said and left as CABINET has it"""
    with open(path, encoding='utf-8-sig', errors='replace') as f:
        s = dict(re.findall(r'(?m)^(View\w+|CabinetAutofitMode|BGSet)[ \t]*=[ \t]*(\S*)', f.read()))
    v = {k: list(x) if isinstance(x, list) else x for k, x in CABINET.items()}
    for k, want in (('BGSet', '1'), ('CabinetAutofitMode', '0'), ('ViewCabMode', '0')):
        if s.get(k) != want:
            print('%s = %s, not %s: then it is not the Legacy view of the cabinet, and this script is wrong for it' % (k, s.get(k, ''), want))
    for k, to in INI.items():
        if not s.get(k):
            print('%s is blank: the table\'s own value counts' % k)
            continue
        n, i = to if isinstance(to, tuple) else (to, None)
        was = v[n] if i is None else v[n][i]
        if abs(float(s[k]) - was) > 1e-4:
            print('%s = %s, CABINET has %g' % (k, s[k], was))
        if i is None:
            v[n] = float(s[k])
        else:
            v[n][i] = float(s[k])
    return v


def upright(v):
    """the same view for an upright still: rotation 0, the lens across the short side, screen x and y scales swapped"""
    if int(round(v['rotation'] / 90)) % 2 == 0:
        return dict(v)
    w, h = v['size']
    fov = 2 * math.degrees(math.atan(math.tan(math.radians(v['fov']) / 2) * w / h))
    return dict(v, rotation=0., fov=fov, scale=[v['scale'][1], v['scale'][0], v['scale'][2]], size=[h, w])


def still_ini(spec, view, base, out):
    v = dict(CABINET, **view)
    u = upright(v)
    if abs(u['size'][1] / u['size'][0] - 16 / 9) > .01:
        raise SystemExit('Play-Test takes 9:16 stills, this screen is %d x %d' % tuple(u['size']))
    W, H = float(spec['table']['width']), float(spec['table']['height'])
    q = [(x, y, z) for x in (0, W / 2, W) for y in (0, H / 2, H) for z in (0, 60, 300)]
    a, b = View(spec, v), View(spec, u)
    off = float(np.abs(a.project(q)[:, :2] / a.upright_size - b.project(q)[:, :2] / b.upright_size).max() * max(a.upright_size))
    if off > .1:
        raise SystemExit('the upright still would be %.1f px off the player\'s view' % off)
    val = {'BGSet': 1, 'CabinetAutofitMode': 0, 'ViewCabMode': 0}
    for k, to in INI.items():
        val[k] = round(u[to[0]][to[1]] if isinstance(to, tuple) else u[to], 4)
    with open(base, encoding='utf-8-sig') as f:
        t = f.read()
    for k, x in val.items():
        t, n = re.subn(r'(?m)^%s[ \t]*=.*$' % k, '%s = %s' % (k, x), t)
        if n != 1:
            raise SystemExit('%s: %d lines "%s ="' % (base, n, k))
    with open(out, 'w', encoding='utf-8') as f:
        f.write(t)
    print('wrote %s: the player\'s view upright, %.3f px off (rotation %g, lens %.3f, scales %g %g)' % (out, off, u['rotation'], u['fov'], *u['scale'][:2]))


def rot_x(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0, 0], [0, c, s, 0], [0, -s, c, 0], [0, 0, 0, 1.0]])


def rot_z(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, s, 0, 0], [-s, c, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1.0]])


def scale(x, y, z):
    return np.diag([x, y, z, 1.0])


def translate(x, y, z):
    m = np.eye(4)
    m[3, :3] = [x, y, z]
    return m


def ramp_edges(p):
    """both edges of a ramp, point by point, 50 above its floor"""
    hb, ht = float(p.get('height_bottom', 0)), float(p.get('height_top', 0))
    wb = float(p.get('width_bottom', 80))
    wt = float(p.get('width_top', wb))
    q = p['points']
    run = [0.0]
    for a, c in zip(q, q[1:]):
        run.append(run[-1] + math.dist(a[:2], c[:2]))
    edge = []
    for i, a in enumerate(q):
        k = run[i] / run[-1] if run[-1] else 0
        u, c = q[max(i - 1, 0)], q[min(i + 1, len(q) - 1)]
        n = math.dist(u[:2], c[:2]) or 1.0
        half = (wb + (wt - wb) * k) / 2
        nx, ny = (c[1] - u[1]) / n * half, -(c[0] - u[0]) / n * half
        z = hb + (ht - hb) * k + (float(a[2]) if len(a) > 2 else 0) + 50
        edge += [(a[0] + nx, a[1] + ny, z), (a[0] - nx, a[1] - ny, z)]
    return np.array(edge, float)


def ramp_box(p):
    """Ramp::GetBoundingVertices: the box round the ramp's edges, 50 above its floor (2 x PHYS_SKIN, "leave room for ball")."""
    e = ramp_edges(p)
    lo, hi = e.min(0), e.max(0)
    return [(float(x), float(y), float(z)) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]


def legacy_bounds(spec):
    """The points VPX fits the Legacy camera to: the table's rectangle at each wall's heights, and each ramp's box. Rubbers
    are left out: they lie inside the table, far below its tallest wall."""
    t = spec['table']
    w, h = float(t['width']), float(t['height'])
    pts = []
    for p in spec['parts']:
        if p['type'] in ('wall', 'post'):
            for z in (float(p.get('height', 50)), float(p.get('height_bottom', 0))):
                pts += [(x, y, z) for x in (0.0, w) for y in (0.0, h)]
        elif p['type'] == 'ramp':
            pts += ramp_box(p)
    return np.array(sorted(set(pts)), float)


class View:
    """project(points) -> pixel x, y as the player sees the picture (upright), and depth."""

    def __init__(self, spec, view=None, bounds=None):
        v = dict(CABINET, **(view or {}))
        self.v = v
        self.W, self.H = v['size']
        self.aspect = self.W / self.H
        rot, inc = math.radians(v['rotation']), math.radians(v['lookat'])
        lay = np.eye(4)
        lay[2, 1] = -math.tan(0.5 * math.radians(v['layback']))   # layback._32
        self.bounds = legacy_bounds(spec) if bounds is None else np.asarray(bounds, float)
        fit = self._fit(self.bounds, lay, rot, inc)
        pos = np.array([v['pos'][0] - fit[0], v['pos'][1] - fit[1], -(fit[2] + v['pos'][2]), 1.0]) @ rot_z(-rot) @ rot_x(-inc)
        self.mat = lay @ translate(*pos[:3]) @ rot_x(inc) @ rot_z(rot) @ scale(v['scale'][0], -v['scale'][1], -v['scale'][2])

    def _fit(self, pts, lay, rot, inc):
        sy = math.tan(0.5 * math.radians(self.v['fov']))
        sx = sy * self.aspect
        q = (np.c_[pts, np.ones(len(pts))] @ lay)[:, :3]
        y = math.cos(inc) * q[:, 1] - math.sin(inc) * q[:, 2]
        z = math.sin(inc) * q[:, 1] + math.cos(inc) * q[:, 2]
        x = math.cos(rot) * q[:, 0] - math.sin(rot) * y
        y = math.sin(rot) * q[:, 0] + math.cos(rot) * y
        y1, y0 = (y + sy * z).max(), (y - sy * z).min()
        x1, x0 = (x + sx * z).max(), (x - sx * z).min()
        return ((x1 + x0) / 2, (y1 + y0) / 2, max((y1 - y0) / (2 * sy), (x1 - x0) / (2 * sx)))

    def raster(self, pts):
        """Pixels in VPX's own picture (landscape on a landscape screen), and the view depth."""
        pts = np.asarray(pts, float).reshape(-1, 3)
        p = np.c_[pts, np.ones(len(pts))] @ self.mat
        t = math.tan(0.5 * math.radians(self.v['fov']))
        nx, ny = p[:, 0] / p[:, 2] / (t * self.aspect), p[:, 1] / p[:, 2] / t
        return np.c_[(nx + 1) / 2 * self.W, (1 - ny) / 2 * self.H, p[:, 2]]

    def project(self, pts):
        """Pixels as the player sees it: the picture turned back by the rotation, the table's top edge up."""
        r = self.raster(pts)
        q = int(round(self.v['rotation'] / 90)) % 4
        x, y = {0: (r[:, 0], r[:, 1]), 1: (r[:, 1], self.W - r[:, 0]), 2: (self.W - r[:, 0], self.H - r[:, 1]),
                3: (self.H - r[:, 1], r[:, 0])}[q]
        return np.c_[x, y, r[:, 2]]

    def matrix(self):
        """the same as project() in one 3x4 matrix: (x, y, h, 1) -> (pixel x * w, pixel y * w, w)"""
        t = math.tan(0.5 * math.radians(self.v['fov']))
        a, b, w = self.mat[:, 0] / (t * self.aspect), self.mat[:, 1] / t, self.mat[:, 2]
        x, y = (a + w) / 2 * self.W, (w - b) / 2 * self.H
        q = int(round(self.v['rotation'] / 90)) % 4
        return np.array([*{0: (x, y), 1: (y, self.W * w - x), 2: (self.W * w - x, self.H * w - y), 3: (self.H * w - y, x)}[q], w])

    @property
    def upright_size(self):
        return (self.W, self.H) if int(round(self.v['rotation'] / 90)) % 2 == 0 else (self.H, self.W)


def read_glb(path):
    """a plates.py .glb: points (table axes, from the part's own zero), texture coordinates from the top left, triangles"""
    with open(path, 'rb') as f:
        b = f.read()
    n = struct.unpack_from('<I', b, 12)[0]
    j, blob = json.loads(b[20:20 + n]), b[28 + n:]
    kinds, lanes = {5126: np.float32, 5123: np.uint16, 5125: np.uint32}, {'VEC3': 3, 'VEC2': 2, 'SCALAR': 1}

    def acc(i):
        a = j['accessors'][i]
        v = j['bufferViews'][a['bufferView']]
        k = lanes[a['type']]
        return np.frombuffer(blob, kinds[a['componentType']], a['count'] * k, v.get('byteOffset', 0) + a.get('byteOffset', 0)).reshape(-1, k)
    p = j['meshes'][0]['primitives'][0]
    v = acc(p['attributes']['POSITION']) / (.0254 * 1.0625 / 50)      # metres -> VPX units
    uv = acc(p['attributes']['TEXCOORD_0'])
    return np.c_[v[:, 0], v[:, 2], v[:, 1]], np.c_[uv[:, 0], 1 - uv[:, 1]], acc(p['indices']).reshape(-1, 3).astype(int)


def ears(q):
    """triangles of a simple outline"""
    def cross(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    n = len(q)
    i = list(range(n))
    if sum(q[k][0] * q[(k + 1) % n][1] - q[(k + 1) % n][0] * q[k][1] for k in range(n)) < 0:
        i.reverse()
    out = []
    while len(i) > 3:
        for k in range(len(i)):
            a, b, c = i[k - 1], i[k], i[(k + 1) % len(i)]
            if cross(q[a], q[b], q[c]) > 0 and not any(
                    min(cross(q[a], q[b], q[m]), cross(q[b], q[c], q[m]), cross(q[c], q[a], q[m])) >= 0 for m in i if m not in (a, b, c)):
                break
        out.append((a, b, c))
        i.pop(k)
    return out + [tuple(i)]


class Picture:
    """a small z-buffer renderer from the player's camera"""

    def __init__(self, view, sc):
        self.v, self.sc = view, sc
        self.W, self.H = (int(round(s * sc)) for s in view.upright_size)
        self.img = np.full((self.H, self.W, 3), 16, np.float32)
        self.Z = np.zeros((self.H, self.W), np.float32)

    def draw(self, P, T, paint):
        """paint: a colour, or a function (triangle number, corner weights (n, 3)) -> colours (n, 3)"""
        r = self.v.project(P)
        p, d = r[:, :2] * self.sc, np.abs(r[:, 2])
        for n, t in enumerate(T):
            a, b, c = p[t[0]], p[t[1]], p[t[2]]
            x0, y0 = np.maximum(np.floor(np.minimum(np.minimum(a, b), c)).astype(int), 0)
            x1, y1 = np.minimum(np.ceil(np.maximum(np.maximum(a, b), c)).astype(int) + 1, [self.W, self.H])
            D = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
            if x1 <= x0 or y1 <= y0 or abs(D) < 1e-9:
                continue
            X, Y = np.meshgrid(np.arange(x0, x1) + .5, np.arange(y0, y1) + .5)
            f = ((X - a[0]) * (c[1] - a[1]) - (Y - a[1]) * (c[0] - a[0])) / D
            g = ((b[0] - a[0]) * (Y - a[1]) - (b[1] - a[1]) * (X - a[0])) / D
            w = np.stack([(1 - f - g) / d[t[0]], f / d[t[1]], g / d[t[2]]], -1)
            z = w.sum(-1)
            m = (f >= -1e-6) & (g >= -1e-6) & (f + g <= 1 + 1e-6) & (z > self.Z[y0:y1, x0:x1] * 1.00002)
            if m.any():
                self.Z[y0:y1, x0:x1][m] = z[m]
                self.img[y0:y1, x0:x1][m] = paint(n, (w / z[..., None])[m]) if callable(paint) else paint

    @staticmethod
    def textured(tex, uv, T):
        h, w = tex.shape[:2]

        def paint(n, k):
            s = (k @ uv[list(T[n])]) * [w, h]
            return tex[np.clip(s[:, 1], 0, h - 1).astype(int), np.clip(s[:, 0], 0, w - 1).astype(int)]
        return paint

    def spec(self, spec, playfield=None):
        from PIL import Image
        w, h = float(spec['table']['width']), float(spec['table']['height'])
        q, T = np.array([[0, 0], [w, 0], [w, h], [0, h]]), [(0, 1, 2), (0, 2, 3)]
        paint = (150, 150, 156)
        if playfield:
            im = Image.open(playfield).convert('RGB')
            im.thumbnail((1400, 3200))
            paint = self.textured(np.asarray(im, np.float32), q / [w, h], T)
        self.draw(np.c_[q, np.zeros(4)], T, paint)
        for p in spec['parts']:
            if not p.get('visible', True):
                continue
            if p['type'] == 'wall' and 'points' in p:
                o = np.array([a[:2] for a in p['points']], float)
                z0, z1, n = float(p.get('height_bottom', 0)), float(p.get('height', 50)), len(o)
                self.draw(np.c_[o, np.full(n, z1)], ears(o), (112, 112, 118))
                side = [t for i in range(n) for t in ((i, (i + 1) % n, n + i), ((i + 1) % n, n + (i + 1) % n, n + i))]
                self.draw(np.r_[np.c_[o, np.full(n, z0)], np.c_[o, np.full(n, z1)]], side, (78, 78, 84))
            elif p['type'] == 'ramp':
                e = ramp_edges(p) - [0, 0, 50]
                self.draw(e, [t for i in range(0, len(e) - 2, 2) for t in ((i, i + 1, i + 2), (i + 1, i + 3, i + 2))], (134, 134, 142))

    def parts(self, path):
        from PIL import Image
        with open(path, encoding='utf-8') as f:
            for d in json.load(f).values():
                if d.get('add_blend'):          # a lit copy of a face: only there while its lamp is on
                    continue
                V, uv, T = read_glb(d['mesh'])
                a = math.radians(d.get('prim_rot2_z', 0))
                V = V @ np.array([[math.cos(a), math.sin(a), 0], [-math.sin(a), math.cos(a), 0], [0, 0, 1]]) + d['position']
                self.draw(V, T, self.textured(np.asarray(Image.open(d['image']).convert('RGB'), np.float32), uv, T))

    def save(self, path):
        from PIL import Image
        Image.fromarray(np.clip(self.img, 0, 255).astype(np.uint8)).save(path)
        print('wrote', path, '%d x %d' % (self.W, self.H))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('spec')
    ap.add_argument('points', nargs='*')
    ap.add_argument('--view')
    ap.add_argument('--view-ini')
    ap.add_argument('--still-ini', nargs=2, metavar=('BASE', 'OUT'))
    ap.add_argument('--size')
    ap.add_argument('--picture')
    ap.add_argument('--parts', action='append', default=[])
    ap.add_argument('--playfield')
    ap.add_argument('--scale', type=float, default=.25)
    a = ap.parse_args()
    view = read_ini(a.view_ini) if a.view_ini else {}
    if a.view:
        with open(a.view, encoding='utf-8') as f:
            view = json.load(f)
    if a.size:
        view['size'] = [int(s) for s in a.size.split('x')]
    with open(a.spec, encoding='utf-8') as f:
        spec = json.load(f)
    if a.still_ini:
        return still_ini(spec, view, *a.still_ini)
    v = View(spec, view)
    w, h = v.upright_size
    print('the player\'s picture: %d x %d; the camera is fitted to parts up to %.0f high' % (w, h, v.bounds[:, 2].max()))
    for s in a.points:
        p = [float(q) for q in s.split(',')]
        x, y, _ = v.project([p])[0]
        print('%-22s -> %7.1f %7.1f  %s' % (s, x, y, 'on screen' if 0 <= x < w and 0 <= y < h else 'OFF'))
    if a.picture:
        pic = Picture(v, a.scale)
        pic.spec(spec, a.playfield)
        for p in a.parts:
            pic.parts(p)
        pic.save(a.picture)


if __name__ == '__main__':
    main()
