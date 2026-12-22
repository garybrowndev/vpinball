"""A picture of ramp_look.py's parts without VPX, from a photo's own camera, beside that photo.

    python -I -X utf8 ramp_view.py <spec.json> <work folder> <template pack> <out.jpg> <photo> <x0,y0,x1,y1> [--scale 0.7] [--ball x,y[,x,y ...]]
                                   [--playfield <image>] [--table] [--no-clear]
    python -I -X utf8 ramp_view.py <spec.json> <work folder> <template pack> --lamps <photo|player>     which lamps the parts cover

The photo "player" is the player's own Legacy view instead (legacy_view.py must be beside this script; its box is in screen pixels, upright);
there is no photo beside it then. The box is in photo pixels. --ball puts balls on the spec's ramp floors. --table adds nothing but the render (no photo).
What is VPX's own (src/shaders/bgfx/material.sh, fs_basic.sc): the surroundings picture (table.json env_image, its scale), alpha = image alpha x opacity,
raised toward the edge by GeometricOpacity, clearcoat by Fresnel, source-alpha blending, opaque parts first, clear parts by the height of
their position, clear parts don't write depth. What is not: shadows, lamps, reflections of other parts, tone mapping, the two scene lights
(a plain fill light instead). It is for places, shapes and how much a clear part hides, not for the final brightness.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image

import ramp_look as rl


def read_hdr(p):
    """a Radiance .hdr picture, linear light"""
    b = open(p, 'rb').read()
    i = b.index(b'\n\n') + 2
    j = b.index(b'\n', i)
    d = b[i:j].split()
    h, w = int(d[1]), int(d[3])
    a, k, out = np.frombuffer(b, np.uint8, offset=j + 1), 0, np.zeros((h, w, 4), np.uint8)
    if a[0] != 2 or a[1] != 2:
        out = a[:h * w * 4].reshape(h, w, 4)
    else:
        for y in range(h):
            k += 4
            for c in range(4):
                x = 0
                while x < w:
                    n = int(a[k])
                    if n > 128:
                        out[y, x:x + n - 128, c] = a[k + 1]
                        x, k = x + n - 128, k + 2
                    else:
                        out[y, x:x + n, c] = a[k + 1:k + 1 + n]
                        x, k = x + n, k + 1 + n
    return out[..., :3] * np.exp2(out[..., 3:].astype(float) - 136)


class Sky:
    def __init__(self, template):
        t = rl.load(os.path.join(template, 'table.json'))
        im = read_hdr(os.path.join(template, 'images', t['env_image'] + '.hdr'))
        f = max(1, im.shape[0] // 64)
        h, w = im.shape[0] // f * f, im.shape[1] // f * f
        self.e = im[:h, :w].reshape(h // f, f, w // f, f, 3).mean((1, 3)) * t['env_emission_scale']
        # what a dull surface gets: the cosine-weighted mean, for 9 x 18 directions
        n, m = self.e.shape[:2]
        th, ph = (np.arange(n) + .5) / n * np.pi, ((np.arange(m) + .5) / m - .5) * 2 * np.pi
        D = np.dstack([np.outer(np.sin(th), np.cos(ph)), np.outer(np.sin(th), np.sin(ph)), np.outer(np.cos(th), np.ones(m))]).reshape(-1, 3)
        W = np.repeat(np.sin(th), m)
        q = np.array([[a, b] for a in np.linspace(0, np.pi, 9) for b in np.linspace(-np.pi, np.pi, 17)])
        Q = np.c_[np.sin(q[:, 0]) * np.cos(q[:, 1]), np.sin(q[:, 0]) * np.sin(q[:, 1]), np.cos(q[:, 0])]
        c = np.maximum(Q @ D.T, 0) * W
        self.d = (c @ self.e.reshape(-1, 3) / c.sum(1)[:, None]).reshape(9, 17, 3)

    def look(self, a, r):
        """r: directions in VPX space (z down is the table; the shader's z is up here)"""
        u = np.arctan2(r[..., 1], r[..., 0]) / (2 * np.pi) + .5
        v = np.arccos(np.clip(r[..., 2], -1, 1)) / np.pi
        return a[np.clip((v * a.shape[0]).astype(int), 0, a.shape[0] - 1), np.clip((u * a.shape[1]).astype(int), 0, a.shape[1] - 1)]

    def dull(self, n):
        u = np.arctan2(n[..., 1], n[..., 0]) / (2 * np.pi) + .5
        v = np.arccos(np.clip(n[..., 2], -1, 1)) / np.pi
        return self.d[np.round(v * 8).astype(int), np.round(u * 16).astype(int)]


FILL = .55      # the fill light in place of the two scene lights


def vpx_colour(c):
    return rl.lin([c & 255, c >> 8 & 255, c >> 16 & 255]) if isinstance(c, int) else np.array(c)


def shade(sky, mat, tex, N, V):
    """colour and alpha as fs_basic.sc makes them; tex: rgba 0..1 linear"""
    nv = (N * V).sum(-1)
    N = np.where(nv[..., None] < 0, -N, N)
    nv = np.minimum(np.abs(nv), 1)
    base, a = vpx_colour(mat['base_color']) * tex[..., :3], tex[..., 3] * (mat['opacity'] if mat['is_opacity_active'] else 1)
    R = 2 * nv[..., None] * N - V
    env = sky.look(sky.e, R)
    f = (1 - nv[..., None]) ** 5
    if mat['type'] == 1:
        rough = np.clip(1 - mat['roughness'], 0, 1)
        col = (base + (mat['edge'] - base) * f * .4) * (env * (1 - rough) + sky.dull(R) * rough + FILL * .4)
    else:
        col = base * (sky.dull(N) + FILL * np.clip(N[..., 2:], .25, 1))
    sp = vpx_colour(mat['clearcoat_color']) * .08
    if sp.max() > 0:
        w = sp + (mat['edge'] - sp) * f
        col = col * (1 - w) + env * w
    if mat['is_opacity_active']:
        t = mat['thickness']
        a = np.where(a < 1, a + (1 - a) * mat['edge_alpha'] * (1 - nv / (nv * (1 - t) + t)), a)
    return col, a


class Photo:
    """a photo's camera"""

    def __init__(self, cam):
        self.see, self.eye, self.cam = cam.see, cam.eye(), cam

    def dirs(self, u, v):
        q = self.cam.q
        return np.dstack([(u - q[7]) / q[0], (v - q[8]) / q[0], np.ones_like(u)]) @ self.cam.R * [1, 1, -1]


class Player:
    """the player's Legacy view as a camera. VPX leans the table (layback) before it looks at it; as a picture that is the same as a
    camera at the point where all lines of sight meet, which is what eye is"""

    def __init__(self, spec):
        import math

        import legacy_view
        self.v = legacy_view.View(spec)
        self.A = self.v.mat[:3, :3]
        self.eye = -self.v.mat[3, :3] @ np.linalg.inv(self.A)
        self.t = math.tan(.5 * math.radians(self.v.v['fov']))
        self.turn = int(round(self.v.v['rotation'] / 90)) % 4

    def see(self, p):
        p = np.asarray(p, float)
        r = self.v.project(p.reshape(-1, 3))
        return r[:, :2].reshape(*p.shape[:-1], 2), r[:, 2].reshape(p.shape[:-1])

    def dirs(self, u, v):
        W, H = self.v.W, self.v.H
        x, y = {0: (u, v), 1: (W - v, u), 2: (W - u, H - v), 3: (v, H - u)}[self.turn]
        q = np.dstack([(2 * x / W - 1) * self.t * self.v.aspect, (1 - 2 * y / H) * self.t, np.ones_like(u)])
        return q @ np.linalg.inv(self.A)


class View:
    def __init__(self, cam, box, scale, sky):
        self.cam, self.k, self.o, self.sky = cam, scale, np.array(box[:2], float), sky
        self.w, self.h = int((box[2] - box[0]) * scale), int((box[3] - box[1]) * scale)
        self.eye = cam.eye
        self.z = np.full((self.h, self.w), np.inf)
        self.c = np.zeros((self.h, self.w, 3))
        self.cover = np.zeros((self.h, self.w))      # how much a clear part hides what is behind it

    def rays(self, x0, y0, x1, y1):
        u, v = np.meshgrid((np.arange(x0, x1) + .5) / self.k + self.o[0], (np.arange(y0, y1) + .5) / self.k + self.o[1])
        d = self.cam.dirs(u, v)
        return d / np.linalg.norm(d, axis=-1)[..., None]

    def floor(self, im, size):
        d = self.rays(0, 0, self.w, self.h)
        t = -self.eye[2] / d[..., 2]
        p = self.eye + d * t[..., None]
        uv = p[..., :2] / size * [im.shape[1], im.shape[0]]
        on = (p[..., 0] > 0) & (p[..., 0] < size[0]) & (p[..., 1] > 0) & (p[..., 1] < size[1])
        n = np.array([0, 0, 1.])
        self.c = np.where(on[..., None], rl.lin(rl.sample(im, uv)) * vpx_colour(0xb4b4b4) * (self.sky.dull(n) + FILL), .02)
        self.z = self.cam.see(p)[1]

    def mesh(self, V, N, UV, T, tex, mat):
        clear = mat['is_opacity_active']
        uv, z = self.cam.see(V)
        p = (uv - self.o) * self.k
        t3 = p[T]
        lo, hi = np.floor(t3.min(1)).astype(int), np.ceil(t3.max(1)).astype(int) + 1
        lo, hi = np.maximum(lo, 0), np.minimum(hi, [self.w, self.h])
        ar = (t3[:, 1, 0] - t3[:, 0, 0]) * (t3[:, 2, 1] - t3[:, 0, 1]) - (t3[:, 1, 1] - t3[:, 0, 1]) * (t3[:, 2, 0] - t3[:, 0, 0])
        iz = 1 / z
        for i in np.where((lo < hi).all(1) & (np.abs(ar) > 1e-6))[0]:
            x0, y0, x1, y1 = *lo[i], *hi[i]
            X, Y = np.arange(x0, x1) + .5, (np.arange(y0, y1) + .5)[:, None]
            a, b, c = t3[i]
            w1 = ((X - a[0]) * (c[1] - a[1]) - (Y - a[1]) * (c[0] - a[0])) / ar[i]
            w2 = ((b[0] - a[0]) * (Y - a[1]) - (b[1] - a[1]) * (X - a[0])) / ar[i]
            w0 = 1 - w1 - w2
            m = (w0 >= 0) & (w1 >= 0) & (w2 >= 0)
            if not m.any():
                continue
            j = T[i]
            q = np.stack([w0[m] * iz[j[0]], w1[m] * iz[j[1]], w2[m] * iz[j[2]]], 1)
            d = 1 / q.sum(1)
            Z = self.z[y0:y1, x0:x1]
            ok = d < Z[m]
            if not ok.any():
                continue
            q, d = q[ok] * d[ok, None], d[ok]
            n, u, pos = q @ N[j], q @ UV[j], q @ V[j]
            n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]
            view = self.eye - pos
            view /= np.linalg.norm(view, axis=1)[:, None]
            if not clear and ((n * view).sum(1) < 0).mean() > .5:
                continue                                            # a back face: culled
            col, al = shade(self.sky, mat, tex(u), n, view)
            r, s = np.nonzero(m)
            r, s = r[ok] + y0, s[ok] + x0
            if clear:
                self.c[r, s] = col * al[:, None] + self.c[r, s] * (1 - al[:, None])
                self.cover[r, s] = 1 - (1 - self.cover[r, s]) * (1 - al)
            else:
                self.c[r, s] = col
                self.z[r, s] = d

    def ball(self, x, y, h, r=25.):
        """a steel ball; returns the pixels it covers"""
        c = np.array([x, y, h])
        p = (self.cam.see(c)[0] - self.o) * self.k
        s = np.abs((self.cam.see(c + np.vstack([np.eye(3), -np.eye(3)]) * r * 1.3)[0] - self.o) * self.k - p).max() + 3
        x0, y0, x1, y1 = max(int(p[0] - s), 0), max(int(p[1] - s), 0), min(int(p[0] + s) + 1, self.w), min(int(p[1] + s) + 1, self.h)
        d = self.rays(x0, y0, x1, y1)
        b = (d * (c - self.eye)).sum(-1)
        q = b * b - ((c - self.eye) ** 2).sum() + r * r
        t = b - np.sqrt(np.maximum(q, 0))
        P = self.eye + d * t[..., None]
        z = self.cam.see(P)[1]
        m = (q > 0) & (z < self.z[y0:y1, x0:x1])
        n = (P - c) / r
        R = d - 2 * (d * n).sum(-1)[..., None] * n
        self.c[y0:y1, x0:x1][m] = (self.sky.look(self.sky.e, R) * .75 + .03)[m]
        self.z[y0:y1, x0:x1][m] = z[m]
        full = np.zeros((self.h, self.w), bool)
        full[y0:y1, x0:x1] = m
        return full

    def picture(self, gain=1.):
        return Image.fromarray(rl.srgb(self.c * gain).round().astype(np.uint8))


