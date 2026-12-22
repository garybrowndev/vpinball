"""How the small hardware looks: flippers, bumpers, slingshots, targets, posts, rubbers, screws, domes, plunger. Data in, pack parts out.

    python -I -X utf8 hardware_look.py build <looks-hardware.json>                      images and .glb files into <root>/<out>/<image>-<hash>
    python -I -X utf8 hardware_look.py put   <looks-hardware.json> <pack folder>        everything into a finished pack (a test copy)
    python -I -X utf8 hardware_look.py compare <looks-hardware.json> <pack folder> [view ...]   the pack beside both photos ("views")
    from hardware_look import make; r = make(spec_path, work_dir, out_dir, group)       what gen_table.py calls at the end

First VPX's own shapes: "parts" gives an existing part another material, image or visibility and never touches its collision. Only where
that looks wrong a mesh stands in for it ("meshes": shapes in numbers, made by hardware_mesh.py in Blender). Everything here is a toy.

The JSON (titles/<title>/looks-hardware.json):
  root, out, blender     work folder, where the results go below it, blender.exe. Results stay there: some images come from photos. Each set of numbers
                         (the spec's posts and walls that a mesh is cut from count too) has a folder of its own (ready.py); a build makes the one it
                         needs by itself (Blender, seconds)
  image, cells           one shared picture for all meshes; a cell is a colour or a small drawing of our own in it
  kit, meshes            see hardware_mesh.py. In "at": [x, y, h, turn]; h may be "plate:<name>+dz" (top of a plate in looks-plastics.json);
                         "posts:<name,name*>" takes the places of spec parts, "targets:<names>" and "flippers:<names>" places and turns; "band": "band:<rubber>" and
                         "wall:<name>" take a spec part's posts or outline. A mesh with "for" is made once and stands at every place in it
                         Sizes straight from the spec: an item with "fit": "Post_A,Post_B*" is made for each of those parts, and numbers in its
                         shapes may be "r+4", "t", "h-5": r = the part's radius (post_r), t = its rubber's thickness, h = its height.
                         {"ring": {"out": "r+t", "tube": 5, "h": 28}} a rubber ring whose outside is where the ball meets it ("high": half its height,
                         where that differs);
                         {"rail": "wall:<name>", "from": [x, y], "to": [x, y], "thick": 3, "h": [0, 47]} sheet steel whose face is the wall's
                         outline from corner to corner in the spec's order (without: all round), lying inside the wall: what is seen
                         is exactly what the ball hits.
                         {"spring": [x, y0, y1, h], "R": 8.7, "r": 1.6, "pitch": 13.4, "tight": 5} a coil spring along the table
  mirror                 a rail's face shows the playfield before it, as polished steel does: "photo" (a camera in looks-plastics.json), "eye" [x, y, h]
                         of the player, "strength" and "base" (the steel's own colour), both measured; without it a tall rail is a flat grey band.
                         A rail may have a "base" and "strength" of its own
  targets                pictures for VPX's own target meshes: the face cut out of a photo by its four corners (top left, top right, bottom
                         right, bottom left as seen from the front), the rest of the mesh in plain colours
  materials, parts       as in the pack files; names may end in *, a colour may be #rrggbb. "image": "@name" = made here
  photos, views          for compare: more cameras than looks-plastics.json has; the table regions to compare
  glow                   the lit faces: a mesh a hair larger, drawn added on top while its lamp is lit ("lamp": number)
  moves                  what the script moves (bumper rings, sling rubbers, bats): script() writes it into the table script; looks_build.py calls it
gen_table.py: see "_gen_table" in the JSON."""
import copy
import fnmatch
import glob
import json
import math
import os
import re
import shutil
import subprocess
import sys

import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pack_view as pv   # noqa: E402
import ready   # noqa: E402

SIZE = 512


def load(p):
    return json.load(open(p, encoding='utf-8'))


def save(p, o):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(o, f, indent=1, ensure_ascii=False)
        f.write('\n')


def colorref(h):
    """#rrggbb as the pack files hold a colour: red in the low byte"""
    return int(h[5:7] + h[3:5] + h[1:3], 16)


def rgb(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float)


