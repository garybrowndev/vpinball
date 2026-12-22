"""Make a toy's 3D model without a modelling program: shape as a distance field, meshed, reduced, textured, written as .glb.
numpy and Pillow only. A title's own recipe (which shapes, where) lives outside the repo with the toy; this file is general.

Frame: VPX units (47.06 = 1 inch), x right, y toward the player, z up. A shape is a function p (n, 3) -> distance, negative
inside. write_glb turns that into what VPX reads (src/math/MeshGLTF.cpp): meters, gltf(x, y, z) = vpx(x, z, y), +Y up,
POSITION / NORMAL / TEXCOORD_0 and indices of the first triangle primitive. VPX takes nothing else from the file: no colours,
no material, no texture. So colour comes from an image the part names, times its material's base colour (keep that white:
src/shaders/bgfx/fs_basic.sc).

    python -I toy_mesh.py <file.glb>        checks a .glb the way VPX reads it and prints its size and counts
"""
import heapq
import json
import math
import struct
import sys

import numpy as np

VPU_PER_METER = 50. / (0.0254 * 1.0625)     # MeshGLTF.cpp


# ---- shapes ----------------------------------------------------------------------------------------------------------

def ball(p, c, r):
    return np.linalg.norm(p - np.asarray(c, float), axis=1) - r


WIDE = [0.]      # the least reach of every within; raise it while looking farther from the surface than that (how open a place is)


def within(p, lo, hi, f, reach=3.):
    """f only where it matters: more than `reach` outside the box lo..hi the distance to the box stands in for it (always less
    than the true one). A shape of many parts is many times faster this way. reach must be more than the seam's rounding."""
    q = np.maximum(np.asarray(lo, float) - p, p - np.asarray(hi, float))
    d = np.linalg.norm(np.maximum(q, 0), axis=1)
    out = d + .01
    n = d < max(reach, WIDE[0])
    if n.any():
        out[n] = f(p[n])
    return out


def frame(ax):
    """rows = local axes: ax is a 3x3 matrix, or (rx, ry, rz) degrees turned about x, then y, then z"""
    a = np.asarray(ax, float)
    if a.shape == (3, 3):
        return a
    x, y, z = np.radians(a)
    rx = np.array([[1, 0, 0], [0, math.cos(x), -math.sin(x)], [0, math.sin(x), math.cos(x)]])
    ry = np.array([[math.cos(y), 0, math.sin(y)], [0, 1, 0], [-math.sin(y), 0, math.cos(y)]])
    rz = np.array([[math.cos(z), -math.sin(z), 0], [math.sin(z), math.cos(z), 0], [0, 0, 1]])
    return (rz @ ry @ rx).T


def ellipsoid(p, c, r, turn=(0, 0, 0)):
    q = (p - np.asarray(c, float)) @ frame(turn).T
    r = np.asarray(r, float)
    k0 = np.linalg.norm(q / r, axis=1)
    k1 = np.linalg.norm(q / (r * r), axis=1)
    return k0 * (k0 - 1) / np.maximum(k1, 1e-9)


def limb(p, a, b, ra, rb):
    """a rounded cone from a (radius ra) to b (radius rb)"""
    a, b = np.asarray(a, float), np.asarray(b, float)
    ba = b - a
    L = np.linalg.norm(ba)
    ba = ba / L
    pa = p - a
    y = pa @ ba
    x = np.linalg.norm(pa - y[:, None] * ba, axis=1)
    s = (ra - rb) / L
    if abs(s) >= 1:
        return np.minimum(ball(p, a, ra), ball(p, b, rb))
    c = math.sqrt(1 - s * s)
    k = y * c - x * s       # along the cone's own side
    d = x * c + y * s - ra
    return np.where(k < 0, np.hypot(x, y) - ra, np.where(k > L * c, np.hypot(x, y - L) - rb, d))


def chain(p, pts, k=0.):
    """limbs through a list of (x, y, z, r)"""
    out = None
    for a, b in zip(pts, pts[1:]):
        d = limb(p, a[:3], b[:3], a[3], b[3])
        out = d if out is None else join(out, d, k)
    return out