def texture(im):
    if im is None:
        return lambda u: np.ones((len(u), 4))
    a = np.asarray(im.convert('RGBA'), float)
    a = np.dstack([rl.lin(a[..., :3]), a[..., 3] / 255])
    return lambda u: a[((u[:, 1] % 1) * a.shape[0]).astype(int) % a.shape[0], ((u[:, 0] % 1) * a.shape[1]).astype(int) % a.shape[1]] if len(u) else np.zeros((0, 4))


_cache = {}


def scene(L, work, template, view, playfield, size, balls=(), clear=True, only=None):
    """draws everything; returns the ball masks with the picture before the clear parts were laid over them"""
    if playfield:
        view.floor(np.asarray(Image.open(playfield).convert('RGB')), size)
    tm = os.path.join(template, 'materials')
    mats = {n: {**rl.MATERIAL, **m} for n, m in L.d['materials'].items()}
    todo = []
    for me in L.d['meshes']:
        if only and me['name'] not in only:
            continue
        m = mats.get(me['material']) or rl.load(os.path.join(tm, me['material'] + '.json'))
        if me['name'] not in _cache:
            _cache[me['name']] = (rl.build(L, me), texture(rl.image(L, work, me['image']) if me.get('image') else None))
        g, tex = _cache[me['name']]
        todo.append((m['is_opacity_active'], me.get('sort_h', (g[0][:, 2].min() + g[0][:, 2].max()) / 2), me['name'], g, tex, m))
    for c, _, n, g, tex, m in todo:
        if not c:
            view.mesh(*g, tex, m)
    masks = [view.ball(*b) for b in balls]
    before = view.c.copy()
    for c, _, n, g, tex, m in sorted((t for t in todo if t[0]), key=lambda t: t[1]):
        if clear:
            view.mesh(*g, tex, m)
    return masks, before


