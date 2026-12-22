"""The whole table as the player will see it, with every looks part that exists, before VPX runs; beside the real machine's photo.

    python -X utf8 table_view.py <titles/<set>/looks-review.json> [--pack <folder>] [--scale .5] [--samples 96] [--only pictures|ball|views] [--try]
    python -X utf8 table_view.py <titles/<set>/looks-review.json> --still <VPX still in the player's view>     after a run with the same pack

Takes the newest looks build's pack (what VPX draws), adds the finished parts that are not in it yet (house, signs, figures, panels ...)
and hides the plain blocks they stand for. When a build has a part itself, the build's own one is drawn. Needs pack_view.py (VPX's own
shapes), legacy_view.py (the player's view) and Blender (table_view_blender.py). All pictures go to "out", never into git.

Writes
  player.png          the player's picture; player-photo.png: the photo laid over our shapes in the same view (grey: the photo doesn't
                      see that place). A part whose print slides off its shape there stands in the wrong place, or has the wrong height
  player-both.png     the two side by side
  photo-ours.png      our table from the photo's own camera, photo-both.png: beside the photo. This one is exact also for raised parts
  owners.png          every part in its own colour, with parts.txt: what it is, who made it, how much of the player's picture it fills
  colours.txt         every part's brightness and colour against the photo, from the photo's camera, measured against the playfield's
  view-<name>.png     with --only views: the player's picture with other view values ("views"), views.png: all of them side by side
  still-parts.txt     with --still: the real VPX picture against player-photo.png, part by part, what differs most on the screen first
  ball.txt, ball.png  for each way of the ball (real paths out of test logs): how much of the ball is hidden, and by which part

looks-review.json
  "builds", "out", "blender", "work"    folders and files; "pack": a fixed build in place of the newest
  "photo": {"file", "cam": [f, turn x3, shift x3, optical centre x2]}     the photo's camera, as photo_cam.py / looks_camera.py give it
  "add":  [{"toy": ["looks-x.json", "x"], "hide": ["Name*"], "material": "PlasticPrint", "by": "<branch>", "turn": {"Part": [axis, degrees]},
            "fresh": true},                          fresh: this folder's numbers count, also when the build holds an older one
           {"models": "looks-models.json", "from": "<branch>"},         figures: place_models.py's list; read from that branch if not here
           {"hardware": "looks-hardware.json"}]                         hardware_look.py put
  "hide": parts of the pack that must not be drawn, whatever is added; "materials": {"Playfield": {"base_color": 16777215}} other values, to try
  "no_top": walls whose top is not drawn, only their sides
  "try": {"hide": [...], "no_top": [...]}     proposals: with --try they count too, and the pictures go to <out>/try
  "views": {"<name>": {"say": "...", "scale": [x, y, z], "pos": [x, y, z], ...}}     legacy_view.py's values; what is left out is the cabinet's
  "by":   {"Name*": "<branch>"}         whose part it is, first match counts
  "ways": {"left ramp": {"log": "<at.log>", "track": "aim:left ramp:*:rep", "from": [y or null, ...]}}
"""
import argparse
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
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import legacy_view   # noqa: E402
import pack_view as pv   # noqa: E402
import plates   # noqa: E402
import ready   # noqa: E402

LIT = .25


def load(p):
    with open(p, encoding='utf-8-sig') as f:
        return json.load(f)