def box(p, c, h, r=0., turn=(0, 0, 0)):
    q = np.abs((p - np.asarray(c, float)) @ frame(turn).T) - np.asarray(h, float) + r
    return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0) - r


def join(a, b, k=0.):
    """a and b together; k = how far the seam is rounded"""
    if k <= 0:
        return np.minimum(a, b)
    h = np.maximum(k - np.abs(a - b), 0) / k
    return np.minimum(a, b) - h * h * k / 4


def cut(a, b, k=0.):
    """a without b"""
    return -join(-a, b, k)


def polygon(uv, pts):
    """signed distance to a closed outline in the plane, negative inside"""
    V = np.asarray(pts, float)
    d = np.full(len(uv), np.inf)
    s = np.ones(len(uv))
    for i in range(len(V)):
        a, b = V[i], V[i - 1]
        e, w = b - a, uv - a
        t = np.clip((w @ e) / (e @ e), 0, 1)
        q = w - t[:, None] * e
        d = np.minimum(d, (q * q).sum(1))
        c1, c2, c3 = uv[:, 1] >= a[1], uv[:, 1] < b[1], e[0] * w[:, 1] > e[1] * w[:, 0]
        s = np.where((c1 & c2 & c3) | (~c1 & ~c2 & ~c3), -s, s)
    return s * np.sqrt(d)


def smooth_outline(pts, n=6):
    """a closed Catmull-Rom curve through the points"""
    P = np.asarray(pts, float)
    out = []
    for i in range(len(P)):
        a, b, c, d = P[i - 1], P[i], P[(i + 1) % len(P)], P[(i + 2) % len(P)]
        for t in np.arange(n) / n:
            out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array(out)


# ---- meshing ---------------------------------------------------------------------------------------------------------

def field(f, lo, hi, step, block=200000, coarse=4):
    """the distance on a grid. A coarse grid first: far from the surface its value is good enough, so only the cells near the
    surface are worked out in full (about a tenth of the work)"""
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    m = np.ceil((hi - lo) / (step * coarse)).astype(int) + 1
    n = (m - 1) * coarse + 1

    def values(ax):
        P = np.stack(np.meshgrid(*ax, indexing='ij'), -1).reshape(-1, 3)
        return np.concatenate([f(P[i:i + block]) for i in range(0, len(P), block)])
    C = values([lo[i] + step * coarse * np.arange(m[i]) for i in range(3)]).reshape(m)
    D = np.empty(n)
    near = np.zeros(n, bool)
    lim = 1.35 * step * coarse
    cell = np.full(m - 1, np.inf)
    val = np.zeros(m - 1)
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1):
                v = C[a:m[0] - 1 + a, b:m[1] - 1 + b, c:m[2] - 1 + c]
                cell, val = np.minimum(cell, np.abs(v)), val + v / 8
    for a in range(coarse + 1):
        for b in range(coarse + 1):
            for c in range(coarse + 1):
                sl = (slice(a, a + (m[0] - 1) * coarse, coarse), slice(b, b + (m[1] - 1) * coarse, coarse), slice(c, c + (m[2] - 1) * coarse, coarse))
                D[sl] = val
                near[sl] |= cell < lim
    I = np.argwhere(near)
    P = lo + step * I
    D[near] = np.concatenate([f(P[i:i + block]) for i in range(0, len(P), block)])
    return D, lo