def lamps(spec, L, folder, work, template, name):
    """for every lamp of the lights file: how much of it solid parts hide, and how much light clear parts take, seen from a camera"""
    cam = Player(spec) if name == 'player' else Photo(L.cams[name])
    w, h = (2160, 3840) if name == 'player' else rl.photo(L, work, name).shape[1::-1]
    v = View(cam, (0, 0, w, h), .4, Sky(template))
    v.z[:] = 1e9
    scene(L, work, template, v, None, None)
    over = L.d.get('lamps', {})
    hit = []
    for e in rl.load(os.path.join(folder, spec['table']['lights_file']))['lamps']:
        x = e[4] if len(e) > 4 else {}
        if e[3] in ('gi', 'flood'):
            continue
        at, z = x.get('at', e[1:3]), x.get('height', 0.)
        if e[0] in over:
            *at, z = over[e[0]]
        o = np.array(x['outline'], float) if 'outline' in x else rl.circle(*at, x.get('r', 12), 12)
        q = np.vstack([np.array(at) + (o - at) * f for f in (.3, .6, .9)])
        uv, d = cam.see(np.c_[q, np.full(len(q), z)])
        i = ((uv - v.o) * v.k).astype(int)
        ok = (i >= 0).all(1) & (i[:, 0] < v.w) & (i[:, 1] < v.h)
        if not ok.any():
            continue
        i, d = i[ok], d[ok]
        hid = (v.z[i[:, 1], i[:, 0]] < d - 2).mean()
        # a light above the drawing height of the clear part it sits in is drawn after it, on top (a flash lamp on its dome)
        hit.append((e[0], e[3], hid, 0. if e[0] in over else v.cover[i[:, 1], i[:, 0]].mean()))
    n = sum(1 for q in hit if q[2] > .1)
    print('%s: %d lamps looked at, %d of them more than a tenth behind solid parts' % (name, len(hit), n))
    for q in sorted(hit, key=lambda q: -q[2] - q[3] / 9):
        if q[2] > .02 or q[3] > .3:
            print('   lamp %-8s %-7s solid parts hide %3.0f %%, clear parts take %2.0f %% of the light' % (q[0], q[1], 100 * q[2], 100 * q[3]))


