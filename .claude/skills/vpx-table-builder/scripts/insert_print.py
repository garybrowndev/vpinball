"""Dark print stays dark on lit inserts, without a draw call more: VPX draws the insert lights after GI, and the print itself gets a little more ink.

looks_build.py does it when the looks file has  "insert_print": {...}  ({} takes every value below):
  "ink"             how much darker the print on an insert becomes in the playfield picture (default 0.6; 0 = leave the picture alone)
  "lo", "hi"        a spot counts as print when it is darker than lo x the insert's own bright ground, as ground above hi x (default 0.22, 0.45;
                    brightest colour channel, sRGB). In between it runs over softly
  "min", "max"      how much of an insert must be / may be print, or its picture is left alone (default 0.04, 0.6): plain arrows have none
  "skip", "only"    lamp names (L12) whose picture to leave alone, or the only ones to take
  "grow"            how far past the insert's outline print is looked for, in units (default 1)
As a program, to see it without a build:
    python -X utf8 insert_print.py <spec.json> <playfield picture> <out folder>
      insert-print-check.jpg (each insert: as it is, what counts as print, with the ink), and what was left alone
    python -X utf8 insert_print.py <spec.json> <playfield picture> --still <VPX still in the player's view> [more stills] [--work=<folder>]
      how much brighter the ground is than the print, in linear light, over all inserts with print; with the title's work folder first the photo itself

Why letters turned grey. An insert light adds "art + lamp" to the playfield, multiplied by the picture (light.cpp Render, fs_classic_light.sc): the
letters stay dark. But RenderPass.cpp draws it among the opaque parts, before the GI lamps, and those multiply what is there by about 3
(fs_light.sc with light.cpp's blend). The lit ground then stands far above white, and where it meets a letter inside one pixel, that surplus wins
over the black. Elvira: 20 to 1 with the insert lamps alone, 8 to 1 with GI on top; the photo has 36 to 1.
The cure. light.cpp draws an insert light with the see-through parts when the material of the wall it stands on is see-through, and "depth_bias"
then puts it behind GI in the order. So every insert light stands on DECK, a wall under the whole playfield that is never drawn, has no collision
and wears a copy of the playfield's material, and gets BIAS. No light is drawn that was not drawn before: 0 draw calls more. That alone
gives 14 to 1, with the ink 21 to 1 (measured, 4K stills, medians of 62 inserts). Tried and left out: a see-through layer with only the print
over the inserts: 25 to 1 with the lights after GI, 6 to 7 to 1 with the lights before it (stills of 1350 x 2400), and one draw call.
Cupped Inserts (F12, Playfield Wear: worn inserts the ball drops into) finds inserts by the lights that stand on no wall (CuppedInserts.cpp Build).
So each insert light leaves a stand-in there, STAND_IN + its name: same outline, never lit, never drawn.
"""
import copy
import glob
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import looks_camera as lc   # noqa: E402

DECK = 'InsertDeck'      # the wall and its material
BIAS = -1.               # RenderPass.cpp sorts by "depth_bias - height", largest first: after what lies on the playfield, before all that is higher
STAND_IN = 'Cup_'
FINE = 4                 # print is looked for at this many pixels per unit


def load(p):
    with open(p, encoding='utf-8-sig') as f:
        return json.load(f)


def material(playfield, plan=None):
    """the playfield's own material, "see-through" at full strength. plan: the light plan's values for it ({"base_color": {"value": ...}})"""
    m = {k: v for k, v in playfield.items() if k != '$type'}
    m.update({k: v['value'] for k, v in (plan or {}).items() if isinstance(v, dict) and 'value' in v})
    m.update(is_opacity_active=True, opacity=1., edge_alpha=0.)
    return m


