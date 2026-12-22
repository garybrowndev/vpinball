"""Where was the camera? Solve several photos of one table together, with the 3D points they share.

    python -X utf8 photo_cam.py <looks.json> [--write] [--drop name,name]

The JSON (titles/<title>/looks-plates.json) holds
  "root": folder the photo paths start from (outside the repo)
  "points": {"name": [x, y, h, sigma]}   VPX units, h = height above the playfield; null = unknown (it is solved)
  "levels": [["a", "b", 62.1, 1.0]]      height of a minus height of b, known from a scale drawing (0 = same height), +-1.0
  "photos": {"key": {"file": "source/x*.webp", "px": 1.5, "centre_px": 40, "see": {"name": [u, v, (sigma)]}, "cam": [...]}}
"px" = how well a pixel was read; "centre_px" = how far the optical centre may be from the picture's middle (a cropped photo:
large). "cam" = f, rotation vector (3), translation (3), cx, cy of  pixel ~ K (R [x, y, -h] + t). A photo without "cam" needs
"start": {"eye": [x, y, h], "at": [x, y, h], "f": 1800, "roll": 0} (a guess is enough). --write puts "cam" and the solved
points ("solved": {name: [x, y, h, +-h]}) back into the JSON.
Prints per photo: focal length, eye, the rms miss in pixels and the worst points; per point: height and its error."""
import glob
import json
import math
import os
import sys

import numpy as np

STEP = np.array([1, 1e-5, 1e-5, 1e-5, .1, .1, .1, .5, .5])


def rot(r):
    a = math.sqrt(float(r @ r)) or 1e-12
    k = np.array([[0, -r[2], r[1]], [r[2], 0, -r[0]], [-r[1], r[0], 0]]) / a
    return np.eye(3) + math.sin(a) * k + (1 - math.cos(a)) * k @ k


def matrix(cam):
    """3x4, for homogeneous (x, y, -h, 1)"""
    K = np.array([[cam[0], 0, cam[7]], [0, cam[0], cam[8]], [0, 0, 1.]])
    return K @ np.c_[rot(np.array(cam[1:4], float)), cam[4:7]]


def project(cam, X, depth=False):
    X = np.atleast_2d(np.asarray(X, float))
    w = np.c_[X[:, 0], X[:, 1], -X[:, 2], np.ones(len(X))] @ matrix(cam).T
    p = w[:, :2] / w[:, 2:]
    return (p, w[:, 2]) if depth else p


def eye(cam):
    M = matrix(cam)
    c = -np.linalg.inv(M[:, :3]) @ M[:, 3]
    return np.array([c[0], c[1], -c[2]])


def ray(cam, uv):
    """eye and unit directions of pixels, in x, y, h"""
    uv = np.atleast_2d(np.asarray(uv, float))
    d = np.c_[uv, np.ones(len(uv))] @ np.linalg.inv(matrix(cam)[:, :3]).T
    d[:, 2] *= -1
    return eye(cam), d / np.linalg.norm(d, axis=1)[:, None]


def on_plane(cam, uv, point, normal):
    """where the line of sight of each pixel meets a plane"""
    e, d = ray(cam, uv)
    n = np.asarray(normal, float)
    return e + d * (((np.asarray(point, float) - e) @ n) / (d @ n))[:, None]


def look(e, at, f, cx, cy, roll=0.):
    """a start value from a guessed eye and target"""
    e, t = np.array([e[0], e[1], -e[2]], float), np.array([at[0], at[1], -at[2]], float)
    z = (t - e) / np.linalg.norm(t - e)
    x = np.cross([0, 0, 1.], z)
    x = x / np.linalg.norm(x) if np.linalg.norm(x) > 1e-6 else np.array([1., 0, 0])
    y = np.cross(z, x)
    c, s = math.cos(roll), math.sin(roll)
    R = np.array([c * x + s * y, -s * x + c * y, z])
    a = math.acos(max(-1, min(1, (np.trace(R) - 1) / 2)))
    if a < 1e-9:
        r = np.zeros(3)
    elif abs(a - math.pi) < 1e-4:
        B = (R + np.eye(3)) / 2
        i = int(np.argmax(np.diag(B)))
        r = B[i] / math.sqrt(B[i, i]) * a
    else:
        r = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]]) / (2 * math.sin(a)) * a
    return np.r_[f, r, -R @ e, cx, cy]