# ---------------------------------------------------------------- the shared picture
def cell(c, rnd):
    """our own drawing of one cell, no photo in it"""
    w, h = c['size']
    k, col = c.get('draw', 'flat'), rgb(c.get('color', '#000000'))
    a = np.tile(col, (h, w, 1))
    Y, X = np.mgrid[0:h, 0:w]
    u, v = (X + .5) / w, (Y + .5) / h
    r, an = np.hypot(u - .5, v - .5) * 2, np.arctan2(v - .5, u - .5)
    if k == 'brushed':                                   # brushed steel: fine lines along u
        a = a + (rnd.normal(0, c.get('spread', 7), (h, 1)) + rnd.normal(0, 2, (h, w)))[..., None]
    elif k == 'bands':                                   # bent steel and what it mirrors: "stops" [place from the top 0..1, colour], fine lines along u
        t = c['stops']
        a = np.stack([np.interp(v[:, 0], [q[0] for q in t], [rgb(q[1])[i] for q in t]) for i in range(3)], -1)[:, None].repeat(w, 1)
        a = a + (rnd.normal(0, c.get('spread', 5), (h, 1)) + rnd.normal(0, 2, (h, w)))[..., None]
    elif k == 'round':                                   # a turned part of glass or plastic: light and dark streaks round it
        if c.get('across'):                              # on a wire or tube: there the picture's height runs round it
            u, v = v, 1 - u
        s = .5 + .5 * np.cos(2 * np.pi * (u * c.get('n', 3)))
        a = a * (1 - s ** 3)[..., None] + rgb(c['color2']) * (s ** 3)[..., None]
        a = a * (.75 + .5 * (1 - v))[..., None]
    elif k == 'cross':                                   # a screw head from above
        d = np.minimum(np.maximum(abs(u - .5) - .24, abs(v - .5) - .055), np.maximum(abs(v - .5) - .24, abs(u - .5) - .055)) * w
        m = np.clip(.5 - d, 0, 1)[..., None]
        a = a * (1.08 - .25 * r[..., None] ** 2) * (1 - m) + rgb(c['color2']) * m
    elif k == 'ribs':                                    # a lamp dome from above: ribs inside, light from one side
        s = .5 + .5 * np.sin(an * c.get('n', 40))
        s = s * np.clip((r - .12) * 4, 0, 1) * np.clip((1.02 - r) * 6, 0, 1)
        a = a * (1 - s[..., None] * .55) + rgb(c['color2']) * (s[..., None] * .55)
        if 'color3' in c:                                # lit: a bright middle
            g = np.clip(1 - r / c.get('spot', .75), 0, 1)[..., None] ** 1.2
            a = a * (1 - g) + rgb(c['color3']) * g * (.72 + .28 * s[..., None])
        a = a * np.clip(1.25 - .45 * r, 0, 1.2)[..., None]
    elif k == 'star':                                    # a lit lamp dome from above: deep red, dark ribs, and in the middle the lamp behind the ribs,
        n = c.get('n', 40)                               # a yellow star: one streak a rib, longest toward the player, none at the back. The lamp stands
        r, an = np.hypot(u - .5, v - .5 - c.get('low', 0.) / 2) * 2, np.arctan2(v - .5 - c.get('low', 0.) / 2, u - .5)      # low in the dome: seen from the front it lies nearer the player than the dome's top
        i = np.floor((an / (2 * np.pi) + .5) * n).astype(int) % n
        s = np.clip(1.8 * np.sin(((an / (2 * np.pi) + .5) * n % 1) * np.pi) - .15, 0, 1)                  # 1 on a rib's middle, 0 between two
        back = abs((an + np.pi / 2 + np.pi) % (2 * np.pi) - np.pi)                                        # angle from the table's back
        a = a + (rgb(c['color2']) - a) * ((1 - s) * np.clip((r - .15) * 5, 0, 1) * .8)[..., None]
        end = c.get('spot', .62) * (.78 + .22 * np.sin(back / 2)) * (1 - .28 * rnd.random(n)[i])
        g = np.clip((end - r) / .16, 0, 1) * np.clip((r - .1) / .08, 0, 1) * np.clip((back - .2) * 4, 0, 1) * (.4 + .6 * s)
        a = a + (rgb(c['color4']) - a) * np.clip(g * 2, 0, 1)[..., None]
        a = a + (rgb(c['color3']) - a) * np.clip(g * 2 - 1, 0, 1)[..., None]
    elif k == 'screw':                                   # a chromed screw or nut with or without its washer: ramp_look.py draws them all
        from ramp_look import screw_top
        a = screw_top(w, c.get('washer', 0.), c.get('recess', .36), c.get('colours'))
    elif k == 'dimples':                                 # the pyramid pattern on a lane guide's top
        n, m = c.get('n', [9, 14])
        p = np.maximum(abs((u * n) % 1 - .5), abs((v * m) % 1 - .5)) * 2
        side = np.where(abs((u * n) % 1 - .5) > abs((v * m) % 1 - .5), np.where((u * n) % 1 > .5, .55, .9), np.where((v * m) % 1 > .5, 1.5, 1.05))
        a = a * side[..., None] + (rgb(c['color2']) - a) * (np.clip(.35 - p, 0, 1) * 1.6)[..., None]
    elif k == 'speckle':                                 # textured vinyl or crackle paint
        s = rnd.normal(0, 1, (h, w))
        s = (s + np.roll(s, 1, 0) + np.roll(s, 1, 1) + np.roll(s, (1, 1), (0, 1))) / 2
        a = a + (s * c.get('spread', 14))[..., None]
    elif k == 'grain':                                   # wood
        s = np.cumsum(rnd.normal(0, 1, (h, 1)), 0)
        s = (s - s.mean()) / (s.std() + 1e-6)
        a = a + (s * c.get('spread', 9) + rnd.normal(0, 3, (h, w)))[..., None]
    return np.clip(a, 0, 255)


def atlas(J, out):
    rnd = np.random.default_rng(7)
    im, cells, x, y, row = np.zeros((SIZE, SIZE, 3)), {}, 2, 2, 0
    for n, c in sorted(((n, c) for n, c in J['cells'].items() if not n.startswith('_')), key=lambda k: -k[1]['size'][1]):
        w, h = c['size']
        if x + w + 2 > SIZE:
            x, y, row = 2, y + row + 4, 0
        a = c['picture'] if 'picture' in c else cell(c, rnd)
        im[y - 2:y + h + 2, x - 2:x + w + 2] = np.pad(a, ((2, 2), (2, 2), (0, 0)), 'edge')
        cells[n] = {'cell': [x / SIZE, y / SIZE, (x + w) / SIZE, (y + h) / SIZE], **({'map': 'top'} if c.get('map') else {}), **({'flat': True} if c.get('draw', 'flat') == 'flat' and 'picture' not in c else {})}
        x, row = x + w + 4, max(row, h)
    if y + row > SIZE:
        raise SystemExit('the cells do not fit into %d x %d' % (SIZE, SIZE))
    Image.fromarray(im.astype(np.uint8)).save(os.path.join(out, J['image'] + '.png'))
    return cells