def surface_nets(D, lo, step):
    """one vertex per grid cell the surface crosses, one quad per grid edge it crosses. Returns vertices, triangles wound so
    that (b - a) x (c - a) points out, in plain right-handed arithmetic on the x, y, z numbers."""
    S = D < 0
    nx, ny, nz = D.shape
    acc = np.zeros((nx - 1, ny - 1, nz - 1, 3))
    cnt = np.zeros((nx - 1, ny - 1, nz - 1))
    for ax in range(3):
        o1, o2 = [a for a in range(3) if a != ax]
        A = np.moveaxis(D, ax, 0)
        a, b = A[:-1], A[1:]
        cr = (a < 0) != (b < 0)
        t = np.where(cr, a / np.where(cr, a - b, 1), 0)
        for i in (0, 1):
            for j in (0, 1):
                sl = (slice(None), slice(i, cr.shape[1] - 1 + i), slice(j, cr.shape[2] - 1 + j))
                c, w = np.moveaxis(cr[sl], 0, ax), np.moveaxis(t[sl], 0, ax)
                cnt += c
                acc[..., ax] += w * c
                acc[..., o1] += i * c
                acc[..., o2] += j * c
    on = cnt > 0
    idx = -np.ones(on.shape, int)
    idx[on] = np.arange(on.sum())
    V = lo + step * (np.argwhere(on) + acc[on] / cnt[on][:, None])
    T = []
    for ax in range(3):
        o1, o2 = (ax + 1) % 3, (ax + 2) % 3
        A = np.transpose(S, (ax, o1, o2))
        I = np.transpose(idx, (ax, o1, o2))
        e = A[:-1, 1:-1, 1:-1] != A[1:, 1:-1, 1:-1]
        i, j, k = np.nonzero(e)
        q = np.stack([I[i, j, k], I[i, j + 1, k], I[i, j + 1, k + 1], I[i, j, k + 1]], 1)
        flip = ~A[:-1, 1:-1, 1:-1][e]
        q[flip] = q[flip][:, ::-1]
        T += [q[:, [0, 1, 2]], q[:, [0, 2, 3]]]
    return V, np.concatenate(T)


def gradient(f, P, e=.05):
    g = np.stack([f(P + e * np.eye(3)[i]) - f(P - e * np.eye(3)[i]) for i in range(3)], 1)
    return g / np.maximum(np.linalg.norm(g, axis=1), 1e-9)[:, None]


def mesh(f, lo, hi, step, snap=2):
    """the shape's surface; every vertex is moved onto the true surface afterwards"""
    D, lo = field(f, lo, hi, step)
    V, T = surface_nets(D, lo, step)
    for _ in range(snap):
        d = f(V)
        V = V - np.clip(d, -step, step)[:, None] * gradient(f, V)
    return clean(V, T)


def clean(V, T, tol=1e-9):
    T = T[(T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 2] != T[:, 0])]
    used = np.unique(T)
    m = -np.ones(len(V), int)
    m[used] = np.arange(len(used))
    return V[used], m[T]


def largest(V, T, keep=1):
    """drop loose crumbs: keep the biggest connected pieces"""
    par = np.arange(len(V))
    while True:
        m = par[T].min(1)
        new = par.copy()
        for c in range(3):
            np.minimum.at(new, T[:, c], m)
        new = new[new]
        if (new == par).all():
            break
        par = new
    u, n = np.unique(par[T[:, 0]], return_counts=True)
    ok = u[np.argsort(-n)[:keep]]
    return clean(V, T[np.isin(par[T[:, 0]], ok)])


def volume(V, T):
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    return float((a * np.cross(b, c)).sum() / 6)


