"""Continue the art round a hole into it: every missing spot is copied from a place nearby whose surroundings look the same.

fill(img, hole, avoid, k, reach) is what playfield_image.py calls. It is patch matching (Barnes 2009: a good match for one pixel is a
good guess for its neighbours) from coarse to fine (Wexler 2007), at 1 px per VPX unit; the last copy is made at full sharpness.
It invents nothing: lines and patterns run on, and what was really there stays unknown. Same input, same result.
"""
import numpy as np
from PIL import Image

HALF = 3                                                   # patches of 7 x 7
PATCH = np.array([(y, x) for y in range(-HALF, HALF + 1) for x in range(-HALF, HALF + 1)])


def shrink(a, f):
    h, w = a.shape[0] // f * f, a.shape[1] // f * f
    return a[:h, :w].reshape(h // f, f, w // f, f, -1).mean((1, 3))


def grow(m, r):
    """a mask made r pixels wider (square)"""
    s = np.pad(m.astype(np.int32), ((r + 1, r), (r + 1, r))).cumsum(0).cumsum(1)
    n = 2 * r + 1
    return (s[n:, n:] - s[:-n, n:] - s[n:, :-n] + s[:-n, :-n]) > 0


def run_in(img, hole):
    """a first guess: average down until nothing is missing, then back up"""
    w = (~hole).astype(np.float32)[..., None]
    lv = [(img * w, w)]
    while min(lv[-1][0].shape[:2]) > 2:
        c, w = (np.pad(a, [(0, a.shape[0] % 2), (0, a.shape[1] % 2), (0, 0)]) for a in lv[-1])
        c, w = (a.reshape(a.shape[0] // 2, 2, a.shape[1] // 2, 2, -1).sum((1, 3)) for a in (c, w))
        k = np.minimum(w, 1) / np.maximum(w, 1e-9)
        lv.append((c * k, w * k))
    up = lv[-1][0] / np.maximum(lv[-1][1], 1e-9)
    for c, w in lv[-2::-1]:
        big = np.stack([np.asarray(Image.fromarray(up[..., i].astype('f4')).resize((c.shape[1], c.shape[0]), Image.BILINEAR)) for i in range(up.shape[2])], -1)
        up = c + big * (1 - w)
    return up


def cost(img, py, px, oy, ox, chunk=20000):
    """how different each pixel's patch is from the one its offset points to"""
    out = np.empty(len(py), np.float32)
    for s in range(0, len(py), chunk):
        y, x = py[s:s + chunk, None] + PATCH[:, 0], px[s:s + chunk, None] + PATCH[:, 1]
        d = img[y, x] - img[y + oy[s:s + chunk, None], x + ox[s:s + chunk, None]]
        out[s:s + chunk] = np.einsum('ijk,ijk->i', d, d)
    return out


def match(img, py, px, oy, ox, good, reach, rng, rounds):
    """improve the offsets: try the neighbours' ones, then random ones nearer and nearer to the best so far"""
    h, w = img.shape[:2]
    at = np.full((h, w), -1, np.int32)
    at[py, px] = np.arange(len(py))
    best = cost(img, py, px, oy, ox)

    def attempt(ny, nx, may):
        cy, cx = py + ny, px + nx
        may = may & (np.abs(ny) <= reach) & (np.abs(nx) <= reach) & (cy >= HALF) & (cx >= HALF) & (cy < h - HALF) & (cx < w - HALF)
        i = np.flatnonzero(may)
        i = i[good[cy[i], cx[i]]]
        if len(i):
            c = cost(img, py[i], px[i], ny[i], nx[i])
            b = c < best[i]
            i = i[b]
            oy[i], ox[i], best[i] = ny[i], nx[i], c[b]
    for _ in range(rounds):
        for step in (8, 3, 1):
            for dy, dx in ((0, -step), (-step, 0), (0, step), (step, 0)):
                qy, qx = py + dy, px + dx
                n = np.where((qy >= 0) & (qx >= 0) & (qy < h) & (qx < w), at[np.clip(qy, 0, h - 1), np.clip(qx, 0, w - 1)], -1)
                attempt(oy[n].copy(), ox[n].copy(), n >= 0)
        r = reach
        while r >= 1:
            attempt(oy + rng.integers(-r, r + 1, len(py)), ox + rng.integers(-r, r + 1, len(py)), np.ones(len(py), bool))
            r //= 3
    return oy, ox


def vote(img, hole, py, px, oy, ox):
    """each missing pixel becomes the average of what all patches over it say"""
    h, w = hole.shape
    s, n = np.zeros((h * w, 3), np.float64), np.zeros(h * w)
    g = np.exp(-(PATCH ** 2).sum(1) / (2 * 1.5 ** 2))
    for (dy, dx), f in zip(PATCH, g):
        i = (py + dy) * w + px + dx
        c = img[py + dy + oy, px + dx + ox]
        n += np.bincount(i, minlength=h * w) * f
        for k in range(3):
            s[:, k] += np.bincount(i, c[:, k] * f, h * w)
    out = img.copy()
    out[hole] = (s / np.maximum(n, 1e-9)[:, None]).reshape(h, w, 3)[hole]
    return out


def fill(img, hole, avoid, k, reach=110, seed=1):
    """img (h, w, 3) at k px per unit; hole: missing; avoid: neither missing nor to be copied from (inserts, other fillings).
    Copies come from at most `reach` units away. Returns the image with the hole filled."""
    if not hole.any():
        return img
    rng = np.random.default_rng(seed)
    ys, xs = np.nonzero(hole)
    pad = int((reach + 2 * HALF + 2) * k)
    y0, x0 = max(ys.min() - pad, 0) // k * k, max(xs.min() - pad, 0) // k * k
    box = (slice(y0, min(ys.max() + pad, img.shape[0])), slice(x0, min(xs.max() + pad, img.shape[1])))
    full, fh, fa = img[box].astype(np.float32), hole[box], avoid[box]
    off = None
    for f in (8, 4, 2, 1):
        z = f * k
        h_ = shrink(fh[..., None].astype(np.float32), z)[..., 0]
        known = 1 - h_
        im = shrink(full * (~fh)[..., None], z) / np.maximum(known, 1e-6)[..., None]
        mh = h_ > (0 if f < 8 else .3)
        good = ~grow(mh | (shrink(fa[..., None].astype(np.float32), z)[..., 0] > .2), HALF)
        good[:HALF], good[-HALF:], good[:, :HALF], good[:, -HALF:] = False, False, False, False
        im = run_in(im.astype(np.float32), mh).astype(np.float32)
        t = grow(mh, HALF)
        t[:HALF], t[-HALF:], t[:, :HALF], t[:, -HALF:] = False, False, False, False
        py, px = np.nonzero(t)
        if not good.any():
            continue
        r = max(4, reach // f)
        if off is None:                                    # anywhere allowed
            oy, ox = np.zeros(len(py), int), np.zeros(len(py), int)
        else:
            u, v = np.clip(py // 2, 0, off.shape[0] - 1), np.clip(px // 2, 0, off.shape[1] - 1)
            oy, ox = off[u, v, 0] * 2, off[u, v, 1] * 2
        gy, gx = np.nonzero(good)
        for _ in range(60):                                # offsets that point outside the good area start again at a random place
            cy, cx = np.clip(py + oy, 0, im.shape[0] - 1), np.clip(px + ox, 0, im.shape[1] - 1)
            bad = np.flatnonzero(~good[cy, cx] | (np.abs(oy) > r) | (np.abs(ox) > r))
            if not len(bad):
                break
            oy[bad], ox[bad] = rng.integers(-r, r + 1, len(bad)), rng.integers(-r, r + 1, len(bad))
        if len(bad):                                       # nothing good in reach: any good place
            j = rng.integers(0, len(gy), len(bad))
            oy[bad], ox[bad] = gy[j] - py[bad], gx[j] - px[bad]
            r = max(r, int(max(np.abs(oy).max(), np.abs(ox).max())))
        if off is not None:                                # start from what the coarser picture found, not from the blur
            im = vote(im, mh, py, px, oy, ox)
        for _ in range({8: 8, 4: 5, 2: 3, 1: 2}[f]):
            oy, ox = match(im, py, px, oy, ox, good, r, rng, 1)
            im = vote(im, mh, py, px, oy, ox)
        off = np.zeros((*mh.shape, 2), int)
        off[py, px] = np.stack([oy, ox], -1)
    # the copy at full sharpness, each spot mixed from its own and its neighbours' sources so that no seam shows
    yy, xx = np.nonzero(fh)
    s, n = np.zeros((len(yy), 3)), np.zeros(len(yy))
    H, W = full.shape[:2]
    for dy, dx, w in ((0, 0, 1.), (-1, 0, .5), (1, 0, .5), (0, -1, .5), (0, 1, .5)):
        u, v = np.clip(yy // k + dy, 0, off.shape[0] - 1), np.clip(xx // k + dx, 0, off.shape[1] - 1)
        a, b = yy + off[u, v, 0] * k, xx + off[u, v, 1] * k
        ok = (a >= 0) & (b >= 0) & (a < H) & (b < W) & ((off[u, v] != 0).any(-1))
        ok[ok] &= ~fh[a[ok], b[ok]]
        s[ok] += full[a[ok], b[ok]] * w
        n[ok] += w
    out = img.copy()
    part = full.copy()
    done = n > 0
    part[yy[done], xx[done]] = s[done] / n[done][:, None]
    if (~done).any():
        left = np.zeros_like(fh)
        left[yy[~done], xx[~done]] = True
        part = run_in(part, left)
    out[box] = np.where(fh[..., None], part, img[box])
    return out
