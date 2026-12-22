"""What VPX's light does to a flat playfield, calculated from its own formulas (no VPX run): how bright the art is with the lamps
off, how much each GI bulb adds and where, and what the tone mapper and the colour table make of it.

    python -X utf8 light_model.py --pack <build>/<rev>/pack [--looks titles/<set>/looks-light.json] [--png gi.png]

Prints, for the pack as it is and (with --looks) for the proposal: the output of six reference greys and colours with the lamps
off and with GI on, the GI spread over the open playfield, and the area the lights cover (their fill cost grows with it).

Formulas, all read in the source (paths from the repo root):
  environment   src/shaders/bgfx/material.sh lightLoop: diffuse * irradiance * env_emission_scale * global_emission_scale;
                irradiance = cosine-weighted mean of the environment image around the normal (src/renderer/Renderer.cpp EnvmapPrecalc)
  scene lights  none: on BGFX the two lights above the table reach only the balls. Their range (cAmbient_LightRange) is set for the
                ball shader alone (Renderer.cpp SetupShaders), stays 0 for every other part, and a range of 0 makes the falloff 0
                (material.sh DoPointLight). Seen in a render too. So light_emission_scale changes nothing on the playfield
  bulb light    src/shaders/bgfx/fs_light.sc with the blend of src/parts/light.cpp: under = under * (1 + m*A) + (1-m)*A,
                A = colour * intensity * (1 - d/falloff)^power, m = modulate_vs_add, d = distance to the bulb in 3D
  insert light  fs_classic_light.sc, added onto the art; GI then multiplies both, unless the lights come after GI (insert_print.py)
  bloom         fs_pp_bloom.sc (soft knee from 0, threshold 2.5), taken as its own colour: right for large even areas only
  tone mapping  fs_pp_tonemap.sc: 0 Reinhard, 3 Neutral; then sRGB; then the colour table (image_color_grade)
Left out: ambient occlusion, reflections, ball, anything that shades the playfield. Checked against a real render (see
titles/ehoh/looks-light.md): white playfield, lamps off.
"""
import argparse, glob, json, math, os
import numpy as np
from PIL import Image


Y = np.array([0.176204, 0.812985, 0.0108109])   # brightness as VPX weighs it (fs_pp_tonemap.sc)


def lin(c):
    c = np.asarray(c, float)
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def srgb(c):
    c = np.clip(np.asarray(c, float), 0, 1)
    return np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055)


def rgb_int(c):   # 0x00BBGGRR, taken as linear (src/utils/color.h convertColor)
    return np.array([c & 255, c >> 8 & 255, c >> 16 & 255]) / 255


def read_hdr(path):
    """Radiance .hdr (RGBE, run-length coded rows) -> float array h x w x 3"""
    b = open(path, 'rb').read()
    i = b.index(b'\n\n') + 2
    j = b.index(b'\n', i)
    p = b[i:j].split(); h, w = int(p[1]), int(p[3]); i = j + 1
    out = np.zeros((h, w, 4), np.uint8)
    for y in range(h):
        if b[i] == 2 and b[i + 1] == 2 and (b[i + 2] << 8 | b[i + 3]) == w:
            i += 4
            for c in range(4):
                x = 0
                while x < w:
                    n = b[i]; i += 1
                    if n > 128:
                        out[y, x:x + n - 128, c] = b[i]; i += 1; x += n - 128
                    else:
                        out[y, x:x + n, c] = np.frombuffer(b, np.uint8, n, i); i += n; x += n
        else:
            out[y] = np.frombuffer(b, np.uint8, w * 4, i).reshape(w, 4); i += w * 4
    e = out[..., 3:].astype(int)
    return np.where(e > 0, out[..., :3] * np.exp2(e - 136.0), 0.0)


def irradiance_up(env):
    """cosine-weighted mean over the upper half (row 0 = straight up: ray_to_equirectangular_uv, acos(z))"""
    h, w, _ = env.shape
    t = (np.arange(h) + .5) / h * math.pi
    k = np.clip(np.cos(t), 0, None) * np.sin(t)
    return (env.mean(1) * k[:, None]).sum(0) / k.sum()