def reduce(V, T, target, weight=None):
    """edge collapse by quadric error (Garland, Heckbert) down to `target` triangles. weight: per vertex, > 1 keeps more detail
    there (a face, a hand)"""
    V = [np.array(v) for v in V]
    a = np.array(V)
    n = np.cross(a[T[:, 1]] - a[T[:, 0]], a[T[:, 2]] - a[T[:, 0]])
    area = np.linalg.norm(n, axis=1)
    n = n / np.maximum(area, 1e-12)[:, None]
    pl = np.hstack([n, -(n * a[T[:, 0]]).sum(1)[:, None]])
    K = pl[:, :, None] * pl[:, None, :] * area[:, None, None] / 2
    Q = np.zeros((len(V), 4, 4))
    for c in range(3):
        np.add.at(Q, T[:, c], K)
    if weight is not None:
        Q *= np.asarray(weight, float)[:, None, None]
    tris = [tuple(int(i) for i in t) for t in T]
    of = [set() for _ in V]
    for i, t in enumerate(tris):
        for v in t:
            of[v].add(i)
    ver = [0] * len(V)
    heap = []

    def push(i, j):
        q = Q[i] + Q[j]
        A, b = q[:3, :3], -q[:3, 3]
        m = (V[i] + V[j]) / 2
        L = float(np.dot(V[i] - V[j], V[i] - V[j]))
        reg = 1e-3 * (np.trace(A) + 1e-9)       # pulls toward the middle where the surface is flat
        try:
            x = np.linalg.solve(A + reg * np.eye(3), b + reg * m)
            if np.dot(x - m, x - m) > 4 * L:
                x = m
        except np.linalg.LinAlgError:
            x = m
        h = np.array([*x, 1.])
        heapq.heappush(heap, (float(h @ q @ h) + 1e-7 * L, i, j, ver[i], ver[j], tuple(x)))
    E = np.unique(np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1), axis=0)
    for i, j in E:
        push(int(i), int(j))
    left = len(tris)
    alive = [True] * len(tris)
    while left > target and heap:
        _, i, j, vi, vj, x = heapq.heappop(heap)
        if ver[i] != vi or ver[j] != vj:
            continue
        x = np.array(x)
        both = of[i] & of[j]
        ni = {v for t in of[i] for v in tris[t]} - {i, j}
        nj = {v for t in of[j] for v in tris[t]} - {i, j}
        if len(ni & nj) != len(both) or len(both) != 2:     # would pinch the surface
            continue
        bad = False
        for v in (i, j):
            for t in of[v] - both:
                p = [V[k] for k in tris[t]]
                q = [x if k in (i, j) else V[k] for k in tris[t]]
                n0, n1 = np.cross(p[1] - p[0], p[2] - p[0]), np.cross(q[1] - q[0], q[2] - q[0])
                l0, l1 = math.sqrt(n0 @ n0), math.sqrt(n1 @ n1)
                e = max((q[1] - q[0]) @ (q[1] - q[0]), (q[2] - q[1]) @ (q[2] - q[1]), (q[0] - q[2]) @ (q[0] - q[2]))
                if n0 @ n1 < .2 * l0 * l1 or l1 < .02 * e:
                    bad = True
                    break
            if bad:
                break
        if bad:
            continue
        V[i] = x
        Q[i] = Q[i] + Q[j]
        for t in both:
            alive[t] = False
            left -= 1
            for v in tris[t]:
                of[v].discard(t)
        for t in list(of[j]):
            tris[t] = tuple(i if v == j else v for v in tris[t])
            of[i].add(t)
        of[j] = set()
        ver[i] += 1
        ver[j] += 1
        for v in {v for t in of[i] for v in tris[t]} - {i}:
            push(i, v) if i < v else push(v, i)
    return clean(np.array(V), np.array([t for t, a in zip(tris, alive) if a]))


# ---- texture ---------------------------------------------------------------------------------------------------------

