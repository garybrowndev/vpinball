"""Where a playfield photo was taken from (step L0 of the looks plan), and the insert measuring the looks scripts share.

    python -I -X utf8 looks_camera.py <spec.json> <work folder> [--write] [--sheet <png>]

The spec names a looks file (table.looks_file). Each of its "photos" gets a camera from three kinds of points:
- hand-read flat points ("points": a rectify_photo.py file), only to get started: they are the least exact (Elvira: up to 10 px off);
- every insert the manual draws (lights_file, "at" with "r" or "outline"): its place in the photo is measured here, by
  shifting the drawn outline until the picture looks the same all the way round it. "hidden" names the ones the photo can't show;
- "raised": points on parts of known height, by level. Without them height and distance can't be told apart. A level is
  [height, error] or [height above another level, error, that level]: a manual's scale drawing gives the second kind (lesson 89).
"check" points take no part in the fit: raised points whose height is found from the camera, and how far they then still miss.

--write puts the camera and its errors into the looks file. --sheet draws every insert with its drawn outline (white) and where
the photo has it (magenta). Units are VPX units, heights are up from the playfield. The photo files stay in the work folder.
"""
import json
import math
import os
import sys

os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')           # small matrices: more threads only take the CPU from running tests
import numpy as np
from PIL import Image, ImageDraw

INCH = 47.06
FREE = 9                                                   # f, turn (3), shift (3), optical centre (2)
STEP = np.array([1, 1e-5, 1e-5, 1e-5, .1, .1, .1, .5, .5])


def load(p):
    with open(p, encoding='utf-8-sig') as f:
        return json.load(f)


def rot(r):
    a = math.sqrt(float(r @ r)) or 1e-12
    k = np.array([[0, -r[2], r[1]], [r[2], 0, -r[0]], [-r[1], r[0], 0]]) / a
    return np.eye(3) + math.sin(a) * k + (1 - math.cos(a)) * k @ k


class Camera:
    """q = f, turn (3), shift (3), optical centre (2)"""

    def __init__(self, q):
        self.q = np.array(q, float)
        self.R = rot(self.q[1:4])

    def px(self, pts):
        """photo pixels of points (x, y, height)"""
        p = np.atleast_2d(np.array(pts, float))
        p = np.c_[p[:, 0], p[:, 1], -p[:, 2]] @ self.R.T + self.q[4:7]
        return p[:, :2] / p[:, 2:] * self.q[0] + self.q[7:9]

    def eye(self):
        c = -self.R.T @ self.q[4:7]
        return np.array([c[0], c[1], -c[2]])

    def flat(self, h=0.):
        """3x3: table x, y at height h -> photo pixels"""
        P = np.array([[self.q[0], 0, self.q[7]], [0, self.q[0], self.q[8]], [0, 0, 1.]]) @ np.c_[self.R, self.q[4:7]]
        M = np.c_[P[:, 0], P[:, 1], P[:, 3] - h * P[:, 2]]
        return M / M[2, 2]

    def on_floor(self, pts):
        """where a raised point (x, y, height) lands in the photo laid flat on the playfield"""
        return apply(np.linalg.inv(self.flat()), self.px(pts))


class Matrix(Camera):
    """a camera given as 3x4 numbers: (u, v, 1) ~ P (x, y, 1, height). For a photo that was stretched after it was taken"""

    def __init__(self, P):
        self.P = np.array(P, float)

    def px(self, pts):
        p = np.atleast_2d(np.array(pts, float))
        q = np.c_[p[:, :2], np.ones(len(p)), p[:, 2]] @ self.P.T
        return q[:, :2] / q[:, 2:]

    def flat(self, h=0.):
        M = self.P[:, :3] + np.outer(self.P[:, 3], [0, 0, h])
        return M / M[2, 2]


def camera_of(ph):
    return Matrix(ph['P']) if 'P' in ph else Camera(ph['camera'])


