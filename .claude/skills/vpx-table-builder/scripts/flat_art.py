"""The printed art of a flat face (a back panel, a cabinet side), put together from several photos.

  python -I -X utf8 flat_art.py <looks.json> [--face <name>] [--sheet]

looks.json (titles/<set>/looks-*.json), VPX units, h up from the playfield. The same file feeds plates.py, which makes the .glb.
  "root", "out": the work folder with the photos, and where the pictures go below it, each in a folder <name>-<hash> (ready.py; outside the repo)
  "photos": {"<name>": {"file": "source/x*.webp", "cam": [f, turn x3, shift x3, optical centre x2]}}     as photo_cam.py gives it
  "faces":  [{"name": "...", "at": [x, y, h],            its top left corner, as seen from the front
              "right": [1, 0, 0], "down": [0, 0, -1],    unit steps along the face
              "size": [w, h], "px_per_unit": 2.4,
              "outline": [[u, v], ...], "holes": [[u, v, r], ...],      u right, v down from the corner: what is cut away is see-through
              "fill": "#140a1e",                         where no photo shows anything; "spread" = the colours next to it, faded out;
                                                         "tone" = the colours of the chart below
              "tone": {"u": [...], "v": [...], "colors": ["#rrggbb #rrggbb ...", ...], "scale": .7, "soft": 25, "keep": [outlines]},
                                                         a coarse colour chart (one row per v): the art's large areas get these colours,
                                                         averaged over "soft" units, times scale; its detail stays. Not inside "keep"
              "draw": [[[[u, v], ...], width, "#rrggbb"], ...],   lines (width 0: a filled outline), only where no photo shows anything
              "paint": [[[[u, v], ...], "#0b0b0c"], ...],  plain areas painted on top (an outline and its colour)
              "dots": [[u, v, r, "#c8d0cc"], ...],       round things painted on top (lamps, screw heads)
              "art": [{"photo": "...", ...}, ...]}]      laid over each other in this order
Instead of "art", a face may have "glow": {"of": "<another face>", "spots": [[u, v, r, strength], ...]}: that face's picture as a lamp
lights it, black where its light doesn't reach (r = where it ends; u, v on this face). For a lit copy of the face, added on top.
"color": "#rrggbb" = the light's colour, white if left out.
An "art" entry:
  "take":   [[[u, v], ...], ...]   the parts of the face this photo is used for (default: all of it)
  "pins":   [[u, v, px, py], ...]  4 or more points of the face in the photo, instead of the photo's camera
  "onto":   "<photo>"              slide it onto that photo's art first (the prints are the same), inside "match" (an outline)
  "recolor": {"from": "<photo>", "teach": [outlines]}   another edition's print in this title's colours: for every brightness of this
             photo, the colour the other photo has at the same places inside "teach". "tint": take the colour itself from the "from"
             photo, softened over so many units, and only the brightness from this one (for a sharp grey and a small colour photo)
             or {"color": "#rrggbb"}: this photo's light and dark in one colour, which is what "take" gets on average
  "gain":   {"like": "<photo>", "in": [outlines]}       same exposure as that photo there
  "feather": 3                     soft edge, in units
A picture made here goes into plates.py as a photo of its own, with "cam" = a camera straight in front of the face ("facing" prints
it): "photos": {"<face name>": {"file": "made:<face name>", "cam": [...]}}. A build draws it by itself when its numbers have changed.
Prints how far each "onto" match is off afterwards. --sheet saves every photo laid flat, with a ruler: read "take" outlines there.
"""
import glob
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ready   # noqa: E402


def rot(r):
    a = math.sqrt(float(r @ r)) or 1e-12
    k = np.array([[0, -r[2], r[1]], [r[2], 0, -r[0]], [-r[1], r[0], 0]]) / a
    return np.eye(3) + math.sin(a) * k + (1 - math.cos(a)) * k @ k


def project(q, pts):
    """photo pixels of points (x, y, h)"""
    q = np.asarray(q, float)
    p = np.atleast_2d(np.asarray(pts, float)) * [1, 1, -1] @ rot(q[1:4]).T + q[4:7]
    return p[:, :2] / p[:, 2:] * q[0] + q[7:9]