class Scene:
    def __init__(self, t, mat, env, lut):
        self.t, self.mat, self.env, self.lut = t, mat, env, lut
        self.irr = irradiance_up(env)

    def surface(self, art):
        """linear colour of the flat playfield with this art colour (linear), lamps off"""
        t, m = self.t, self.mat
        g = t['global_emission_scale']; e = t['env_emission_scale'] * g
        diffuse = art * rgb_int(m['base_color'])
        lerp = m['glossy_image_lerp']
        glossy = (art * lerp + 1 - lerp) * rgb_int(m['glossy_color']) * .08
        return (diffuse + glossy) * self.irr * e

    def screen(self, c):
        """linear scene colour (one, or an array of them) -> what the screen shows, 0..255"""
        t = self.t; c = np.asarray(c, float)
        rein = lambda v: v * ((v @ Y * .25 + 1) / (v @ Y + 1))[..., None]
        if t['bloom_strength'] > 0:
            b = rein(c); br = b.max(-1)
            soft = np.clip(br, 0, 5) ** 2 / 10
            c = c + b * (np.maximum(soft, br - 2.5) / np.maximum(br, 1e-5) * t['bloom_strength'])[..., None]
        c = c * t['exposure']
        if t['tonemapper'] == 3:
            x = c.min(-1); c = c - np.where(x < .08, x - 6.25 * x * x, .04)[..., None]
            peak = c.max(-1); s = .76; new = 1 - (1 - s) ** 2 / (np.maximum(peak, s) + 1 - 2 * s); inv = .15 * (peak - new) + 1
            c = np.where((peak < s)[..., None], c, (new - new / inv)[..., None] + c * (new / (inv * np.maximum(peak, 1e-6)))[..., None])
            v = np.clip(c, 0, 1) ** (1 / 2.2)   # FBGamma22, only for Neutral
        else:
            v = srgb(rein(c))
        if t.get('image_color_grade') and self.lut is not None:   # 16 x 16 x 16, blue slices side by side
            q = v * 15; i = np.minimum(q.astype(int), 14); f = q - i; out = 0
            for dr, dg, db in np.ndindex(2, 2, 2):
                w = np.abs(1 - dr - f[..., 0]) * np.abs(1 - dg - f[..., 1]) * np.abs(1 - db - f[..., 2])
                out = out + self.lut[i[..., 1] + dg, (i[..., 2] + db) * 16 + i[..., 0] + dr] * w[..., None]
            v = out
        return np.clip(v * 255, 0, 255)
    def insert(self, art, colour, strength):
        """a lit classic insert that shows the playfield's own image (fs_classic_light.sc: shade, add the lamp, OverlayHDR, ScreenHDR),
        added onto the playfield under it (light.cpp: blend ONE, ONE). strength = intensity * (1 - d/falloff)^power"""
        c = self.surface(art) + colour * strength
        o = np.clip(np.where(art < .5, 2 * art * c, 1 - 2 * (1 - art) * (1 - c)), 0, None)
        return self.surface(art) + np.clip(1 - (1 - art) * (1 - o), 0, None)


def gi_map(lights, w, h, step=10):
    """summed A of these bulb lights over the playfield (they multiply one after another; for small A the sum is the same)"""
    yy, xx = np.mgrid[step / 2:h:step, step / 2:w:step]
    lit = np.ones(xx.shape + (3,)); add = np.zeros_like(lit); A = np.zeros_like(lit)
    for p in lights:
        r2 = (xx - p['x']) ** 2 + (yy - p['y']) ** 2
        d = np.sqrt(r2 + (p['height'] - p['halo']) ** 2)
        k = np.clip(1 - d / p['falloff'], 1e-4, None) ** p['power'] * p['intensity'] * (r2 <= p['radius'] ** 2)
        a = k[..., None] * rgb_int(p['color'])
        m = p['mva']; add = add * (1 + m * a) + (1 - m) * a; lit = lit * (1 + m * a); A += a
    return lit, add, A