# ---------------------------------------------------------------- pictures for VPX's own target meshes
FACES = {'hitTargetRectangleMesh': (lambda c, n: n[1] > .9 and c[1] > .15 and .53 < c[2] < 1.6), 'dropTargetT2Mesh': (lambda c, n: n[1] > .9 and c[2] > .5)}


def homography(src, dst):
    A = []
    for (x, y), (u, v) in zip(src, dst):
        A += [[x, y, 1, 0, 0, 0, -u * x, -u * y, -u], [0, 0, 0, x, y, 1, -v * x, -v * y, -v]]
    return np.linalg.svd(np.array(A))[2][-1].reshape(3, 3)


def target_image(t, root, size=256):
    V, N, uv, I = pv.builtin(t['mesh'])
    im = np.asarray(Image.open(glob.glob(os.path.join(root, t['photo']))[0]).convert('RGB'), float)
    front = [k for k, q in enumerate(I) if FACES[t['mesh']](V[q].mean(0), N[q].mean(0))]
    q = V[I[front]].reshape(-1, 3)
    x0, x1, z0, z1 = q[:, 0].min(), q[:, 0].max(), q[:, 2].min(), q[:, 2].max()
    H = homography([(0, 0), (1, 0), (1, 1), (0, 1)], t['corners'])
    m = t.get('margin', .035)
    out, have = np.tile(rgb(t['rest']), (size, size, 1)), np.zeros((size, size), bool)
    order = [k for k in range(len(I)) if k not in front] + front
    for k in order:
        a = uv[I[k]] * size
        lo, hi = np.maximum(np.floor(a.min(0) - 1).astype(int), 0), np.minimum(np.ceil(a.max(0) + 1).astype(int) + 1, size)
        D = (a[1][0] - a[0][0]) * (a[2][1] - a[0][1]) - (a[1][1] - a[0][1]) * (a[2][0] - a[0][0])
        if (hi <= lo).any() or abs(D) < 1e-6:
            continue
        X, Y = np.meshgrid(np.arange(lo[0], hi[0]) + .5, np.arange(lo[1], hi[1]) + .5)
        v = ((X - a[0][0]) * (a[2][1] - a[0][1]) - (Y - a[0][1]) * (a[2][0] - a[0][0])) / D
        u = ((a[1][0] - a[0][0]) * (Y - a[0][1]) - (a[1][1] - a[0][1]) * (X - a[0][0])) / D
        e = 1.5 / max(1., np.ptp(a, 0).max())
        ok = (v >= -e) & (u >= -e) & (u + v <= 1 + e)
        P = (1 - u - v)[..., None] * V[I[k][0]] + v[..., None] * V[I[k][1]] + u[..., None] * V[I[k][2]]
        if k in front:
            s, r = (P[..., 0] - x0) / (x1 - x0), (z1 - P[..., 2]) / (z1 - z0)
            s2, r2 = (s - m) / (1 - 2 * m), (r - m) / (1 - 2 * m)
            w = np.stack([s2, r2, np.ones_like(s2)], -1) @ H.T
            pu, pv_ = np.clip(w[..., 0] / w[..., 2], 0, im.shape[1] - 1.01), np.clip(w[..., 1] / w[..., 2], 0, im.shape[0] - 1.01)
            iu, iv = pu.astype(int), pv_.astype(int)
            fu, fv = (pu - iu)[..., None], (pv_ - iv)[..., None]
            c = (im[iv, iu] * (1 - fu) + im[iv, iu + 1] * fu) * (1 - fv) + (im[iv + 1, iu] * (1 - fu) + im[iv + 1, iu + 1] * fu) * fv
            c[(s2 < 0) | (s2 > 1) | (r2 < 0) | (r2 > 1)] = rgb(t['rest'])
        else:
            z = P[..., 2].mean()
            c = np.tile(rgb(t['tab'] if 'tab' in t and z > t.get('tab_from', 1.67) else t['rest']), (*X.shape, 1))
        out[lo[1]:hi[1], lo[0]:hi[0]][ok] = c[ok]
        have[lo[1]:hi[1], lo[0]:hi[0]] |= ok
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