def atlas(V, T, size, pad=3, cone=.45):
    """Cut the surface into nearly flat patches, lay each on the plane it faces and pack them. Returns the new vertices (those on
    a seam doubled), triangles, texture places (0..1, v down) and the vertex each new one came from."""
    n = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    area = np.linalg.norm(n, axis=1)
    n = n / np.maximum(area, 1e-12)[:, None]
    ed = {}
    for i, t in enumerate(T):
        for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
            ed.setdefault((min(a, b), max(a, b)), []).append(i)
    nb = [[] for _ in T]
    for l in ed.values():
        for i in l:
            nb[i] += [j for j in l if j != i]
    for i in np.nonzero(area < 1e-9)[0]:                                    # a triangle without area faces where its neighbours face
        q = n[nb[i]].sum(0) if nb[i] else np.array([0, 0, 1.])
        n[i] = q / np.linalg.norm(q) if np.linalg.norm(q) > 1e-9 else [0, 0, 1.]
    area = np.maximum(area, 1e-9)
    patch = -np.ones(len(T), int)
    axes = []
    for seed in np.argsort(-area):
        if patch[seed] >= 0:
            continue
        c = len(axes)
        s = n[seed] * area[seed]
        patch[seed] = c
        front = [seed]
        while front:
            nxt = []
            for i in front:
                for j in nb[i]:
                    if patch[j] < 0 and n[j] @ s > (1 - cone) * np.linalg.norm(s):
                        patch[j] = c
                        s = s + n[j] * area[j]
                        nxt.append(j)
            front = nxt
        axes.append(s / np.linalg.norm(s))
    # tiny patches join their biggest neighbour if they face roughly the same way
    for _ in range(3):
        cnt = np.bincount(patch, minlength=len(axes))
        for i in range(len(T)):
            if cnt[patch[i]] <= 6:
                best = [patch[j] for j in nb[i] if cnt[patch[j]] > 6 and n[i] @ axes[patch[j]] > .25]
                if best:
                    patch[i] = max(best, key=lambda c: n[i] @ axes[c])
    # a patch that folds over itself would paint one place twice: lift the upper layer out as patches of its own
    todo = list(range(len(axes)))
    while todo:
        c = todo.pop()
        t = np.nonzero(patch == c)[0]
        if len(t) < 2:
            continue
        ax = axes[c]
        u = np.cross([0, 0, 1.] if abs(ax[2]) < .9 else [0, 1., 0], ax)
        u /= np.linalg.norm(u)
        P = np.stack([V[T[t]] @ u, V[T[t]] @ np.cross(ax, u)], -1)          # triangle, corner, 2
        turned = n[t] @ ax < .05
        out = set(np.nonzero(turned)[0].tolist()) if not turned.all() else set()
        a, e1, e2 = P[:, 0], P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]
        det = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
        det = np.where(np.abs(det) < 1e-12, 1e-12, det)
        for w in ((1 / 3, 1 / 3, 1 / 3), (.8, .1, .1), (.1, .8, .1), (.1, .1, .8)):
            q = np.tensordot(P, w, (1, 0))                                  # a place inside each triangle
            for s in range(0, len(t), 512):
                d = q[s:s + 512, None] - a[None]
                w1 = (d[..., 0] * e2[:, 1] - d[..., 1] * e2[:, 0]) / det
                w2 = (e1[:, 0] * d[..., 1] - e1[:, 1] * d[..., 0]) / det
                for i, j in np.argwhere((w1 > .01) & (w2 > .01) & (w1 + w2 < .99)):
                    i += s
                    if i != j and i not in out and j not in out:
                        out.add(int(i if area[t[i]] < area[t[j]] else j))
        left = {int(t[i]) for i in out}
        while left:                                                         # each connected piece becomes a patch
            seed = left.pop()
            piece, front = [seed], [seed]
            while front:
                near = [j for i in front for j in nb[i] if j in left and n[j] @ n[seed] > .3]
                front = []
                for j in near:
                    if j in left:
                        left.discard(j)
                        piece.append(j)
                        front.append(j)
            s = (n[piece] * area[piece][:, None]).sum(0)
            axes.append(s / max(np.linalg.norm(s), 1e-12))
            patch[piece] = len(axes) - 1
            todo.append(len(axes) - 1)
    items, src, NT = [], [], np.zeros_like(T)
    base = 0
    for c in np.unique(patch):
        t = np.nonzero(patch == c)[0]
        ax = axes[c]
        u = np.cross([0, 0, 1.] if abs(ax[2]) < .9 else [0, 1., 0], ax)
        u /= np.linalg.norm(u)
        w = np.cross(ax, u)
        vs, inv = np.unique(T[t], return_inverse=True)
        uv = np.stack([V[vs] @ u, V[vs] @ w], 1)
        # turn so the box is smallest
        best = min((np.ptp(uv @ np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]]), axis=0).prod(), a) for a in np.linspace(0, math.pi / 2, 16, endpoint=False))[1]
        uv = uv @ np.array([[math.cos(best), -math.sin(best)], [math.sin(best), math.cos(best)]])
        uv -= uv.min(0)
        if uv[:, 0].max() > uv[:, 1].max():
            uv = uv[:, ::-1]
        NT[t] = base + inv.reshape(-1, 3)
        src.append(vs)
        items.append((uv, base))
        base += len(vs)
    hi = 60.
    lo = .01
    order = sorted(range(len(items)), key=lambda i: -items[i][0][:, 1].max())

    def pack(k):
        x = y = row = 0
        at = {}
        for i in order:
            w, h = np.ceil(items[i][0].max(0) * k) + 2 * pad
            if w > size:
                return None
            if x + w > size:
                x, y, row = 0, y + row, 0
            if y + h > size:
                return None
            at[i] = (x + pad, y + pad)
            x, row = x + w, max(row, h)
        return at
    for _ in range(24):
        m = (lo + hi) / 2
        if pack(m):
            lo = m
        else:
            hi = m
    at = pack(lo)
    UV = np.zeros((base, 2))
    for i, (uv, b) in enumerate(items):
        UV[b:b + len(uv)] = (uv * lo + at[i]) / size
    src = np.concatenate(src)
    return V[src], NT, UV, src, {'patches': len(items), 'texels_per_unit': round(lo, 2)}


