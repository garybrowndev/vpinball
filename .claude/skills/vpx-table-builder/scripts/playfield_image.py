"""The playfield image from a photo (step L1 of the looks plan). gen_table.py calls make() at build time.

    python -I -X utf8 playfield_image.py <spec.json> <work folder> <out.png or .webp> [--map <png>] [--fresh]

Reads the looks file the spec names (table.looks_file), with the photo's camera already in it (looks_camera.py --write).
playfield.photo is laid flat on the table at px_per_unit, over the whole playfield. A photo shows raised parts too, leaning away from
the camera: they are cut out and the playfield under them is put back, so that nothing shows twice once the real parts stand there.
What is cut out, "masks":
- "parts": every part of the spec that stands on the playfield (guides, posts, targets, ramps ...), and every plate, dome and ramp wall
  of the title's plastics file ("plastics", see plastics_image.py), each at its own height as this photo sees it. "skip" names
  parts that are not in the photo or lie under a hand outline anyway;
- "covers": what no file knows (toys, side art, brackets, screws). "outline" (or "circle": [x, y, r]) in VPX units as the flat photo
  shows it, its lean included.
What comes back, in this order:
0. "views": the print itself, where any photo shows it past the parts or through clear plastic (floor_views.py);
1. "other": the same spot in another photo, where that one shows playfield, with its light matched to this one's (not needed with "views");
2. the neighbouring art continued into the gap (continue_art.py): the parts, and covers with "put": "near". "not_from": art
   that must not be copied (figures, inserts are left out anyway): twice the same hand looks wrong;
3. a plain filling for covers that the table's own parts hide from the player: "put": "#rrggbb", or a name from "textures"
   (patches of open playfield from this photo). "soft": how wide its edge runs in, in units (default 1). "put": "ground" takes what
   the list "ground" has there: the layout of the print (roads, lanes, bare wood), painted in the order of the list. An entry has
   an "outline" or "circle", "put" (as above; {"swirl": [colours dark to light]} in a circle; {"whirl": [dark, middle, light], "circle": [x, y, r],
   "hole": its size}, brush strokes winding into a hole), "tiles": [x, y, n], n joints as seen from x, y, "line": a printed border so many
   units wide, "edge": the same along an open line, "shade": [[y, "#rrggbb", how much], ...] a colour that comes and goes along the table, "grain": rough asphalt; with "along": 16 it runs along the table, as wood does. "tread": tread plate, its ribs so many units apart. "smooth": 2 rounds the corners of the outline.
   "text": {"lines": [...], "at": [x, y], "height": of one line, "turn": degrees, "font", "ink", "rim", "wide": of the rim}: lettering, set by us.
   Outlines and colours may be read off any photo; the pictures come only from the photos named in the looks file and from here.
   "narrow": 6: a strip up to twice so many units wide between two pieces of print from "views" is blended from both sides, nothing is drawn there.
   "gaps_from_ground": outlines in which the small gaps of the first list (posts, guides) take the ground too, not the art beside them.
"copies" then put an insert back that the photo shows only in part, from its twin or from another photo ("turn", "mirror", "photo").
"ours": true takes it from the finished picture itself, as far as it is by then; "put": "#rrggbb" is plain colour.
"inserts.dim": how bright an unlit insert is against the photo (1 = as the photo has it).
--map paints what came from where: photo grey, other photo blue (through plastic light blue), continued yellow, plain red, copied green.

A finished image is kept in the work folder (looks-cache) under a hash of all that made it; --fresh makes it again.
The image shows a photo: it goes into the build on SERVER and the cabinet, never into the repo.
"""
import hashlib
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import continue_art as ca   # noqa: E402
import looks_camera as lc   # noqa: E402


def polygon(size, sx, sy, pts, soft=0):
    m = Image.new('L', size)
    ImageDraw.Draw(m).polygon([(x * sx, y * sy) for x, y in pts], fill=255)
    return np.asarray(m.filter(ImageFilter.GaussianBlur(soft)) if soft else m, float) / 255