def read_lights(pack):
    out = []
    for f in glob.glob(os.path.join(pack, 'parts', '*.json')):
        d = json.load(open(f, encoding='utf-8'))
        if d.get('$type') == 'light' and (d['intensity'] or not d['bulb_light']):   # not the stand-ins of insert_print.py: they never shine
            q = np.array([[k['center']['x'], k['center']['y']] for k in d['dragpoints']]); c = np.array([d['center']['x'], d['center']['y']])
            x, y = q[:, 0], q[:, 1]
            out.append(dict(name=os.path.basename(f)[:-5], outline=q, bulb=d['bulb_light'], x=c[0], y=c[1], radius=float(np.hypot(*(q - c).T).max()), falloff=d['radius'], power=d['falloff_power'],
                            intensity=d['intensity'], color=d['color'], after_gi=bool(d.get('surface')) and d.get('depth_bias', 0) < 0, height=d['height'], halo=d['bulb_halo_height'], mva=d['modulate_vs_add'],
                            area=abs(float(np.dot(x, np.roll(y, 1)) - np.dot(y, np.roll(x, 1)))) / 2))
    return out


INSERTS = (('yellow', (205, 175, 60), (255, 220, 32)), ('red', (150, 35, 30), (255, 32, 16)), ('green', (60, 140, 55), (40, 255, 40)), ('blue', (50, 75, 170), (40, 90, 255)), ('white', (215, 210, 200), (255, 245, 230)), ('black letter on it', (28, 24, 22), (255, 245, 230)))


def report_inserts(sc, k, lit, add, after_gi=False):
    """example insert colours (estimates, not measured): unlit, lit at its middle and its rim, without and with GI"""
    print('insert (example)    unlit, GI on  |  lit middle, GI off  |  lit rim, GI off  |  lit middle, GI on  |  lit rim, GI on')
    f = lambda v: ' '.join('%3.0f' % x for x in v)
    for n, art, lamp in INSERTS:
        a, l = lin(np.array(art) / 255) * k.get('art_dim_linear', 1), lin(np.array(lamp) / 255); rim = max(0., 1 - 1 / k['falloff_factor']) ** k['falloff_power'] * k['intensity']
        m, r = sc.insert(a, l, k['intensity']), sc.insert(a, l, rim)
        both = lambda v: v + sc.surface(a) * (lit - 1) + add if after_gi else v * lit + add
        print(f'{n:18s}  {f(sc.screen(sc.surface(a) * lit + add))}   |  {f(sc.screen(m))}   |  {f(sc.screen(r))}   |  {f(sc.screen(both(m)))}   |  {f(sc.screen(both(r)))}')