def apply(H, p):
    p = np.atleast_2d(np.array(p, float))
    q = np.c_[p, np.ones(len(p))] @ H.T
    return q[:, :2] / q[:, 2:]


def homography(src, dst):
    src, dst = np.array(src, float), np.array(dst, float)
    a, s, d = [], np.abs(src).max(), np.abs(dst).max()
    for (x, y), (u, v) in zip(src / s, dst / d):
        a.append([x, y, 1, 0, 0, 0, -u * x, -u * y, -u])
        a.append([0, 0, 0, x, y, 1, -v * x, -v * y, -v])
    H = np.linalg.svd(np.array(a))[2][-1].reshape(3, 3)
    H = np.diag([d, d, 1]) @ H @ np.diag([1 / s, 1 / s, 1])
    return H / H[2, 2]


def flatten(im, H, box, size):
    """the photo laid on the table: box (x0, y0, x1, y1) in VPX units, drawn size px. H: table -> photo"""
    M = H @ np.array([[(box[2] - box[0]) / size[0], 0, box[0]], [0, (box[3] - box[1]) / size[1], box[1]], [0, 0, 1.]])
    return im.transform(size, Image.PERSPECTIVE, tuple((M / M[2, 2]).flatten()[:8]), Image.BICUBIC)


def inserts(lights):
    """every drawn insert of a lights file: name, centre, outline points, outward normals (both every 3 degrees or so)"""
    out = []
    for e in lights['lamps']:
        x = e[4] if len(e) > 4 else {}
        if e[3] not in ('insert', 'flash') or 'at' not in x or not ('r' in x or 'outline' in x):
            continue
        c = np.array(x['at'], float)
        if 'r' in x and 'outline' not in x:
            t = np.linspace(0, 2 * np.pi, 120, endpoint=False)
            n = np.c_[np.cos(t), np.sin(t)]
            out.append((e[0], c, c + x['r'] * n, n))
            continue
        o = np.array(x['outline'], float)
        d = np.roll(o, -1, 0) - o
        lens = np.hypot(*d.T)
        run = np.r_[0, np.cumsum(lens)]
        t = np.linspace(0, run[-1], 120, endpoint=False)
        i = np.searchsorted(run, t, 'right') - 1
        n = np.c_[d[i, 1], -d[i, 0]] / lens[i][:, None]
        if (o[:, 0] * np.roll(o[:, 1], -1) - np.roll(o[:, 0], -1) * o[:, 1]).sum() < 0:
            n = -n
        out.append((e[0], c, o[i] + d[i] * ((t - run[i]) / lens[i])[:, None], n))
    return out


OFF = np.arange(-12, 13, .25)                              # how far either side of the outline the picture is compared


def rings(gray, corner, k, pts, nrm, shift, off=OFF):
    """brightness across the outline, one row per outline point, with the outline moved by shift"""
    p = pts[:, None] + nrm[:, None] * off[None, :, None] + np.array(shift)
    u = np.clip((p[..., 0] - corner[0]) * k - .5, 0, gray.shape[1] - 1.001)
    v = np.clip((p[..., 1] - corner[1]) * k - .5, 0, gray.shape[0] - 1.001)
    i, j = u.astype(int), v.astype(int)
    a, b = (u - i)[..., None], (v - j)[..., None]
    return gray[j, i] * (1 - a) * (1 - b) + gray[j, i + 1] * a * (1 - b) + gray[j + 1, i] * (1 - a) * b + gray[j + 1, i + 1] * a * b