def pieces(img, lights, size, cfg):
    """per insert with print: name, box in units, picture with the print as alpha (RGBA), share of print; and the names without print"""
    lo, hi, grow = cfg.get('lo', .22), cfg.get('hi', .45), cfg.get('grow', 1.)
    sx, sy = img.width / size[0], img.height / size[1]
    out, plain = [], []
    for name, _, pts, normals in lc.inserts(lights):
        lamp = 'L%s' % name
        if lamp in cfg.get('skip', []) or lamp not in cfg.get('only', [lamp]):
            continue
        o = np.asarray(pts, float) + grow * np.asarray(normals, float)
        x0, y0 = np.maximum(np.floor(o.min(0) - 1), 0)
        x1, y1 = np.minimum(np.ceil(o.max(0) + 1), size)
        w, h = int((x1 - x0) * FINE), int((y1 - y0) * FINE)
        a = np.asarray(img.resize((w, h), Image.LANCZOS, (x0 * sx, y0 * sy, min(x1 * sx, img.width), min(y1 * sy, img.height))), float)
        m = Image.new('L', (w * 4, h * 4))
        ImageDraw.Draw(m).polygon([((x - x0) * FINE * 4, (y - y0) * FINE * 4) for x, y in o], fill=255)
        m = np.asarray(m.resize((w, h), Image.BOX), float) / 255
        v = a.max(2)
        ground = np.percentile(v[m > .5], 90)
        d = np.clip((hi - v / max(ground, 1)) / (hi - lo), 0, 1)
        d = d * d * (3 - 2 * d) * m
        inner = Image.new('L', (w, h))                      # the share is counted inside: a dark ring round the insert is no print
        c = o.mean(0)
        ImageDraw.Draw(inner).polygon([(((x - c[0]) * .75 + c[0] - x0) * FINE, ((y - c[1]) * .75 + c[1] - y0) * FINE) for x, y in o], fill=255)
        share = float((d[np.asarray(inner) > 0] > .5).mean())
        if not cfg.get('min', .04) <= share <= cfg.get('max', .6):
            plain.append(lamp)
            continue
        out.append((lamp, (x0, y0, x1, y1), np.dstack([a, d * 255]).round().clip(0, 255).astype('u1'), share))
    return out, plain


def paint(img, P, size, ink):
    """the playfield picture with the print darker by `ink`"""
    a = np.asarray(img, float).copy()
    sx, sy = img.width / size[0], img.height / size[1]
    for _, (x0, y0, x1, y1), rgba, _ in P:
        l, t, r, b = (int(round(v)) for v in (x0 * sx, y0 * sy, x1 * sx, y1 * sy))
        d = np.asarray(Image.fromarray(rgba[..., 3]).resize((r - l, b - t), Image.BOX), float) / 255
        a[t:b, l:r] *= (1 - ink * d)[..., None]
    return Image.fromarray(a.round().clip(0, 255).astype('u1'))


def deck(wall, dragpoints, size, group, image):
    """the wall the insert lights stand on. wall: any finished wall; dragpoints: gen_table's own function"""
    w = copy.deepcopy(wall)
    W, H = size
    w.update(part_group=group, named_layer=group, ui_locked=False, dragpoints=dragpoints(wall['dragpoints'][0], [[0, 0], [W, 0], [W, H], [0, H]]), height_bottom=-1., height_top=0.,
             collidable=False, hitEvent=False, is_bottom_solid=False, droppable=False, slingshot_animation=False, reflection_enabled=False,
             visible=False, side_visible=False, image=image, side_image='', top_material=DECK, side_material=DECK)
    return w


def after_gi(parts, image, save):
    """puts every insert light of the folder `parts` on the deck and leaves its stand-in. Returns the stand-ins' names.
    `image`: light.cpp skips a light that is off only when it shows the same picture as what it stands on"""
    names = []
    for f in sorted(glob.glob(os.path.join(parts, '*.json'))):
        p = load(f)
        if p.get('$type') != 'light' or p.get('bulb_light') or p.get('image') != image or p.get('surface'):
            continue
        s = copy.deepcopy(p)
        s.update(bulb_light=True, visible=False, state=0., intensity=0., show_reflection_on_ball=False, timer_enabled=False)
        p.update(surface=DECK, depth_bias=BIAS)
        names.append(STAND_IN + os.path.basename(f)[:-5])
        save(os.path.join(parts, names[-1] + '.json'), s)
        save(f, p)
    return names


