"""Plastics and apron of a table: their printed images from photos, their walls, and the pictures that check them (looks plan, L2).

    python -I -X utf8 plastics_image.py <looks-plastics.json> <work folder> <out folder> [--check] [--compare]

The JSON (titles/<set>/looks-plastics.json) holds numbers only: per plate its outline in VPX units, its height, which sheet it is
printed on and how to find its picture in the photos. The photos stay in the work folder, the sheets in the out folder: never in git.
Always written: sheet-<name>.webp (table-wide images, `px_per_unit` pixels per VPX unit, with alpha only where a plate is see-through) and plates.json (what
gen_table.py must build: walls with a top image). gen_table.py can also import make() and walls().
--check    outline against photo at known corners, lamps under each plate, walls that stick through a plate
--compare  photo beside the rendered plates, from each photo's own camera

How it works. VPX puts a wall's top image by table position (surface.cpp GenerateMesh), so one table-wide sheet serves many plates.
Two plates over one spot need two sheets: `low` (on the playfield's posts) and `high` (on the ramps).
A photo's camera is a 3x4 matrix P: (u, v, 1) ~ P (x, y, 1, h), h = height over the playfield. A raised plate is sampled at its own
height, so it lands where it is and not where it seems to lie. `shift` moves the outline onto the photo first (the photographed
machine is not the drawing to the unit). Where one photo has something in front of a plate (`hide`, `occluders`), the other one is
used; where both do, `fill` or the surrounding print closes the gap.
"""
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter


def load(p):
    with open(p, encoding='utf-8-sig') as f:
        return json.load(f)


def project(P, pts, h=None):
    """photo pixels of plan points [[x, y]] at height h, or of [[x, y, h]]"""
    p = np.atleast_2d(np.array(pts, float))
    z = p[:, 2] if h is None else np.full(len(p), float(h))
    q = np.c_[p[:, :2], np.ones(len(p)), z] @ P.T
    return q[:, :2] / q[:, 2:]


def plane(P, h):
    """3x3: plan (x, y, 1) at height h -> photo"""
    return np.c_[P[:, 0], P[:, 1], P[:, 2] + h * P[:, 3]]


def unproject(P, uv, h):
    """plan points of photo pixels that lie at height h"""
    q = np.c_[np.atleast_2d(np.array(uv, float)), np.ones(len(np.atleast_2d(uv)))] @ np.linalg.inv(plane(P, h)).T
    return q[:, :2] / q[:, 2:]


def homography(src, dst):
    src, dst = np.array(src, float), np.array(dst, float)
    a, s, d = [], np.abs(src).max(), np.abs(dst).max()
    for (x, y), (u, v) in zip(src / s, dst / d):
        a += [[x, y, 1, 0, 0, 0, -u * x, -u * y, -u], [0, 0, 0, x, y, 1, -v * x, -v * y, -v]]
    H = np.linalg.svd(np.array(a))[2][-1].reshape(3, 3)
    H = np.diag([d, d, 1]) @ H @ np.diag([1 / s, 1 / s, 1])
    return H / H[2, 2]


def apply(H, pts):
    q = np.c_[np.atleast_2d(np.array(pts, float)), np.ones(len(np.atleast_2d(pts)))] @ H.T
    return q[:, :2] / q[:, 2:]


def inside(p, o):
    c = False
    for (x1, y1), (x2, y2) in zip(o, o[1:] + o[:1]):
        if (y1 > p[1]) != (y2 > p[1]) and p[0] < (x2 - x1) * (p[1] - y1) / (y2 - y1) + x1:
            c = not c
    return c