# ---------------------------------------------------------------- places
class Places:
    def __init__(self, J, folder):
        spec = load(os.path.join(folder, 'spec.json'))
        self.spec, self.table, self.mirror = {p['name']: p for p in spec['parts']}, spec['table'], 'mirror' in J
        f = os.path.join(folder, 'looks-plastics.json')
        self.plates = {p['name']: p for p in load(f)['plates']} if os.path.exists(f) else {}

    def names(self, pat):
        return [n for n in self.spec if any(fnmatch.fnmatchcase(n, x) for x in pat.split(','))]

    def h(self, v):
        if isinstance(v, (int, float)):
            return float(v)
        m = re.match(r'plate:(\w+)([+-][\d.]+)?$', v)
        if m[1] not in self.plates:
            raise LookupError('looks-plastics.json has no plate %s any more' % m[1])
        return self.plates[m[1]]['height'] + float(m[2] or 0)

    def at(self, a):
        out = []
        for q in ([a] if isinstance(a, str) else a):
            if isinstance(q, str):
                k, _, n = q.partition(':')
                for name in self.names(n):
                    p = self.spec[name]
                    out.append([p['x'], p['y'], 0, p.get('rot', 0) if k == 'targets' else p['start'] if k == 'flippers' else 0])
            else:
                out.append([q[0], q[1], self.h(q[2]) if len(q) > 2 else 0., q[3] if len(q) > 3 else 0.])
        return out

    def num(self, v, p):
        """a number, or "r+4": r radius, t rubber's thickness, h height of spec part p"""
        m = re.match(r'([rth])((?:[+-](?:[\d.]+|[rth]))*)$', v) if isinstance(v, str) else None
        if not m:
            return v
        k = {'r': p.get('radius', p.get('post_r', 0)), 't': p.get('ring', p.get('thickness', 0)), 'h': p.get('height', 50)}
        return round(k[m[1]] + sum((-1 if a == '-' else 1) * (k[b] if b in k else float(b)) for a, b in re.findall(r'([+-])([\d.]+|[rth])', m[2])), 3)

    def fit(self, o, p):
        return {k: self.fit(v, p) for k, v in o.items()} if isinstance(o, dict) else [self.fit(v, p) for v in o] if isinstance(o, list) else self.num(o, p)

    def rail(self, s):
        """the outline of a thin sheet along a wall's edge, on the wall's own side of it"""
        p = self.spec[s['rail'].partition(':')[2]]
        if 'guide' in p:
            from gen_table import guide_outline
            q = guide_outline(p['guide'], float(p.get('thick', 8)))
        else:
            q = p['points']
        q, n = np.array(q, float), len(q)
        side = 1 if sum(q[i - 1][0] * q[i][1] - q[i][0] * q[i - 1][1] for i in range(n)) > 0 else -1
        a, b = s.get('from', 0), s.get('to', n)
        if isinstance(a, list):                                # places, not point numbers: they outlive a wall that gets more points
            for v in (a, b):
                if np.hypot(*(q - v).T).min() > 8:
                    raise LookupError('%s has no corner near %s any more: give the rail new ends' % (p['name'], v))
            a, b = (int(np.hypot(*(q - v).T).argmin()) for v in (a, b))
        w = q[[i % n for i in range(a, b + 1)]] if b > a else q[[i % n for i in range(a, b + n + 1)]]
        d = np.diff(w, axis=0)
        d /= np.linalg.norm(d, axis=1)[:, None]
        m = np.c_[-d[:, 1], d[:, 0]] * side                    # into the wall
        ring = a == 0 and b == n
        first, last = (m[-1], m[0]) if ring else (m[0], m[-1])
        A, B = np.vstack([first, m]), np.vstack([m, last])
        k = A + B
        k = k / np.maximum((k * B).sum(1), .5)[:, None]
        return [[round(float(x), 2) for x in v] for v in np.vstack([w, (w + k * s.get('thick', 3))[::-1]])]

    def shape(self, s):
        s = dict(s)
        if 'rail' in s:
            s['slab'] = self.rail(s)
            if self.mirror:
                s['cell'] = rail_cell(s)
            for k in ('rail', 'from', 'to', 'thick', 'base', 'strength'):
                s.pop(k, None)
        if 'ring' in s:
            g = s.pop('ring')
            c = g['out'] - g['tube']
            s.update(lathe=[[round(c + g['tube'] * math.cos(math.radians(a)), 2), round(g['h'] + g.get('high', g['tube']) * math.sin(math.radians(a)), 2)] for a in range(-125, 126, 25)], cell=g.get('cell', 'rubber'), seg=g.get('seg', 24))
        if 'spring' in s:                                      # [x, y0, y1, h] along the table: `tight` turns together, then `pitch` from turn to turn
            x, y0, y1, h = s.pop('spring')
            R, p, q, n = s.pop('R'), s.pop('pitch'), [], s.pop('tight', 0) * 12
            y = y0
            while y <= y1:
                a = 2 * math.pi * len(q) / 12
                q.append([round(x + R * math.cos(a), 2), round(y, 2), round(h + R * math.sin(a), 2)])
                y += (2.05 * s['r'] if len(q) < n else p) / 12
            s['tube'] = q
        if isinstance(s.get('band'), str):
            k, _, n = s['band'].partition(':')
            s['band'] = [list(q) for q in (self.spec[n]['posts'] if k == 'band' else self.spec[n]['points'])]
        if isinstance(s.get('slab'), str):
            s['slab'] = [list(q) for q in self.spec[s['slab'].partition(':')[2]]['points']]
        if isinstance(s.get('print'), str):                  # the outline of a plate; its picture is laid by table position
            s['print'] = [list(q[:2]) for q in self.plates[s['print'].partition(':')[2]]['outline']]
            s['size'] = [self.table['width'], self.table['height']]
        if 'h' in s:
            s['h'] = [self.h(x) for x in s['h']] if isinstance(s['h'], list) else self.h(s['h'])
        return s


def rail_cell(s):
    """the picture of one rail; a wall can carry several (from other corners, or of other heights)"""
    return 'mirror:' + s['rail'].partition(':')[2] + (':%g,%g' % tuple(s['from']) if isinstance(s.get('from'), list) else '')