def contrast(P, img, M):
    """per insert: brightness of the print and of its ground (8 % and 92 % of the insert's inner part), in linear light"""
    a, out = np.asarray(img.convert('RGB'), float), []
    for _, (x0, y0, x1, y1), _, _ in P:
        cx, cy, r = (x0 + x1) / 2, (y0 + y1) / 2, min(x1 - x0, y1 - y0) * .36
        g = np.linspace(-r, r, 41)
        q = np.array([(cx + x, cy + y, 1.) for x in g for y in g if x * x + y * y <= r * r]) @ np.asarray(M).T
        i = (q[:, :2] / q[:, 2:]).round().astype(int)
        ok = (i >= 0).all(1) & (i[:, 0] < a.shape[1]) & (i[:, 1] < a.shape[0])
        v = (a[i[ok, 1], i[ok, 0]] / 255) ** 2.2 @ [.2126, .7152, .0722] if ok.sum() > 100 else np.zeros(1)
        out.append(np.percentile(v, (8, 92)))
    return np.array(out)


def judge(spec, looks, P, stills, work):
    """prints it for the photo that became the playfield (work = the title's work folder) and for each still"""
    import legacy_view
    ph, V = looks['photos'][looks['playfield']['photo']], legacy_view.View(spec)
    pics = [('the photo', os.path.join(work, ph['file']), lc.camera_of(ph).flat())] if work else []
    pics += [(os.path.basename(f), f, None) for f in stills]
    for name, f, M in pics:
        im = Image.open(f)
        if M is None:
            if im.width > im.height:                       # taken as the cabinet shows it, the table's top on the left
                im = im.transpose(Image.Transpose.ROTATE_270)
            k = im.width / V.upright_size[0]
            M = np.diag([k, k, 1.]) @ np.asarray(V.matrix())[:, [0, 1, 3]]
        c = contrast(P, im, M)
        q = c[:, 1] / np.maximum(c[:, 0], 1e-3)
        print('%-24s print %.3f  ground %.3f  %3.0f to 1 (medians of %d inserts)   worst: %s' % (
            name, *np.median(c, 0), np.median(q), len(P), ', '.join('%s %.1f' % (P[i][0], q[i]) for i in np.argsort(q)[:5])))


def main():
    a = [v for v in sys.argv[1:] if not v.startswith('--')]
    spec, img, out = load(a[0]), Image.open(a[1]).convert('RGB'), a[2]
    here = os.path.dirname(os.path.abspath(a[0]))
    looks = load(os.path.join(here, spec['table']['looks_file']))
    cfg = looks.get('insert_print', {})
    lights, size = load(os.path.join(here, spec['table']['lights_file'])), (float(spec['table']['width']), float(spec['table']['height']))
    P, plain = pieces(img, lights, size, cfg)
    if '--still' in sys.argv:
        return judge(spec, looks, P, a[2:], next((v[7:] for v in sys.argv if v.startswith('--work=')), ''))
    print('share of print:', ' '.join('%s %.2f' % (n, s) for n, _, _, s in P), '\nleft alone:', ' '.join(plain) or 'none')
    ink, up = cfg.get('ink', .6), (lambda a: ((a / 255.) ** .7 * 255).astype('u1'))        # a little brighter, to see the dark end
    sheet = Image.new('RGB', (4 * 304, -(-len(P) // 4) * 112), 'white')
    for i, (n, _, c, _) in enumerate(P):
        d = c[..., 3:] / 255.
        row = np.hstack([up(c[..., :3]), np.repeat(c[..., 3:], 3, 2), up(c[..., :3] * (1 - ink * d))])
        sheet.paste(Image.fromarray(row).resize((3 * 96, 96), Image.LANCZOS), (i % 4 * 304, i // 4 * 112 + 12))
        ImageDraw.Draw(sheet).text((i % 4 * 304, i // 4 * 112), n, fill='black')
    os.makedirs(out, exist_ok=True)
    f = os.path.join(out, 'insert-print-check.jpg')
    sheet.save(f, quality=92)
    print(f)


if __name__ == '__main__':
    main()
