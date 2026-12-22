"""Lines another manual page's playfield figure up with the switch figure, without a frame or a starting guess.

Stern reuses one CAD view across the manual, but as a picture on some pages and never at quite the same scale. First the whole
page against the reference over a range of scales (edges, by Fourier transform), then small tiles one by one, then the best
straight map (scale, shear and shift) through the tiles that agree. Used by read_figures.py; register_figure.py is the older,
by-hand version of the first step.
"""
import math

import numpy as np
from PIL import Image, ImageFilter


def edges(ink, soft=1.0):
    """Where the page changes, a little blurred, mean 0."""
    a = np.asarray(Image.fromarray((np.clip(ink, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(soft)), np.float32) / 255
    e = np.abs(np.diff(a, axis=1, prepend=a[:, :1])) + np.abs(np.diff(a, axis=0, prepend=a[:1, :]))
    return e - e.mean()


def gray(page, scale):
    """The page at `scale` pixels per point, as ink."""
    import fitz
    pm = page.get_pixmap(matrix=fitz.Matrix(scale, scale), colorspace=fitz.csGRAY)
    return 1 - np.frombuffer(pm.samples, np.uint8).reshape(pm.height, pm.stride)[:, :pm.width].astype(np.float32) / 255


def pictures(page, scale):
    """Only the page's large pictures, as ink: without the tables and charts that stand beside a figure. None when there are none."""
    import fitz
    w, h = round(page.rect.width * scale), round(page.rect.height * scale)
    out = Image.new('L', (w, h), 255)
    n = 0
    for i in page.get_image_info(xrefs=True):
        if max(i['width'], i['height']) < 300 or not i['xref']:
            continue
        pm = fitz.Pixmap(page.parent, i['xref'])
        if pm.colorspace is None:                         # a stencil: only the page says in what colour it is laid on
            box = fitz.Rect(i['bbox']) & page.rect
            pm = page.get_pixmap(matrix=fitz.Matrix(scale, scale), clip=box, colorspace=fitz.csGRAY)
            out.paste(Image.frombuffer('L', (pm.width, pm.height), pm.samples, 'raw', 'L', pm.stride, 1), (pm.x, pm.y))
            n += 1
            continue
        if pm.alpha or pm.colorspace is None or pm.colorspace.n != 1:
            pm = fitz.Pixmap(fitz.csGRAY, fitz.Pixmap(pm, 0) if pm.alpha else pm)
        im = Image.frombytes('L', (pm.width, pm.height), pm.samples)
        a, b, c, d, e, f = i['transform']                 # unit square (y down) -> points
        A = np.array([[a / pm.width, c / pm.height, e], [b / pm.width, d / pm.height, f], [0, 0, 1]]) * [[scale], [scale], [1]]
        B = np.linalg.inv(A)
        t = im.transform((w, h), Image.AFFINE, tuple(B[:2].ravel()), Image.BICUBIC, fillcolor=255)
        m = Image.new('L', im.size, 255).transform((w, h), Image.AFFINE, tuple(B[:2].ravel()), Image.NEAREST, fillcolor=0)
        out.paste(t, (0, 0), m)
        n += 1
    return 1 - np.asarray(out, np.float32) / 255 if n else None


def small(ink, k):
    return np.asarray(Image.fromarray((ink * 255).astype(np.uint8)).resize((round(ink.shape[1] * k), round(ink.shape[0] * k)), Image.BOX), np.float32) / 255


def fast(n):
    """The next length with small factors only: a Fourier transform of a prime length takes many times longer."""
    while True:
        m = n
        for p in (2, 3, 5):
            while m % p == 0:
                m //= p
        if m == 1:
            return n
        n += 1


def shift(ref, img):
    """(correlation, dx, dy): where ref's first pixel sits on img."""
    size = (fast(ref.shape[0] + img.shape[0]), fast(ref.shape[1] + img.shape[1]))
    c = np.fft.irfft2(np.fft.rfft2(img, size) * np.conj(np.fft.rfft2(ref, size)), size)
    y, x = np.unravel_index(int(np.argmax(c)), c.shape)
    s = float(c[y, x]) / math.sqrt(float((ref * ref).sum() * (img * img).sum()) or 1)
    return s, (x if x < img.shape[1] else x - size[1]), (y if y < img.shape[0] else y - size[0])


def whole(ref, page, lo, hi, gray=gray):
    """Best scale (units per point) and shift of the page over the reference (ink at 1 px per unit): (a, bx, by, correlation, runner-up)."""
    best = []
    for k, soft, scales in ((0.25, 0.8, np.arange(lo, hi, 0.005 * lo)), (0.5, 0.8, None)):
        if scales is None:
            a = max(best)[1]
            scales, coarse, best = np.arange(a * 0.993, a * 1.0071, a * 0.001), best, []
        er = edges(small(ref, k), soft)
        for a in scales:
            s, x, y = shift(er, edges(gray(page, a * k), soft))
            best.append((s, float(a), -x / k, -y / k))
    s, a, bx, by = max(best)
    far = [c[0] for c in coarse if abs(c[1] - a) > 0.03 * a]
    return a, bx, by, s, max(far) if far else 0.0


def tiles(ref, img, size=170, step=110, reach=26, need=0.22):
    """[(x, y, dx, dy, correlation)]: how far each piece of the reference is off on the image that lies over it."""
    er, ei = edges(ref), edges(img)
    out = []
    for y in range(0, ref.shape[0] - size + 1, step):
        for x in range(0, ref.shape[1] - size + 1, step):
            r = er[y:y + size, x:x + size]
            if (ref[y:y + size, x:x + size] > 0.4).mean() < 0.02:
                continue
            y0, x0, y1, x1 = max(0, y - reach), max(0, x - reach), min(img.shape[0], y + size + reach), min(img.shape[1], x + size + reach)
            i = ei[y0:y1, x0:x1]
            f = (fast(r.shape[0] + i.shape[0]), fast(r.shape[1] + i.shape[1]))
            c = np.fft.irfft2(np.fft.rfft2(i - i.mean(), f) * np.conj(np.fft.rfft2(r - r.mean(), f)), f)[:i.shape[0] - size + 1, :i.shape[1] - size + 1]
            v, u = np.unravel_index(int(np.argmax(c)), c.shape)
            p = i[v:v + size, u:u + size]
            s = float(c[v, u]) / math.sqrt(float(((r - r.mean()) ** 2).sum() * ((p - p.mean()) ** 2).sum()) or 1)
            if s >= need:
                out.append((x + size / 2, y + size / 2, x0 + u - x, y0 + v - y, s))
    return out


def straight(pairs, keep=3.0):
    """Affine map through point pairs [(from x, from y, to x, to y, weight)], dropping those that miss by more than `keep`: (matrix 2x3, used, median miss)."""
    p = np.array(pairs, float)
    A = np.column_stack([p[:, 0], p[:, 1], np.ones(len(p))])
    d = p[:, 2:4] - p[:, :2]
    ok, miss = np.hypot(*(d - np.median(d, axis=0)).T) < 14, None
    for _ in range(12):
        if ok.sum() < 6:
            break
        w = np.sqrt(p[ok, 4])[:, None]
        M = np.linalg.lstsq(A[ok] * w, p[ok, 2:4] * w, rcond=None)[0].T
        miss = np.hypot(*(p[:, 2:4] - A @ M.T).T)
        new = miss < max(keep, 2.2 * float(np.median(miss[ok])))
        if (new == ok).all():
            break
        ok = new
    if ok.sum() < 6 or miss is None:
        raise ValueError('only %d of %d tiles agree: these two figures do not match' % (ok.sum(), len(p)))
    return M, int(ok.sum()), float(np.median(miss[ok]))


def align(ref, off, page, frame_ref, lo=None, hi=None):
    """The map from the page's points to table units. ref, off: the switch figure as ink at 1 px per unit and the unit of its
    first pixel. Returns {'m': 2 x 3 matrix, 'corr', 'next', 'tiles', 'miss', 'scale'}: x = m[0][0]*px + m[0][1]*py + m[0][2]."""
    try:
        return line_up(ref, off, page, frame_ref, lo, hi, gray)
    except ValueError:
        if pictures(page, 1.0) is None:
            raise
        # what stands beside the figure got in the way: the pictures alone, over a wider range of scales
        x0, y0, x1, y1 = frame_ref
        k = (ref.shape[1] + 2 * off) / (x1 - x0)
        return line_up(ref, off, page, frame_ref, 0.8 * k, 1.35 * k, pictures)


def line_up(ref, off, page, frame_ref, lo, hi, gray):
    x0, y0, x1, y1 = frame_ref
    k = (ref.shape[1] + 2 * off) / (x1 - x0)          # units per point on the reference page
    lo, hi = lo or 0.93 * k, hi or 1.2 * k
    a, bx, by, s, nxt = whole(ref, page, lo, hi, gray)
    img = gray(page, a)
    H, W = ref.shape
    X, Y = round(-bx), round(-by)                     # the reference's first pixel on the page's picture
    over = np.zeros_like(ref)
    ys, xs = max(0, Y), max(0, X)
    p = img[ys:Y + H, xs:X + W]
    over[ys - Y:ys - Y + p.shape[0], xs - X:xs - X + p.shape[1]] = p
    t = tiles(ref, over)
    # from the page's points to units: pixel (x + dx, y + dy) of `over` shows what the reference has at (x, y)
    pairs = [((x + dx + X) / a, (y + dy + Y) / a, x + off, y + off, c) for x, y, dx, dy, c in t]
    q = [(px * a, py * a, ux, uy, c) for px, py, ux, uy, c in pairs]   # same units both sides, for the outlier test
    M, used, miss = straight(q)
    if used < 0.4 * len(t):
        raise ValueError('only %d of %d tiles agree: these two figures do not match' % (used, len(t)))
    M = M.copy()
    M[:, :2] *= a
    return {'m': [[float(v) for v in r] for r in M], 'corr': round(s, 4), 'next': round(nxt, 4), 'tiles': [used, len(t)], 'miss': round(miss, 2), 'scale': round(a, 4)}


def picture(page, m, width, height, margin=60, colour=False):
    """The page's figure in table units, 1 px per unit: (array, offset). Ink, or RGB with colour."""
    import fitz
    k = math.sqrt(abs(m[0][0] * m[1][1] - m[0][1] * m[1][0]))
    z = max(1.0, k)
    pm = page.get_pixmap(matrix=fitz.Matrix(z, z), colorspace=fitz.csRGB)
    im = Image.frombytes('RGB', (pm.width, pm.height), pm.samples)
    if not colour:
        im = im.convert('L')
    A = np.array([[*m[0]], [*m[1]], [0, 0, 1]], float)
    B = np.linalg.inv(A)                              # units -> points
    B[:2] *= z
    B[:, 2] += B[:, :2] @ np.array([-margin, -margin], float)
    im = im.transform((round(width + 2 * margin), round(height + 2 * margin)), Image.AFFINE, tuple(B[:2].ravel()), Image.BICUBIC, fillcolor='white')
    a = np.asarray(im)
    return (a if colour else 1 - a.astype(np.float32) / 255), -margin