def quilt(sample, shape, rng, tile, tries=40):
    """an area covered with patches of a sample: each patch is one of the five best fitting of `tries` random cuts (always the
    best one gives a wallpaper), half of them mirrored, and overlaps what is there by a quarter with a soft edge"""
    s = sample.astype(float)
    even = np.asarray(Image.fromarray(sample).filter(ImageFilter.GaussianBlur(min(sample.shape[:2]) / 4)), float)
    s = s - even + even.mean((0, 1))                                    # the sample's own light and shade would repeat with every patch
    tile = min(tile, *s.shape[:2])
    lap = max(2, tile // 4)
    ramp = np.minimum((np.arange(tile) + 1) / (lap + 1), 1)
    out = np.zeros((shape[0] + tile, shape[1] + tile, 3))
    for y in range(0, shape[0], tile - lap):
        for x in range(0, shape[1], tile - lap):
            there = out[y:y + tile, x:x + tile]
            cuts = []
            for _ in range(tries):
                j, i = rng.integers(0, s.shape[0] - tile + 1), rng.integers(0, s.shape[1] - tile + 1)
                c = s[j:j + tile, i:i + tile][:, ::int(rng.integers(0, 2)) * 2 - 1]
                e = (((c[:, :lap] - there[:, :lap]) ** 2).sum() if x else 0) + (((c[:lap] - there[:lap]) ** 2).sum() if y else 0)
                cuts.append((e, len(cuts), c))
            c = sorted(cuts, key=lambda v: v[:2])[int(rng.integers(0, 5))][2]
            a = np.ones((tile, tile))
            if x:
                a = a * ramp[None]
            if y:
                a = a * ramp[:, None]
            out[y:y + tile, x:x + tile] = there * (1 - a[..., None]) + c * a[..., None]
    return out[:shape[0], :shape[1]]


def color(v):
    return np.array([int(v[i:i + 2], 16) for i in (1, 3, 5)], float)


def ground(pf, src, size, sx, sy, k, rng):
    """the layout of the print, drawn from the list "ground" """
    img = np.zeros((size[1], size[0], 3))
    for g in pf['ground']:
        o = circle(*g['circle'], n=90) if 'circle' in g else g['outline']
        for _ in range(g.get('smooth', 0)):                # corners cut off
            o = [(p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t) for p, q in zip(o, list(o[1:]) + [o[0]]) for t in (.25, .75)]
        m = polygon(size, sx, sy, o, soft=k * g.get('soft', .5))
        ys, xs = np.nonzero(m > 0)
        b = (slice(ys.min(), ys.max() + 1), slice(xs.min(), xs.max() + 1))
        shape, new, put = (b[0].stop - b[0].start, b[1].stop - b[1].start), img[b].copy(), g.get('put')
        Y, X = np.mgrid[b[0], b[1]]
        Y, X = (Y + .5) / sy, (X + .5) / sx
        if isinstance(put, dict) and 'whirl' in put:       # brush strokes that wind into a dark hole
            cx, cy, r = put['circle']
            d, th = np.hypot(X - cx, Y - cy) / r, np.arctan2(Y - cy, X - cx) / 2 / math.pi % 1
            at = np.log(d + .08) * put.get('close', .9) + th    # 1 further = the next turn of the same stroke
            v = np.zeros(shape)
            for n, long, w in ((26, 5, .5), (60, 9, .35), (120, 16, .2)):
                q = rng.normal(0, 1, (long, n))
                a, b1 = at * n % n, th * long % long
                i, j, u, s = a.astype(int) % n, b1.astype(int) % long, a % 1, b1 % 1
                u, s = u * u * (3 - 2 * u), s * s * (3 - 2 * s)
                v += w * ((q[j, i] * (1 - u) + q[j, (i + 1) % n] * u) * (1 - s) + (q[(j + 1) % long, i] * (1 - u) + q[(j + 1) % long, (i + 1) % n] * u) * s)
            v = v - np.clip(1.25 - d / put['hole'], 0, 1) * 2.2 + put.get('light', 0)
            cs, x = np.array([color(c) for c in put['whirl']]), [-.35, -.2, .2, .35]     # hard edges, as from a brush: dark, middle, light
            new = np.stack([np.interp(v, x, cs[[0, 1, 1, 2], i]) for i in range(3)], -1)
        elif isinstance(put, dict):                        # water going round
            cx, cy, r = g['circle']
            d, th = np.hypot(X - cx, Y - cy) / r, np.arctan2(Y - cy, X - cx)
            wob = sum(a * np.asarray(Image.fromarray(rng.normal(0, 1, (f, f)).astype('f4')).resize(shape[::-1], Image.BICUBIC), float) for f, a in ((7, .2), (19, .09), (60, .025)))
            turn = np.log(d + .12) * 1.5 + wob              # arms that wind in, no two alike, with thin dark strokes between them
            v = .66 + .14 * np.sin(3 * th + 5 * turn) + .12 * np.sin(8 * th + 13 * turn)
            for n, k1, at, deep in ((5, 8, .86, .5), (9, 15, .88, .4), (14, 21, .9, .3)):
                v = v - deep * np.clip((np.sin(n * th + k1 * turn + n) - at) / (1 - at), 0, 1) * np.clip(1.25 - .5 * d, .4, 1)
            v = np.clip(v * np.clip((d - .1) * 5, 0, 1), 0, 1) * (len(put['swirl']) - 1)
            cs = np.array([color(c) for c in put['swirl']])
            i = np.minimum(v.astype(int), len(cs) - 2)
            new = cs[i] + (cs[i + 1] - cs[i]) * (v - i)[..., None]
        elif put and put.startswith('#'):
            new[:] = color(put)
        elif put:
            x0, y0, x1, y1 = pf['textures'][put]
            new = quilt(src[round(y0 * sy):round(y1 * sy), round(x0 * sx):round(x1 * sx)], shape, rng, round(pf.get('patch', 32) * k))
        if 'shade' in g:
            s = sorted(g['shade'])
            q = [np.interp(Y, [v[0] for v in s], c) for c in np.array([[*color(v[1]), v[2]] for v in s]).T]
            new = new * (1 - q[3][..., None]) + np.stack(q[:3], -1) * q[3][..., None]
        if g.get('grain'):
            n = sum(np.asarray(Image.fromarray(rng.normal(0, 1, (shape[0] // (f * g.get('along', 1)) + 2, shape[1] // f + 2)).astype('f4')).resize(shape[::-1], Image.BICUBIC), float)
                    for f in (2, 5, 14))
            new = new * (1 + g['grain'] * n)[..., None]
        if g.get('tread'):                                 # short ribs, every other one across
            p = float(g['tread'])
            u, v = (X + Y) / p / math.sqrt(2), (X - Y) / p / math.sqrt(2)
            a, c = np.abs(u % 1 - .5), np.abs(v % 1 - .5)
            odd = (np.floor(u) + np.floor(v)) % 2
            rib = np.where(odd > 0, np.clip(1 - a / .16, 0, 1) * np.clip((.42 - c) / .1, 0, 1), np.clip(1 - c / .16, 0, 1) * np.clip((.42 - a) / .1, 0, 1))
            new = new * (.94 + .3 * rib)[..., None]
        img[b] = img[b] * (1 - m[b][..., None]) + new * m[b][..., None]
        if g.get('line'):
            l = Image.new('L', size)
            q = [(x * sx, y * sy) for x, y in o]
            ImageDraw.Draw(l).line(q + q[:2], fill=255, width=max(1, round(g['line'] * k)), joint='curve')
            if g.get('tiles'):                             # joints all round, not beyond the line
                j, (cx, cy, n) = Image.new('L', size), g['tiles']
                for i in range(n):
                    a = 2 * math.pi * i / n
                    ImageDraw.Draw(j).line([(cx * sx, cy * sy), ((cx + 999 * math.cos(a)) * sx, (cy + 999 * math.sin(a)) * sy)], fill=255, width=max(1, round(g['line'] * k * .7)))
                l = Image.fromarray(np.maximum(np.asarray(l), (np.asarray(j) * (m > .5)).astype('u1')))
            l = np.asarray(l.filter(ImageFilter.GaussianBlur(k * .4)), float)[..., None] / 255
            img = img * (1 - l) + color(g.get('ink', '#0d1216')) * l
        if g.get('edge'):
            l = Image.new('L', size)
            for q in g['edge']:
                ImageDraw.Draw(l).line([(x * sx, y * sy) for x, y in q], fill=255, width=round(2.5 * k), joint='curve')
            l = np.asarray(l.filter(ImageFilter.GaussianBlur(k * .4)), float)[..., None] / 255
            img = img * (1 - l) + color(g.get('ink', '#0d1216')) * l
        if g.get('text'):
            img = letters(img, g['text'], sx, sy, k)
    return np.clip(img, 0, 255)


def letters(img, q, sx, sy, k):
    """a few printed words: dark letters with a light rim"""
    f = 4                                                  # drawn larger, then turned and made small
    px = q['height'] * k * f
    font = ImageFont.truetype(q.get('font', 'ariblk.ttf'), round(px * 1.25))
    rim = round(q.get('wide', 1.5) * k * f)
    side = round(max(font.getlength(s) for s in q['lines']) + 4 * rim + px * len(q['lines']) * 1.4)
    out = []
    for w in (rim, 0):
        m = Image.new('L', (side, side))
        for i, s in enumerate(q['lines']):
            ImageDraw.Draw(m).text((side / 2, side / 2 + (i - (len(q['lines']) - 1) / 2) * px * q.get('lead', 1.2)), s, fill=255, font=font, anchor='mm', stroke_width=w)
        out.append(m.rotate(q.get('turn', 0), Image.BICUBIC).resize((side // f, side // f), Image.BOX))
    x, y, n = round(q['at'][0] * sx - side / f / 2), round(q['at'][1] * sy - side / f / 2), side // f
    b = (slice(y, y + n), slice(x, x + n))
    for m, c in zip(out, (q.get('rim', '#f4f1ea'), q.get('ink', '#14100f'))):
        m = np.asarray(m, float)[..., None] / 255
        img[b] = img[b] * (1 - m) + color(c) * m
    return img


def bridge(img, strip, known, k):
    """a narrow strip between two pieces of print: across it, from the one side's colour to the other's. Copied patches (continue_art.py) would
    set foreign pieces into it, and a clear edge hides most of it anyway"""
    f = np.repeat(known[..., None], 3, -1) * 1.
    s = [np.asarray(Image.fromarray(np.clip(v * 255, 0, 255).astype('u1')).filter(ImageFilter.GaussianBlur(k * .4)), float) for v in (img / 255 * f, f)]
    even = s[0] / np.maximum(s[1], 1) * 255                               # the print beside the strip, without its noise
    out, wide = img.copy(), np.full(strip.shape, 1e9)
    for turn in (False, True):
        m, c = (known.T, even.transpose(1, 0, 2)) if turn else (known, even)
        n = m.shape[1]
        i = np.arange(n)[None]
        a = np.maximum.accumulate(np.where(m, i, -1), 1)
        b = np.minimum.accumulate(np.where(m, i, n)[:, ::-1], 1)[:, ::-1]
        y, x = np.nonzero((strip.T if turn else strip) & (a >= 0) & (b < n))
        a, b = a[y, x], b[y, x]
        u = ((x - a) / (b - a))[:, None]
        v = c[y, a] * (1 - u) + c[y, b] * u
        q = (x, y) if turn else (y, x)
        near = b - a < wide[q]
        q = (q[0][near], q[1][near])
        out[q], wide[q] = v[near], (b - a)[near]
    return out


def capsule(x, y, r0, x1, y1, r1, n=10):
    """outline of a bat: a circle at each end and the straight sides between"""
    a = math.atan2(y1 - y, x1 - x)
    t = np.linspace(math.pi / 2, 3 * math.pi / 2, n)
    return [[x + r0 * math.cos(a + v), y + r0 * math.sin(a + v)] for v in t] + [[x1 + r1 * math.cos(a + v + math.pi), y1 + r1 * math.sin(a + v + math.pi)] for v in t]


def circle(x, y, r, n=24):
    return [[x + r * math.cos(v), y + r * math.sin(v)] for v in np.linspace(0, 2 * math.pi, n, endpoint=False)]


def strip(line, width):
    """outline of a line of some width"""
    p = np.array(line, float)[:, :2]
    d = np.gradient(p, axis=0)
    n = np.c_[-d[:, 1], d[:, 0]] / np.maximum(np.hypot(*d.T), 1e-9)[:, None] * np.broadcast_to(width, (len(p),))[:, None] / 2
    return (p + n).tolist() + (p - n)[::-1].tolist()


def standing(spec, looks=None, here='.'):
    """what the spec puts on the playfield: (name, outline, lowest, highest). A clear ramp is left out (the playfield shows through it;
    its walls come from the plastics file). Of a wire ramp only the wires hide something, when the looks file has them drawn (wire_look.py)"""
    out, drawn = [], next((a for a in (looks or {}).get('add', []) if a['by'] == 'wire_look'), None)
    if drawn:
        import wire_look
        out, drawn = wire_look.shapes(spec, lc.load(os.path.join(here, drawn['file'])) if 'file' in drawn else None)
    for p in spec['parts']:
        t, n = p['type'], p['name']
        if drawn and n in drawn:
            continue
        if t == 'wall' and (p.get('visible', True) or 'guide' in p):
            o = p.get('points')
            if o is None:
                o = strip(p['guide'], float(p.get('thick', 8)))
            out.append((n, o, float(p.get('height_bottom', 0)), float(p.get('height', 50))))
        elif t == 'post':
            out.append((n, circle(p['x'], p['y'], float(p['radius']) + float(p.get('ring', 0))), 0, float(p.get('height', 50)) + 8))   # 8: its screw
        elif t == 'rubber':
            out.append((n, strip(p['posts'], 2 * (p['post_r'] + p.get('thickness', 4))), 10, 40))
        elif t in ('target', 'droptarget'):
            out.append((n, circle(p['x'], p['y'], 1.35 * float(p.get('size_x', 32)) / 2 + 2), 0, 50))
        elif t == 'bumper':
            out.append((n, circle(p['x'], p['y'], 2 * float(p['radius'])), 0, 75))
        elif t == 'flipper':
            a = math.radians(p['start'])
            out.append((n, capsule(p['x'], p['y'], 23, p['x'] + p['length'] * math.sin(a), p['y'] - p['length'] * math.cos(a), 14), 0, 50))
        elif t == 'ramp' and 'Opacity' not in p.get('material', ''):
            q = np.array(p['points'], float)
            run = np.r_[0, np.cumsum(np.hypot(*np.diff(q[:, :2], axis=0).T))]
            k = run / max(run[-1], 1e-9)
            w = p['width_bottom'] + (p['width_top'] - p['width_bottom']) * k
            for i in range(len(q) - 1):
                h = [p['height_bottom'] + (p['height_top'] - p['height_bottom']) * v for v in k[i:i + 2]]
                out.append((n, strip(q[i:i + 2], w[i:i + 2]), min(h), max(h) + p.get('wall', 0) * .85))
    return out


def plates(doc, photo):
    """plates, domes and clear ramps' walls of a plastics file, as one photo shows them. A clear plate is only its edge"""
    out = []
    for p in doc['plates']:
        h, th = float(p.get('photo_height') or p['height']), float(p.get('thickness') or doc.get('thickness', 4))
        s = (p.get('shift') or {}).get(photo, [0, 0])
        o = [[x + s[0], y + s[1]] for x, y in p['outline']]
        if p.get('material', '').endswith('Clear'):
            out += [(p['name'], strip([a, b], 5), h - th, h) for a, b in zip(o, o[1:] + o[:1]) if a != b]
        else:
            out.append((p['name'], o, h - th, h + 2))
        if p.get('dome'):
            out.append((p['name'] + ' dome', circle(*p['dome']), h, h + 24))
    for w in doc.get('occluders', []):
        out += [(w['name'], strip([a, b], w['w']), *w['z']) for a, b in zip(w['line'], w['line'][1:])]
    return out


def shade(size, sx, sy, cam, shapes, grow=0):
    """where these shapes are in the photo laid flat: bottom, top and the sides between"""
    m = Image.new('L', size)
    d = ImageDraw.Draw(m)
    for _, o, lo, hi in shapes:
        o = np.array(o, float)
        a, b = (cam.on_floor(np.c_[o, np.full(len(o), z)]) * [sx, sy] for z in (lo, hi))
        for q in [a, b] + [np.array([a[i], a[i - 1], b[i - 1], b[i]]) for i in range(len(o))]:
            d.polygon([tuple(v) for v in q.tolist()], fill=255)
    if grow:
        m = m.filter(ImageFilter.MaxFilter(2 * round(grow * sx) + 1))
    return np.asarray(m) > 0


def from_other(img, bad, img2, bad2, k):
    """the missing spots the other photo shows, in this photo's light: the ratio of both round each spot, where both show playfield"""
    both = ~(bad | bad2)
    f = 4 * k
    a, b, w = (ca.shrink(v, f) for v in (img * both[..., None], img2 * both[..., None], both[..., None].astype(float)))

    def blur(v):
        for ax in (0, 1):
            c = np.cumsum(np.pad(v, [(7, 6) if i == ax else (0, 0) for i in range(3)]), axis=ax)
            v = np.take(c, range(13, c.shape[ax]), ax) - np.take(c, range(0, c.shape[ax] - 13), ax)
        return v
    g = np.clip((blur(a) + blur(w) * 2 + 1e-3) / (blur(b) + blur(w) * 2 + 1e-3), .5, 2)
    g = np.stack([np.asarray(Image.fromarray(g[..., i].astype('f4')).resize((img.shape[1], img.shape[0]), Image.BILINEAR)) for i in range(3)], -1)
    use = bad & ~bad2
    out = img.copy()
    out[use] = np.clip(img2 * g, 0, 255)[use]
    return out, use


def make(spec_path, work, map_path=None, fresh=False):
    """(image, what it is made of). Same input, same image."""
    here = os.path.dirname(os.path.abspath(spec_path))
    spec = lc.load(spec_path)
    tb = spec['table']
    looks = lc.load(os.path.join(here, tb['looks_file']))
    pf = looks['playfield']
    ph = looks['photos'][pf['photo']]
    lights = lc.load(os.path.join(here, tb['lights_file']))
    mk = pf.get('masks', {})
    pdoc = None
    if mk.get('plastics'):
        q = os.path.join(here, mk['plastics'])
        if os.path.exists(q):
            pdoc = lc.load(q)
        else:
            print('playfield image: WARNING: no %s: plastics, domes and ramp walls stay printed on the playfield' % mk['plastics'])
    shapes = [s for s in standing(spec, looks, here) if s[0] not in mk.get('skip', [])] if mk.get('parts') else []
    code = b''.join(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), f), 'rb').read() for f in ('playfield_image.py', 'continue_art.py', 'looks_camera.py'))
    names = []
    if pf.get('views'):
        import floor_views as seen
        vd = lc.load(os.path.join(here, pf['views']))
        views, at = seen.sets(work, vd, dict(ph, name=pf['photo']), (0., 0., float(tb['width']), float(tb['height'])))
        names = [v['name'] for v in views]
        code += open(seen.__file__, 'rb').read() + json.dumps([os.path.basename(at[n]) for n in names]).encode()
    key = hashlib.sha256(code + json.dumps([pf, looks['photos'], [i[2].tolist() for i in lc.inserts(lights)], shapes, pdoc and [pdoc.get(n) for n in ('plates', 'occluders', 'thickness')],
                                            tb['width'], tb['height']], sort_keys=True).encode()).hexdigest()[:20]
    keep = os.path.join(work, 'looks-cache', 'playfield-' + key)
    if not fresh and os.path.exists(keep + '.json'):
        if map_path:
            Image.open(keep + '-map.png').save(map_path)
        return Image.open(keep + '.png').convert('RGB'), dict(lc.load(keep + '.json'), cached=True)

    W, H = float(tb['width']), float(tb['height'])
    size = tuple(round(v * pf['px_per_unit']) // 4 * 4 for v in (W, H))   # graphics cards compress in blocks of 4: stretched to fit, never cropped
    sx, sy = size[0] / W, size[1] / H
    k = pf['px_per_unit']

    def flat(p):
        return np.asarray(lc.flatten(Image.open(os.path.join(work, p['file'])).convert('RGB'), lc.flat_of(p), (0, 0, W, H), size))
    src = flat(ph)
    img = src.astype(float)
    covers = [dict(c, outline=circle(*c['circle'])) if 'circle' in c else c for c in pf.get('covers', [])]
    plain = [c for c in covers if c['put'] != 'near']

    def area(cs):
        m = np.zeros((size[1], size[0]), bool)
        for c in cs:
            m |= polygon(size, sx, sy, c['outline']) > 0
        return m
    under = area(plain)
    gap = area([c for c in covers if c['put'] == 'near']) | shade(size, sx, sy, lc.camera_of(ph), shapes + (plates(pdoc, pf['photo']) if pdoc else []), mk.get('grow', 2))
    gap &= ~under
    m = Image.fromarray(((gap | under) * 255).astype('u1'))
    f = 2 * round(3 * k) + 1                                              # slivers of the photo between two gaps go too, inserts stay
    m = np.asarray(m.filter(ImageFilter.MaxFilter(f)).filter(ImageFilter.MinFilter(f))) > 0
    m &= ~area([{'outline': p.tolist()} for _, _, p, _ in lc.inserts(lights)])
    small = (gap | m) & ~under & area([{'outline': o} for o in pf.get('gaps_from_ground', [])])
    gap &= ~small
    taken, how = np.zeros_like(gap), np.zeros(gap.shape, 'u1')
    if names:
        need = gap | under | small
        real, how = seen.compose(src, need, ~need & (np.asarray(Image.open(os.path.join(at[names[0]], 'seen.png'))) == seen.FREE), at, views, k)
        img = np.where((how > 0)[..., None], real, img)
        r = round(pf.get('narrow', 6) * k)                                # a strip up to twice as wide between two pieces of print is continued, not drawn
        slit = ~ca.grow(~ca.grow(how > 0, r), r) & need & (how == 0)
        gap, under, small = gap & (how == 0) & ~slit, under & ~slit, small & ~slit
        img = bridge(img, slit, ~(gap | under | small | slit) | (how > 0), k)
        mine = (how > 0) | slit
        mine |= ~need & ca.grow(mine, 4 * k)                              # where it meets the first photo there is no edge
    if pf.get('other') and not names:
        o = looks['photos'][pf['other']]
        hand = Image.fromarray(((area(covers)) * 255).astype('u1')).filter(ImageFilter.MaxFilter(2 * round(mk.get('other_grow', 9) * k) + 1))
        bad2 = shade(size, sx, sy, lc.camera_of(o), shapes + (plates(pdoc, pf['other']) if pdoc else []), mk.get('grow', 2)) | (np.asarray(hand) > 0)
        ins = area([{'outline': p.tolist()} for _, _, p, _ in lc.inserts(lights)])   # its inserts may be lit
        img, taken = from_other(img, gap | under, flat(o).astype(float), bad2 | ins, k)
        taken &= gap
    ins = ca.grow(area([{'outline': p.tolist()} for _, _, p, _ in lc.inserts(lights)]), 4 * k)
    hole, avoid, reach = gap & ~taken, (under & (how == 0) | ins | area(pf.get('not_from', []))) & ~gap, pf.get('reach', 110)
    f = hashlib.sha256(open(ca.__file__, 'rb').read() + np.clip(img, 0, 255).astype('u1').tobytes() + np.packbits(hole).tobytes() + np.packbits(avoid).tobytes() + repr((k, reach)).encode()).hexdigest()[:20]
    f = os.path.join(work, 'looks-cache', 'fill-%s.png' % f)              # minutes of work, and most changes are elsewhere
    if os.path.exists(f):
        img = np.where(hole[..., None], np.asarray(Image.open(f).convert('RGB'), float), img)
    else:
        img = ca.fill(img, hole, avoid, k, reach=reach)
        os.makedirs(os.path.dirname(f), exist_ok=True)
        whole(Image.fromarray(np.clip(img + .5, 0, 255).astype('u1')), f)
    done = img.copy()
    rng = np.random.default_rng(1)
    if any(c['put'] == 'ground' for c in plain) or small.any():
        base = ground(pf, src, size, sx, sy, k, np.random.default_rng(2))
        m = np.asarray(Image.fromarray((small * 255).astype('u1')).filter(ImageFilter.GaussianBlur(k / 2)), float)[..., None] / 255
        img = img * (1 - m) + base * m
        under |= small
    for c in plain:
        m = polygon(size, sx, sy, c['outline'], soft=k * c.get('soft', 1))[..., None]
        ys, xs = np.nonzero(m[..., 0] > 0)
        b = (slice(ys.min(), ys.max() + 1), slice(xs.min(), xs.max() + 1))
        if c['put'] == 'ground':
            new = base[b]
        elif c['put'].startswith('#'):
            new = color(c['put'])
        else:
            x0, y0, x1, y1 = pf['textures'][c['put']]
            t = src[round(y0 * sy):round(y1 * sy), round(x0 * sx):round(x1 * sx)]
            new = quilt(t, (b[0].stop - b[0].start, b[1].stop - b[1].start), rng, round(pf.get('patch', 32) * k))
        img[b] = img[b] * (1 - m[b]) + new * m[b]
    if names:                                                             # what was drawn runs up to the print, never over it
        w = seen.soft(mine, 1.5 * k)[..., None]
        img = img * (1 - w) + done * w
        under, gap = under & (how == 0), gap | slit                       # in the counts and on the map
    copied = np.zeros((size[1], size[0]))
    missing = np.asarray(Image.fromarray(((gap | under) * 255).astype('u1')).filter(ImageFilter.GaussianBlur(k / 2)), float) / 255
    for c in pf.get('copies', []):
        s = img.copy() if c.get('ours') else flat(looks['photos'][c['photo']]) if 'photo' in c else src
        a, r = math.radians(c.get('turn', 0)), c['r']
        R = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]]) @ np.diag([-1 if c.get('mirror') else 1, 1])
        yy, xx = np.mgrid[int((c['to'][1] - r) * sy):int((c['to'][1] + r) * sy) + 1, int((c['to'][0] - r) * sx):int((c['to'][0] + r) * sx) + 1]
        p = np.stack([(xx + .5) / sx - c['to'][0], (yy + .5) / sy - c['to'][1]], -1)
        far = np.hypot(p[..., 0], p[..., 1])
        q = p @ R + np.array(c.get('from', c['to']))                                   # R turns and mirrors, so its transpose goes back
        u, v = np.clip(q[..., 0] * sx - .5, 0, size[0] - 2), np.clip(q[..., 1] * sy - .5, 0, size[1] - 2)
        i, j = u.astype(int), v.astype(int)
        fu, fv = (u - i)[..., None], (v - j)[..., None]
        got = (s[j, i] * (1 - fu) + s[j, i + 1] * fu) * (1 - fv) + (s[j + 1, i] * (1 - fu) + s[j + 1, i + 1] * fu) * fv
        if 'put' in c:
            got = color(c['put'])
        w = np.clip((r - far) * k / 4, 0, 1)
        if 'outline' in c:                                                # a shaped insert: with its printed rim
            w = polygon(size, sx, sy, c['outline'], soft=k / 2)[yy, xx]
        if not c.get('all'):                                              # "all": the whole patch, not only what is missing
            w = w * missing[yy, xx]
        img[yy, xx] = img[yy, xx] * (1 - w[..., None]) + got * w[..., None]
        copied[yy, xx] = np.maximum(copied[yy, xx], w)
    dim = pf.get('inserts', {}).get('dim', 1)
    if dim != 1:
        for n, _, pts, _ in lc.inserts(lights):
            m = polygon(size, sx, sy, pts, soft=k / 2)[..., None]
            img *= 1 - m * (1 - dim)
    out = Image.fromarray(np.clip(img + .5, 0, 255).astype('u1'))
    g = np.repeat(np.asarray(out.convert('L'), float)[..., None], 3, -1)
    for m, col in ((gap, (255, 220, 0)), (taken | (how == 1), (60, 120, 255)), (how == 2, (120, 220, 255)), (under, (255, 40, 40)), (copied > .5, (40, 220, 40))):
        g[m] = g[m] * .5 + np.array(col) * .5
    show = Image.fromarray(g.astype('u1')).resize((size[0] // 2, size[1] // 2), Image.BOX)
    pct = {n: round(100 * float(m.mean()), 1) for n, m in (('photo', ~(gap | under) & (how == 0)), ('other_photo', taken | (how == 1)), ('through_plastic', how == 2), ('continued', gap & ~taken), ('plain', under), ('copied', copied > .5))}
    info = {'px': list(size), 'photo': pf['photo'], 'pct': pct, 'plastics': bool(pdoc)}
    os.makedirs(os.path.dirname(keep), exist_ok=True)
    whole(out, keep + '.png')
    whole(show, keep + '-map.png')
    whole(Image.fromarray(np.where(copied > .5, 5, np.where(under, 4, np.where(gap & ~taken, 3, np.where(how == 2, 2, np.where(taken | (how == 1), 1, 0))))).astype('u1')), keep + '-kind.png')   # for floor_views.py --share
    with open(keep + '.json', 'w', encoding='utf-8') as f:
        json.dump(info, f)
    if map_path:
        show.save(map_path)
    return out, info


def whole(im, path):
    """a picture other builds may be reading: into its place in one step"""
    new = path + '.%d' % os.getpid()
    im.save(new, format='PNG')
    try:
        os.replace(new, path)
    except PermissionError:                                # somebody reads it now: it has the same key, so the same content
        os.remove(new)


def main():
    lc.easy()
    spec_path, work, out = [a for a in sys.argv[1:] if not a.startswith('--')][:3]
    im, info = make(spec_path, work, sys.argv[sys.argv.index('--map') + 1] if '--map' in sys.argv else None, '--fresh' in sys.argv)
    im.save(out)
    print('playfield image: %dx%d from photo %s%s; %% of the area: %s' % (*info['px'], info['photo'], ' (kept from before)' if info.get('cached') else '', ', '.join('%s %.1f' % (n.replace('_', ' '), v) for n, v in info['pct'].items())))
    print('wrote', out)


if __name__ == '__main__':
    main()