def bake(V, T, UV, size, colour, margin=6, over=2):
    """fill the texture: every texel's place on the model goes to colour(p, n) -> rgb 0..1"""
    n = size * over
    pos, nrm, hit = np.zeros((n, n, 3)), np.zeros((n, n, 3)), np.zeros((n, n), np.int8)         # hit: 1 = by a triangle's margin, 2 = inside one
    N = normals(V, T)
    e = UV[T]
    big = np.abs((e[:, 1, 0] - e[:, 0, 0]) * (e[:, 2, 1] - e[:, 0, 1]) - (e[:, 2, 0] - e[:, 0, 0]) * (e[:, 1, 1] - e[:, 0, 1]))
    for t in T[np.argsort(-big, kind='stable')]:                             # the large ones first: a hair-thin fold must not paint over its neighbour
        a = UV[t] * n - .5
        x0, y0 = np.maximum(np.floor(a.min(0)).astype(int) - 1, 0)
        x1, y1 = np.minimum(np.ceil(a.max(0)).astype(int) + 2, n)
        X, Y = np.meshgrid(np.arange(x0, x1), np.arange(y0, y1))
        d = (a[1, 0] - a[0, 0]) * (a[2, 1] - a[0, 1]) - (a[2, 0] - a[0, 0]) * (a[1, 1] - a[0, 1])
        if abs(d) < 1e-9:
            continue
        w1 = ((X - a[0, 0]) * (a[2, 1] - a[0, 1]) - (a[2, 0] - a[0, 0]) * (Y - a[0, 1])) / d
        w2 = ((a[1, 0] - a[0, 0]) * (Y - a[0, 1]) - (X - a[0, 0]) * (a[1, 1] - a[0, 1])) / d
        rank = np.where((w1 >= 0) & (w2 >= 0) & (w1 + w2 <= 1), 2, np.where((w1 >= -.02) & (w2 >= -.02) & (w1 + w2 <= 1.02), 1, 0))
        ok = rank > hit[y0:y1, x0:x1]
        w = np.stack([1 - w1[ok] - w2[ok], w1[ok], w2[ok]], 1)
        pos[Y[ok], X[ok]], nrm[Y[ok], X[ok]], hit[Y[ok], X[ok]] = w @ V[t], w @ N[t], rank[ok]
    img, hit = np.zeros((n, n, 3)), hit > 0
    P, M = pos[hit], nrm[hit]
    M /= np.maximum(np.linalg.norm(M, axis=1), 1e-9)[:, None]
    img[hit] = np.concatenate([colour(P[i:i + 200000], M[i:i + 200000]) for i in range(0, len(P), 200000)])
    # grow the patches outward, so mipmaps don't pull in the background
    have = hit.copy()
    for _ in range(margin * over):
        s, c = np.zeros_like(img), np.zeros((n, n))
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            h = np.roll(have, (dy, dx), (0, 1))
            s += np.roll(img, (dy, dx), (0, 1)) * h[..., None]
            c += h
        new = ~have & (c > 0)
        img[new] = s[new] / c[new][:, None]
        have |= new
    img[~have] = img[hit].mean(0)
    img = img.reshape(size, over, size, over, 3).mean((1, 3))
    return (np.clip(img, 0, 1) * 255 + .5).astype(np.uint8)