def report(name, sc, gi, all_lights, w, h, box, png=None):
    lit, add, A = gi_map(gi, w, h)
    n, m = lit.shape[:2]; x0, y0, x1, y1 = (int(v / 10) for v in box)
    part = A[y0:y1, x0:x1].mean(-1)
    q = np.percentile(part, (5, 25, 50, 75, 95))
    print(f'\n== {name}\nGI, summed strength A over the open playfield {box}: 5 % {q[0]:.2f}, 25 % {q[1]:.2f}, median {q[2]:.2f}, 75 % {q[3]:.2f}, 95 % {q[4]:.2f}; dark (A < 0.1): {100 * (part < .1).mean():.0f} %')
    cov = sum(p['area'] for p in all_lights)
    print(f'area of all lights: {cov / 1e6:.2f} M square units = {cov / (w * h):.2f} playfields')
    print('art (sRGB)          lamps off -> screen    GI on, at the darkest 5 %, median, brightest 5 % of the playfield')
    lm = lit[y0:y1, x0:x1]; ad = add[y0:y1, x0:x1]; order = np.argsort(part, None)
    for label, art in (('white 255', (255,) * 3), ('light grey 188', (188,) * 3), ('mid grey 128', (128,) * 3), ('dark 60', (60,) * 3), ('red 200 30 30', (200, 30, 30)), ('blue 40 70 160', (40, 70, 160)), ('purple 120 50 140', (120, 50, 140))):
        c = sc.surface(lin(np.array(art) / 255)); off = sc.screen(c); s = []
        for p in (.05, .5, .95):
            i = np.unravel_index(order[int(p * (order.size - 1))], part.shape)
            s.append(sc.screen(c * lm[i] + ad[i]))
        f = lambda v: ' '.join('%3.0f' % x for x in v)
        print(f'{label:18s}  {f(off)}   |  ' + '  |  '.join(f(v) for v in s))
    mid = np.unravel_index(order[order.size // 2], part.shape)
    if png:
        k = np.clip(A.mean(-1) / 2, 0, 1); Image.fromarray((srgb(k) * 255).astype(np.uint8)).resize((m * 4, n * 4)).save(png)
    return lm[mid], ad[mid]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--pack', required=True); ap.add_argument('--looks'); ap.add_argument('--png'); a = ap.parse_args()
    t = json.load(open(os.path.join(a.pack, 'table.json'), encoding='utf-8'))
    mat = json.load(open(os.path.join(a.pack, 'materials', t['playfield_material'] + '.json'), encoding='utf-8'))
    env = read_hdr(glob.glob(os.path.join(a.pack, 'images', t['env_image'] + '.hdr'))[0])
    lf = [f for f in glob.glob(os.path.join(a.pack, 'images', t['image_color_grade'] + '.*')) if not f.endswith('.json')] if t['image_color_grade'] else []
    lut = np.asarray(Image.open(lf[0]).convert('RGB')).astype(float) / 255 if lf else None
    L = read_lights(a.pack); w, h = t['right'], t['bottom']; box = (100, 700, 850, 1750)   # between the slings, orbits and ramps: open art
    kind = json.load(open(a.looks, encoding='utf-8')) if a.looks else None
    gi_names = lambda p: p['bulb'] and p['name'].split('_')[0] in ('L171', 'L172', 'L173', 'L174')
    gi = [p for p in L if gi_names(p)]
    sc = Scene(t, mat, env, lut)
    late = any(p['after_gi'] for p in L if not p['bulb'])
    print('irradiance from straight up:', sc.irr.round(3), ' GI bulbs:', len(gi))
    m = report('as built', sc, gi, L, w, h, box, a.png)
    report_inserts(sc, dict(intensity=2.5, falloff_factor=1.3, falloff_power=.5), *m, late)
    if kind:
        t2 = dict(t); t2.update({k: v['value'] for k, v in kind['table'].items()})
        m2 = dict(mat); m2.update({k: v['value'] for k, v in kind.get('materials', {}).get(t['playfield_material'], {}).items()})
        k = {n: v['value'] for n, v in kind['lights']['gi'].items() if isinstance(v, dict)}
        L2 = []
        for p in L:
            p = dict(p)
            if gi_names(p):
                p.update(radius=k['radius'], falloff=k['falloff'], power=k['falloff_power'], intensity=k['intensity'], height=k['height'], halo=k['bulb_halo_height'], mva=k['modulate_vs_add'], area=math.pi * k['radius'] ** 2)
            L2.append(p)
        q = {n: v['value'] for n, v in kind['lights']['gi_fill'].items() if isinstance(v, dict)}
        fills = []
        for z in kind['lights']['gi_fill']['list']:
            o = np.array(z['outline']); x, y = o[:, 0], o[:, 1]
            fills.append(dict(name=z['name'], bulb=True, x=z['at'][0], y=z['at'][1], radius=9999., falloff=q['falloff'], power=q['falloff_power'], intensity=z['intensity'], color=q['color'], height=q['height'], halo=q['bulb_halo_height'], mva=q['modulate_vs_add'],
                              area=abs(float(np.dot(x, np.roll(y, 1)) - np.dot(y, np.roll(x, 1)))) / 2))
        s2 = Scene(t2, m2, env, lut if t2['image_color_grade'] else None)
        m = report('proposal', s2, [p for p in L2 if gi_names(p)] + fills, L2 + fills, w, h, box, a.png and a.png.replace('.png', '-new.png'))
        report_inserts(s2, {n: v['value'] for n, v in kind['lights']['insert'].items() if isinstance(v, dict)}, *m, late)


if __name__ == '__main__':
    main()