def save(p, o):
    with open(p, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(o, f, indent=1)


def like(name, pats):
    return next((p for p in pats if fnmatch.fnmatchcase(name, p)), None)


def camera(cam):
    """a photo camera [f, turn, shift, cx, cy] (table axes x, y, -h) as a 3x4 matrix for (x, y, h, 1)"""
    f, r, t, cx, cy = cam[0], np.array(cam[1:4], float), np.array(cam[4:7], float), cam[7], cam[8]
    a = math.sqrt(float(r @ r)) or 1e-12
    k = np.array([[0, -r[2], r[1]], [r[2], 0, -r[0]], [-r[1], r[0], 0]]) / a
    R = np.eye(3) + math.sin(a) * k + (1 - math.cos(a)) * k @ k
    return np.array([[f, 0, cx], [0, f, cy], [0, 0, 1.]]) @ np.c_[R * [1, 1, -1], t]


def eye(P):
    return -np.linalg.solve(P[:, :3], P[:, 3])


def see(P, X):
    q = np.c_[X, np.ones(len(X))] @ P.T
    return q[:, :2] / q[:, 2:], q[:, 2]


def newest(builds):
    """the newest build that holds looks parts and is finished"""
    b = [d for d in glob.glob(os.path.join(builds, '*')) if os.path.isdir(os.path.join(d, 'pack', 'parts')) and os.path.exists(os.path.join(d, 'build-info.json'))
         and 'looks_build.py' in load(os.path.join(d, 'build-info.json')).get('generator_files', [])]
    return max(b, key=lambda d: os.path.getmtime(os.path.join(d, 'build-info.json')))


class Table:
    def __init__(self, cfg_path, pack=None, trial=False):
        self.here, C = os.path.dirname(os.path.abspath(cfg_path)), load(cfg_path)
        if trial:
            for a, v in C.get('try', {}).items():
                C[a] = C.get(a, []) + v if isinstance(v, list) else v
            C['out'] = os.path.join(C['out'], 'try')
        self.C, self.out, self.root = C, C['out'], C['work']
        os.makedirs(os.path.join(self.out, 'work'), exist_ok=True)
        src = pack or C.get('pack') or os.path.join(newest(C['builds']), 'pack')
        self.src = src
        copy = os.path.join(self.out, 'work', 'pack')
        shutil.rmtree(copy, ignore_errors=True)
        shutil.copytree(src, copy)
        self.notes = ['pack: %s' % src]
        for a in C['add']:
            if 'hardware' in a and not glob.glob(os.path.join(copy, 'parts', a.get('sign', 'Hw*.json'))):
                r = subprocess.run([sys.executable, '-X', 'utf8', os.path.join(HERE, 'hardware_look.py'), 'put', os.path.join(self.here, a['hardware']), copy],
                                   capture_output=True, text=True, encoding='utf-8')
                self.notes += ['hardware: ' + l for l in (r.stdout + r.stderr[-600:]).strip().splitlines()]
        P = self.P = pv.load_pack(copy)
        own = set(P['parts'])
        for n, m in C.get('materials', {}).items():
            P['materials'].setdefault(n, {}).update({k: v for k, v in m.items() if k[0] != '_'})
        hide, by = list(C.get('hide', [])), []
        for a in C['add']:
            new = {}
            if 'toy' in a:
                for n, p in ready.parts(plates.ready_parts(os.path.join(self.here, a['toy'][0]), a['toy'][1])).items():
                    if str(p.get('follows', '')).startswith(('light', 'lamp')):
                        continue                           # a lit copy: drawn only while its lamp burns
                    new[n] = (p['mesh'], p['image'], a.get('material', 'PlasticPrint'), p['position'], p.get('prim_rot2_z', 0), a.get('turn', {}).get(n), 1.)
            elif 'models' in a:
                L = self.data(a)
                for p in L['parts']:
                    m = L['models'][p['model']]
                    new[p['name']] = (os.path.join(self.root, m['mesh']), os.path.join(self.root, m['image']), m.get('material_name', 'Toy'), [p['x'], p['y'], p['z']], p.get('rot_z', 0), None, p.get('scale', 1.))
                    P['materials'].setdefault(m.get('material_name', 'Toy'), {'type': 0, 'base_color': 0xffffff, 'opacity': 1., **m.get('material', {})})
            else:
                continue
            here = [n for n in new if n in own]
            if new and len(here) == len(new) and not a.get('fresh'):
                self.notes.append('in the build itself: %s' % (a['toy'][1] if 'toy' in a else a.get('models')))
                continue
            for n, (mesh, im, mat, at, rz, turn, k) in new.items():
                if n in own and not a.get('fresh'):
                    continue
                o = {'$type': 'primitive', 'visible': True, 'mesh': mesh, 'image': '@' + im, 'material': mat, 'static_rendering': True, 'add_blend': False, 'lightmap': '',
                     'disable_lighting_top': LIT, 'position': dict(zip('xyz', at)), 'size': {c: k for c in 'xyz'}, **{'prim_trans_' + c: 0. for c in 'xyz'},
                     **{'prim_rot1_' + c: 0. for c in 'xyz'}, **{'prim_rot2_' + c: 0. for c in 'xyz'}}
                o['prim_rot2_z'] = rz
                if turn:
                    o['prim_rot1_' + turn[0]] = turn[1]
                P['parts'][n] = o
                by.append((n, a.get('by', '?')))
            hide += a.get('hide', [])
            self.notes.append('added: %s: %s' % (a['toy'][1] if 'toy' in a else a.get('models'), ', '.join(sorted(set(new) if a.get('fresh') else set(new) - own))))
        self.by = dict(by)
        self.items = []
        for n in sorted(P['parts']):
            p = P['parts'][n]
            if like(n, hide) or p['$type'] == 'primitive' and p.get('add_blend'):
                continue
            for sub, V, N, uv, I, mat, tex, live in pv.shapes(p, P):
                if sub == 'top' and like(n, C.get('no_top', [])):
                    continue
                m = P['materials'].get(mat, {})
                lit = p.get('disable_lighting_top', 0) if p['$type'] in ('surface', 'primitive') else 0
                self.items.append({'name': n, 'sub': sub, 'material': mat, 'image': self.image(tex), 'solid': not m.get('is_opacity_active'), 'own_light': float(lit), 'g': (V, N, uv, I)})
        w, h = P['w'], P['h']
        self.items.append({'name': 'Playfield', 'sub': '', 'material': P['table'].get('playfield_material', 'Playfield'), 'image': self.image(P['table'].get('image') or 'Playfield'), 'solid': True, 'own_light': 0.,
                           'g': (np.array([[0, 0, 0], [w, 0, 0], [w, h, 0], [0, h, 0.]]), np.tile([0, 0, 1.], (4, 1)), np.array([[0, 0], [1, 0], [1, 1], [0, 1.]]), np.array([[0, 1, 2], [0, 2, 3]]))})

    def data(self, a):
        """a data file of this folder, or of another worker's branch as long as it isn't merged"""
        p = os.path.join(self.here, a['models'])
        if os.path.exists(p):
            return load(p)
        top = subprocess.run(['git', 'rev-parse', '--show-prefix'], cwd=self.here, capture_output=True, text=True).stdout.strip()
        return json.loads(subprocess.run(['git', 'show', '%s:%s%s' % (a['from'], top, a['models'])], cwd=self.here, capture_output=True).stdout.decode('utf-8-sig'))

    def image(self, name):
        if not name:
            return ''
        if name[0] == '@':
            return name[1:]
        f = [os.path.join(pv.REPO, 'src', 'assets', name[1:] + '.webp')] if name[0] == '*' else [x for x in glob.glob(os.path.join(self.P['dir'], 'images', glob.escape(name) + '.*')) if not x.endswith('.json')]
        return f[0].replace('\\', '/') if f and os.path.exists(f[0]) else ''

    def owner(self, n):
        k = like(n, self.C['by'])
        return self.by.get(n) or (self.C['by'][k] if k else '?')

    def blender(self, views=(), sets=(), threads=3):
        """draws views; casts sets of rays [(eye, directions)]. Returns per set (item met first among the solid parts, how far, the same for the clear)"""
        w = os.path.join(self.out, 'work')
        np.savez(os.path.join(w, 'scene.npz'), **{'%s%d' % (k, i): a for i, it in enumerate(self.items) for k, a in zip('VNUI', it['g'])})
        env = [f for f in glob.glob(os.path.join(self.P['dir'], 'images', self.P['table'].get('env_image', 'environment') + '.*')) if not f.endswith('.json')]
        J = {'scene': os.path.join(w, 'scene.npz'), 'items': [{k: v for k, v in it.items() if k != 'g'} for it in self.items], 'views': list(views), 'threads': threads,
             'materials': {k: {a: b for a, b in m.items() if not isinstance(b, (dict, list))} for k, m in self.P['materials'].items()}, 'env': env[0] if env else ''}
        if sets:
            n = [len(d) for _, d in sets]
            np.savez(os.path.join(w, 'rays.npz'), E=np.vstack([np.tile(e, (len(d), 1)) for e, d in sets]).astype(np.float32) if len({tuple(e) for e, _ in sets}) > 1 else np.array([sets[0][0]]),
                     D=np.vstack([d for _, d in sets]).astype(np.float32))
            J.update(rays=os.path.join(w, 'rays.npz'), rays_out=os.path.join(w, 'hits.npz'))
        save(os.path.join(w, 'job.json'), J)
        r = subprocess.run([self.C['blender'], '-b', '--factory-startup', '-noaudio', '-P', os.path.join(HERE, 'table_view_blender.py'), '--', os.path.join(w, 'job.json')],
                           capture_output=True, text=True, encoding='utf-8', errors='replace', creationflags=getattr(subprocess, 'BELOW_NORMAL_PRIORITY_CLASS', 0))
        if 'DONE' not in r.stdout:
            raise SystemExit('Blender stopped:\n' + (r.stdout + r.stderr)[-3000:])
        print('\n'.join(l for l in r.stdout.splitlines() if l.startswith(('drew', 'rays', 'CPU'))))
        if not sets:
            return []
        h, res, a = np.load(os.path.join(w, 'hits.npz')), [], 0
        for k in n:
            res.append([h[x][a:a + k] for x in ('solid_item', 'solid_far', 'clear_item', 'clear_far')])
            a += k
        return res


def pixel_rays(P, size):
    W, H = size
    x, y = np.meshgrid(np.arange(W) + .5, np.arange(H) + .5)
    d = np.c_[x.ravel(), y.ravel(), np.ones(W * H)] @ np.linalg.inv(P[:, :3]).T
    if np.linalg.det(P[:, :3]) and (P[2, :3] @ d[0]) < 0:
        d = -d
    return d / np.linalg.norm(d, axis=1)[:, None]


def label(im, text, size=22):
    d = ImageDraw.Draw(im)
    try:
        f = ImageFont.truetype('arial.ttf', size)
    except OSError:
        f = None
    d.rectangle([0, 0, d.textlength(text, font=f) + 12, size + 10], fill=(0, 0, 0))
    d.text((6, 4), text, fill=(255, 255, 255), font=f)
    return im


def side(a, b, path):
    o = Image.new('RGB', (a.width + b.width + 10, max(a.height, b.height)), (255, 255, 255))
    o.paste(a, (0, 0))
    o.paste(b, (a.width + 10, 0))
    o.save(path)
    print(path)


def pictures(T, s, samples):
    spec = load(os.path.join(T.here, 'spec.json'))
    V = legacy_view.View(spec, T.C.get('view'))
    W, H = [int(round(v * s)) for v in V.upright_size]
    Pp = np.diag([s, s, 1]) @ V.matrix()
    ph = T.C['photo']
    photo = Image.open(os.path.join(T.root, ph['file'])).convert('RGB')
    k = ph.get('scale', .5)
    size = (round(photo.width * k), round(photo.height * k))
    Pf = np.diag([k, k, 1]) @ camera(ph['cam'])
    o = T.out
    res = T.blender([{'name': 'player', 'P': Pp.tolist(), 'size': [W, H], 'out': os.path.join(o, 'player.png'), 'samples': samples},
                     {'name': 'photo', 'P': Pf.tolist(), 'size': list(size), 'out': os.path.join(o, 'photo-ours.png'), 'samples': samples}],
                    [(eye(Pp), pixel_rays(Pp, (W, H))), (eye(Pf), pixel_rays(Pf, size))])
    np.savez(os.path.join(o, 'work', 'player-hits.npz'), item=res[0][0].reshape(H, W), far=res[0][1].reshape(H, W), clear=res[0][2].reshape(H, W), clear_far=res[0][3].reshape(H, W))
    np.savez(os.path.join(o, 'work', 'photo-hits.npz'), item=res[1][0].reshape(size[::-1]), far=res[1][1].reshape(size[::-1]), clear=res[1][2].reshape(size[::-1]), clear_far=res[1][3].reshape(size[::-1]))
    # the photo laid over our solid shapes, in the player's view
    item, far = res[0][0], res[0][1]
    X = eye(Pp) + pixel_rays(Pp, (W, H)) * np.where(item >= 0, far, 0)[:, None]
    q, w = see(Pf, X)
    a = np.asarray(photo.resize(size, Image.LANCZOS), float)
    i, j = np.clip(q[:, 1], 0, size[1] - 1.001), np.clip(q[:, 0], 0, size[0] - 1.001)
    i0, j0 = i.astype(int), j.astype(int)
    u, v = (j - j0)[:, None], (i - i0)[:, None]
    c = (a[i0, j0] * (1 - u) + a[i0, np.minimum(j0 + 1, size[0] - 1)] * u) * (1 - v) + (a[np.minimum(i0 + 1, size[1] - 1), j0] * (1 - u) + a[np.minimum(i0 + 1, size[1] - 1), np.minimum(j0 + 1, size[0] - 1)] * u) * v
    d = np.linalg.norm(X - eye(Pf), axis=1)
    near = np.minimum.reduce([res[1][1].reshape(size[::-1])[np.clip(i0 + y, 0, size[1] - 1), np.clip(j0 + x, 0, size[0] - 1)] for x in (0, 1) for y in (0, 1)])
    bad = (item < 0) | (q[:, 0] < 0) | (q[:, 1] < 0) | (q[:, 0] >= size[0]) | (q[:, 1] >= size[1]) | (near < d - 6 - .012 * d * (w > 0))
    c = np.where(bad[:, None], c * .12 + 60, c)
    drape = Image.fromarray(np.clip(c, 0, 255).astype(np.uint8).reshape(H, W, 3))
    drape.save(os.path.join(o, 'player-photo.png'))
    Image.fromarray((~bad.reshape(H, W) * 255).astype(np.uint8)).save(os.path.join(o, 'work', 'player-seen.png'))
    side(label(Image.open(os.path.join(o, 'player.png')).convert('RGB'), 'ours, the player\'s view'), label(drape.copy(), 'the real machine\'s photo laid over our shapes (grey: not seen in it)'), os.path.join(o, 'player-both.png'))
    side(label(Image.open(os.path.join(o, 'photo-ours.png')).convert('RGB'), 'ours, from the photo\'s camera'), label(photo.resize(size, Image.LANCZOS), 'the real machine (LE)'), os.path.join(o, 'photo-both.png'))
    colours(T, Image.open(os.path.join(o, 'photo-ours.png')).convert('RGB'), photo.resize(size, Image.LANCZOS), res[1], size)
    # who made what, and how much of the picture it is
    names = sorted({it['name'] for it in T.items})
    rng = np.random.default_rng(3)
    col = {n: rng.integers(50, 256, 3) for n in names}
    col['Playfield'] = np.array([40, 44, 48])
    top = np.where(np.isfinite(res[0][3]) & (res[0][3] < far), res[0][2], item)
    pic = np.zeros((W * H, 3), np.uint8)
    pic[top >= 0] = np.array([col[it['name']] for it in T.items])[top[top >= 0]]
    Image.fromarray(pic.reshape(H, W, 3)).save(os.path.join(o, 'owners.png'))
    n_of = np.array([names.index(it['name']) for it in T.items])
    cnt = np.bincount(n_of[top[top >= 0]], minlength=len(names))
    yx = np.divmod(np.arange(W * H), W)
    with open(os.path.join(o, 'parts.txt'), 'w', encoding='utf-8') as f:
        print('\n'.join(T.notes), file=f)
        print('\nshare of the player\'s picture, middle in it (%d x %d), part, owner, material' % (W, H), file=f)
        for k in np.argsort(-cnt):
            m = n_of[np.maximum(top, 0)] == k
            m &= top >= 0
            it = next(i for i in T.items if i['name'] == names[k])
            print('%6.2f %%  %s  %-26s %-26s %s%s' % (100 * cnt[k] / (W * H), '%4d,%4d' % (np.median(yx[1][m]), np.median(yx[0][m])) if m.any() else '   -     ', names[k], T.owner(names[k]), it['material'], '  ' + os.path.basename(it['image']) if it['image'] else ''), file=f)
    print('\n'.join(T.notes))


def views(T, s, samples):
    """the same table with other view values, to choose from"""
    spec, todo, L = load(os.path.join(T.here, 'spec.json')), [], T.C['views']
    for n, v in L.items():
        V = legacy_view.View(spec, {**T.C.get('view', {}), **{k: x for k, x in v.items() if k != 'say'}})
        todo.append({'name': n, 'P': (np.diag([s, s, 1]) @ V.matrix()).tolist(), 'size': [int(round(q * s)) for q in V.upright_size], 'out': os.path.join(T.out, 'view-%s.png' % n), 'samples': samples})
    T.blender(todo)
    im = [label(Image.open(t['out']).convert('RGB'), L[t['name']]['say']) for t in todo]
    o = Image.new('RGB', (sum(i.width + 16 for i in im) - 16, im[0].height), (255, 255, 255))
    for k, i in enumerate(im):
        o.paste(i, (k * (i.width + 16), 0))
    o.save(os.path.join(T.out, 'views.png'))
    print(os.path.join(T.out, 'views.png'))


def colours(T, ours, photo, hit, size):
    """part by part: how much brighter ours is than the photo, if the playfield counts as 1"""
    lin = lambda im: (lambda c: np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4))(np.asarray(im, float).reshape(-1, 3) / 255)
    A, B, item = lin(ours), lin(photo), np.where(np.isfinite(hit[3]) & (hit[3] < hit[1]), -1, hit[0])      # not through clear plastic
    g = item.reshape(size[::-1])
    core = np.ones_like(g, bool)
    for ax in (0, 1):
        for d in (-3, 3):
            core &= np.roll(g, d, ax) == g         # not at a part's edge
    g = np.where(core, g, -1).ravel()
    names = np.array([it['name'] for it in T.items])
    rows, base = [], None
    for n in sorted(set(names)):
        m = np.isin(g, np.where(names == n)[0])
        if m.sum() < 150:
            continue
        a, b = np.mean(A[m], 0) + .002, np.mean(B[m], 0) + .002
        rows.append((n, int(m.sum()), a, b))
        if n == 'Playfield':
            base = a / b
    with open(os.path.join(T.out, 'colours.txt'), 'w', encoding='utf-8') as f:
        print('part, pixels, brightness against the photo (playfield = 1), the same for red green blue, mean colour ours / photo (0-255)', file=f)
        srgb = lambda c: ' '.join('%3d' % v for v in 255 * np.where(c <= .0031308, c * 12.92, 1.055 * np.clip(c, 0, 1) ** (1 / 2.4) - .055))
        for n, k, a, b in sorted(rows, key=lambda q: -abs(math.log((q[2] / q[3] / base) @ [.3, .59, .11]))):
            r = a / b / base
            print('%-24s %6d  x %4.2f   %4.2f %4.2f %4.2f   %s / %s   %s' % (n, k, (a / base) @ [.3, .59, .11] / (b @ [.3, .59, .11]), *r, srgb(a), srgb(b), T.owner(n)), file=f)


