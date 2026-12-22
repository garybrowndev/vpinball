"""Where a photo's camera stood, and the 3D places of parts that several photos show. numpy only.

    python -I photo_cam.py <points.json> <out.json>

points.json, VPX units (x right, y toward the player, h up; 47.06 = 1 inch), photo positions in pixels:

  {"photos": {"<name>": {"size": [w, h], "crop": 0.05,          crop: how far the optical centre may sit off the middle,
                         "f": 2700,                                    as a share of the width; f, if known, is a start value
                         "floor": [[u, v, x, y], [u, v, x, y, sigma_px], ...],      points on the playfield (inserts)
                         "known": [[u, v, x, y, h, sigma_px], ...],                 points of known height
                         "seen":  {"<point or figure:landmark>": [u, v], ...}}},    things to be placed
   "copies":  {"<figure>": {"of": "<model>", "at": [x, y, h], "turn": deg, "free": ["x","y","h","turn"]}},
   "models":  {"<model>": {"<landmark>": [x, y, h], ...}},     start values, in the model's own frame
   "points":  {"<name>": [x, y, h, [sx, sy, sh]]}}                  start value, and optional limits (sigmas) on it

One model stands several times on the table ("copies"), so all its photos together give one set of landmarks: its measured
shape. The landmark frame is fixed by the copies: at least one copy needs a known place and turn (leave it out of "free").
Everything is solved at once by damped least squares. Misfit 1.0 = the points sit as far off as their sigmas say.
"""
import json
import math
import sys

import numpy as np

SIGMA = 2.0     # px, when a point names none


def rot(r):
    a = math.sqrt(float(np.dot(r, r))) or 1e-12
    k = np.array([[0, -r[2], r[1]], [r[2], 0, -r[0]], [-r[1], r[0], 0]]) / a
    return np.eye(3) + math.sin(a) * k + (1 - math.cos(a)) * k @ k


class Cam:
    """q = focal length, rotation (3), translation (3), optical centre (2). VPX is left handed, so the camera sees z = -h."""

    def __init__(self, q):
        self.q = np.array(q, float)
        self.R, self.t = rot(self.q[1:4]), self.q[4:7]
        K = np.array([[self.q[0], 0, self.q[7]], [0, self.q[0], self.q[8]], [0, 0, 1.]])
        M = K @ np.hstack([self.R, self.t.reshape(3, 1)])
        M[:, 2] *= -1               # takes h instead of -h
        self.P = M

    def px(self, X):
        """(n, 3) places -> (n, 2) pixels and the depth in front of the camera"""
        X = np.atleast_2d(np.asarray(X, float))
        w = X @ self.P[:, :3].T + self.P[:, 3]
        return w[:, :2] / w[:, 2:3], w[:, 2]

    def centre(self):
        c = -self.R.T @ self.t
        return np.array([c[0], c[1], -c[2]])

    def crop(self, x0, y0, scale):
        """the same camera for a crop that starts at x0, y0 and is enlarged by scale"""
        q = self.q.copy()
        q[7], q[8], q[0] = (q[7] - x0) * scale, (q[8] - y0) * scale, q[0] * scale
        return Cam(q)