def measure(im, H, ins, reach=8, k=4, colour=False):
    """how far an insert sits from its drawn place (dx, dy) in the photo laid flat with H, and how unlike the rings stay (0-255).
    By brightness; colour=True compares the colours, three times the work (a red insert on pink has almost no edge in brightness)"""
    name, c, pts, nrm = ins
    r = np.abs(pts - c).max() + 13 + reach
    box = (c[0] - r, c[1] - r, c[0] + r, c[1] + r)
    w = int(2 * r * k)
    g = np.asarray(flatten(im, H, box, (w, w)).convert('RGB' if colour else 'L'), float).reshape(w, w, -1)
    best = (1e9, (0., 0.))
    for step, rad, thin in ((1., reach, 4), (.25, 1., 2)):   # first roughly, with every fourth point
        best = (1e9, best[1])
        x0, y0 = best[1]
        for dx in np.arange(-rad, rad + .01, step):
            for dy in np.arange(-rad, rad + .01, step):
                s = rings(g, box, w / (2 * r), pts[::thin], nrm[::thin], (x0 + dx, y0 + dy), OFF[::thin]).std(axis=0).mean()
                if s < best[0]:
                    best = (s, (x0 + dx, y0 + dy))
    return best[1], best[0]


def least_squares(res, z, step, rounds=800):
    r, lam = res(z), 1e-2
    n = len(z)

    def jac(z, r):
        return np.array([(res(z + np.eye(n)[i] * step[i]) - r) / step[i] for i in range(n)]).T
    for _ in range(rounds):
        J = jac(z, r)
        A = J.T @ J
        d = np.linalg.solve(A + lam * np.diag(np.diag(A)), -J.T @ r)
        t = res(z + d)
        if t @ t < r @ r:
            done = r @ r - t @ t < 1e-10 * (r @ r)
            z, r, lam = z + d, t, max(lam / 3, 1e-12)
            if done:
                break
        else:
            lam *= 4
            if lam > 1e12:
                break
    J = jac(z, r)
    err = np.sqrt(np.diag(np.linalg.pinv(J.T @ J)) * max(1, r @ r / max(1, len(r) - n)))
    return z, err


def level_heights(levels):
    h = {}
    while len(h) < len(levels):
        for k, v in levels.items():
            if len(v) < 3 or v[2] in h:
                h[k] = v[0] + (h[v[2]] if len(v) > 2 else 0)
    return h


def start(H, size):
    """a first camera from the flat fit alone, optical centre in the middle of the picture"""
    cx, cy = size[0] / 2, size[1] / 2
    M = np.array([[1, 0, -cx], [0, 1, -cy], [0, 0, 1.]]) @ H
    f = math.sqrt(abs((M[0, 0] * M[0, 1] + M[1, 0] * M[1, 1]) / (M[2, 0] * M[2, 1])))
    f = min(max(f, .5 * max(size)), 3 * max(size))
    B = np.diag([1 / f, 1 / f, 1]) @ M
    B /= (np.linalg.norm(B[:, 0]) + np.linalg.norm(B[:, 1])) / 2
    if B[2, 2] < 0:
        B = -B
    U, _, V = np.linalg.svd(np.c_[B[:, 0], B[:, 1], np.cross(B[:, 0], B[:, 1])])
    R = U @ V
    a = math.acos(max(-1, min(1, (np.trace(R) - 1) / 2)))
    r = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]]) * (.5 if a < 1e-9 else a / (2 * math.sin(a)))
    return np.r_[f, r, B[:, 2], cx, cy]


