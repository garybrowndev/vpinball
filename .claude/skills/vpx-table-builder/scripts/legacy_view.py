"""What a player sees: VPX's Legacy view worked out in Python, without starting VPX.

The same matrices as ViewSetup::ComputeMVP and ViewSetup::FitCameraToVertices (src/renderer/ViewSetup.cpp), for a spec plus
the view values of an ini's [TableOverride]. Use it to find out which part of a wall, panel or toy is on the player's screen
and how many pixels it gets, before drawing any detail.

  python -X utf8 legacy_view.py <spec.json> [--view view.json] [--size 3840x2160] x,y,z [x,y,z ...]
prints each point's place on the screen as the player sees it (upright: 0,0 = top left) and whether it is inside.

Things to know (read in the source, 2026-12-22):
- The Legacy view moves its camera until the whole table fits, up to the TALLEST WALL. Surface::GetBoundingVertices gives the
  table's full rectangle at every wall's top and bottom height, also for invisible walls. So one tall wall (a back panel or a
  cabinet side made as a wall) makes the whole table smaller on the player's screen. Primitives and flashers don't count
  (Primitive::GetBoundingVertices leaves legacy_bounds alone): tall looks parts must be primitives.
- Ramps count with their own box, 50 above their floor.
- Checked 2026-12-22 against a 4K screenshot of another table on this cabinet (11 inserts read off the picture): 5 px rms, 9 at
  worst, of 3840, with nothing fitted.
"""
import json
import math
import sys

import numpy as np

# Gary's cabinet: [TableOverride] and [Player] of the live VPinballX.ini, read 2026-12-22. Re-read it before relying on it.
CABINET = {'rotation': 270.0, 'lookat': 3.0, 'fov': 30.0, 'layback': 50.0, 'scale': [1.05, 1.2, 1.0],
           'pos': [0.0, 0.0, 0.0], 'size': [3840, 2160]}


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


def ramp_box(p):
    """Ramp::GetBoundingVertices: the box round the ramp's edges, 50 above its floor (2 x PHYS_SKIN, "leave room for ball")."""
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
    lo, hi = np.min(edge, 0), np.max(edge, 0)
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

    @property
    def upright_size(self):
        return (self.W, self.H) if int(round(self.v['rotation'] / 90)) % 2 == 0 else (self.H, self.W)


def main():
    a = sys.argv[1:]
    view = {}
    if '--view' in a:
        i = a.index('--view')
        with open(a[i + 1], encoding='utf-8') as f:
            view = json.load(f)
        del a[i:i + 2]
    if '--size' in a:
        i = a.index('--size')
        view['size'] = [int(s) for s in a[i + 1].split('x')]
        del a[i:i + 2]
    with open(a[0], encoding='utf-8') as f:
        spec = json.load(f)
    v = View(spec, view)
    w, h = v.upright_size
    print('the player\'s picture: %d x %d; the camera is fitted to parts up to %.0f high' % (w, h, v.bounds[:, 2].max()))
    for s in a[1:]:
        p = [float(q) for q in s.split(',')]
        x, y, _ = v.project([p])[0]
        print('%-22s -> %7.1f %7.1f  %s' % (s, x, y, 'on screen' if 0 <= x < w and 0 <= y < h else 'OFF'))


if __name__ == '__main__':
    main()