def homography(src, dst):
    """3x3 that takes src to dst (4 or more pairs)"""
    src, dst = np.asarray(src, float), np.asarray(dst, float)
    s, d, a = np.abs(src).max(), np.abs(dst).max(), []
    for (x, y), (u, v) in zip(src / s, dst / d):
        a += [[x, y, 1, 0, 0, 0, -u * x, -u * y, -u], [0, 0, 0, x, y, 1, -v * x, -v * y, -v]]
    H = np.linalg.svd(np.array(a))[2][-1].reshape(3, 3)
    H = np.diag([d, d, 1]) @ H @ np.diag([1 / s, 1 / s, 1])
    return H / H[2, 2]


def apply(H, p):
    p = np.atleast_2d(np.asarray(p, float))
    q = np.c_[p, np.ones(len(p))] @ H.T
    return q[:, :2] / q[:, 2:]


class Face:
    def __init__(self, f, photos, work):
        self.f, self.k = f, float(f.get('px_per_unit', 2))
        self.w, self.h = f['size']
        self.W, self.H = (int(round(v * self.k / 4)) * 4 for v in f['size'])   # multiples of 4: texture compression
        self.photos, self.work, self.im, self.Hs = photos, work, {}, {}

    def point(self, uv):
        uv = np.atleast_2d(np.asarray(uv, float))
        return np.array(self.f['at'], float) + uv[:, :1] * np.array(self.f['right'], float) + uv[:, 1:] * np.array(self.f['down'], float)

    def facing(self, away=20000.):
        """the camera that would take exactly this picture: far off, square to the face"""
        r, d = np.array(self.f['right'], float), np.array(self.f['down'], float)
        z = lambda v: v * [1, 1, -1]                       # photo_cam's axes: x, y, -h
        R = np.array([z(r), z(d), np.cross(z(r), z(d))])   # picture right, picture down, into the picture
        c = z(np.array(self.f['at'], float)) - R[2] * away
        a = math.acos(max(-1., min(1., (np.trace(R) - 1) / 2)))
        if a > math.pi - 1e-6:                             # half a turn: the axis comes out of R + 1
            v = np.sqrt(np.maximum(np.diag(R) + 1, 0) / 2)
            i = int(v.argmax())
            v = np.array([v[j] if j == i else R[i, j] / (2 * v[i]) for j in range(3)]) * a
        else:
            v = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]]) * (.5 if a < 1e-9 else a / (2 * math.sin(a)))
        return [round(float(q), 9) for q in (away * self.k, *v, *(-R @ c), 0, 0)]

    def fit(self, art):
        """face units -> photo pixels"""
        if 'pins' in art:
            p = np.array(art['pins'], float)
            H = homography(p[:, :2], p[:, 2:])
            print('  %s: %d pins, off by %.1f units on average' % (art['photo'], len(p), np.hypot(*(apply(np.linalg.inv(H), p[:, 2:]) - p[:, :2]).T).mean()))
            return H
        c = [[0, 0], [self.w, 0], [self.w, self.h], [0, self.h]]
        return homography(c, project(self.photos[art['photo']]['cam'], self.point(c)))

    def flat(self, name, H, k=None, size=None):
        """the photo laid flat; and where it has picture at all"""
        if name not in self.im:
            self.im[name] = Image.open(glob.glob(os.path.join(self.work, self.photos[name]['file']))[0]).convert('RGB')
        im, k = self.im[name], k or self.k
        M = H @ np.diag([1 / k, 1 / k, 1])
        M = M / M[2, 2]
        size = size or (self.W, self.H)
        # a photo with more pixels than the face needs would sparkle: shrink it first
        c = apply(M, [[size[0] / 2, size[1] / 2], [size[0] / 2 + 8, size[1] / 2], [size[0] / 2, size[1] / 2 + 8]])
        dens = min(math.dist(c[0], c[1]), math.dist(c[0], c[2])) / 8
        src, s = im, 1.0
        if dens > 1.6:
            s = 1.25 / dens
            src = im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.LANCZOS)
        M = np.diag([src.width / im.width, src.height / im.height, 1]) @ M
        out = src.transform(size, Image.PERSPECTIVE, tuple((M / M[2, 2]).flatten()[:8]), Image.BICUBIC)
        has = Image.new('L', src.size, 255).transform(size, Image.PERSPECTIVE, tuple((M / M[2, 2]).flatten()[:8]), Image.NEAREST)
        return np.asarray(out, float), np.asarray(has) > 0

    def mask(self, outlines, feather=0.0):
        m = Image.new('L', (self.W, self.H), 0)
        d = ImageDraw.Draw(m)
        for o in outlines:
            d.polygon([(u * self.k, v * self.k) for u, v in o], fill=255)
        if feather:
            m = m.filter(ImageFilter.GaussianBlur(feather * self.k))
        return np.asarray(m, float) / 255


