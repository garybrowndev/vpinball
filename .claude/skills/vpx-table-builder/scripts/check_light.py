"""Does a build's light do what titles/<set>/looks-light.json asks for? Reads the lamp stills of Play-Test -LampShow (L8's picture test).

    pwsh -File Play-Test.ps1 -Title ehoh -Rev rN -LampShow '0-0,171-174,1-137,1-999' -Tag light1
    python -X utf8 check_light.py --looks titles/ehoh/looks-light.json --pack <build>/rN/pack --pics <build>/rN/light1
        [--dark 0-0] [--gi 171-174] [--inserts 1-137] [--all 1-999]        which range is which scene ('-' = no such still)

Finds the flat playfield in the still by itself: the start points in looks-light.json (test.view) roughly, then every lit insert
exactly. Then it compares the stills at every open point of the playfield (a 25-unit grid; not on an insert, not where a part covers it:
the dark still must agree with light_model.py there). Prints each number with its limit and writes light-check.txt beside the stills.
Inserts: the mean brightness on the screen over the whole face, lit against unlit, as measured on pictures of real machines (looks-light.md,
section 9). Until 2026-12-22 it was a spot of 7 x 7 pixels in the middle, which can sit on a letter. What a part covers depends on the camera:
test.limits: insert_lit_to_gi is for the middle of all inserts, insert_lit_to_gi_each for every single one but weak_inserts of them.
test.hidden_inserts is for the player's own view, so judge the inserts on stills from there (Measure-Speed.ps1 -Plan, "still": true).
Exit 1 when a number is outside its limit.
"""
import argparse, glob, json, math, os, sys
import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import light_model as M   # noqa: E402