def mirrors(J, folder):
    """a picture for every rail: what the player sees mirrored in its face. Into the JSON's cells; Places.shape gives the rail its name"""
    g, P = J['mirror'], Places(J, folder)
    ph = load(os.path.join(folder, 'looks-plastics.json'))['photos'][g['photo']]
    M, eye = np.array(ph['P'], float), np.array(g['eye'], float)
    im = Image.open(os.path.join(J['root'], ph['file'])).convert('RGB').filter(ImageFilter.GaussianBlur(g.get('blur', 5)))
    im = (np.asarray(im, float) / 255) ** 2.2
    base, plain, rnd = (rgb(g['base']) / 255) ** 2.2, (rgb(J['cells']['brushed']['color']) / 255) ** 2.2, np.random.default_rng(11)
    for s in [i['shape'] for m in J['meshes'] for i in m['items'] if 'rail' in i.get('shape', {})]:
        q = np.array(P.rail(s))
        if sum(q[i - 1][0] * q[i][1] - q[i][0] * q[i - 1][1] for i in range(len(q))) < 0:
            q = q[::-1]                                        # as hardware_mesh.py's slab runs round it
        d = np.roll(q, -1, 0) - q
        L = np.r_[0, np.cumsum(np.linalg.norm(d, axis=1))]
        w, h = int(np.clip(L[-1] / 7, 24, 250)), 16
        u = (np.arange(w) + .5) / w * L[-1]
        k = np.clip(np.searchsorted(L, u, 'right') - 1, 0, len(q) - 1)
        d = d / np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]
        z0, z1 = (P.h(v) for v in s['h'])
        z = z1 - (np.arange(h) + .5) / h * (z1 - z0)
        X = np.concatenate([np.tile(q[k] + d[k] * (u - L[k])[:, None], (h, 1, 1)), np.tile(z[:, None, None], (1, w, 1))], -1)
        n = np.c_[d[k][:, 1], -d[k][:, 0], np.zeros(w)]
        v = X - eye
        f = (v * n).sum(-1)[..., None]
        r = v - 2 * f * n
        F = X + r * (X[..., 2:] / np.maximum(-r[..., 2:], 1e-6))
        c = np.stack([F[..., 0], F[..., 1], np.ones((h, w))], -1) @ M[:, :3].T
        i = np.clip((c[..., :2] / c[..., 2:]).round().astype(int), 0, [im.shape[1] - 1, im.shape[0] - 1])
        a = np.where(f < 0, ((rgb(s['base']) / 255) ** 2.2 if 'base' in s else base) + s.get('strength', g['strength']) * im[i[..., 1], i[..., 0]], plain) ** (1 / 2.2) * 255
        J['cells'][rail_cell(s)] = {'size': [w, h], 'picture': np.clip(a + rnd.normal(0, 3, (h, 1, 1)), 0, 255)}


def jobs(J, folder, cells):
    P, out = Places(J, folder), []
    for m in J['meshes']:
        items = []
        for it in m['items']:
            it = {k: v for k, v in it.items() if not k.startswith('_')}
            if 'fit' in it:
                for n in P.names(it['fit']):
                    p = P.spec[n]
                    for sh in (J['kit'][it['kit']] if 'kit' in it else [it['shape']]):
                        sh = {k: v.replace('@', n) if isinstance(v, str) else v for k, v in sh.items()}         # "band:@": the part's own posts
                        items.append({'shape': P.shape(P.fit(sh, p)), 'at': [[p['x'], p['y'], 0]] if 'x' in p else [[0, 0, 0]]})
                continue
            if 'at' in it:
                it['at'] = P.at(it['at'])
            if 'shape' in it:
                it['shape'] = P.shape(it['shape'])
            items.append(it)
        out.append({'name': m['name'], 'items': items, 'smooth': m.get('smooth', 40), 'pivot': m.get('pivot', [0, 0, 0])})
    return {'cells': cells, 'kit': J['kit'], 'meshes': out}


def ready_folder(J, folder):
    """the folder with this JSON's pictures and meshes, made now if these numbers have none yet"""
    use = {k: J[k] for k in ('image', 'cells', 'kit', 'meshes', 'mirror', 'targets') if k in J}
    pics = [glob.glob(os.path.join(J['root'], {**J['targets'].get('_all', {}), **t}['photo']))[0] for n, t in sorted(J['targets'].items()) if not n.startswith('_')]
    if 'mirror' in J:
        ph = load(os.path.join(folder, 'looks-plastics.json'))['photos'][J['mirror']['photo']]
        use['through'] = ph['P']
        pics.append(os.path.join(J['root'], ph['file']))
    k = ready.key([use, J['targets'].get('_all'), jobs(J, folder, {})], pics, ('hardware_look.py', 'hardware_mesh.py'))
    return ready.get(ready.folder(J['root'], J['out'], J['image'], k), lambda new: build(copy.deepcopy(J), folder, new))


def build(J, folder, out):
    """every picture and mesh into the folder out"""
    if 'mirror' in J:
        mirrors(J, folder)
    job = jobs(J, folder, atlas(J, out))
    for n, t in J['targets'].items():
        if not n.startswith('_'):
            target_image({**J['targets']['_all'], **t}, J['root']).save(os.path.join(out, n + '.png'))
    f = os.path.join(out, 'job.json')
    save(f, job)
    b = os.path.join(J['root'], J['blender']) if not os.path.isabs(J['blender']) else J['blender']
    r = subprocess.run([b, '--background', '--factory-startup', '--threads', '4', '--python-exit-code', '1', '--python', os.path.join(HERE, 'hardware_mesh.py'), '--', f, out],
                       capture_output=True, text=True, timeout=600)
    print('\n'.join(x for x in r.stdout.splitlines() if x.startswith('MESH')))
    if r.returncode or 'Error' in r.stderr:
        raise SystemExit(r.stdout[-1500:] + r.stderr[-3000:])