def occlusion(f, P, N, reach=12., rays=40, steps=8, seed=1):
    """how much of the sky each place sees, 0 (a deep fold) to 1, by marching short rays through the shape"""
    rng = np.random.default_rng(seed)
    k = np.arange(rays) + .5
    z = 1 - k / rays
    a = math.pi * (1 + 5 ** .5) * k + rng.random()
    D = np.stack([np.sqrt(1 - z * z) * np.cos(a), np.sqrt(1 - z * z) * np.sin(a), z], 1)
    t = np.where(np.abs(N[:, 2:3]) < .9, [[0, 0, 1.]], [[1., 0, 0]])
    U = np.cross(t, N)
    U /= np.linalg.norm(U, axis=1)[:, None]
    W = np.cross(N, U)
    out = np.zeros(len(P))
    for d in D:
        R = d[0] * U + d[1] * W + d[2] * N
        free = np.ones(len(P))
        for s in (np.arange(1, steps + 1) / steps) ** 1.5 * reach:
            v = f(P + .3 * N + s * R)
            free = np.minimum(free, np.clip(.5 + v / (.15 * s + .2), 0, 1) + (s / reach) ** 2 * .3)
        out += np.clip(free, 0, 1) * d[2]
    return out / D[:, 2].sum()


def noise(P, scale, seed=0):
    """smooth random values about 0 (value noise), the same for the same place"""
    q = P / scale
    i = np.floor(q).astype(np.int64)
    f = q - i
    f = f * f * (3 - 2 * f)
    out = np.zeros(len(P))
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                h = (i[:, 0] + dx) * 374761393 + (i[:, 1] + dy) * 668265263 + (i[:, 2] + dz) * 2147483647 + seed * 1274126177
                h = (h ^ (h >> 13)) * 1274126177
                h = ((h ^ (h >> 16)) & 0xffff) / 65535. - .5
                out += h * (f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1]) * (f[:, 2] if dz else 1 - f[:, 2])
    return out * 2


# ---- .glb ------------------------------------------------------------------------------------------------------------

def normals(V, T, group=None):
    """smooth normals; group: vertices with the same number share one (across a texture seam)"""
    n = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    g = np.arange(len(V)) if group is None else np.asarray(group)
    s = np.zeros((g.max() + 1, 3))
    for c in range(3):
        a, b = V[T[:, (c + 1) % 3]] - V[T[:, c]], V[T[:, (c + 2) % 3]] - V[T[:, c]]
        w = np.arccos(np.clip((a * b).sum(1) / np.maximum(np.linalg.norm(a, axis=1) * np.linalg.norm(b, axis=1), 1e-12), -1, 1))
        np.add.at(s, g[T[:, c]], n / np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None] * w[:, None])
    s = s[g]
    k = np.linalg.norm(s, axis=1)
    good = np.flatnonzero(k > 1e-9)
    for i in np.flatnonzero(k <= 1e-9):                    # only triangles without area meet here: a direction of length 0 is a black dot in VPX
        s[i] = s[good[((V[good] - V[i]) ** 2).sum(1).argmin()]]
    return s / np.maximum(np.linalg.norm(s, axis=1), 1e-9)[:, None]


def write_glb(path, V, T, UV, N=None, name='toy'):
    """V, N in the VPX frame, triangles with (b - a) x (c - a) pointing out as numbers (what mesh() gives), UV with v down"""
    N = normals(V, T) if N is None else N
    if not (np.isfinite(V).all() and np.isfinite(N).all() and np.isfinite(UV).all()):
        raise SystemExit('places, normals or texture places are not numbers')
    if volume(V, T) < 0:
        raise SystemExit('the triangles face inward')
    P = (V[:, [0, 2, 1]] / VPU_PER_METER).astype('<f4')
    M = N[:, [0, 2, 1]].astype('<f4')
    # swapping y and z mirrors the numbers, so the triangles are turned to keep their outside out (glTF: counter-clockwise)
    I = T[:, [0, 2, 1]].astype('<u2' if len(V) <= 65535 else '<u4')
    # MeshGLTF.cpp: tv = 1 - v of the file, and VPX's tv runs down
    tex = np.stack([UV[:, 0], 1 - UV[:, 1]], 1).astype('<f4')
    blobs = [P.tobytes(), M.tobytes(), tex.tobytes(), I.tobytes()]
    views, bin_ = [], b''
    for i, b in enumerate(blobs):
        views.append({'buffer': 0, 'byteOffset': len(bin_), 'byteLength': len(b), 'target': 34963 if i == 3 else 34962})
        bin_ += b + b'\0' * (-len(b) % 4)
    doc = {'asset': {'version': '2.0', 'generator': 'vpx-table-builder toy_mesh.py'}, 'buffers': [{'byteLength': len(bin_)}], 'bufferViews': views,
           'accessors': [{'bufferView': 0, 'componentType': 5126, 'count': len(P), 'type': 'VEC3', 'min': P.min(0).astype(float).tolist(), 'max': P.max(0).astype(float).tolist()},
                         {'bufferView': 1, 'componentType': 5126, 'count': len(P), 'type': 'VEC3'},
                         {'bufferView': 2, 'componentType': 5126, 'count': len(P), 'type': 'VEC2'},
                         {'bufferView': 3, 'componentType': 5123 if len(V) <= 65535 else 5125, 'count': int(I.size), 'type': 'SCALAR'}],
           'meshes': [{'name': name, 'primitives': [{'attributes': {'POSITION': 0, 'NORMAL': 1, 'TEXCOORD_0': 2}, 'indices': 3, 'mode': 4}]}],
           'nodes': [{'mesh': 0, 'name': name}], 'scenes': [{'nodes': [0]}], 'scene': 0}
    js = json.dumps(doc, separators=(',', ':')).encode()
    js += b' ' * (-len(js) % 4)
    with open(path, 'wb') as f:
        f.write(struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(bin_)))
        f.write(struct.pack('<II', len(js), 0x4E4F534A) + js + struct.pack('<II', len(bin_), 0x004E4942) + bin_)