AT = re.compile(r"AT ([\d,]+\.\d+)s (.*?)'?\s*$")


def tracks(path, want):
    out, cur = [], None
    with open(path, encoding='utf-8', errors='replace') as f:
        for l in f:
            m = AT.search(l)
            if not m:
                continue
            g = m.group(2)
            if g.startswith('track on '):
                cur = [] if fnmatch.fnmatchcase(g[9:], want) else None
                if cur is not None:
                    out.append(cur)
            elif g.startswith('track off'):
                cur = None
            elif cur is not None and g.startswith('TR '):
                cur.append([float(v) for v in g[3:].split(',')[:3]])
    return [np.array(t) for t in out if len(t) > 2]


def ball(T, s):
    """how much of the ball the player sees along its real ways"""
    spec = load(os.path.join(T.here, 'spec.json'))
    V = legacy_view.View(spec, T.C.get('view'))
    P = np.diag([s, s, 1]) @ V.matrix()
    E, R = eye(P), 25.
    g = np.array([[math.cos(a) * r, math.sin(a) * r] for r, k in ((.3, 6), (.62, 12), (.9, 18)) for a in np.arange(k) * 2 * math.pi / k] + [[0, 0]])
    ways, sets, dist = [], [], []
    for name, w in T.C['ways'].items():
        cell = {}
        for f in w['log'] if isinstance(w['log'], list) else [w['log']]:
            for t in tracks(os.path.join(T.root, f), w['track']):
                for x, y, h in t:
                    if w.get('y') and not w['y'][0] <= y <= w['y'][1] or w.get('x') and not w['x'][0] <= x <= w['x'][1]:
                        continue
                    cell.setdefault((int(x // 14), int(y // 14), int(max(h, 0) // 20)), []).append((x, y, max(h, 0.) + R))
        B = [np.mean(v, 0) for k, v in sorted(cell.items(), key=lambda q: -q[0][1]) if len(v) >= w.get('least', 1)]
        ways.append((name, np.array(B)))
        for c in B:
            to = c - E
            far = np.linalg.norm(to)
            z = to / far
            a = np.cross(z, [0, 0, 1.])
            a /= np.linalg.norm(a)
            b = np.cross(z, a)
            Q = c + (g[:, :1] * a + g[:, 1:] * b) * R - z * np.sqrt(np.maximum(1 - (g ** 2).sum(1), 0))[:, None] * R      # the ball's near face
            sets.append(Q - E)
    D = np.vstack(sets)
    dist = np.linalg.norm(D, axis=1)
    hit = T.blender(sets=[(E, D / dist[:, None])])[0]
    n = len(g)
    hid = (hit[1] < dist - 1.5).reshape(-1, n)
    dim = ((hit[3] < dist - 1.5).reshape(-1, n)) & ~hid
    who = hit[0].reshape(-1, n)
    pic = Image.open(os.path.join(T.out, 'player.png')).convert('RGB')
    pic = Image.blend(pic, Image.new('RGB', pic.size, (0, 0, 0)), .45)
    d, i = ImageDraw.Draw(pic), 0
    with open(os.path.join(T.out, 'ball.txt'), 'w', encoding='utf-8') as f:
        print('How much of the ball the player sees along its real ways (test logs; places 14 units apart). hidden = behind solid parts,\nclear = seen through clear plastic. A stretch is listed where half the ball or more is hidden.\n', file=f)
        for name, B in ways:
            m = len(B)
            h, c = hid[i:i + m].mean(1), dim[i:i + m].mean(1)
            print('%-26s %4d places: hidden on average %3.0f %%, more than half hidden at %3.0f %% of them, through clear plastic %3.0f %%' % (name, m, 100 * h.mean(), 100 * (h >= .5).mean(), 100 * c.mean()), file=f)
            part = {}
            for k in range(m):
                q, _ = see(P, B[k:k + 1])
                r = 4 + 3 * s
                d.ellipse([q[0, 0] - r, q[0, 1] - r, q[0, 0] + r, q[0, 1] + r], fill=(int(255 * min(1, 2 * h[k])), int(255 * min(1, 2 - 2 * h[k])), int(200 * c[k])))
                if h[k] >= .5:
                    for it in np.unique(who[i + k][hid[i + k]]):
                        part.setdefault(T.items[it]['name'], []).append(k)
            for p, ks in sorted(part.items(), key=lambda q: -len(q[1])):
                b = B[ks]
                print('      behind %-24s %-26s at %3d places: x %.0f to %.0f, y %.0f to %.0f, h %.0f to %.0f' % (p, T.owner(p), len(ks), *[v for a in range(3) for v in (b[:, a].min() - (25 if a == 2 else 0), b[:, a].max() - (25 if a == 2 else 0))]), file=f)
            i += m
        # lamps
        print('\nLamps and inserts that solid parts hide from the player (their middle, the player\'s own height):', file=f)
        L = {k: p for k, p in T.P['parts'].items() if p['$type'] == 'light' and (p['intensity'] or not p['bulb_light'])}   # without insert_print.py's stand-ins
        X = np.array([[p['center']['x'], p['center']['y'], p.get('height', 0) + 1.] for p in L.values()])
        dd = np.linalg.norm(X - E, axis=1)
        r = T.blender(sets=[(E, (X - E) / dd[:, None])])[0]
        for k, (nm, p) in enumerate(L.items()):
            if r[1][k] < dd[k] - 2:
                print('  %-9s x %4.0f y %4.0f h %3.0f  behind %s (%s)' % (nm, *X[k][:2], X[k][2] - 1, T.items[r[0][k]]['name'], T.owner(T.items[r[0][k]]['name'])), file=f)
    pic.save(os.path.join(T.out, 'ball.png'))
    print(os.path.join(T.out, 'ball.txt'))


def still(out, path):
    """a still VPX made, against the photo in the same view: brightness (the playfield's middle counts as 1) and colour of every part"""
    names = np.array([it['name'] for it in load(os.path.join(out, 'work', 'job.json'))['items']] + ['-'])
    h = np.load(os.path.join(out, 'work', 'player-hits.npz'))
    H, W = h['item'].shape
    name = names[np.where(np.isfinite(h['clear_far']) & (h['clear_far'] < h['far']), h['clear'], h['item']).astype(int)]
    ours, photo = (np.asarray(Image.open(p).convert('RGB').resize((W, H), Image.LANCZOS).filter(ImageFilter.GaussianBlur(W / 360)), float) for p in (path, os.path.join(out, 'player-photo.png')))
    seen = np.asarray(Image.open(os.path.join(out, 'work', 'player-seen.png'))) > 127
    A, B = (ours / 255) ** 2.2, (photo / 255) ** 2.2
    a, b = A @ [.2126, .7152, .0722], B @ [.2126, .7152, .0722]
    y = np.arange(H)[:, None] / H
    mid = (name == 'Playfield') & seen & (y > .42) & (y < .8)
    k = np.median(a[mid] / np.maximum(b[mid], 1e-3))

    def lab(c):
        q = np.clip(c, 0, 1) @ np.array([[.4124, .3576, .1805], [.2126, .7152, .0722], [.0193, .1192, .9505]]).T / [.9505, 1, 1.089]
        q = np.where(q > .008856, np.cbrt(q), 7.787 * q + 16 / 116)
        return np.stack([116 * q[..., 1] - 16, 500 * (q[..., 0] - q[..., 1]), 200 * (q[..., 1] - q[..., 2])], -1)
    E, rows = np.linalg.norm(lab(A / k) - lab(B), axis=2), []
    for n in np.unique(name):
        m = (name == n) & seen
        if m.sum() > 150:
            rows.append((E[m].sum(), n, m.sum(), np.median(a[m]) / k / max(np.median(b[m]), 1e-4), np.median(ours[m], 0), np.median(photo[m], 0), E[m].mean()))
    with open(os.path.join(out, 'still-parts.txt'), 'w', encoding='utf-8') as f:
        print('%s\npart, pixels of %d x %d, brightness against the photo (playfield = 1), ours, photo, colour difference (dE)' % (path, W, H), file=f)
        for r in sorted(rows, key=lambda r: -r[0]):
            print('%-26s %6d %5.2f  %-12s %-12s %3.0f' % (r[1], r[2], r[3], ','.join('%d' % v for v in r[4]), ','.join('%d' % v for v in r[5]), r[6]), file=f)
    print(f.name)


def main():
    a = argparse.ArgumentParser()
    a.add_argument('config')
    a.add_argument('--pack')
    a.add_argument('--scale', type=float, default=.5)
    a.add_argument('--samples', type=int, default=96)
    a.add_argument('--only', choices=('pictures', 'ball', 'views'))
    a.add_argument('--try', dest='trial', action='store_true')
    a.add_argument('--still')
    a = a.parse_args()
    if a.still:
        return still(load(a.config)['out'], a.still)
    T = Table(a.config, a.pack, a.trial)
    if a.only == 'views':
        return views(T, a.scale, a.samples)
    if a.only != 'ball':
        pictures(T, a.scale, a.samples)
    if a.only != 'pictures':
        ball(T, a.scale)


if __name__ == '__main__':
    main()