# ---------------------------------------------------------------- into the pack
def primitive(name, group, **k):
    p = {'$type': 'primitive', 'ui_locked': True, 'ui_visible': True, 'legacy_layer': 0, 'named_layer': group, 'part_group': group, 'add_blend': False, 'collidable': False,
         'color': 16777215, 'collision_reduction_factor': 0.0, 'disable_lighting_below': 1.0, 'disable_lighting_top': 0.0, 'display_texture': False, 'draw_textures_inside': False,
         'backfaces_enabled': False, 'ui_edge_factor': 0.25, 'elasticity': 0.3, 'elasticity_falloff': 0.0, 'alpha': 100.0, 'hitEvent': False, 'image': '', 'toy': True, 'lightmap': '',
         'mesh_file': '', 'physics_material': '', 'material': '', 'normal_map': '', 'object_space_normal_map': False, 'overwrite_physics': True, 'depth_bias': 0.0,
         'reflection_enabled': True, 'reflection_probe': '', 'refraction_probe': '', 'friction': 0.3, 'scatter': 0.0, 'reflection_strength': 1.0, 'refraction_thickness': 10.0,
         **{'prim_%s_%s' % (a, b): 0.0 for a in ('rot1', 'trans', 'rot2') for b in 'xyz'}, 'side_color': 9868950, 'sides': 4, 'state_src_link': '', 'static_rendering': True,
         'threshold': 2.0, 'visible': True, 'use_mesh': True, 'position': {'x': 0.0, 'y': 0.0, 'z': 0.0, 'w': 0.0}, 'size': {'x': 1.0, 'y': 1.0, 'z': 1.0, 'w': 0.0},
         'use_depth_mask': True, 'mesh': 'meshes/%s.glb' % name}
    bad = set(k) - set(p)
    if bad:
        raise SystemExit('%s: unknown %s' % (name, sorted(bad)))
    p.update(k)
    return p


def lamp_part(parts, n):
    """the light part of a lamp number: L184, or L171_2 for a further bulb"""
    k = 'L%s' % n
    return k if k in parts else next((x for x in sorted(parts) if x.startswith(k + '_')), '')


def put(J, folder, pack, group):
    """writes images, materials, meshes and parts into the pack; returns the new part names and what it changed"""
    P = Places(J, folder)
    files = {os.path.splitext(os.path.basename(f))[0]: f for f in glob.glob(os.path.join(pack, 'parts', '*.json'))}
    done = {'parts': [], 'images': [], 'changed': {}, 'missing': []}
    try:
        src = ready_folder(J, folder)
    except LookupError as e:                               # the spec lost a wall or a post that a mesh is cut from
        done['missing'].append(str(e))
        return done

    def image(n):
        if n not in done['images']:
            shutil.copy(os.path.join(src, n + '.png'), os.path.join(pack, 'images', n + '.png'))
            w, h = Image.open(os.path.join(src, n + '.png')).size
            save(os.path.join(pack, 'images', n + '.json'), {'$type': 'image', 'import_path': n + '.png', 'width': w, 'height': h, 'alpha_test': -1.0, 'opaque': True})
            done['images'].append(n)
        return n
    base = {'$type': 'material', 'type': 0, 'wrap_lighting': 0.0, 'roughness': 0.6, 'glossy_image_lerp': 0.43, 'thickness': 0.05, 'edge': 1.0, 'edge_alpha': 1.0, 'opacity': 1.0,
            'base_color': 16777215, 'glossy_color': 0, 'clearcoat_color': 0, 'refraction_tint': 16777215, 'is_opacity_active': False, 'elasticity': 0.0,
            'elasticity_falloff': 0.0, 'friction': 0.0, 'scatter_angle': 0.0}
    for n, m in J['materials'].items():
        if not n.startswith('_'):
            m = {k: colorref(v) if isinstance(v, str) and v.startswith('#') else v for k, v in m.items() if not k.startswith('_')}
            save(os.path.join(pack, 'materials', n + '.json'), {**base, **m})
    for m in J['meshes']:
        places = P.at(m['for']) if 'for' in m else [[0, 0, 0, 0]]
        for i, (x, y, h, turn) in enumerate(places):
            name = m['name'] + (str(i + 1) if 'for' in m else '')
            os.makedirs(os.path.join(pack, 'meshes'), exist_ok=True)
            shutil.copy(os.path.join(src, m['name'] + '.glb'), os.path.join(pack, 'meshes', name + '.glb'))
            pv_ = m.get('pivot', [0, 0, 0])
            k = {a: b for a, b in m.items() if a not in ('name', 'items', 'for', 'pivot', 'smooth', 'lamp', 'image', 'by_script') and not a.startswith('_')}
            lamp = m['lamp'][i] if isinstance(m.get('lamp'), list) else m.get('lamp')
            if lamp is not None:
                k['lightmap'] = lamp_part(files, lamp)
                if not k['lightmap']:
                    done['missing'].append('%s: no light for lamp %s' % (name, lamp))
            img = m.get('image', J['image'])
            p = primitive(name, group, image=image(img) if not img.startswith('=') else img[1:], **k)
            p['position'].update(x=float(x + pv_[0]), y=float(y + pv_[1]), z=float(h + pv_[2]))
            p['prim_rot1_z' if m.get('by_script') else 'prim_rot2_z'] = float(turn)        # RotZ: the script turns it further
            save(os.path.join(pack, 'parts', name + '.json'), p)
            done['parts'].append(name)
    for m in J.get('moves', []):                               # a bat that stands in for a flipper has the outline the ball meets
        if 'flipper' in m and m['flipper'] in files:
            p = load(files[m['flipper']])
            for s in [s for x in J['meshes'] if m['bat'].startswith(x['name']) for i in x['items'] for s in (J['kit'][i['kit']] if 'kit' in i else [i['shape']]) if 'bat' in s]:
                if max(abs(a - b) for a, b in zip(s['bat'], (p['base_radius'], p['end_radius'], p['flipper_radius_max']))) > .05:
                    done['missing'].append('%s is not the shape of %s (%.2f, %.2f, %.2f)' % (m['bat'], m['flipper'], p['base_radius'], p['end_radius'], p['flipper_radius_max']))
    for pat, ch in J['parts'].items():
        if pat.startswith('_'):
            continue
        hit = [n for n in files if any(fnmatch.fnmatchcase(n, x) for x in pat.split(','))]
        if not hit:
            done['missing'].append('no part named ' + pat)
        for n in hit:
            p = load(files[n])
            for k, v in ch.items():
                if k.startswith('_'):
                    continue
                if k not in p:
                    raise SystemExit('%s (%s) has no %r' % (n, p['$type'], k))
                p[k] = image(v[1:]) if isinstance(v, str) and v.startswith('@') else v
            save(files[n], p)
            done['changed'].setdefault(pat, []).append(n)
    return done