def main():
    a = sys.argv[1:]
    if '--lamps' in a:
        spec = rl.load(a[0])
        L = rl.Look(spec, rl.load(a[a.index('--data') + 1]) if '--data' in a else rl.load_data(a[0]))
        return lamps(spec, L, os.path.dirname(os.path.abspath(a[0])), a[1], a[2], a[4])
    opt = lambda n, d=None: a[a.index(n) + 1] if n in a else d
    spec_path, work, template, out, name = a[:5]
    box = [float(v) for v in a[5].split(',')]
    k = float(opt('--scale', '1'))
    spec = rl.load(spec_path)
    L = rl.Look(spec, rl.load(opt('--data')) if '--data' in a else rl.load_data(spec_path))
    v = View(Player(spec) if name == 'player' else Photo(L.cams[name]), box, k, Sky(template))
    b = [float(q) for q in opt('--ball', '').split(',') if q]
    balls = []
    for x, y in zip(b[::2], b[1::2]):
        h = min(((np.hypot(*(c.r[:, :2] - [x, y]).T).min(), float(c.height([[x, y]])[0])) for c in L.chains.values()))[1]
        balls.append((x, y, h + 25))
    masks, before = scene(L, work, template, v, opt('--playfield'), np.array([spec['table']['width'], spec['table']['height']], float), balls, '--no-clear' not in a)
    r = v.picture()
    if '--table' in a or name == 'player':
        r.save(out, quality=90)
    else:
        p = Image.fromarray(np.array(rl.photo(L, work, name)[int(box[1]):int(box[3]), int(box[0]):int(box[2])])).resize(r.size, Image.LANCZOS)
        s = Image.new('RGB', (r.width * 2 + 10, r.height), 'white')
        s.paste(p, (0, 0)), s.paste(r, (r.width + 10, 0))
        s.save(out, quality=90)
    for (x, y, h), m in zip(balls, masks):
        alone = View(v.cam, box, k, v.sky).ball(x, y, h).sum()
        if not m.any():
            print('ball %.0f,%.0f at %.0f: not in sight (behind solid parts or outside the box)' % (x, y, h))
            continue
        # how clearly it stands out: its brightness pattern after the clear parts were drawn over it, against before
        g0, g1 = before[m].mean(1), v.c[m].mean(1)
        print('ball %4.0f,%4.0f at %3.0f: %3.0f %% of it not behind solid parts; clear parts take %2.0f %% of its light on average, %2.0f %% at the worst tenth; its own contrast left %3.0f %%' % (
            x, y, h, 100 * m.sum() / alone, 100 * v.cover[m].mean(), 100 * np.percentile(v.cover[m], 90), 100 * np.std(g1) / np.std(g0)))
    print('wrote', out, r.size)


if __name__ == '__main__':
    main()