def start(pts, cx, cy, f0=None):
    """a first camera from at least 4 floor points: the flat fit, taken apart"""
    A = []
    for u, v, x, y in pts:
        u, v = u - cx, v - cy
        A += [[x, y, 1, 0, 0, 0, -u * x, -u * y, -u], [0, 0, 0, x, y, 1, -v * x, -v * y, -v]]
    A = np.array(A, float)
    s = np.abs(A).max(0)
    H = (np.linalg.svd(A / s)[2][-1] / s).reshape(3, 3)
    h1, h2 = H[:, 0], H[:, 1]
    f = f0
    if not f:
        d = h1[2] * h2[2]
        f = math.sqrt(abs(-(h1[0] * h2[0] + h1[1] * h2[1]) / d)) if abs(d) > 1e-18 else 3000.
        f = min(max(f, 300.), 30000.)
    M = np.diag([1 / f, 1 / f, 1]) @ H
    M /= (np.linalg.norm(M[:, 0]) + np.linalg.norm(M[:, 1])) / 2
    if M[2, 2] < 0:
        M = -M
    U, _, V = np.linalg.svd(np.array([M[:, 0], M[:, 1], np.cross(M[:, 0], M[:, 1])]).T)
    R = U @ V
    a = math.acos(max(-1, min(1, (np.trace(R) - 1) / 2)))
    r = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]]) * a / (2 * math.sin(a) or 1e-12)
    return np.array([f, *r, *M[:, 2], cx, cy])


def start3d(pts, cx, cy):
    """a first camera from at least 6 points of known place and height (u, v, x, y, h): for a photo that shows little floor"""
    p = np.array(pts, float)
    m, s = p[:, 2:].mean(0), np.abs(p[:, 2:] - p[:, 2:].mean(0)).max()
    X = np.hstack([(p[:, 2:] - m) / s * [1, 1, -1], np.ones((len(p), 1))])
    A = []
    for (u, v), x in zip(p[:, :2] - [cx, cy], X):
        A += [[*x, 0, 0, 0, 0, *(-u * x)], [0, 0, 0, 0, *x, *(-v * x)]]
    P = np.linalg.svd(np.array(A) / np.abs(A).max(0))[2][-1] / np.abs(A).max(0)
    P = P.reshape(3, 4)
    P = P / np.linalg.norm(P[2, :3])
    if (X @ P[2]).mean() < 0:
        P = -P
    r3 = P[2, :3]
    f = (np.linalg.norm(np.cross(P[0, :3], r3)) + np.linalg.norm(np.cross(P[1, :3], r3))) / 2
    R = np.array([(P[0, :3] - (P[0, :3] @ r3) * r3) / f, (P[1, :3] - (P[1, :3] @ r3) * r3) / f, r3])
    U, _, V = np.linalg.svd(R)
    R = U @ np.diag([1, 1, np.linalg.det(U @ V)]) @ V
    a = math.acos(max(-1, min(1, (np.trace(R) - 1) / 2)))
    r = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]]) * a / (2 * math.sin(a) or 1e-12)
    t = np.array([(P[0, 3]) / f, (P[1, 3]) / f, P[2, 3]]) * s
    return np.array([f, *r, *(t - R @ (m * [1, 1, -1])), cx, cy])


def least_squares(res, z, st, it=300):
    r, lam = res(z), 1e-3
    for _ in range(it):
        J = np.array([(res(z + np.eye(len(z))[i] * st[i]) - r) / st[i] for i in range(len(z))]).T
        A = J.T @ J
        for _ in range(12):
            try:
                n = res(z - np.linalg.solve(A + lam * np.diag(np.diag(A) + 1e-12), J.T @ r))
            except np.linalg.LinAlgError:
                n = r + np.inf
            if n @ n < r @ r:
                break
            lam *= 5
        else:
            break
        z = z - np.linalg.solve(A + lam * np.diag(np.diag(A) + 1e-12), J.T @ r)
        done = r @ r - n @ n < 1e-7 * (r @ r)
        r, lam = n, max(lam / 5, 1e-12)
        if done:
            break
    J = np.array([(res(z + np.eye(len(z))[i] * st[i]) - r) / st[i] for i in range(len(z))]).T
    return z, r, J


def turned(p, deg):
    """turn a model place about the vertical axis, the way VPX's rot_z does (positive = clockwise seen from above)"""
    a = math.radians(deg)
    p = np.asarray(p, float)
    return np.stack([p[..., 0] * math.cos(a) - p[..., 1] * math.sin(a), p[..., 0] * math.sin(a) + p[..., 1] * math.cos(a), p[..., 2]], -1)