def solve(cams, pts, obs, prior, cprior, levels=(), it=100, robust=3.):
    """Least squares over all cameras and points at once; misses over `robust` sigmas count less.
    obs (cam, point, u, v, sigma); prior {point: [(value, sigma) | None] * 3}; cprior {cam: {index: (value, sigma)}};
    levels (a, b, difference, sigma). Returns cams, points, their sigmas, and the misfit (1 = as well as sigma says)."""
    cn, pn = list(cams), list(pts)
    ci = {c: 9 * i for i, c in enumerate(cn)}
    pi = {p: 9 * len(cn) + 3 * i for i, p in enumerate(pn)}
    N = 9 * len(cn) + 3 * len(pn)
    z = np.concatenate([np.asarray(cams[c], float) for c in cn] + [np.asarray(pts[p], float) for p in pn])
    # everything that is not a pixel is linear: rows of (index, factor), value, sigma
    lin = [([(ci[c] + i, 1.)], v, s) for c, q in cprior.items() for i, (v, s) in q.items()]
    lin += [([(pi[p] + i, 1.)], *t) for p, q in prior.items() for i, t in enumerate(q) if t]
    lin += [([(pi[a] + 2, 1.), (pi[b] + 2, -1.)], d, s) for a, b, d, s in levels if a in pi and b in pi]
    LA, Lb = np.zeros((len(lin), N)), np.zeros(len(lin))
    for k, (t, v, s) in enumerate(lin):
        for i, f in t:
            LA[k, i] += f / s
        Lb[k] = v / s
    by = {c: [o for o in obs if o[0] == c] for c in cn}

    def res(z, jac):
        r, R = [LA @ z - Lb], [LA]
        for c in cn:
            o = by[c]
            if not o:
                continue
            q, uv, s = z[ci[c]:ci[c] + 9], np.array([t[2:4] for t in o]), np.array([t[4] for t in o])[:, None]
            X = np.array([z[pi[t[1]]:pi[t[1]] + 3] for t in o])
            a = project(q, X)
            r.append(((a - uv) / s).ravel())
            if jac:
                D = np.zeros((2 * len(o), N))
                for i in range(9):
                    e = q.copy()
                    e[i] += STEP[i]
                    D[:, ci[c] + i] = ((project(e, X) - a) / s / STEP[i]).ravel()
                for i in range(3):
                    e = X.copy()
                    e[:, i] += .05
                    d = (project(q, e) - a) / s / .05
                    for j, t in enumerate(o):
                        D[2 * j:2 * j + 2, pi[t[1]] + i] = d[j]
                R.append(D)
        r = np.concatenate(r)
        w = np.where(np.abs(r) < robust, 1, np.sqrt(robust / np.maximum(np.abs(r), 1e-9)))
        return (r * w, np.vstack(R) * w[:, None]) if jac else r * w

    lam = 1e-3
    r = res(z, False)
    cost = r @ r
    for _ in range(it):
        r, J = res(z, True)
        A, g = J.T @ J, J.T @ r
        dA = np.maximum(np.diag(A), 1e-9)
        for _ in range(14):
            d = np.linalg.solve(A + np.diag(lam * dA + 1e-9), -g)
            n = res(z + d, False)
            if n @ n < cost:
                break
            lam *= 5
        else:
            break
        z, done, cost, lam = z + d, cost - n @ n < 1e-7 * cost, n @ n, max(lam / 4, 1e-10)
        if done:
            break
    r, J = res(z, True)
    s2 = max(1., cost / max(1, len(r) - N))
    sd = np.sqrt(np.maximum(np.diag(np.linalg.pinv(J.T @ J)), 0) * s2)
    return ({c: z[ci[c]:ci[c] + 9] for c in cn}, {p: z[pi[p]:pi[p] + 3] for p in pn},
            {c: sd[ci[c]:ci[c] + 9] for c in cn}, {p: sd[pi[p]:pi[p] + 3] for p in pn}, math.sqrt(cost / max(1, len(r) - N)))


def photo_path(root, name):
    g = sorted(glob.glob(os.path.join(root, name)))
    if not g:
        raise SystemExit('no photo %s under %s' % (name, root))
    return g[0]