def blur(a, r):
    """Gaussian blur of a float picture (Pillow has none): exact for a small r, three box blurs for a large one"""
    a = np.asarray(a, float)
    n = int(math.ceil(3 * r))
    for ax in (0, 1):
        a = np.moveaxis(a, ax, 0)
        if r <= 4:
            x = np.arange(-n, n + 1)
            w = np.exp(-x * x / (2 * r * r))
            p = np.pad(a, ((n, n),) + ((0, 0),) * (a.ndim - 1), 'edge')
            a = sum(v * p[i:i + a.shape[0]] for i, v in enumerate(w / w.sum()))
        else:
            b = max(1, int(round(r)))          # box of 2b + 1, three times: sd = sqrt(b (b + 1)), about r
            for _ in range(3):
                p = np.pad(a, ((b + 1, b),) + ((0, 0),) * (a.ndim - 1), 'edge').cumsum(0)
                a = (p[2 * b + 1:] - p[:-2 * b - 1]) / (2 * b + 1)
        a = np.moveaxis(a, 0, ax)
    return a


def soft(a, m, r):
    """a blurred by r inside mask m only"""
    w = blur(m.astype(float), r)
    return blur(a * m[..., None], r) / np.maximum(w, 1e-3)[..., None]


def lum(a):
    return a @ [.299, .587, .114]


def edges(g):
    g = blur(g, 1.2)
    return np.hypot(np.gradient(g, axis=1), np.gradient(g, axis=0))