def read_glb(path):
    """V, T, UV (v down), N back in the VPX frame, read the way MeshGLTF.cpp does"""
    with open(path, 'rb') as f:
        d = f.read()
    magic, ver, size = struct.unpack_from('<III', d)
    if magic != 0x46546C67 or ver != 2 or size != len(d):
        raise SystemExit(f'{path}: not a glTF 2 binary, or its length is wrong')
    n = struct.unpack_from('<I', d, 12)[0]
    doc, b = json.loads(d[20:20 + n]), d[28 + n:]
    pr = next(p for m in doc['meshes'] for p in m['primitives'] if p.get('mode', 4) == 4)

    def acc(i):
        a = doc['accessors'][i]
        v = doc['bufferViews'][a['bufferView']]
        t = {5126: '<f4', 5123: '<u2', 5125: '<u4', 5121: 'u1'}[a['componentType']]
        k = {'VEC3': 3, 'VEC2': 2, 'SCALAR': 1}[a['type']]
        st = v.get('byteStride', 0) or k * np.dtype(t).itemsize
        raw = np.frombuffer(b, 'u1', st * (a['count'] - 1) + k * np.dtype(t).itemsize, v.get('byteOffset', 0) + a.get('byteOffset', 0))
        idx = np.arange(a['count'])[:, None] * st + np.arange(k * np.dtype(t).itemsize)
        return np.frombuffer(raw[idx].tobytes(), t).reshape(-1, k)
    at = pr['attributes']
    V = acc(at['POSITION']).astype(float)[:, [0, 2, 1]] * VPU_PER_METER
    T = acc(pr['indices']).astype(int).reshape(-1, 3)[:, [0, 2, 1]]
    N = acc(at['NORMAL']).astype(float)[:, [0, 2, 1]] if 'NORMAL' in at else normals(V, T)
    UV = acc(at['TEXCOORD_0']).astype(float) if 'TEXCOORD_0' in at else np.zeros((len(V), 2))
    if T.max() >= len(V):
        raise SystemExit(f'{path}: a triangle names vertex {T.max()} of {len(V)}')
    return V, T, np.stack([UV[:, 0], 1 - UV[:, 1]], 1), N


if __name__ == '__main__':
    V, T, UV, N = read_glb(sys.argv[1])
    print('%d vertices, %d triangles, x %.1f..%.1f  y %.1f..%.1f  z %.1f..%.1f (VPX units)' % (len(V), len(T), *np.stack([V.min(0), V.max(0)], 1).ravel()))
    f = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    print('volume %.0f (positive = faces out), %.1f%% of the normals agree with their triangle, texture places %.3f..%.3f' % (
        volume(V, T), 100 * ((f * N[T].sum(1)).sum(1) > 0).mean(), UV.min(), UV.max()))