def solve(ph, im, ins, here):
    """camera of one photo; returns (Camera, {insert: (dx, dy) still off}, report dict, lines to print)"""
    say = []
    hand = load(os.path.join(here, ph['points']))['pairs']
    H = homography([p[1] for p in hand], [p[0] for p in hand])
    hidden = ph.get('hidden', {})
    found = {}
    for i in ins:
        if i[0] in hidden:
            continue
        d, _ = measure(im, H, i)
        found[i[0]] = (i[1], apply(H, i[1] + d)[0])
    names = list(found)
    # an outline that settled on something else stands out against a plain flat fit of the others
    keep = list(names)
    for _ in range(6):
        F = homography([found[n][0] for n in keep], [found[n][1] for n in keep])
        off = {n: float(np.hypot(*(apply(F, found[n][0])[0] - found[n][1]))) for n in names}
        lim = max(3 * float(np.median([off[n] for n in keep])), 2.5)
        k2 = [n for n in names if off[n] < lim]
        if k2 == keep:
            break
        keep = k2
    dropped = [n for n in names if n not in keep]
    xy = np.array([[*found[n][0], 0.] for n in keep])
    uv = np.array([found[n][1] for n in keep])
    levels, raised = ph['levels'], ph['raised']
    if not raised:
        raise SystemExit('looks_camera.py: %s has no "raised" points: height and distance could not be told apart. Six points on two levels were enough once' % ph['file'])
    lk = list(levels)
    ruv = np.array([p[1] for p in raised], float)

    def res(z):
        c, h = Camera(z[:FREE]), dict(zip(lk, z[FREE:]))
        return np.concatenate([(c.px(xy) - uv).ravel(), ((c.px([(*p[2], h[p[3]]) for p in raised]) - ruv) / 1.5).ravel(),
                               [(h[k] - (h[v[2]] if len(v) > 2 else 0) - v[0]) / v[1] for k, v in levels.items()]])
    h0 = level_heights(levels)
    z, err = least_squares(res, np.r_[start(homography(xy[:, :2], uv), im.size), [h0[k] for k in lk]], np.r_[STEP, np.full(len(lk), .1)])
    cam, h = Camera(z[:FREE]), dict(zip(lk, z[FREE:]))
    back = np.linalg.inv(cam.flat())
    left = {n: apply(back, found[n][1])[0] - found[n][0] for n in keep}
    # a second look at the ones set aside, close to where the camera expects them
    back_in = []
    for i in ins:
        if i[0] in dropped:
            d, _ = measure(im, cam.flat(), i, reach=3, colour=True)
            if np.hypot(*d) < 3:
                left[i[0]] = np.array(d)
                found[i[0]] = (i[1], cam.px([(*(i[1] + d), 0)])[0])
                back_in.append(i[0])
    dropped = [n for n in dropped if n not in back_in]
    size = {n: float(np.hypot(*v)) for n, v in left.items()}
    worst = max(size, key=size.get)
    hd = [(float(np.hypot(*(apply(back, p[0])[0] - p[1]))), i) for i, p in enumerate(hand)]
    say.append('%d inserts measured (%d hidden%s): %.2f units off on average, %.2f at worst (%s)' % (
        len(left), len(hidden), (', %s only on a second look' % ' '.join(back_in) if back_in else '') + (', %s set aside: settled on something else' % ' '.join(dropped) if dropped else ''), np.mean(list(size.values())), size[worst], worst))
    say.append('hand-read flat points: %.1f units off on average, %.1f at worst' % (np.mean([d for d, _ in hd]), max(hd)[0]))
    say.append('focal length %.0f px +- %.0f, optical centre %.0f,%.0f +- %.0f,%.0f' % (z[0], err[0], z[7], z[8], err[7], err[8]))
    e = cam.eye()
    say.append('camera over %.0f,%.0f, %.0f units (%.1f in) above the playfield' % (*e, e[2] / INCH))
    for i, k in enumerate(lk):
        m = [float(np.hypot(*(cam.px([(*p[2], h[k])])[0] - p[1]))) for p in raised if p[3] == k]
        say.append('  level %-22s %6.1f +- %.1f units; its %d points miss by %s px' % (k, h[k], err[FREE + i], len(m), ' '.join('%.1f' % v for v in m)))
    chk = []
    for n, puv, pxy in ph.get('check', []):
        t = np.arange(-10, 260, .5)
        d = np.hypot(*(cam.px([(*pxy, v) for v in t]) - puv).T)
        i = int(d.argmin())
        flat = float(np.hypot(*(cam.px([(*pxy, 0)])[0] - puv)))
        chk.append([n, round(float(t[i]), 1), round(float(d[i]), 1), round(flat, 1)])
        say.append('  check %-40s height %5.1f (%.2f in), then %.1f px off; as a flat point %.0f px off' % (n, t[i], t[i] / INCH, d[i], flat))
    rep = {'inserts': len(left), 'inserts_off_mean': round(float(np.mean(list(size.values()))), 2), 'inserts_off_worst': [worst, round(size[worst], 2)],
           'eye': [round(float(v), 1) for v in e], 'focal_err': round(float(err[0]), 1), 'levels': {k: [round(float(h[k]), 1), round(float(err[FREE + i]), 1)] for i, k in enumerate(lk)},
           'check': chk}
    return cam, {n: found[n][1] for n in left}, rep, say