def solve_json(J, drop=()):
    from PIL import Image
    see = {k: {n: o for n, o in p['see'].items() if n not in drop} for k, p in J['photos'].items() if p.get('see')}
    used = {n for s in see.values() for n in s}
    P = {n: J['points'].get(n, [None, None, None, 1]) for n in sorted(used)}
    cams, cprior = {}, {}
    for k in see:
        p = J['photos'][k]
        W, H = Image.open(photo_path(J['root'], p['file'])).size
        if p.get('cam'):
            cams[k] = np.array(p['cam'], float)
        else:
            s = p['start']
            cams[k] = look(s['eye'], s['at'], s['f'], W / 2, H / 2, s.get('roll', 0))
        m = p.get('centre_px', .02 * W)
        cprior[k] = {7: (W / 2, m), 8: (H / 2, m)}
    prior = {n: [(v, t[3] if len(t) > 3 else 1.) if v is not None else None for v in t[:3]] for n, t in P.items()}
    obs = [(k, n, o[0], o[1], o[2] if len(o) > 2 else J['photos'][k].get('px', 2.)) for k, s in see.items() for n, o in s.items()]
    old = J.get('solved', {})

    def start(n):
        x, y, h = P[n][:3]
        if n in old:
            return [v if v is not None else old[n][i] for i, v in enumerate((x, y, h))]
        A, b = [np.eye(3) * 1e-3], [np.array([400, 400, 80]) * 1e-3]
        for k, s in see.items():
            if n in s and J['photos'][k].get('cam'):
                M = matrix(cams[k])
                for t, row in ((s[n][0], 0), (s[n][1], 1)):
                    m = M[row] - t * M[2]
                    q = np.linalg.norm(m[:3])
                    A.append(np.array([[m[0], m[1], -m[2]]]) / q)
                    b.append([-m[3] / q])
        for i, v in enumerate((x, y, h)):
            if v is not None:
                A.append(np.eye(3)[i:i + 1] * 1e3)
                b.append([v * 1e3])
        return np.linalg.lstsq(np.vstack(A), np.concatenate(b), rcond=None)[0]
    pts = {n: start(n) for n in P}
    lev = [(l[0], l[1], l[2], l[3] if len(l) > 3 else 1.) for l in J.get('levels', [])]
    if any(not J['photos'][k].get('cam') for k in see):     # rough cameras first: points held, centre held
        hold = {n: [(v, 2.) for v in pts[n]] for n in pts}
        cams = solve(cams, pts, [(*o[:4], 25.) for o in obs], hold, cprior, robust=1e9, it=300)[0]
    return solve(cams, pts, obs, prior, cprior, lev) + (obs,)


if __name__ == '__main__':
    path = sys.argv[1]
    J = json.load(open(path, encoding='utf-8'))
    drop = sys.argv[sys.argv.index('--drop') + 1].split(',') if '--drop' in sys.argv else ()
    C, P, sC, sP, fit, obs = solve_json(J, drop)
    print('misfit %.2f (1 = as well as the reading errors say)' % fit)
    for k, q in C.items():
        e = sorted(((n, *(project(q, P[n])[0] - (u, v))) for c, n, u, v, s in obs if c == k), key=lambda t: -math.hypot(*t[1:]))
        print('%-6s f %.0f +-%.0f, centre %.0f,%.0f, eye %s, %d points, rms %.1f px; worst: %s' % (
            k, q[0], sC[k][0], q[7], q[8], eye(q).round().tolist(), len(e), math.sqrt(np.mean([a * a + b * b for _, a, b in e])),
            ', '.join('%s %.1f,%.1f' % t for t in e[:6])))
    for n in P:
        if J['points'].get(n, [0, 0, None])[2] is None:
            print('   %-10s %7.1f %7.1f  h %6.1f +-%.1f' % (n, *P[n], sP[n][2]))
    if '--write' in sys.argv:
        for k in C:
            J['photos'][k]['cam'] = [float('%.7g' % v) for v in C[k]]
        J['solved'] = {n: [round(float(v), 1) for v in P[n]] + [round(float(sP[n][2]), 1)] for n in P}
        import plates
        plates.save_json(J, path)
        print('written', path)
