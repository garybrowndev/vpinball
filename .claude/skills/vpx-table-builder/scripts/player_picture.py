"""A build as the player sees it, drawn offline: no VPX, no test slot. For looks work between two real runs.

    python -I -X utf8 player_picture.py <build folder> <out.jpg> [--scale .5] [--box x0,y0,x1,y1] [--lit] [--turn part:rx=9.8,part:rz=90]

legacy_view.py gives the camera (the cabinet's view), pack_view.py the parts with their pictures, the build's own playfield image lies
under them. --box looks at one spot (table units). --lit: also the faces that glow with a lamp. --turn: moving parts, as the script turns them.
It is not VPX's light: one lamp from above, no glow, no reflections. It shows place, size, pictures and what hides what.
"""
import glob
import json
import math
import os
import sys

os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
import numpy as np   # noqa: E402
from PIL import Image   # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import legacy_view as lv   # noqa: E402
import pack_view as pv   # noqa: E402


def camera(view, w, h):
    """3x4 matrix, table x, y, 1, height -> pixel of the player's picture"""
    X = np.array([(x, y, z) for x in (0, w / 3, w) for y in (0, h / 4, h / 2, h) for z in (0, 60, 170, 300)], float)
    u = np.asarray(view.project(X))[:, :2]
    s = np.array([1e-3, 1e-3, 1, 1e-3])
    A = []
    for (x, y, z), (p, q) in zip(X, u):
        r = np.array([x, y, 1, z]) * s
        A += [[*r, 0, 0, 0, 0, *(-p * r)], [0, 0, 0, 0, *r, *(-q * r)]]
    P = np.linalg.svd(np.array(A))[2][-1].reshape(3, 4) * s
    m = np.c_[X[:, :2], np.ones(len(X)), X[:, 2]] @ P.T
    if np.abs(m[:, :2] / m[:, 2:] - u).max() > .5:
        raise SystemExit('the view is no plain camera')
    return P if m[0, 2] > 0 else -P


def main(a):
    def opt(n, d=None):
        if n not in a:
            return d
        i = a.index(n)
        v = a[i + 1]
        del a[i:i + 2]
        return v
    scale, box, turn = float(opt('--scale', .5)), opt('--box'), opt('--turn', '')
    lit = '--lit' in a
    build, out = [v for v in a if v != '--lit'][:2]
    spec = json.load(open(os.path.join(build, 'spec.json'), encoding='utf-8'))
    w, h = float(spec['table']['width']), float(spec['table']['height'])
    view = lv.View(spec)
    P = camera(view, w, h)
    pack = pv.load_pack(os.path.join(build, 'pack'))
    for t in [v for v in turn.split(',') if v]:
        n, _, q = t.partition(':')
        k, _, deg = q.partition('=')
        p = pack['parts'][n]
        p['prim_rot1_' + k[1]] = p.get('prim_rot1_' + k[1], 0) + float(deg)
    pf = Image.open([f for f in glob.glob(os.path.join(build, 'pack', 'images', 'Playfield.*')) if not f.endswith('.json')][0]).convert('RGB')
    W, H = view.upright_size
    W, H = math.ceil(W * 1.2), math.ceil(H * 1.05)           # a little more than the screen: high parts stick out of it
    M = P[:, :3] @ np.diag([w / pf.width, h / pf.height, 1])
    M = np.linalg.inv(M)
    floor = pf.transform((W, H), Image.PERSPECTIVE, tuple((M / M[2, 2]).ravel()[:8]), Image.BICUBIC)
    tmp = out + '.floor.png'
    floor.save(tmp)
    try:
        b = [float(v) for v in box.split(',')] if box else [0, 0, w, h]
        items = pv.items_of(pack, '', '', lit)
        _, img = pv.view(pack, {'file': os.path.abspath(tmp), 'P': P.tolist()}, b, items, '', scale, 60 if box else 0, grey=False)
    finally:
        os.remove(tmp)
    Image.fromarray((np.clip(img, 0, 1) * 255).astype('u1')).save(out, quality=90)
    print(out, img.shape[1], 'x', img.shape[0])


if __name__ == '__main__':
    main(sys.argv[1:])
