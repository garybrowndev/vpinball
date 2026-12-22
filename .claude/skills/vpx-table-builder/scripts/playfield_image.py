"""The playfield image from a photo (step L1 of the looks plan). gen_table.py calls make() at build time.

    python -I -X utf8 playfield_image.py <spec.json> <work folder> <out.png or .webp> [--map <png>]

Reads the looks file the spec names (table.looks_file), with the photo's camera already in it (looks_camera.py --write):
- the photo named in playfield.photo is laid flat on the table at px_per_unit, over the whole playfield;
- "covers": the areas where the photo shows something above the playfield (a house, a ramp, a flipper) and not the playfield
  itself. Outlines are in VPX units as the flat photo shows them, so a raised part's outline includes its lean. "soft": how wide its edge runs in (default 1). "put" says what goes there:
    "photo"      leave the photo as it is, for now (a flat plastic that its own step will replace);
    "#rrggbb"    one colour;
    "<name>"     no source shows this area: it is covered with patches of that "textures" sample, open playfield of the same photo;
- "copies": an insert the photo shows only in part gets the missing part from a twin ("turn" degrees, "mirror"), only inside covers;
- "inserts.dim": how bright an unlit insert is against the photo (1 = as the photo has it).
--map paints what came from where: photo grey, filled red, copied green, left as photo yellow.

The image shows a photo: it goes into the build on SERVER and the cabinet, never into the repo.
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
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


def make(spec_path, work, map_path=None):
    """(image, what it is made of). Same input, same image."""
    here = os.path.dirname(os.path.abspath(spec_path))
    tb = lc.load(spec_path)['table']
    looks = lc.load(os.path.join(here, tb['looks_file']))
    pf = looks['playfield']
    ph = looks['photos'][pf['photo']]
    W, H = float(tb['width']), float(tb['height'])
    size = tuple(round(v * pf['px_per_unit']) // 4 * 4 for v in (W, H))   # graphics cards compress in blocks of 4: stretched to fit, never cropped
    sx, sy = size[0] / W, size[1] / H
    im = lc.flatten(Image.open(os.path.join(work, ph['file'])).convert('RGB'), lc.flat_of(ph), (0, 0, W, H), size)
    src = np.asarray(im)
    img = src.astype(float)
    k = pf['px_per_unit']
    covers = pf.get('covers', [])
    fills = [c for c in covers if c['put'] != 'photo']
    hole = np.zeros((size[1], size[0]), bool)
    for c in fills:
        hole |= polygon(size, sx, sy, c['outline']) > 0
    rng = np.random.default_rng(1)
    for c in fills:
        m = polygon(size, sx, sy, c['outline'], soft=k * c.get('soft', 1))[..., None]
        ys, xs = np.nonzero(m[..., 0] > 0)
        b = (slice(ys.min(), ys.max() + 1), slice(xs.min(), xs.max() + 1))
        if c['put'].startswith('#'):
            new = np.array([int(c['put'][i:i + 2], 16) for i in (1, 3, 5)], float)
        else:
            x0, y0, x1, y1 = pf['textures'][c['put']]
            t = src[round(y0 * sy):round(y1 * sy), round(x0 * sx):round(x1 * sx)]
            new = quilt(t, (b[0].stop - b[0].start, b[1].stop - b[1].start), rng, round(pf.get('patch', 32) * k))
        img[b] = img[b] * (1 - m[b]) + new * m[b]
    copied = np.zeros((size[1], size[0]))
    for c in pf.get('copies', []):
        a, r = math.radians(c.get('turn', 0)), c['r']
        R = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]]) @ np.diag([-1 if c.get('mirror') else 1, 1])
        yy, xx = np.mgrid[int((c['to'][1] - r) * sy):int((c['to'][1] + r) * sy) + 1, int((c['to'][0] - r) * sx):int((c['to'][0] + r) * sx) + 1]
        p = np.stack([(xx + .5) / sx - c['to'][0], (yy + .5) / sy - c['to'][1]], -1)
        far = np.hypot(p[..., 0], p[..., 1])
        q = p @ R + np.array(c['from'])                                   # R turns and mirrors, so its transpose goes back
        u, v = np.clip(q[..., 0] * sx - .5, 0, size[0] - 2), np.clip(q[..., 1] * sy - .5, 0, size[1] - 2)
        i, j = u.astype(int), v.astype(int)
        fu, fv = (u - i)[..., None], (v - j)[..., None]
        got = (src[j, i] * (1 - fu) + src[j, i + 1] * fu) * (1 - fv) + (src[j + 1, i] * (1 - fu) + src[j + 1, i + 1] * fu) * fv
        w = np.clip((r - far) * k / 4, 0, 1)
        if 'outline' in c:                                                # a shaped insert: with its printed rim
            w = polygon(size, sx, sy, c['outline'], soft=k / 2)[yy, xx]
        w = w * np.asarray(Image.fromarray((hole * 255).astype('u1')).filter(ImageFilter.GaussianBlur(k / 2)), float)[yy, xx] / 255
        img[yy, xx] = img[yy, xx] * (1 - w[..., None]) + got * w[..., None]
        copied[yy, xx] = np.maximum(copied[yy, xx], w)
    dim = pf.get('inserts', {}).get('dim', 1)
    if dim != 1:
        for n, _, pts, _ in lc.inserts(lc.load(os.path.join(here, tb['lights_file']))):
            m = polygon(size, sx, sy, pts, soft=k / 2)[..., None]
            img *= 1 - m * (1 - dim)
    out = Image.fromarray(np.clip(img + .5, 0, 255).astype('u1'))
    left = np.zeros_like(hole)
    for c in covers:
        if c['put'] == 'photo':
            left |= polygon(size, sx, sy, c['outline']) > 0
    left &= ~hole
    if map_path:
        g = np.repeat(np.asarray(out.convert('L'), float)[..., None], 3, -1)
        for m, col in ((left, (255, 220, 0)), (hole, (255, 40, 40)), (copied > .5, (40, 220, 40))):
            g[m] = g[m] * .5 + np.array(col) * .5
        Image.fromarray(g.astype('u1')).resize((size[0] // 2, size[1] // 2), Image.BOX).save(map_path)
    info = {'px': list(size), 'photo': pf['photo'], 'filled_pct': round(100 * float(hole.mean()), 1), 'copied_pct': round(100 * float((copied > .5).mean()), 1),
            'left_as_photo_pct': round(100 * float(left.mean()), 1)}
    return out, info


def main():
    lc.easy()
    spec_path, work, out = [a for a in sys.argv[1:] if not a.startswith('--')][:3]
    im, info = make(spec_path, work, sys.argv[sys.argv.index('--map') + 1] if '--map' in sys.argv else None)
    im.save(out)
    print('playfield image: %dx%d from photo %s; %.1f %% filled, %.1f %% copied from a twin, %.1f %% raised plastics left as the photo has them' % (
        *info['px'], info['photo'], info['filled_pct'], info['copied_pct'], info['left_as_photo_pct']))
    print('wrote', out)


if __name__ == '__main__':
    main()