class Looks:
    def __init__(self, path, work):
        self.d = load(path)
        self.work = work
        self.k = float(self.d['px_per_unit'])
        self.size = (self.d['width'], self.d['height'])
        self.P = {n: np.array(p['P'], float) for n, p in self.d['photos'].items()}
        self.im = {}

    def photo(self, n):
        if n not in self.im:
            self.im[n] = Image.open(os.path.join(self.work, self.d['photos'][n]['file'])).convert('RGB')
        return self.im[n]

    def to_photo(self, plate, n):
        """3x3 for this plate: plan -> photo n, with the plate's own registration"""
        if n in plate.get('pairs', {}):                         # four or more corners read in the photo: exact, whatever the height
            q = plate['pairs'][n]
            return homography([a for a, _ in q], [b for _, b in q])
        dx, dy = plate.get('shift', {}).get(n, (0, 0))
        return plane(self.P[n], plate.get('photo_height', plate['height'])) @ np.array([[1, 0, dx], [0, 1, dy], [0, 0, 1.]])

    def mask(self, polys, box, blur=0.):
        """1 inside the polygons; box = plan (x0, y0) and pixel size"""
        (x0, y0), (w, h) = box
        m = Image.new('L', (w, h), 0)
        d = ImageDraw.Draw(m)
        for o in polys:
            d.polygon([((x - x0) * self.k, (y - y0) * self.k) for x, y in o], fill=255)
        if blur:
            m = m.filter(ImageFilter.GaussianBlur(blur))
        return np.asarray(m, float) / 255

    def hidden(self, plate, n, box):
        """what stands in front of the plate in photo n: (solid things: 1 = gone, see-through ramp walls: 1 = there but smeared)"""
        (x0, y0), (w, h) = box
        back = np.linalg.inv(self.to_photo(plate, n))
        solid, smear = Image.new('L', (w, h), 0), Image.new('L', (w, h), 0)
        d = ImageDraw.Draw(solid)

        def put(o):
            d.polygon([tuple((v - (x0, y0)) * self.k) for v in np.array(o, float)], fill=255)
        for o in plate.get('hide', {}).get(n, []):
            put(o)
        if n in plate.get('only', {}):                          # the print is clean only here (plan polygons)
            keep = 255 - self.mask(plate['only'][n], box) * 255
            solid.paste(Image.fromarray(keep.astype('uint8')))
            d = ImageDraw.Draw(solid)
        for q in self.d['plates']:                              # a printed plate higher up, or the prints on a clear one
            if q['height'] <= plate['height'] + 5:
                continue
            for o in [f['outline'] for f in q.get('films', [])] or ([q['outline']] if q['print'] == 'printed' else []):
                put(apply(back, apply(self.to_photo(q, n), o)))
        s = ImageDraw.Draw(smear)
        for c in self.d.get('occluders', []):
            if c['z'][0] >= plate['height']:
                for z in np.linspace(*c['z'], 4):
                    q = (apply(back, project(self.P[n], c['line'], z)) - (x0, y0)) * self.k
                    s.line([tuple(v) for v in q], fill=255, width=max(1, int(round(c['w'] * self.k))), joint='curve')
        soft = ImageFilter.GaussianBlur(.75 * self.k)
        return [np.asarray(m.filter(soft), float) / 255 for m in (solid, smear)]

    def patch(self, box, h, photo='le'):
        """a piece of a photo, plan box at height h, at sheet resolution"""
        x0, y0, x1, y1 = box
        size = (int((x1 - x0) * self.k), int((y1 - y0) * self.k))
        M = plane(self.P[photo], h) @ np.array([[1 / self.k, 0, x0], [0, 1 / self.k, y0], [0, 0, 1.]])
        return np.asarray(self.photo(photo).transform(size, Image.PERSPECTIVE, tuple((M / M[2, 2]).ravel()[:8]), Image.BICUBIC), float)

    def art(self, plate):
        """(rgb 0-255 float, alpha 0-1, (x0, y0)) of one printed plate"""
        o = np.array(plate['outline'], float)
        pad = 3
        x0, y0 = np.floor(o.min(0)) - pad
        x1, y1 = np.ceil(o.max(0)) + pad
        w, h = int((x1 - x0) * self.k), int((y1 - y0) * self.k)
        box = ((x0, y0), (w, h))
        S = np.array([[1 / self.k, 0, x0], [0, 1 / self.k, y0], [0, 0, 1.]])
        body = self.mask([plate['outline']], box)
        rgb = None
        for n in plate.get('from', ['le']):
            M = self.to_photo(plate, n) @ S
            t = np.asarray(self.photo(n).transform((w, h), Image.PERSPECTIVE, tuple((M / M[2, 2]).ravel()[:8]), Image.BICUBIC), float)
            solid, smear = self.hidden(plate, n, box)
            vis = np.clip(1 - 2 * solid, 0, 1)
            good = vis * (1 - .8 * smear)                       # behind a clear wall is better than nothing, but not by much
            if rgb is None:
                rgb, see, best = t, vis, good
                continue
            both = (best > .95) & (good > .95) & (body > .9)
            if both.sum() > 200:                                # the second photo in the first one's light
                t = np.clip(t * np.clip((np.median(rgb[both], 0) + 1) / (np.median(t[both], 0) + 1), .5, 2.), 0, 255)
            take = np.clip((good - best) / .3, 0, 1)[..., None]
            rgb = rgb * (1 - take) + t * take
            see, best = np.maximum(see, vis), np.maximum(best, good)
        rgb = self.fill(plate, rgb, see, body, box)
        for p in plate.get('paint', []):                        # what has to go: a lit dome, a glare spot
            m = self.mask([p['outline']], box, 1.2)[..., None]
            c = np.array([int(p['color'][i:i + 2], 16) for i in (1, 3, 5)], float)
            rgb = rgb * (1 - m) + c * m
        a = np.ones_like(body)
        if 'films' in plate:                                    # clear plastic with prints on it: opaque only where there is print
            clear = np.array(plate.get('clear_rgb', [215, 220, 225]), float)
            on = np.zeros_like(body)
            for f in plate['films']:
                on = np.maximum(on, self.mask([f['outline']], box, 1.5) * f.get('alpha', .85))
            mix = np.clip(on / .4, 0, 1)[..., None]
            rgb = rgb * mix + clear * (1 - mix)
            a = np.maximum(np.full_like(body, float(plate.get('clear_alpha', .1))), on)
        for hole in plate.get('holes', []):
            a = a * (1 - self.mask([hole], box, .8))
        return rgb, a, box

    def shapes(self, new, L, box):
        """plain shapes of our own over the filler: {"poly": [[x, y], ...]}, {"ring": [x, y, r0, r1]}, {"sector": [x, y, r0, r1, from, to]}
        (degrees, 0 = to the right, 90 = toward the player), each with its "color" """
        (x0, y0), (w, h) = box
        X, Y = np.meshgrid(x0 + (np.arange(w) + .5) / self.k, y0 + (np.arange(h) + .5) / self.k)
        for s in L:
            c = np.array([int(s['color'][i:i + 2], 16) for i in (1, 3, 5)], float)
            if 'poly' in s:
                m = self.mask([s['poly']], box, .6)
            else:
                x, y, r0, r1 = (s.get('ring') or s['sector'])[:4]
                r = np.hypot(X - x, Y - y)
                m = np.clip((r - r0) * self.k + .5, 0, 1) * np.clip((r1 - r) * self.k + .5, 0, 1) if r0 > 0 else np.clip((r1 - r) * self.k + .5, 0, 1)
                if 'sector' in s:
                    a0, a1 = s['sector'][4:]
                    m = m * ((np.degrees(np.arctan2(Y - y, X - x)) - a0) % 360 < a1 - a0)
            new = new * (1 - m[..., None]) + c * m[..., None]
        return new

    def fill(self, plate, rgb, see, body, box):
        """close what no photo shows: a mirrored tile of the same print, one colour, or the surrounding colours running in; "shapes" on top"""
        f = plate.get('fill', {})
        keep = np.clip((see - .3) / .5, 0, 1)[..., None]
        h, w = see.shape
        if 'clone' in f:                                        # "clone": plan box, "at": its height in the LE photo (default: this plate's)
            t = self.patch(f['clone'], f.get('at', plate['height']))
            t = np.concatenate([t, t[:, ::-1]], 1)
            t = np.concatenate([t, t[::-1]], 0)
            new = np.tile(t, (h // t.shape[0] + 1, w // t.shape[1] + 1, 1))[:h, :w]
        elif 'color' in f:
            new = np.ones((h, w, 1)) * np.array([int(f['color'][i:i + 2], 16) for i in (1, 3, 5)], float)
        else:                                                   # average down until every gap has a colour, then smoothly back up
            q = (see * (body > .5) > .95).astype(float)
            lev = [(rgb * q[..., None], q)]
            while min(lev[-1][1].shape) > 2:
                c, q = lev[-1]
                H, W = q.shape
                c = np.pad(c, ((0, H % 2), (0, W % 2), (0, 0)))
                q = np.pad(q, ((0, H % 2), (0, W % 2)))
                lev.append((c.reshape(c.shape[0] // 2, 2, -1, 2, 3).sum((1, 3)) / 4, q.reshape(q.shape[0] // 2, 2, -1, 2).sum((1, 3)) / 4))
            new = None
            for c, q in reversed(lev):
                H, W = q.shape
                if new is None:
                    new = np.ones((H, W, 1)) * c.sum((0, 1)) / max(q.sum(), 1e-6)
                    continue
                big = np.dstack([np.asarray(Image.fromarray(new[..., i].astype('float32')).resize((W, H), Image.BILINEAR)) for i in range(3)])
                n = np.minimum(q * 2, 1)[..., None]
                new = c / np.maximum(q, 1e-6)[..., None] * n + big * (1 - n)
        if 'shapes' in f:
            new = self.shapes(np.broadcast_to(new, (h, w, 3)), f['shapes'], box)
        return rgb * keep + new * (1 - keep)

    def sheets(self):
        out = {}
        for s in self.d['sheets']:
            W, H = (int(v * self.k) // 4 * 4 for v in self.size)       # GPU texture compression wants multiples of 4
            rgb, a = np.zeros((H, W, 3)), np.zeros((H, W))
            cover = np.zeros((H, W))
            for p in sorted((p for p in self.d['plates'] if p.get('sheet') == s), key=lambda p: p['height']):
                c, al, ((x0, y0), (w, h)) = self.art(p)
                m = self.mask([p['outline']], ((x0, y0), (w, h)))
                m = np.asarray(Image.fromarray((m * 255).astype('uint8')).filter(ImageFilter.MaxFilter(5)), float) / 255   # a rim of 1 unit past the outline
                X, Y = int(round(x0 * self.k)), int(round(y0 * self.k))
                sx, sy = max(0, -X), max(0, -Y)
                X, Y = max(0, X), max(0, Y)
                w, h = min(w - sx, W - X), min(h - sy, H - Y)
                m = m[sy:sy + h, sx:sx + w]
                keep = np.where(cover[Y:Y + h, X:X + w] > 0, p['height'] >= cover[Y:Y + h, X:X + w], True)
                t = (m > .5) & keep
                rgb[Y:Y + h, X:X + w][t] = c[sy:sy + h, sx:sx + w][t]
                a[Y:Y + h, X:X + w][t] = al[sy:sy + h, sx:sx + w][t]
                cover[Y:Y + h, X:X + w][t] = p['height']
            im = Image.fromarray(np.dstack([np.clip(rgb, 0, 255), a * 255]).round().astype('uint8'), 'RGBA')
            if not any('films' in p for p in self.d['plates'] if p.get('sheet') == s):      # nothing to see through: no alpha channel
                im = im.convert('RGB')
            out[s] = im
        return out


def walls(looks):
    """the plates as gen_table.py wall parts: no collision, looks only"""
    out = []
    for p in looks['plates']:
        t = p.get('thickness', looks['thickness'])
        q = {'type': 'wall', 'name': 'Pl_' + p['name'], 'points': p['outline'], 'height': p['height'], 'height_bottom': round(p['height'] - t, 2), 'toy': True,
             'material': p['material'], 'side_material': p['side_material']}
        if p.get('sheet'):
            q['image'] = looks['sheets'][p['sheet']]['image']
        out.append(q)
    return out


def make(path, work, out):
    """write the sheets and plates.json; returns {image name: file} and the wall parts"""
    L = Looks(path, work)
    os.makedirs(out, exist_ok=True)
    files = {}
    sh = L.sheets()
    for s, im in sh.items():
        f = os.path.join(out, 'sheet-%s.webp' % s)
        im.save(f, quality=95, method=4, exact=True)
        files[L.d['sheets'][s]['image']] = f
    parts = walls(L.d)
    with open(os.path.join(out, 'plates.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump({'images': {k: os.path.basename(v) for k, v in files.items()}, 'materials': L.d['materials'], 'parts': parts}, f, indent=1)
    return L, sh, files, parts


def render(L, sh, n, box, k):
    """the plates as photo n's camera sees them, over the photo turned grey (only its box, k times as large)"""
    x0, y0, x1, y1 = box
    size = (int((x1 - x0) * k), int((y1 - y0) * k))
    base = L.photo(n).crop(box).resize(size, Image.LANCZOS).convert('L').convert('RGB')
    base = Image.blend(base, Image.new('RGB', size, (60, 60, 60)), .55).convert('RGBA')
    for p in sorted(L.d['plates'], key=lambda p: p['height']):   # flat plates seen from above: lowest first is exact
        q = (project(L.P[n], p['outline'], p['height']) - (x0, y0)) * k
        lo = np.maximum(np.floor(q.min(0)).astype(int) - 1, 0)
        hi = np.minimum(np.ceil(q.max(0)).astype(int) + 2, size)
        if (hi <= lo).any():
            continue
        s = tuple(int(v) for v in hi - lo)
        T = np.array([[1 / k, 0, x0 + lo[0] / k], [0, 1 / k, y0 + lo[1] / k], [0, 0, 1.]])
        M = np.diag([L.k, L.k, 1]) @ np.linalg.inv(plane(L.P[n], p['height'])) @ T
        m = Image.new('L', s, 0)
        line = [tuple(v) for v in q - lo]
        ImageDraw.Draw(m).polygon(line, fill=255)
        mat = L.d['materials'][p['material']]
        op = mat['opacity'] if mat.get('is_opacity_active') else 1.
        if p.get('sheet'):
            t = sh[p['sheet']].transform(s, Image.PERSPECTIVE, tuple((M / M[2, 2]).ravel()[:8]), Image.BICUBIC).convert('RGBA')
        else:
            c = mat['base_color']                               # 0x00BBGGRR
            t = Image.new('RGBA', s, (c & 255, c >> 8 & 255, c >> 16 & 255, 255))
        t.putalpha(Image.fromarray((np.asarray(t.getchannel('A'), float) * np.asarray(m, float) / 255 * op).astype('uint8')))
        if p['print'] != 'printed':
            ImageDraw.Draw(t).line(line + line[:1], fill=(225, 235, 245, 255), width=1)
        base.alpha_composite(t, tuple(int(v) for v in lo))
    return base.convert('RGB')


def compare(L, sh, out):
    made = []
    for c in L.d['views']:
        a = L.photo(c['photo']).crop(c['box'])
        k = c.get('zoom', 1)
        a = a.resize((int(a.width * k), int(a.height * k)), Image.LANCZOS)
        b = render(L, sh, c['photo'], c['box'], k)
        s = Image.new('RGB', (a.width * 2 + 8, a.height), 'white')
        s.paste(a, (0, 0))
        s.paste(b, (a.width + 8, 0))
        f = os.path.join(out, 'compare-%s-%s.png' % (c['name'], c['photo']))
        s.save(f)
        made.append(f)
    return made


def corners(L):
    """how far each plate, as built, is from the photo, in VPX units at the plate's height. (name, photo, height, kind, distances)"""
    rows = []
    for p in L.d['plates']:
        for n, q in p.get('corners', {}).items():
            rows.append((p['name'], n, p['height'], 'corners', [float(np.hypot(*(unproject(L.P[n], uv, p['height'])[0] - xy))) for xy, uv in q]))
        for n in p.get('shift', {}):                            # the whole outline, where its edges sit in the photo
            e = np.hypot(*(unproject(L.P[n], apply(L.to_photo(p, n), p['outline']), p['height']) - np.array(p['outline'], float)).T)
            rows.append((p['name'], n, p['height'], 'outline', [float(np.mean(e)), float(e.max())]))
        for n, q in p.get('pairs', {}).items():
            e = [float(np.hypot(*(unproject(L.P[n], uv, p['height'])[0] - xy))) for xy, uv in q]
            rows.append((p['name'], n, p['height'], 'corners', e))
    return rows


def lamps_under(L, lights):
    """every lamp of a lights file (gen_table.lights_from_figure parts) that sits under a plate"""
    out = []
    for l in lights:
        w = [p for p in L.d['plates'] if inside((l['x'], l['y']), p['outline'])]
        if w:
            out.append((l['name'], l['lamp'], l['x'], l['y'], 'glow at %g' % l['height'] if l.get('bulb') else 'insert', [(p['name'], p['height'], p['print']) for p in w]))
    return out


def sticking_through(L, spec):
    """visible playfield walls and posts higher than the underside of a plate over them: (name, top, plate, underside, whole wall under plates)"""
    out = []
    for q in spec['parts']:
        if q['type'] not in ('wall', 'post') or q.get('visible') is False or float(q.get('height_bottom', 0)) > 40:
            continue
        pts = q.get('points') or ([[q['x'], q['y']]] if 'x' in q else q.get('guide', []))
        top = float(q.get('height', 50))
        whole = all(any(inside(a, p['outline']) for p in L.d['plates'] if p['print'] == 'printed') for a in pts)
        for p in L.d['plates']:
            low = p['height'] - p.get('thickness', L.d['thickness'])
            if top > low + .01 and any(inside(a, p['outline']) for a in pts):
                out.append((q['name'], top, p['name'], round(low, 1), whole))
    return out


def main():
    a = [v for v in sys.argv[1:] if not v.startswith('--')]
    path, work, out = a[:3]
    L, sh, files, parts = make(path, work, out)
    for n, f in files.items():
        print('%s: %s, %dx%d, %d KB' % (n, f, *sh[[s for s in sh if L.d['sheets'][s]['image'] == n][0]].size, os.path.getsize(f) // 1024))
    print('%d plates: %s' % (len(parts), ', '.join('%d %s' % (sum(p['print'] == k for p in L.d['plates']), k) for k in ('printed', 'clear', 'clear with prints'))))
    if '--check' in sys.argv:
        print('plates against the photos (VPX units; outline = mean and worst of its points):')
        for n, ph, h, kind, e in corners(L):
            print('  %-20s %-8s at %5.1f  %-8s %s' % (n, ph, h, kind, ' '.join('%.1f' % v for v in e)))
        here = os.path.dirname(os.path.abspath(path))
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import gen_table
        spec = load(os.path.join(here, 'spec.json'))
        print('lamps under plates:')
        for r in lamps_under(L, gen_table.lights_from_figure(os.path.join(here, spec['table']['lights_file']))):
            print('  %-7s lamp %-4d %6.1f,%6.1f %-12s %s' % (*r[:5], '; '.join('%s at %g (%s)' % v for v in r[5])))
        print('walls that stick through:')
        for r in sticking_through(L, spec):
            print('  %s, top %g, through %s (underside %g)%s' % (*r[:4], ': all of it is under printed plates, hide it' if r[4] else ''))
    if '--compare' in sys.argv:
        print('\n'.join(compare(L, sh, out)))


if __name__ == '__main__':
    main()