def flat_of(ph):
    """table -> photo, at playfield level"""
    return camera_of(ph).flat()


def dump(o, ind=0):
    """JSON with one entry per line where it fits, so an edit is a small diff"""
    t = json.dumps(o, ensure_ascii=False)
    if len(t) + ind <= 170 or not isinstance(o, (dict, list)) or not o:
        return t
    pad = ' ' * (ind + 2)
    if isinstance(o, dict):
        body = [pad + json.dumps(k, ensure_ascii=False) + ': ' + dump(v, ind + 2) for k, v in o.items()]
        return '{\n' + ',\n'.join(body) + '\n' + ' ' * ind + '}'
    return '[\n' + ',\n'.join(pad + dump(v, ind + 2) for v in o) + '\n' + ' ' * ind + ']'


def sheet(im, H, ins, got, path):
    k, cell, cols = 4, 200, 10
    sh = Image.new('RGB', (cols * cell, (len(ins) + cols - 1) // cols * cell))
    back = np.linalg.inv(H)
    for i, (n, c, pts, nrm) in enumerate(ins):
        r = np.abs(pts - c).max() + 16
        w = int(2 * r * k)
        t = flatten(im, H, (c[0] - r, c[1] - r, c[0] + r, c[1] + r), (w, w))
        d = ImageDraw.Draw(t)
        for move, col in ((None, 'white'), (got.get(n), 'magenta')):
            if col == 'white' or move is not None:
                p = [tuple(q) for q in ((pts + (0 if move is None else apply(back, move)[0] - c) - c + r) * k).tolist()]
                d.line(p + p[:1], fill=col, width=2)
        t = t.resize((cell - 4, cell - 4), Image.LANCZOS)
        ImageDraw.Draw(t).text((3, 2), n + ('' if n in got else ' hidden'), fill='yellow')
        sh.paste(t, (i % cols * cell, i // cols * cell))
    sh.save(path)


def easy():
    """give way to running test tables: they need steady speed"""
    if os.name == 'nt':
        import ctypes
        k = ctypes.windll.kernel32
        k.GetCurrentProcess.restype = ctypes.c_void_p
        k.SetPriorityClass(ctypes.c_void_p(k.GetCurrentProcess()), 0x4000)   # below normal


def main():
    easy()
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    spec_path, work = args[:2]
    here = os.path.dirname(os.path.abspath(spec_path))
    tb = load(spec_path)['table']
    lp = os.path.join(here, tb['looks_file'])
    looks = load(lp)
    ins = inserts(load(os.path.join(here, tb['lights_file'])))
    for name, ph in looks['photos'].items():
        if 'P' in ph:   # solved elsewhere, its numbers are in the file
            continue
        im = Image.open(os.path.join(work, ph['file'])).convert('RGB')
        print('== photo %s: %s, %dx%d' % (name, ph['file'], *im.size))
        cam, got, rep, say = solve(ph, im, ins, here)
        print('\n'.join(say))
        ph['camera'], ph['fit'] = [float('%.10g' % v) for v in cam.q], rep
        if '--sheet' in sys.argv:
            p = sys.argv[sys.argv.index('--sheet') + 1]
            sheet(im, cam.flat(), ins, got, p)
            print('wrote', p)
    if '--write' in sys.argv:
        with open(lp, 'w', encoding='utf-8', newline='\n') as f:
            f.write(dump(looks) + '\n')
        print('wrote', lp)


if __name__ == '__main__':
    main()