def lab(rgb):
    x = M.lin(np.asarray(rgb, float) / 255) @ np.array([[.4124, .2126, .0193], [.3576, .7152, .1192], [.1805, .0722, .9505]]) / np.array([.9505, 1, 1.089])
    f = np.where(x > .008856, np.cbrt(x), 7.787 * x + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


NEUTRAL = False   # set from the table's tonemapper


def level(px):
    """screen colour -> scene brightness: gamma and tone mapping undone, as for a grey (bloom and colour table ignored)"""
    c = np.asarray(px, float) / 255
    if NEUTRAL:
        y = np.minimum(c ** 2.2 @ M.Y, .985)
        y = np.where(y > .76, .0576 / (1 - np.minimum(y, .985)) + .52, y)
        return np.where(y < .04, np.sqrt(y / 6.25), y + .04)
    y = np.minimum(M.lin(c) @ M.Y, .98)
    return (y - 1 + np.sqrt((1 - y) ** 2 + y)) * 2   # y = l (l/4 + 1) / (l + 1)

def even(px, art):
    """px made as bright as art: what is left is a colour error (a tint, a colour table), not an uneven light"""
    a, b = M.lin(np.asarray(px, float) / 255), M.lin(np.asarray(art, float) / 255); y = np.array([.2126, .7152, .0722])
    return M.srgb(a * ((b @ y) / np.maximum(a @ y, 1e-4))[:, None]) * 255


def fit(P, Q):
    P, Q = np.asarray(P, float), np.asarray(Q, float); s = np.array([1e3, 1e3, 1])
    A = [r for (x, y), (u, v) in zip(P / 1e3, Q / 1e3) for r in ([x, y, 1, 0, 0, 0, -u * x, -u * y, -u], [0, 0, 0, x, y, 1, -v * x, -v * y, -v])]
    h = np.linalg.svd(np.array(A))[2][-1].reshape(3, 3)
    return np.diag(s) @ h @ np.diag(1 / s)


def place(H, p):
    q = np.c_[np.asarray(p, float).reshape(-1, 2), np.ones(len(np.asarray(p).reshape(-1, 2)))] @ H.T
    return q[:, :2] / q[:, 2:]


def main():
    global NEUTRAL
    ap = argparse.ArgumentParser()
    for n in ('looks', 'pack', 'pics'): ap.add_argument('--' + n, required=True)
    for n, d in (('dark', '0-0'), ('gi', '171-174'), ('inserts', '1-137'), ('all', '1-999')): ap.add_argument('--' + n, default=d)
    a = ap.parse_args()
    J = json.load(open(a.looks, encoding='utf-8')); lim = J['test']['limits']
    t = json.load(open(os.path.join(a.pack, 'table.json'), encoding='utf-8')); mat = json.load(open(os.path.join(a.pack, 'materials', t['playfield_material'] + '.json'), encoding='utf-8'))
    NEUTRAL = t['tonemapper'] == 3
    pic = {}
    for n in ('dark', 'gi', 'inserts', 'all'):
        r = getattr(a, n); f = glob.glob(os.path.join(a.pics, '**', f'lamps_{r}.png'), recursive=True) if r != '-' else []
        if f: pic[n] = np.asarray(Image.open(f[0]).convert('RGB')).astype(float)
    out, bad = [], 0

    def say(name, v, lo=None, hi=None, unit=''):
        nonlocal bad
        ok = (lo is None or v >= lo) and (hi is None or v <= hi); bad += not ok
        out.append(f"{'ok  ' if ok else 'FAIL'}  {name}: {v:.2f}{unit}" + (f"   (limit {'' if lo is None else f'{lo} '}to{'' if hi is None else f' {hi}'})" if lo is not None or hi is not None else ''))

    if 'dark' not in pic: sys.exit('no dark still')
    lamps = pic.get('inserts', pic.get('all')); dark = pic['dark']; hh, ww = dark.shape[:2]
    L = M.read_lights(a.pack); ins = [p for p in L if not p['bulb']]
    diff = np.abs(lamps - (pic['gi'] if 'inserts' not in pic and 'gi' in pic else dark)).sum(-1)   # what only the inserts add

    def find(points):   # each lit insert pulls the fit to its own middle, looked for in a window that fits its size on the picture
        H = fit([q[:2] for q in points], [[q[2] * ww, q[3] * hh] for q in points])
        for win in (30, 20, 14, 14):
            P, Q = [], []
            for p, (u, w), (u1, _) in zip(ins, place(H, [(p['x'], p['y']) for p in ins]), place(H, [(p['x'] + p['radius'], p['y']) for p in ins])):
                u, w, k = int(u), int(w), max(win, int(1.4 * abs(u1 - u)))
                if not (k < u < ww - k and k < w < hh - k) or p['radius'] > 45: continue
                d = diff[w - k:w + k + 1, u - k:u + k + 1]; m = d > max(40, .3 * d.max())
                if m.sum() < 40 or m[[0, -1]].mean() > .3: continue
                y, x = np.nonzero(m); P.append((p['x'], p['y'])); Q.append((u - k + x.mean(), w - k + y.mean()))
            if len(P) < 8: return H, np.array([99.])
            H = fit(P, Q); e = np.hypot(*(place(H, P) - Q).T); keep = e < max(3., 3 * np.median(e)); H = fit(np.array(P)[keep], np.array(Q)[keep])
        return H, np.hypot(*(place(H, np.array(P)[keep]) - np.array(Q)[keep]).T)
    view, (H, e) = max(((k, find(v)) for k, v in J['test']['view']['points'].items()), key=lambda r: len(r[1][1]) / (1 + np.median(r[1][1])))   # the view that fits
    say(f'playfield found in the still ({view} view) from {len(e)} of {len(ins)} inserts, median miss', float(np.median(e)), None, 3, ' px')

    env = M.read_hdr(glob.glob(os.path.join(a.pack, 'images', t['env_image'] + '.hdr'))[0])
    lf = [f for f in glob.glob(os.path.join(a.pack, 'images', t['image_color_grade'] + '.*')) if not f.endswith('.json')] if t['image_color_grade'] else []
    sc = M.Scene(t, mat, env, np.asarray(Image.open(lf[0]).convert('RGB')).astype(float) / 255 if lf else None)
    pf = np.asarray(Image.open([f for f in glob.glob(os.path.join(a.pack, 'images', t['image'] + '.*')) if not f.endswith('.json')][0]).convert('RGB')).astype(float)
    sx, sy = pf.shape[1] / t['right'], pf.shape[0] / t['bottom']
    at = lambda im, u, w, r=3: np.median(im[int(w) - r:int(w) + r + 1, int(u) - r:int(u) + r + 1].reshape(-1, 3), 0)
    pts, art, model, xy = [], [], [], []
    for y in range(700, 1751, 25):
        for x in range(100, 851, 25):
            if any(math.hypot(x - p['x'], y - p['y']) < p['radius'] + 12 for p in ins): continue
            u, w = place(H, (x, y))[0]
            if not (4 < u < ww - 4 and 4 < w < hh - 4): continue
            c = at(pf, x * sx, y * sy, max(2, int(3 * sx))); pts.append((u, w)); xy.append((x, y)); art.append(c); model.append(sc.screen(sc.surface(M.lin(c / 255))))
    xy = np.array(xy, float); art, model = np.array(art), np.array(model); d = np.array([at(dark, *p) for p in pts])
    g = float(np.median(level(d) / np.maximum(level(model), .01)))
    open_ = np.abs(d - model).max(1) < 25
    say('lamps off: brightness against the model', g, .8, 1.25)
    say('open playfield points used', int(open_.sum()), 100)
    # colours: the mean over 9 x 9 units, in the still and in the image, so that fine print and half a pixel of misalignment don't count
    box = lambda im, u, w, r: im[max(0, int(w - r)):int(w + r) + 1, max(0, int(u - r)):int(u + r) + 1].reshape(-1, 3).mean(0)
    unit = float(np.median(np.hypot(*(place(H, xy + [4.5, 0]) - place(H, xy)).T)))
    wide_art = np.array([box(pf, x * sx, y * sy, 4.5 * sx) for x, y in xy]); wide_px = {n: np.array([box(pic[n], *p, unit) for p in pts]) for n in ('gi', 'all') if n in pic}
    pts = [p for p, k in zip(pts, open_) if k]; art, d = art[open_], d[open_]
    for n in ('gi', 'all'):
        if n not in pic: continue
        px = np.array([at(pic[n], *p) for p in pts]); gain = level(px) / np.maximum(level(d), .005); lv = gain * J['test']['dark_level']
        q = np.percentile(lv, (5, 50, 95)); tag = 'GI on' if n == 'gi' else 'all lamps on'
        lo, hi = lim['gi_level']
        say(f'{tag}: brightness of the art, median (1 = its own colour)', q[1], lo, hi)
        say(f'{tag}: darkest 5 % against the median', q[0] / q[1], lim['level_5pct_to_median'])
        say(f'{tag}: brightest 5 % against the median', q[2] / q[1], None, lim['level_95pct_to_median'])
        say(f'{tag}: playfield points that get nothing', 100 * float((gain < 1.05).mean()), None, lim['unlit_points_pct'], ' %')
        A, S = (lab(even(v, w)) for v, w in ((wide_px[n][open_], wide_art[open_]), (wide_art[open_], wide_art[open_]))); st = [np.hypot(*v[:, 1:].T) for v in (A, S)]
        say(f'{tag}: colours moved (Lab a or b, the larger, mean)', float(np.abs((A - S).mean(0)[1:]).max()), None, lim['art_shift_ab'])
        say(f'{tag}: colour strength of the art, median (1 = as in the image)', float(np.median((st[0] / np.maximum(st[1], 1))[st[1] > 15])), *lim['art_strength'])
        say(f'{tag}: open points clipped to white', 100 * float((px.min(1) >= 252).mean()), None, lim['clipped_pct'], ' %')
    hid = [n for n in J['test'].get('hidden_inserts', {}) if n[0] != '_']   # a part covers the middle, on the real machine too
    def face(im, p):   # mean brightness on the screen over the insert's outline, a little inside its edge; None = not all of it is in the picture
        mid = p['outline'].mean(0); q = place(H, mid + .88 * (p['outline'] - mid)); lo, hi = np.floor(q.min(0)).astype(int) - 1, np.ceil(q.max(0)).astype(int) + 2
        if lo.min() < 0 or hi[0] > ww or hi[1] > hh: return None
        m = Image.new('L', (int(hi[0] - lo[0]), int(hi[1] - lo[1]))); ImageDraw.Draw(m).polygon([tuple(v - lo) for v in q], fill=255)
        return float((M.lin(im[lo[1]:hi[1], lo[0]:hi[0]][np.asarray(m) > 0] / 255) @ M.Y).mean())
    for n, base, k in (('inserts', 'dark', 'insert_lit_to_dark'), ('all', 'gi', 'insert_lit_to_gi')):
        if n not in pic or base not in pic: continue
        r = []; lo, hi = (int(z) for z in getattr(a, n).split('-'))
        for p in ins:
            if not lo <= int(p['name'][1:].split('_')[0]) <= hi: continue   # this still doesn't light it
            if p['name'] in hid: continue
            lit, unlit = face(pic[n], p), face(pic[base], p)
            if lit is not None: r.append((lit / max(unlit, .002), p['name']))
        r.sort(); floor = lim.get(k + '_each', lim[k]); weak = [f'{b} {v:.1f}' for v, b in r if v < floor]; middle = float(np.median([v for v, _ in r]))
        if k + '_each' in lim: say(f'inserts lit ({n} against {base}): middle of {len(r)}, times as bright', middle, lim[k])
        say(f'inserts lit ({n} against {base}, middle {middle:.1f} times): weaker than {floor} times', len(weak), None, lim['weak_inserts'], f' of {len(r)}' + (f' ({len(hid)} hidden ones left out)' if hid else '') + (': ' + ', '.join(weak[:12]) if weak else ''))
    txt = '\n'.join(out) + f"\n{'FAIL' if bad else 'PASS'}: {bad} of {len(out)} outside their limit"
    print(txt); open(os.path.join(a.pics, 'light-check.txt'), 'w', encoding='utf-8').write(txt + '\n')
    return int(bad > 0)


if __name__ == '__main__':
    sys.exit(main())