CAM_STEP = np.array([1, 1e-5, 1e-5, 1e-5, .1, .1, .1, .5, .5])
AXES = ('x', 'y', 'h', 'turn')


def solve(job):
    ph = job['photos']
    names, q0 = list(ph), {}
    copies, models, points = job.get('copies', {}), job.get('models', {}), job.get('points', {})
    for n in names:
        p = ph[n]
        w, h = p['size']
        c0 = p.get('centre', [w / 2, h / 2])
        if len(p['floor']) >= 4:
            s = start([f[:4] for f in p['floor']], *c0, p.get('f'))
            fit = [[f[0], f[1], f[2], f[3], 0., f[4] if len(f) > 4 else SIGMA] for f in p['floor']]
        else:       # little floor in view: the start values of the things seen must be good (from a first solve)
            fit = [[f[0], f[1], f[2], f[3], 0., f[4] if len(f) > 4 else SIGMA] for f in p['floor']] + [list(k) for k in p.get('known', [])]
            for k, v in p.get('seen', {}).items():
                if ':' in k:
                    d = copies[k.split(':')[0]]
                    at = turned(models[d['of']][k.split(':')[1]][:3], d['turn']) + d['at']
                else:
                    at = points[k][:3]
                fit.append([v[0], v[1], *at, v[2] if len(v) > 2 else SIGMA])
            s = start3d([k[:5] for k in fit], *c0)
        r = lambda q, fit=fit: np.concatenate([(Cam(q).px([k[2:5]])[0][0] - k[:2]) / k[5] for k in fit] + [(q[7:9] - c0) / (max(p.get('crop', .02), 1e-4) * w)])
        q0[n] = least_squares(r, s, CAM_STEP)[0]
    used = {k for n in names for k in ph[n].get('seen', {})}
    lay, z = {}, []

    def put(key, vals):
        lay[key] = slice(len(z), len(z) + len(vals))
        z.extend(float(v) for v in vals)
    for n in names:
        put(('cam', n), q0[n])
    for c, d in copies.items():
        free = [a for a in AXES if a in d.get('free', [])]
        put(('copy', c), [dict(zip(AXES, [*d['at'], d['turn']]))[a] for a in free])
    for m, d in models.items():
        for k, v in d.items():
            if any(f'{c}:{k}' in used for c in copies if copies[c]['of'] == m):
                put(('mark', m, k), v[:3])
    for k, v in points.items():
        if k in used:
            put(('point', k), v[:3])
    z = np.array(z)
    st = np.full(len(z), .05)
    for n in names:
        st[lay['cam', n]] = CAM_STEP

    def place(z, key):
        if ':' in key:
            c, k = key.split(':')
            d = copies[c]
            a = dict(zip(AXES, [*d['at'], d['turn']]))
            a.update(zip([x for x in AXES if x in d.get('free', [])], z[lay['copy', c]]))
            return turned(z[lay['mark', d['of'], k]], a['turn']) + [a['x'], a['y'], a['h']]
        return z[lay['point', key]]

    def res(z):
        out = []
        for n in names:
            p, q = ph[n], z[lay['cam', n]]
            c = Cam(q)
            fl, kn, seen = p['floor'], p.get('known', []), p.get('seen', {})
            X = [[f[2], f[3], 0.] for f in fl] + [k[2:5] for k in kn] + [place(z, k) for k in seen]
            U = np.array([f[:2] for f in fl] + [k[:2] for k in kn] + [v[:2] for v in seen.values()], float)
            S = np.array([f[4] if len(f) > 4 else p.get('sigma', SIGMA) for f in fl] + [k[5] if len(k) > 5 else p.get('sigma', SIGMA) for k in kn]
                         + [v[2] if len(v) > 2 else p.get('sigma', SIGMA) for v in seen.values()])
            out.append(((c.px(X)[0] - U) / S[:, None]).ravel())
            c0 = p.get('centre', [p['size'][0] / 2, p['size'][1] / 2])
            out.append((q[7:9] - c0) / (max(p.get('crop', .02), 1e-4) * p['size'][0]))
        for k, v in points.items():
            if len(v) > 3 and k in used:
                out.append((z[lay['point', k]] - v[:3]) / np.array(v[3], float))
        for m, d in models.items():     # an optional limit on a landmark, too
            for k, v in d.items():
                if len(v) > 3 and ('mark', m, k) in lay:
                    out.append((z[lay['mark', m, k]] - v[:3]) / np.array(v[3], float))
        return np.concatenate(out)

    z, r, J = least_squares(res, z, st)
    dof = max(1, len(r) - len(z))
    s2 = float(r @ r) / dof
    e = np.sqrt(np.abs(np.diag(np.linalg.pinv(J.T @ J))) * max(1., s2))
    out = {'misfit': round(math.sqrt(s2), 3), 'cameras': {}, 'copies': {}, 'models': {}, 'points': {}}
    for n in names:
        q = z[lay['cam', n]]
        c, p = Cam(q), ph[n]
        off = {}
        for f in p['floor']:
            off['floor %g,%g' % tuple(f[2:4])] = float(np.hypot(*(c.px([[f[2], f[3], 0.]])[0][0] - f[:2])))
        for k in p.get('known', []):
            off['known %g,%g,%g' % tuple(k[2:5])] = float(np.hypot(*(c.px([k[2:5]])[0][0] - k[:2])))
        for k, v in p.get('seen', {}).items():
            off[k] = float(np.hypot(*(c.px([place(z, k)])[0][0] - v[:2])))
        out['cameras'][n] = {'q': [float(v) for v in q], 'at': [round(float(v), 1) for v in c.centre()], 'size': p['size'],
                             'off_px': {k: round(v, 1) for k, v in off.items()}}
    for c, d in copies.items():
        a = dict(zip(AXES, [*d['at'], d['turn']]))
        fr = [x for x in AXES if x in d.get('free', [])]
        a.update(zip(fr, (float(v) for v in z[lay['copy', c]])))
        out['copies'][c] = dict({k: round(v, 2) for k, v in a.items()}, of=d['of'], error={k: round(float(v), 2) for k, v in zip(fr, e[lay['copy', c]])})
    for key, s in lay.items():
        if key[0] == 'mark':
            out['models'].setdefault(key[1], {})[key[2]] = {'at': [round(float(v), 1) for v in z[s]], 'error': [round(float(v), 1) for v in e[s]]}
        if key[0] == 'point':
            out['points'][key[1]] = {'at': [round(float(v), 1) for v in z[s]], 'error': [round(float(v), 1) for v in e[s]]}
    return out


def report(o):
    print('misfit %.2f (1 = as the sigmas say)' % o['misfit'])
    for n, c in o['cameras'].items():
        print('%s: f %.0f px, optical centre %.0f,%.0f, camera over %.0f,%.0f at %.0f' % (n, c['q'][0], c['q'][7], c['q'][8], *c['at']))
        print('   off (px): ' + ', '.join('%s %.1f' % kv for kv in sorted(c['off_px'].items(), key=lambda kv: -kv[1])[:8]))
    for c, d in o['copies'].items():
        print('copy %s: %s' % (c, {k: v for k, v in d.items() if k != 'of'}))
    for m, d in o['models'].items():
        for k, v in d.items():
            print('  %s %-16s %s +- %s' % (m, k, v['at'], v['error']))
    for k, v in o['points'].items():
        print('  point %-24s %s +- %s' % (k, v['at'], v['error']))


if __name__ == '__main__':
    with open(sys.argv[1], encoding='utf-8-sig') as f:
        o = solve(json.load(f))
    report(o)
    with open(sys.argv[2], 'w', encoding='utf-8', newline='\n') as f:
        json.dump(o, f, indent=1)
