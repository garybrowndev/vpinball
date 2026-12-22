"""What the photos really show of the playfield under, behind and between the raised parts, from every side.

    python -X utf8 floor_views.py <spec.json> <work folder>                               every photo's flat picture and mask, made if missing; what each shows
    python -X utf8 floor_views.py --register <spec.json> <work folder> [name,name]        lays photos on the first one
    python -X utf8 floor_views.py --share <spec.json> <pack folder> <...-kind.png> [<map.png>]     how much of the playfield the player sees is real photo

One photo from above shows half of the print: the rest lies under ramps, toys and plates. Other photos look past them from the side, and clear
plastic lets some through. This script finds out where, with the finished parts themselves: it draws a finished build's own parts from each
photo's camera. A place on the playfield that no part covers there is "free", one behind clear plastic only is "clear", everything else is hidden.
playfield_image.py then takes the print from these photos before it continues or draws anything (looks file, "playfield": {"views": "looks-views.json"}):

  {"out": "models/print",                                where the results go, below the work folder: <name>-<hash> per photo (ready.py), flat.png and
                                                         seen.png (255 free, 128 clear, 0 hidden). They show photos: never in git
   "pack": "build/r194m71/pack",                         the finished build whose parts hide the playfield. Build folders are never written over, so its
                                                         name says it all. Name a newer one when parts have moved
   "photos": [{"name": "right", "file": "source/<photo>", "cam": [9 numbers] or "P": 3x4,
               "floor": [[..],[..],[..]],                table -> photo pixel for the playfield, written by --register
               "side": "above",                          photos with the same word stand in one spot: they can't tell what the plastic does
               "clear": three pairs keep, haze,          what the clear plastic does to red, green and blue there, if it is known; else measured
               "free", "through": [[[x, y], ...], ...],  places (as the flat photo shows them) where the eye finds the print open, or behind clear
                                                         plastic, though our own part, a little wider than the real one, says hidden
               "not": [[[x, y], ...], ...],              places where something stands that no part is made for, or a clear edge bends the picture
               "only": [[[x, y], ...], ...]}]}           where this photo is wanted (without: everywhere)
The first photo is always the one playfield.photo names, with its camera from the looks file ("first" in this file: its "side", "not"). The
order is the order of trust; "off": true leaves a photo out.

--register: small squares of print that both photos show free are laid over each other, and one flat fit goes through the shifts (squares on
raised parts drop out by themselves). Prints the error, writes "floor" into the views file."""
import glob
import inspect
import os
import sys

os.environ.setdefault('OPENBLAS_NUM_THREADS', '2')
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import looks_camera as lc   # noqa: E402
import pack_view as pv   # noqa: E402
import ready   # noqa: E402

K = 2                                                      # pixels per unit of the flat pictures, as playfield.px_per_unit
MARGIN = 3.                                                # units round a part that are not trusted (its place, its shadow line)
FREE, CLEAR = 255, 128


def matrix(ph):
    """3x4: table x, y, 1, height -> photo pixel"""
    if 'P' in ph:
        return np.array(ph['P'], float)
    c = lc.Camera(ph.get('cam') or ph['camera'])
    k = np.array([[c.q[0], 0, c.q[7]], [0, c.q[0], c.q[8]], [0, 0, 1.]])
    m = k @ np.c_[c.R[:, 0], c.R[:, 1], c.q[4:7], -c.R[:, 2]]
    return m / m[2, 2]


def find(work, name):
    f = os.path.join(work, name)
    return f if os.path.exists(f) else sorted(glob.glob(f.replace('*', '') + '*'))[0]


