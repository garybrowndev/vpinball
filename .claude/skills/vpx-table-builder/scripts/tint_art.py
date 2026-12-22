"""One flat piece of artwork out of two photos: a sharp one in the wrong colours (another edition of the machine) and a small or
soft one in the right colours. Takes the fine lines from the first and the colours from the second.

    python -X utf8 tint_art.py <job.json>

job: {"out": "<png, outside the repo>", "size": [w, h],
      "sharp":  {"file": "<photo>", "corners": [[u, v] x4]},       top left, top right, bottom right, bottom left of the print
      "colour": {"file": "<photo>", "corners": [[u, v] x4]},
      "hold": 1.0}                                                 how much of the sharp photo's detail to use (0 = colour photo only)
Both prints are laid flat. The colour photo's corners are then moved a little (up to 6 % of the size) until its light and dark
parts lie on those of the sharp one; the script prints the match before and after (1 = the same) and the final corners.
It only works when both editions are the same drawing with the same light and dark parts: a match under 0.6 is a warning.
"""
import glob
import json
import sys

import numpy as np
from PIL import Image


def homography(src, dst):
    A = []
    for (x, y), (u, v) in zip(src, dst):
        A += [[x, y, 1, 0, 0, 0, -u * x, -u * y, -u], [0, 0, 0, x, y, 1, -v * x, -v * y, -v]]
    return np.linalg.svd(np.array(A, float))[2][-1].reshape(3, 3)


def flat(im, corners, w, h):
    """the print seen straight on, w x h pixels"""
    H = homography([(0, 0), (w, 0), (w, h), (0, h)], corners)
    X, Y = np.meshgrid(np.arange(w) + .5, np.arange(h) + .5)
    q = np.stack([X, Y, np.ones_like(X)], -1) @ H.T
    u, v = np.clip(q[..., 0] / q[..., 2], 0, im.shape[1] - 1.001), np.clip(q[..., 1] / q[..., 2], 0, im.shape[0] - 1.001)
    i, j = u.astype(int), v.astype(int)
    a, b = (u - i)[..., None], (v - j)[..., None]
    return (im[j, i] * (1 - a) + im[j, i + 1] * a) * (1 - b) + (im[j + 1, i] * (1 - a) + im[j + 1, i + 1] * a) * b


def blur(a, s):
    """Gaussian, s pixels"""
    if s < .3:
        return a
    n = int(3 * s) + 1
    k = np.exp(-.5 * (np.arange(-n, n + 1) / s) ** 2)
    k /= k.sum()
    for ax in (0, 1):
        p = [(0, 0)] * a.ndim
        p[ax] = (n, n)
        a = np.apply_along_axis(lambda r: np.convolve(r, k, 'valid'), ax, np.pad(a, p, 'edge'))
    return a


def match(a, b):
    a, b = a - a.mean(), b - b.mean()
    return float((a * b).sum() / np.sqrt((a * a).sum() * (b * b).sum() + 1e-9))


def main():
    with open(sys.argv[1], encoding='utf-8-sig') as f:
        job = json.load(f)
    w, h = job['size']
    load = lambda p: np.asarray(Image.open(sorted(glob.glob(p))[0]).convert('RGB'), float)
    S, C = load(job['sharp']['file']), load(job['colour']['file'])
    grey = lambda a: a @ [.3, .59, .11]
    cs, cc = np.array(job['sharp']['corners'], float), np.array(job['colour']['corners'], float)
    side = (np.linalg.norm(cc[1] - cc[0]) + np.linalg.norm(cc[2] - cc[3])) / 2
    soft = max(w / side * .6, .5)                      # how soft the colour photo is once enlarged to w pixels
    s = flat(S, cs, w, h)
    k = max(1, w // 90)                                # search on a small copy
    sm = grey(flat(S, cs, w // k, h // k))
    sm = blur(sm, soft / k)
    score = lambda c: match(sm, grey(flat(C, c, w // k, h // k)))
    best, step = score(cc), side * .02
    first, home = best, cc.copy()
    while step > side * .001:
        moved = False
        for i in range(4):
            for d in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                n = cc.copy()
                n[i] += np.array(d) * step
                if np.abs(n - home).max() > side * .06:
                    continue
                v = score(n)
                if v > best + 1e-5:
                    best, cc, moved = v, n, True
        if not moved:
            step /= 2
    print('match %.2f -> %.2f, colour corners %s' % (first, best, cc.round(1).tolist()))
    if best < .6:
        print('WARNING: the two prints do not look alike; check the picture')
    c = flat(C, cc, w, h)
    g = grey(s)
    ratio = np.clip((g + 12) / (blur(g, soft) + 12), .35, 2.4) ** job.get('hold', 1.)
    Image.fromarray(np.clip(c * ratio[..., None], 0, 255).astype(np.uint8)).save(job['out'])
    print('wrote', job['out'])


if __name__ == '__main__':
    main()