def ticks(path):
    """does this file need the looks timer?"""
    return any('sling' in m or 'flap' in m for m in load(path).get('moves', []))


def script(path, text, tick):
    """the table script with the moving hardware in it ("moves"). It only follows what play does: no part of play reads it.
      {"bumper": name, "ring": mesh, "times": f}          the ring goes down with the bumper's own (hidden) ring
      {"sling": wall, "rest": mesh, "hit": mesh, "ms": n}  the stretched rubber with the arm shows for n ms after a kick. `tick` gets the line that
                                                           ends it, for the looks timer: a mesh has no timer of its own, and core.vbs's
                                                           queue (50 places, steps of 40 ms) belongs to play
      {"flap": wall, "mesh": mesh, "hinge": [x, y], "long": l, "rest": [[distance, degrees], ...], "back": d}  a one-way spring flap, held at its lower
                                                           end: while the wall lets a ball through (not collidable) the mesh turns to the left,
                                                           just as far as that ball needs, and springs back d degrees every 20 ms. "rest": where
                                                           the flap lies at rest, seen from the hinge, in degrees right of straight up the table
      {"flipper": name, "bat": mesh}                       the bat stands as the (hidden) flipper does, in the same frame
    check_play_same.py knows these lines: change both together"""
    out = []
    for m in load(path).get('moves', []):
        if 'bumper' in m:
            n = m['bumper']
            if re.search(r'(?im)^\s*Sub\s+%s_Animate\b' % n, text):
                raise SystemExit('the script has its own %s_Animate' % n)
            out.append('Sub %s_Animate : %s.TransZ = %s.CurrentRingOffset * %g : End Sub' % (n, m['ring'], n, m['times']))
        elif 'flipper' in m:
            n = m['flipper']
            if re.search(r'(?im)^\s*Sub\s+%s_Animate\b' % n, text):
                raise SystemExit('the script has its own %s_Animate' % n)
            out.append('Sub %s_Animate : %s.RotZ = %s.CurrentAngle : End Sub' % (n, m['bat'], n))
        elif 'sling' in m:
            n = m['sling']
            text, k = re.subn(r'(?im)^(\s*Sub\s+%s_Slingshot\s*(?:\(\s*\))?)[ \t]*:?[ \t]*' % n, lambda q: '%s : HwSling_%s : ' % (q[1].rstrip(), n), text, count=1)
            if not k:
                raise SystemExit('the script has no %s_Slingshot' % n)
            a, b = m['rest'], m['hit']
            out += ['Dim HwBack_%s : HwBack_%s = 0' % (n, n), 'Sub HwSling_%s : %s.Visible = False : %s.Visible = True : HwBack_%s = GameTime + %d : End Sub' % (n, a, b, n, m['ms'])]
            tick.append('If HwBack_%s > 0 Then If GameTime >= HwBack_%s Then HwBack_%s = 0 : %s.Visible = False : %s.Visible = True' % (n, n, n, b, a))
        elif 'flap' in m:
            n, (x, y), rest = m['flap'], m['hinge'], m['rest']
            if len(rest) != 2:
                raise SystemExit('moves: %s: "rest" takes two places' % n)
            (d0, a0), (d1, a1) = rest
            out += ['Dim HwFlapA_%s : HwFlapA_%s = 0' % (n, n), 'Sub HwFlap_%s' % n, '\tDim b, d, t, a : a = 0',
                    '\tIf Not %s.Collidable Then' % n, '\t\tFor Each b In GetBalls',
                    '\t\t\tIf b.Z < 60 And b.Y < %g And b.Y > %g And b.X > %g + (%g - b.Y) * 0.05 Then' % (y - 5, y - m['long'] - 40, x, y),
                    '\t\t\t\td = Sqr((b.X - %g) ^ 2 + (b.Y - %g) ^ 2)' % (x, y),
                    '\t\t\t\tt = Atn((b.X - %g) / (%g - b.Y))' % (x, y),
                    "\t\t\t\tIf d <= b.Radius + 1 Then   ' beside the hinge: not in its way yet", '\t\t\t\t\tt = 9',
                    '\t\t\t\tElseIf d ^ 2 < %g + b.Radius ^ 2 Then   \' the line from the hinge that touches the ball\'s left side' % m['long'] ** 2,
                    '\t\t\t\t\td = Sqr(d ^ 2 - b.Radius ^ 2) : t = t - Atn(b.Radius / d)',
                    "\t\t\t\tElseIf d < %g + b.Radius Then   ' the tip still lies against it" % m['long'],
                    '\t\t\t\t\td = (d ^ 2 + %g - b.Radius ^ 2) / (2 * d * %g) : t = t - 2 * Atn(Sqr((1 - d) / (1 + d))) : d = %g' % (m['long'] ** 2, m['long'], m['long']),
                    '\t\t\t\tElse', '\t\t\t\t\tt = 9', '\t\t\t\tEnd If',
                    '\t\t\t\td = BldFlapRest(d, %g, %g, %g, %g) - t * 57.29578 + 0.4' % (d0, a0, d1, a1),
                    '\t\t\t\tIf d > a Then a = d', '\t\t\tEnd If', '\t\tNext', '\tEnd If',
                    '\tIf a > %g Then a = %g' % (m['most'], m['most']), '\tIf a < HwFlapA_%s - %g Then a = HwFlapA_%s - %g' % (n, m['back'], n, m['back']),
                    '\tHwFlapA_%s = a : %s.RotZ = -a' % (n, m['mesh']), 'End Sub',
                    'Function BldFlapRest(d, d0, a0, d1, a1)', '\tBldFlapRest = a0', '\tIf d > d0 Then BldFlapRest = a0 + (d - d0) * (a1 - a0) / (d1 - d0)', 'End Function']
            tick.append('HwFlap_%s' % n)
        else:
            raise SystemExit('moves: what is %s' % m)
    return text.rstrip('\n') + '\n\n' + "' looks: small hardware that moves with play. Follows it, changes nothing in it\n" + '\n'.join(out) + '\n' if out else text