def covered(pack, P, size, margin):
    """what the parts hide in this photo: (solid parts, how much light the clear ones let through)"""
    items = pv.items_of(pack)
    clear = [i for i in items if pack['materials'].get(i[6], {}).get('is_opacity_active')]
    names = {id(i) for i in clear}
    m = Image.new('L', size)
    d = ImageDraw.Draw(m)
    walls = Image.new('L', size)                           # a clear wall seen along its sheet is a bright or dark line, no window
    dw = ImageDraw.Draw(walls)
    for it in items:
        V, I = it[2], it[5]
        if V[:, 2].max() < .6:
            continue
        see = id(it) in names
        if see:
            n = np.cross(V[I[:, 1]] - V[I[:, 0]], V[I[:, 2]] - V[I[:, 0]])
            I = I[np.abs(n[:, 2]) < .5 * np.linalg.norm(n, axis=1)]
        q = np.c_[V[:, 0], V[:, 1], np.ones(len(V)), np.maximum(V[:, 2], 0)] @ P.T
        ok = q[:, 2] > 1e-6
        p = q[:, :2] / np.where(ok, q[:, 2], 1)[:, None]
        for t in I:
            if ok[t].all():
                a = p[t]
                if a.max() > 0 and a[:, 0].min() < size[0] and a[:, 1].min() < size[1]:
                    (dw if see else d).polygon([tuple(v) for v in a.tolist()], fill=255, outline=255)
    m = ImageChops.lighter(m, walls)
    for _ in range(max(int(round(margin)), 1)):
        m = m.filter(ImageFilter.MaxFilter(3))
    half = (size[0] // 2, size[1] // 2)
    M = np.diag([half[0] / size[0], half[1] / size[1], 1.]) @ P
    white, black = (pv.draw(pack, M, half, clear, np.full((half[1], half[0], 3), v))[0] for v in (1., 0.))
    return m, Image.fromarray((np.clip(white - black, 0, 1).mean(2) * 255).astype('u1')).resize(size, Image.BILINEAR)


def fit(box, k=K):
    """the size of the playfield picture: blocks of 4 pixels, see playfield_image.py"""
    return tuple(round((box[i + 2] - box[i]) * k) // 4 * 4 for i in (0, 1))


def flat(im, H, box, size=None, how=Image.BICUBIC):
    size = size or tuple(int(round((box[i + 2] - box[i]) * K)) for i in (0, 1))
    M = H @ np.array([[(box[2] - box[0]) / size[0], 0, box[0]], [0, (box[3] - box[1]) / size[1], box[1]], [0, 0, 1.]])
    return im.transform(size, Image.PERSPECTIVE, tuple((M / M[2, 2]).flatten()[:8]), how)


def seen(solid, light, H, box, size=None):
    """255 free, 128 through clear plastic, 0 hidden or outside the photo"""
    s = np.asarray(flat(Image.eval(solid, lambda v: 255 - v), H, box, size, Image.BILINEAR))        # outside the photo = 0 = hidden
    t = np.asarray(flat(light, H, box, size, Image.BILINEAR))
    out = np.where(s > 250, np.where(t > 250, FREE, np.where(t > 140, CLEAR, 0)), 0).astype('u1')
    return out


def edges(im):
    """brightness steps, as strong in a dark photo as in a light one"""
    g = np.log1p(np.asarray(im.convert('L').filter(ImageFilter.GaussianBlur(1.2)), float))
    gy, gx = np.gradient(g)
    return np.hypot(gx, gy)


def shift(a, b, r):
    """how far patch a (n x n) sits in b (n + 2r square): (dx, dy, likeness 0..1)"""
    n = len(a)
    a = a - a.mean()
    size = (len(b), len(b))
    c = np.fft.irfft2(np.fft.rfft2(b, size) * np.conj(np.fft.rfft2(a, size)), size)[:2 * r + 1, :2 * r + 1]
    s, q = (np.pad(np.cumsum(np.cumsum(v, 0), 1), ((1, 0), (1, 0))) for v in (b, b * b))
    win = lambda v: v[n:, n:] - v[:-n, n:] - v[n:, :-n] + v[:-n, :-n]
    var = np.maximum(win(q) - win(s) ** 2 / n / n, 1e-12)
    c = c / np.sqrt(var * (a * a).sum() + 1e-12)
    j, i = np.unravel_index(c.argmax(), c.shape)
    best = c[j, i]
    dx = dy = 0.
    if 0 < i < 2 * r and 0 < j < 2 * r:                    # between the pixels
        dx = .5 * (c[j, i - 1] - c[j, i + 1]) / (c[j, i - 1] - 2 * best + c[j, i + 1] - 1e-12)
        dy = .5 * (c[j - 1, i] - c[j + 1, i]) / (c[j - 1, i] - 2 * best + c[j + 1, i] - 1e-12)
    return i - r + dx, j - r + dy, best


def register(base, ok, im, solid, light, H, box, say):
    """the flat fit of a photo to the first one"""
    A, half = edges(base), 20 * K
    for r, step in ((16 * K, 24 * K), (8 * K, 24 * K), (4 * K, 24 * K), (4 * K, 12 * K)):
        B, m = edges(flat(im, H, box)), seen(solid, light, H, box) == FREE
        both = ok & m
        s = np.pad(np.cumsum(np.cumsum(both, 0), 1), ((1, 0), (1, 0)))
        P, Q = [], []
        y, x = (v.ravel() for v in np.mgrid[half + r:len(A) - half - r:step, half + r:len(A[0]) - half - r:step])
        n = s[y + half, x + half] - s[y - half, x + half] - s[y + half, x - half] + s[y - half, x - half]
        i = np.nonzero(n >= .75 * (2 * half) ** 2)[0]
        if len(i) > 500:
            i = np.random.default_rng(3).choice(i, 500, replace=False)
        for y, x in zip(y[i], x[i]):
            a = A[y - half:y + half, x - half:x + half] * both[y - half:y + half, x - half:x + half]
            dx, dy, like = shift(a, B[y - half - r:y + half + r, x - half - r:x + half + r], r)
            if like > .5:
                P.append([box[0] + x / K, box[1] + y / K])
                Q.append([box[0] + (x + dx) / K, box[1] + (y + dy) / K])
        if len(P) < 6:
            say('   only %d squares of print in common: the first camera is kept' % len(P))
            return H, None
        P, Q = np.array(P), lc.apply(H, np.array(Q))
        rng, best = np.random.default_rng(1), (0, None)
        back = np.linalg.inv(H)
        for _ in range(400):                               # the fit most squares agree on
            i = rng.choice(len(P), 4, replace=False)
            try:
                h = lc.homography(P[i], Q[i])
                e = np.hypot(*(lc.apply(back, lc.apply(h, P)) - lc.apply(back, Q)).T)
            except np.linalg.LinAlgError:
                continue
            if (e < 1.5).sum() > best[0]:
                best = ((e < 1.5).sum(), e < 1.5)
        keep = best[1]
        for _ in range(5):
            h = lc.homography(P[keep], Q[keep])
            e = np.hypot(*(lc.apply(np.linalg.inv(h), Q) - P).T)
            keep = e < max(2.5 * np.median(e[keep]), .6)
        H = h
    say('   %d of %d squares agree: %.2f units off on average, %.2f at worst' % (keep.sum(), len(P), e[keep].mean(), e[keep].max()))
    return H, {'squares': int(keep.sum()), 'off': round(float(e[keep].mean()), 2), 'worst': round(float(e[keep].max()), 2)}


def polygons(box, outlines):
    size = fit(box)
    m = Image.new('1', size)
    for o in outlines or []:
        ImageDraw.Draw(m).polygon([((x - box[0]) * size[0] / (box[2] - box[0]), (y - box[1]) * size[1] / (box[3] - box[1])) for x, y in o], fill=1)
    return np.asarray(m)


_packs = {}


def parts_of(work, vw):
    d = os.path.join(work, vw['pack'])
    if d not in _packs:
        if not os.path.exists(os.path.join(d, 'table.json')):
            raise SystemExit('floor views: %s is not there: name a finished build in "pack" (looks-views.json)' % d)
        _packs[d] = pv.load_pack(d)
    return _packs[d]


def look(work, vw, ph, H):
    """(photo, what solid parts hide, what clear ones let through), and says how large it shows the table"""
    im = Image.open(find(work, ph['file'])).convert('RGB')
    c = lc.apply(H, [[500., 700.], [540., 700.]])
    px = max(np.hypot(*(c[1] - c[0])) / 40, .3)            # photo pixels per unit, about
    return (im, *covered(parts_of(work, vw), matrix(ph), im.size, MARGIN * px))


def floor(ph):
    P = matrix(ph)
    return np.array(ph['floor'], float) if 'floor' in ph else P[:, :3] / P[2, 2]


def draw(new, work, vw, ph, box):
    """flat.png and seen.png of one photo into the folder new"""
    H = floor(ph)
    im, solid, light = look(work, vw, ph, H)
    s = seen(solid, light, H, box, fit(box))
    for what, v in (('through', CLEAR), ('free', FREE), ('not', 0)):
        s[polygons(box, ph.get(what))] = v
    if ph.get('only'):
        s[~polygons(box, ph['only'])] = 0
    flat(im, H, box, fit(box)).save(os.path.join(new, 'flat.png'))
    Image.fromarray(s).save(os.path.join(new, 'seen.png'))


def sets(work, vw, first, box):
    """(the photos in their order, {name: folder with flat.png and seen.png}): made now where these numbers have none yet"""
    photos, at = [dict(first, **vw.get('first', {}))] + [p for p in vw['photos'] if not p.get('off')], {}
    code = [inspect.getsource(f) for f in (matrix, covered, fit, flat, seen, polygons, look, floor, draw)]
    for ph in photos:
        k = ready.key([{a: v for a, v in ph.items() if a != 'fit'}, box, K, MARGIN, vw['pack'], code], [find(work, ph['file'])])
        at[ph['name']] = ready.get(ready.folder(work, vw['out'], ph['name'], k), lambda new: draw(new, work, vw, ph, box))
    return photos, at


def files(spec_path):
    here = os.path.dirname(os.path.abspath(spec_path))
    tb = lc.load(spec_path)['table']
    looks = lc.load(os.path.join(here, tb['looks_file']))
    pf = looks['playfield']
    return os.path.join(here, pf['views']), dict(looks['photos'][pf['photo']], name=pf['photo']), (0., 0., float(tb['width']), float(tb['height']))


def show(spec_path, work):
    f, first, box = files(spec_path)
    for n, d in sets(work, lc.load(f), first, box)[1].items():
        s = np.asarray(Image.open(os.path.join(d, 'seen.png')))
        print('%-12s free %4.1f %%, through clear plastic %4.1f %%   %s' % (n, 100 * (s == FREE).mean(), 100 * (s == CLEAR).mean(), d))


def register_all(spec_path, work, only=''):
    """every photo's flat fit to the first one, into the views file"""
    f, first, box = files(spec_path)
    vw = lc.load(f)
    H = floor(first)
    im, solid, light = look(work, vw, first, H)
    base, ok = flat(im, H, box), seen(solid, light, H, box) == FREE
    for ph in vw['photos']:
        if ph.get('off') or only and ph['name'] not in only.split(','):
            continue
        print(ph['name'])
        H = matrix(ph)[:, :3] / matrix(ph)[2, 2]
        H, off = register(base, ok, *look(work, vw, ph, H), H, box, print)
        ph['floor'] = [[float('%.9g' % v) for v in r] for r in H]
        if off:
            ph['fit'] = off
    with open(f, 'w', encoding='utf-8', newline='\n') as o:
        o.write(lc.dump(vw) + '\n')
    print('wrote', f)


# ---------------------------------------------------------------- for playfield_image.py
def soft(m, r):
    """a mask with a soft edge that lies inside it"""
    i = Image.fromarray((m * 255).astype('u1')).filter(ImageFilter.GaussianBlur(r))
    return np.clip(np.asarray(i, float) / 255 * 2 - 1, 0, 1)


def clean(m, r):
    """without crumbs and slivers narrower than r"""
    return m & (soft(m, r) > .12)


def small(v, w, f):
    """means of f x f blocks: (sum of v where w counts, how much counted), both per block"""
    h, k = v.shape[0] // f * f, v.shape[1] // f * f
    w = w[:h, :k].astype('f4')
    s = np.stack([(v[:h, :k, i] * w).reshape(h // f, f, k // f, f).mean((1, 3)) for i in range(v.shape[2])], -1)
    return s, w.reshape(h // f, f, k // f, f).mean((1, 3))


def spread(v, r):
    """a wide soft blur of a small array"""
    n = int(3 * r) + 1
    g = np.exp(-.5 * (np.arange(-n, n + 1) / r) ** 2)
    for ax in (0, 1):
        v = np.apply_along_axis(lambda u: np.convolve(u, g / g.sum())[n:n + len(u)], ax, v)
    return v


def large(v, shape):
    return np.stack([np.asarray(Image.fromarray(v[..., i].astype('f4')).resize((shape[1], shape[0]), Image.BILINEAR)) for i in range(v.shape[2])], -1)


LIN = np.where(np.arange(256) <= 10, np.arange(256) / 255 / 12.92, ((np.arange(256) / 255 + .055) / 1.055) ** 2.4).astype('f4')


def srgb(v):
    v = np.clip(v, 0, 1)
    return np.where(v <= .0031308, v * 12.92, 1.055 * v ** (1 / 2.4) - .055) * 255


def same_light(a, b, both, k):
    """(factors that bring b into the light of a, as a small picture; the whole photo's): the ratio of the two where both show the same print,
    near by if there is any, else over the whole photo"""
    f = 4 * k
    (x, n), (y, _) = small(a, both, f), small(b, both, f)
    ok = n > .5
    if ok.sum() < 20:
        return None, np.ones(3)
    g = np.log(np.maximum(x, 1e-3)) - np.log(np.maximum(y, 1e-3))
    whole = np.median(g[ok], axis=0)
    q, w = spread(np.clip(g - whole, -1, 1) * ok[..., None], 30 * k / f), spread(ok[..., None] * 1., 30 * k / f)
    near = q / np.maximum(w, 1e-6) * np.clip(w / .15, 0, 1)
    return np.exp(whole + near), np.exp(whole)


def tint(clear, plain, m, k):
    """what a clear part does to the print under it, per colour: seen = keep x print + haze. From places one photo shows through it and another,
    from another side, free; evened out over a few units: two photos fit within a unit, not within a pixel. Clear plastic keeps 75 % or more"""
    (a, n), (b, _) = small(clear, m, 2 * k), small(plain, m, 2 * k)
    q = n > .9
    if q.sum() < 60:
        return None
    a, b = a[q] / n[q][:, None], b[q] / n[q][:, None]
    out = []
    for i in range(3):
        x, y = b[:, i], a[:, i]
        s = np.clip(((x - x.mean()) * (y - y.mean())).sum() / max(((x - x.mean()) ** 2).sum(), 1e-9), .75, 1.)
        out += [[float(s), float(np.clip(np.median(y - s * x), 0, .08))]]
    return np.array(out, 'f4')


def compose(img, need, ok, at, photos, k, say=print):
    """the print the photos show in the places of `need`: (picture, 0 nothing / 1 seen free / 2 seen through clear plastic).
    img: the first photo laid flat, ok: where it shows playfield and nothing else. photos, at: from sets()"""
    base = LIN[img]
    pics, free, clear, plain, has = {}, {}, {}, np.zeros_like(base), np.zeros(need.shape, bool)
    for ph in photos:
        n = ph['name']
        a = np.asarray(Image.open(os.path.join(at[n], 'flat.png')).convert('RGB'))
        s = np.asarray(Image.open(os.path.join(at[n], 'seen.png')))
        if a.shape != img.shape:
            raise SystemExit('floor views: %s has another size than the playfield picture: playfield.px_per_unit must be %d' % (n, K))
        pics[n], free[n], clear[n] = LIN[a], clean(s == FREE, 2 * k), clean(s == CLEAR, 2 * k)
        if ph is not photos[0]:
            g, whole = same_light(base, pics[n], ok & free[n], k)
            pics[n] = pics[n] * large(g, need.shape) if g is not None else pics[n]
            say('   %-11s light x %s; %.2f %% of the table free here, %.2f %% through plastic' % (n, ' '.join('%.2f' % v for v in whole), 100 * (free[n] & need).mean(), 100 * (clear[n] & need).mean()))
    for ph in photos[::-1]:                                # seen free by any photo: the first in the list on top
        b, m = pics[ph['name']], free[ph['name']] & need
        w = np.maximum(soft(m, 1.5 * k), (m & ~has) * 1.).astype('f4')[..., None]
        plain, has = plain * (1 - w) + b * w, has | m
    # through plastic: the haze and the tint out, then the darkest reading of a place (a reflection only ever adds light)
    best, low, some = np.zeros_like(base), np.full(need.shape, 9., 'f4'), np.zeros(need.shape, bool)
    for ph in photos:
        n = ph['name']
        m = clear[n] & need
        if not m.any():
            continue
        if 'clear' in ph:
            q = np.array(ph['clear'], 'f4')
        else:                                              # measured against the photos that see the same place free from another side
            q = [tint(pics[n], pics[o['name']], clear[n] & free[o['name']], k) for o in photos if o.get('side') != ph.get('side')]
            q = [v for v in q if v is not None]
            seen_both = len(q)
            q = np.mean(q, 0) if q else np.array([[.9, .01]] * 3, 'f4')
            say('   %-11s its clear plastic keeps %s of the light and adds %s (%s)' % (n, ' '.join('%.2f' % v for v in q[:, 0]), ' '.join('%.3f' % v for v in q[:, 1]),
                                                                                       'measured against %d photos' % seen_both if seen_both else 'a guess: no photo sees the same place free'))
        q[:, 1] = np.minimum(q[:, 1], np.percentile(pics[n][m][::11], 2, axis=0) * .8)      # haze is a reflection and differs from place to place: never more
        b = np.clip((pics[n] - q[:, 1]) / q[:, 0], 0, 1).astype('f4')                      # than the darkest places seen through the plastic have
        l, w = (np.asarray(Image.fromarray((v * 255).astype('u1')).filter(ImageFilter.GaussianBlur(3 * k)), 'f4') for v in (np.sqrt(b.mean(2)) * m, m * 1.))
        l = np.where(m, (l / np.maximum(w, 1)) ** 2, 9.)
        take = m & (l < low * .85)                          # clearly darker than what the photos before it had
        w = np.maximum(soft(take, 1.5 * k), (take & ~some) * 1.).astype('f4')[..., None]
        best, low, some = best * (1 - w) + b * w, np.where(take, l, low), some | m
    w = np.maximum(soft(has, 1.5 * k), (has & ~some) * 1.).astype('f4')[..., None]
    out, got = best * (1 - w) + plain * w, np.zeros(need.shape, 'u1')
    got[some], got[has] = 2, 1
    return srgb(out), got


KINDS = ['the photo', 'other photos', 'through plastic', 'continued', 'drawn', 'copied']


def share(spec_path, pack_dir, kinds, picture=None):
    """how much of the playfield the player sees is a photo, in pixels of his screen. kinds: playfield_image.py's looks-cache/playfield-<key>-kind.png"""
    import legacy_view as lv
    spec = lc.load(spec_path)
    v = lv.View(spec)
    P = v.matrix()[:, [0, 1, 3, 2]]
    P = P / P[2, 2]
    size = tuple(v.upright_size)
    solid, light = covered(pv.load_pack(pack_dir), P, size, 1)
    box = (0., 0., float(spec['table']['width']), float(spec['table']['height']))
    kind = np.asarray(Image.open(kinds))
    back = np.linalg.inv(P[:, :3])                         # screen -> table
    M = np.diag([kind.shape[1] / box[2], kind.shape[0] / box[3], 1.]) @ back
    on = np.asarray(Image.fromarray(kind + 1).transform(size, Image.PERSPECTIVE, tuple((M / M[2, 2]).flatten()[:8]), Image.NEAREST))
    see = (np.asarray(solid) == 0) & (np.asarray(light) > 100) & (on > 0)
    n = np.bincount(on[see], minlength=7)[1:]
    upper = see & (np.arange(size[1])[:, None] < v.project([[box[2] / 2, box[3] / 2, 0]])[0][1])
    u = np.bincount(on[upper], minlength=7)[1:]
    for name, q in (('whole playfield', n), ('upper half', u)):
        print('%-16s %8d pixels: real %.1f %%  (%s)' % (name, q.sum(), 100 * (q[:3].sum() + q[5]) / q.sum(), ', '.join('%s %.1f' % (a, 100 * b / q.sum()) for a, b in zip(KINDS, q))))
    if picture:
        col = np.array([[20, 20, 24], [120, 120, 120], [60, 120, 255], [120, 220, 255], [255, 220, 0], [255, 40, 40], [40, 220, 40]], 'u1')
        Image.fromarray(np.where(see[..., None], col[on], 40).astype('u1')).resize((size[0] // 3, size[1] // 3)).save(picture)


def main():
    a = [v for v in sys.argv[1:] if not v.startswith('--')]
    if '--share' in sys.argv:
        return share(*a)
    lc.easy()
    (register_all if '--register' in sys.argv else show)(*a)


if __name__ == '__main__':
    main()