def ncc(t, w):
    th, tw = t.shape
    t = t - t.mean()
    fs = (w.shape[0] + th, w.shape[1] + tw)
    cc = np.fft.irfft2(np.fft.rfft2(w, fs) * np.conj(np.fft.rfft2(t, fs)), fs)[:w.shape[0] - th + 1, :w.shape[1] - tw + 1]

    def boxsum(a):
        s = np.pad(a, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
        return s[th:, tw:] - s[:-th, tw:] - s[th:, :-tw] + s[:-th, :-tw]
    r = cc / np.sqrt(np.maximum(boxsum(w * w) - boxsum(w) ** 2 / (th * tw), 1e-6) * max((t * t).sum(), 1e-6))
    i = np.unravel_index(r.argmax(), r.shape)
    return i, float(r[i])


def slide_onto(face, name, H, ref, Hr, match):
    """a better H: the photo's print matched against the reference photo's, patch by patch"""
    k, half = 2.0, 22
    size = (int(face.w * k), int(face.h * k))
    A, ha = face.flat(ref, Hr, k, size)
    ea = edges(lum(A))
    m = Image.new('L', size, 0)
    for o in match:
        ImageDraw.Draw(m).polygon([(u * k, v * k) for u, v in o], fill=255)
    m = (np.asarray(m) > 0) & ha
    rng = np.random.default_rng(1)
    said = None
    for reach in (24, 12, 8):
        B, hb = face.flat(name, H, k, size)
        eb, pairs = edges(lum(B)), []
        for y in range(half + reach, size[1] - half - reach, 12):
            for x in range(half + reach, size[0] - half - reach, 12):
                s = np.s_[y - half:y + half, x - half:x + half]
                if m[s].mean() < .7 or not hb[y - half - reach:y + half + reach, x - half - reach:x + half + reach].all() or ea[s].std() < 2:
                    continue
                (v, u), q = ncc(ea[s], eb[y - half - reach:y + half + reach, x - half - reach:x + half + reach])
                if q > .45 and 0 < u < 2 * reach and 0 < v < 2 * reach:
                    pairs.append((x / k, y / k, (x + u - reach) / k, (y + v - reach) / k))
        if len(pairs) < 8:
            break
        p = np.array(pairs)
        best = np.zeros(len(p), bool)
        for _ in range(600):
            i = rng.choice(len(p), 4, replace=False)     # one sample for both sides
            t = homography(p[i, :2], p[i, 2:])
            ok = np.hypot(*(apply(t, p[:, :2]) - p[:, 2:]).T) < 1.2
            if ok.sum() > best.sum():
                best = ok
        if best.sum() < 8:
            break
        t = homography(p[best, :2], p[best, 2:])
        move = np.hypot(*(p[best, 2:] - p[best, :2]).T)
        off = np.hypot(*(apply(t, p[best, :2]) - p[best, 2:]).T)
        said = said or 'it was %.1f units off on average, %.1f at worst' % (move.mean(), move.max())
        H = H @ t
        H = H / H[2, 2]
        last = '%d of %d places match, %.2f units off afterwards' % (best.sum(), len(p), math.sqrt((off ** 2).mean()))
    print('  %s onto %s: %s' % (name, ref, said + '; ' + last if said else 'too few matching places, left as it is'))
    return H


def recolor(src, col, teach, bins=48):
    """src's brightness -> the mean colour col has at the same places"""
    g, c = lum(src)[teach], col[teach]
    edge = np.quantile(g, np.linspace(0, 1, bins + 1))
    at, tab = [], []
    for a, b in zip(edge, edge[1:]):
        s = (g >= a) & (g <= b)
        if s.sum() > 20:
            at.append(g[s].mean())
            tab.append(np.median(c[s], 0))
    at, tab = np.array(at), np.array(tab)
    ker = np.array([1, 2, 3, 2, 1.])
    pad = np.pad(tab, ((2, 2), (0, 0)), 'edge')
    tab = np.stack([np.convolve(pad[:, i], ker / ker.sum(), 'valid') for i in range(3)], -1)
    # brighter than anything taught: go on towards white
    at, tab = np.r_[at, 255.], np.r_[tab, [np.maximum(tab[-1], 235)]]
    gg = lum(src)
    return np.stack([np.interp(gg, at, tab[:, i]) for i in range(3)], -1)


def rgb(c):
    return [int(c[i:i + 2], 16) for i in (1, 3, 5)]


def chart(tone, W, H, k):
    """a soft colour field from a coarse colour chart"""
    c = np.array([[rgb(x) for x in row.split()] for row in tone['colors']], float) * tone.get('scale', 1)
    for ax, (n, at) in enumerate(((H, tone['v']), (W, tone['u']))):
        x = np.interp(np.arange(n) / k, at, np.arange(len(at)))
        i = np.minimum(x.astype(int), len(at) - 2)
        w = (x - i).reshape([-1 if j == ax else 1 for j in range(3)])
        c = np.take(c, i, ax) * (1 - w) + np.take(c, i + 1, ax) * w
    return c


def spread(img, known, reach=(4, 12, 36, 100, 260), fade=False):
    """fill what no photo shows with the colours around it: ever wider averages of what is known. fade: down to nothing beyond reach"""
    out, w = img * known[..., None], known.copy()
    acc, aw = out.copy(), w.copy()
    for r in reach:
        n = blur(out, r) / np.maximum(blur(w, r), 1e-4)[..., None]
        ok = np.clip(blur(w, r) * 6, 0, 1) * (1 - np.clip(aw, 0, 1))
        acc += n * ok[..., None]
        aw += ok
    return acc if fade else acc / np.maximum(aw, 1e-3)[..., None]


def ruler(a, k, path):
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    for i in range(0, int(im.width / k), 50):
        d.line([(i * k, 0), (i * k, 10)], fill='yellow', width=2)
        d.text((i * k + 2, 8), str(i), fill='yellow')
    for i in range(0, int(im.height / k), 25):
        d.line([(0, i * k), (10, i * k)], fill='yellow', width=2)
        d.text((12, i * k - 6), str(i), fill='yellow')
    im.save(path)


def build(f, photos, work, out, sheet=''):
    """the picture into the folder out; sheet: a folder for every photo laid flat, with a ruler"""
    print('%s:' % f['name'])
    face = Face(f, photos, work)
    fill = f.get('fill', '#101010')
    tone = f.get('tone')
    field = chart(tone, face.W, face.H, face.k) if tone else None
    img = np.zeros((face.H, face.W, 3)) + ([0, 0, 0] if fill in ('spread', 'tone') else rgb(fill))
    known = np.zeros((face.H, face.W))
    flat, raw = {}, {}
    for a in f['art']:
        raw.setdefault(a['photo'], a)
    for n, a in raw.items():       # every photo's fit, in the order they are named; "onto" needs its reference first
        H = face.fit(a)
        if 'onto' in a:
            H = slide_onto(face, n, H, a['onto'], face.Hs[a['onto']], a['match'])
        face.Hs[n] = H
        flat[n] = face.flat(n, H)
        if sheet:
            ruler(flat[n][0], face.k, os.path.join(sheet, '%s_%s.png' % (f['name'], n)))
    for a in f['art']:
        A, has = flat[a['photo']]
        A = A.copy()
        rc = a.get('recolor')
        if rc and 'color' in rc:
            g, t = lum(A), face.mask(a.get('take', [])) > .5
            A = np.array(rgb(rc['color'])) * (g / max(g[t].mean(), 1))[..., None]
        elif rc:
            B, hb = flat[rc['from']]
            t = (face.mask(rc['teach']) > .5) & has & hb
            if 'tint' in rc:
                r = rc['tint'] * face.k
                ga, cb = lum(A), soft(B, hb & (t if rc.get('teach') else hb), r)
                A = cb * (ga / np.maximum(soft(A, has, r) @ [.299, .587, .114], 6))[..., None]
            else:
                A = recolor(A, B, t)
        if 'gain' in a:
            B, hb = flat[a['gain']['like']]
            t = (face.mask(a['gain']['in']) > .5) & has & hb
            g = (B[t].mean(0) + 1) / (A[t].mean(0) + 1)
            print('  %s: brightness x %s to match %s' % (a['photo'], ' '.join('%.2f' % v for v in g), a['gain']['like']))
            A = A * g
        full = [[[0, 0], [face.w, 0], [face.w, face.h], [0, face.h]]]
        m = np.minimum(face.mask(a.get('take', full), a.get('feather', 3)), blur(has.astype(float), 2) > .99)
        img = img * (1 - m[..., None]) + np.clip(A, 0, 255) * m[..., None]
        known = np.maximum(known, m)
    if tone:
        for u, v, r, _ in f.get('dots', []):               # lamps and screws stick out: a photo shows them beside their place
            m = 1 - face.mask([[[u + 1.8 * r * math.cos(i / 6), v + 1.8 * r * math.sin(i / 6)] for i in range(38)]], .8)
            img, known = img * m[..., None], known * m
        m = known > .5
        keep = face.mask(tone['keep'], 2) if tone.get('keep') else np.zeros_like(known)
        m &= keep < .5
        r = tone.get('soft', 25) * face.k
        g = np.clip((field + 2) / (soft(img, m, r) + 2), .25, 4)
        img = img * (g * (1 - keep[..., None]) + keep[..., None])
    if fill == 'spread':
        img = spread(img / np.maximum(known, .05)[..., None], known)
    elif fill == 'tone':          # the chart, led over to the photos' colours at their edges
        img = field + spread(img / np.maximum(known, .05)[..., None] - field, known, (3, 8, 20), True)
    for p, w, c in f.get('draw', []):
        d = Image.new('L', (face.W, face.H), 0)
        q = [(u * face.k, v * face.k) for u, v in p]
        if w:
            ImageDraw.Draw(d).line(q, fill=255, width=max(1, round(w * face.k)), joint='curve')
        else:
            ImageDraw.Draw(d).polygon(q, fill=255)
        m = (blur(np.asarray(d, float) / 255, .8) * (1 - known))[..., None]
        img = img * (1 - m) + np.array(rgb(c)) * m
    for p, c in f.get('paint', []):
        m = face.mask([p], .3)[..., None]
        img = img * (1 - m) + np.array(rgb(c)) * m
    for u, v, r, c in f.get('dots', []):
        m = face.mask([[[u + r * math.cos(i / 6), v + r * math.sin(i / 6)] for i in range(38)]], .4)[..., None]
        img = img * (1 - m) + np.array(rgb(c)) * m
    cut = face.mask([f['outline']]) if 'outline' in f else np.ones((face.H, face.W))
    h = Image.new('L', (face.W, face.H), 255)
    for u, v, r in f.get('holes', []):
        ImageDraw.Draw(h).ellipse([(u - r) * face.k, (v - r) * face.k, (u + r) * face.k, (v + r) * face.k], fill=0)
    cut = np.minimum(cut, np.asarray(h) / 255)
    print('  %d x %d px; %.0f%% of the face comes from a photo' % (face.W, face.H, 100 * known[cut > .5].mean()))
    os.makedirs(out, exist_ok=True)
    rgba = Image.fromarray(np.dstack([np.clip(img, 0, 255), cut * 255]).round().astype(np.uint8), 'RGBA')
    path = os.path.join(out, f['name'] + '.png')
    rgba.save(path)
    print('  wrote', path)
    return rgba, known


def glow(f, by_name, out, other):
    """another face's finished picture, lit by lamps"""
    g = f['glow']
    o = by_name[g['of']]
    face, k = Face(f, {}, ''), float(o.get('px_per_unit', 2))
    im = np.asarray(Image.open(other).convert('RGBA'), float)
    d = np.array(f['at'], float) - np.array(o['at'], float)            # this face's corner on the other one
    u0, v0 = d @ np.array(o['right'], float), d @ np.array(o['down'], float)
    v, u = np.mgrid[:face.H, :face.W] / face.k
    i, j = np.clip((v + v0) * k, 0, im.shape[0] - 1).astype(int), np.clip((u + u0) * k, 0, im.shape[1] - 1).astype(int)
    lit = sum(s * np.clip(1 - ((u - a) ** 2 + (v - b) ** 2) / r ** 2, 0, 1) ** 2 for a, b, r, s in g['spots'])
    c = g.get('color', '#ffffff')
    a = im[i, j, :3] * (im[i, j, 3:] / 255) * lit[..., None] * [int(c[k:k + 2], 16) / 255 for k in (1, 3, 5)]
    path = os.path.join(out, f['name'] + '.png')
    Image.fromarray(np.clip(a, 0, 255).round().astype(np.uint8)).save(path)
    print('%s: %s lit by %d spots, %d x %d px\n  wrote %s\n  facing %s' % (f['name'], g['of'], len(g['spots']), face.W, face.H, path, face.facing()))


def ready_file(J, name):
    """the picture of a face, made now if these numbers have none yet"""
    f = next(g for g in J['faces'] if g['name'] == name)
    n = {a: v for a, v in f.items() if a != 'name'}
    ph = {k: J['photos'][k] for k in sorted(ready.words(n.get('art', [])) & set(J['photos']))}
    files = [glob.glob(os.path.join(J['root'], p['file']))[0] for p in ph.values()]
    other = ready_file(J, f['glow']['of']) if f.get('glow') else ''
    k = ready.key([n, {a: p.get('cam') for a, p in ph.items()}], files + ([other] if other else []), ('flat_art.py',))
    if other:                                              # where the other face lies counts too
        o = next(g for g in J['faces'] if g['name'] == f['glow']['of'])
        k = ready.key([k, o['at'], o['right'], o['down'], o.get('px_per_unit', 2)])
    make = (lambda new: glow(f, {g['name']: g for g in J['faces']}, new, other)) if other else (lambda new: build(f, J['photos'], J['root'], new))
    return os.path.join(ready.get(ready.folder(J['root'], J['out'], name, k), make), name + '.png')


def easy():
    """give way to running test tables: they need steady speed"""
    if os.name == 'nt':
        import ctypes
        k = ctypes.windll.kernel32
        k.GetCurrentProcess.restype = ctypes.c_void_p
        k.SetPriorityClass(ctypes.c_void_p(k.GetCurrentProcess()), 0x4000)   # below normal


def main():
    easy()
    with open(sys.argv[1], encoding='utf-8-sig') as f:
        o = json.load(f)
    only = sys.argv[sys.argv.index('--face') + 1] if '--face' in sys.argv else None
    work = os.path.join(o['root'], o['out'], 'work')
    for f in o['faces']:
        if only in (None, f['name']) and (f.get('art') or f.get('glow')):
            if f.get('art') and '--sheet' in sys.argv:
                os.makedirs(work, exist_ok=True)
                build(f, o['photos'], o['root'], work, work)
            print('%s\n  facing %s' % (ready_file(o, f['name']), Face(f, o['photos'], o['root']).facing()))


if __name__ == '__main__':
    main()