def make(spec_path, work_dir, out_dir, group):
    """all of the title's looks-hardware*.json files"""
    folder, r = os.path.dirname(os.path.abspath(spec_path)), {'parts': [], 'images': [], 'changed': {}, 'missing': []}
    for f in sorted(glob.glob(os.path.join(folder, 'looks-hardware*.json'))):
        for k, v in put(load(f), folder, out_dir, group).items():
            r[k] = {**r[k], **v} if isinstance(v, dict) else r[k] + v
    return r


def compare(J, folder, pack, only):
    """compare-<view>-<photo>.png into the out folder: the photo, and the pack drawn from the same camera"""
    photos, work = {**load(os.path.join(folder, 'looks-plastics.json'))['photos'], **J.get('photos', {})}, J['root']
    P = pv.load_pack(pack)
    for n, v in J['views'].items():
        if n.startswith('_') or only and n not in only:
            continue
        items = pv.items_of(P, v.get('only', ''), v.get('hide', J['views'].get('_hide', '')), v.get('lit', False))
        for ph in v.get('photos', ['le', 'premium']):
            a, b = pv.view(P, photos[ph], v['box'], items, work, v.get('scale', 1.5), v.get('height', 60))
            g = os.path.join(J['root'], J['out'], 'compare-%s-%s.png' % (n, ph))
            os.makedirs(os.path.dirname(g), exist_ok=True)
            Image.fromarray((np.clip(np.hstack([a, np.ones((len(a), 6, 3)), b]), 0, 1) * 255).astype(np.uint8)).save(g)
            print(g)


def main(a):
    if a[0] == 'compare':
        compare(load(a[1]), os.path.dirname(os.path.abspath(a[1])), a[2], a[3:])
    elif a[0] == 'build':
        print(ready_folder(load(a[1]), os.path.dirname(os.path.abspath(a[1]))))
    elif a[0] == 'put':
        J, folder = load(a[1]), os.path.dirname(os.path.abspath(a[1]))
        r = put(J, folder, a[2], 'Layout')
        t = load(os.path.join(a[2], 'table.json'))
        t['parts'] += [n for n in r['parts'] if n not in t['parts']]
        t['materials'] = sorted(set(t['materials']) | {n for n in J['materials'] if not n.startswith('_')})
        t['images'] = t['images'] + [n for n in r['images'] if n not in t['images']] if 'images' in t else t.get('images')
        save(os.path.join(a[2], 'table.json'), {k: v for k, v in t.items() if v is not None})
        print('%d new parts, %d images, changed: %s' % (len(r['parts']), len(r['images']), ', '.join('%s (%d)' % (k, len(v)) for k, v in r['changed'].items())))
        for m in r['missing']:
            print('MISSING', m)
    else:
        raise SystemExit(__doc__)


if __name__ == '__main__':
    main(sys.argv[1:])
