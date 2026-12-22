"""Preview a .glb from a photo's own camera (photo_cam.py), beside the photo, and measure how well the outlines agree.
A small z-buffer renderer in numpy. The pictures show the photo, so they go to the work folder, never into the repo.

    python -I toy_render.py <job.json>

job: {"photos": "<folder>", "cameras": "<photo_cam out.json>", "out": "<folder>",
      "toys": {"<name>": {"glb": path, "texture": path or null, "at": [x, y, z], "turn": deg, "scale": 1}},
      "views": [{"name": "...", "photo": "<file name start>", "camera": "<camera name>", "box": [x0, y0, x1, y1], "zoom": 4,
                 "toys": ["..."], "outline": [[u, v], ...] traced on the photo, or none}]}
Each view: photo crop | render | render over the photo with both outlines. With a traced outline it prints the overlap
(shared area / joined area, 1 = the same) and the mean distance between the two outlines in VPX units.
"""
import glob
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import photo_cam
import toy_mesh


def placed(toy):
    V, T, UV, N = toy_mesh.read_glb(toy['glb'])
    k = toy.get('scale', 1)
    V = photo_cam.turned(V * k, toy.get('turn', 0)) + np.asarray(toy['at'], float)
    N = photo_cam.turned(N, toy.get('turn', 0))
    tex = np.asarray(Image.open(toy['texture']).convert('RGB'), float) / 255 if toy.get('texture') else None
    return V, T, UV, N, tex


LIGHTS = (((-.35, .45, .82), .62), ((.55, -.1, .83), .30), ((.1, .9, .42), .22))    # direction to the light, strength


def render(cam, w, h, meshes, over=2, lights=LIGHTS, ambient=.30, gloss=.10, tint=None, back=(38, 38, 44)):
    """meshes: list of (V, T, UV, N, texture or None). cam works in pixels of the w x h picture. Returns picture, mask, depth."""
    W, H = w * over, h * over
    img = np.tile(np.array(back, float) / 255, (H, W, 1))
    zb = np.full((H, W), np.inf)
    eye = cam.centre()
    for V, T, UV, N, tex in meshes:
        p, z = cam.px(V)
        p = p * over
        lit = tex if tex is not None else None
        q = p[T]
        inside = (z[T] > 1).all(1) & (q[..., 0].max(1) > 0) & (q[..., 0].min(1) < W) & (q[..., 1].max(1) > 0) & (q[..., 1].min(1) < H)
        for t in np.nonzero(inside)[0]:
            a, b, c = q[t]
            d = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
            if abs(d) < 1e-9:
                continue
            x0, y0 = max(int(min(a[0], b[0], c[0])), 0), max(int(min(a[1], b[1], c[1])), 0)
            x1, y1 = min(int(max(a[0], b[0], c[0])) + 2, W), min(int(max(a[1], b[1], c[1])) + 2, H)
            X, Y = np.meshgrid(np.arange(x0, x1) + .5, np.arange(y0, y1) + .5)
            w1 = ((X - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (Y - a[1])) / d
            w2 = ((b[0] - a[0]) * (Y - a[1]) - (X - a[0]) * (b[1] - a[1])) / d
            w0 = 1 - w1 - w2
            iz = w0 / z[T[t, 0]] + w1 / z[T[t, 1]] + w2 / z[T[t, 2]]
            ok = (w0 >= 0) & (w1 >= 0) & (w2 >= 0) & (1 / iz < zb[y0:y1, x0:x1])
            if not ok.any():
                continue
            B = np.stack([w0[ok] / z[T[t, 0]], w1[ok] / z[T[t, 1]], w2[ok] / z[T[t, 2]]], 1) / iz[ok][:, None]
            zb[y0:y1, x0:x1][ok] = 1 / iz[ok]
            n = B @ N[T[t]]
            n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]
            v = eye - B @ V[T[t]]
            v /= np.linalg.norm(v, axis=1)[:, None]
            if lit is not None:
                uv = B @ UV[T[t]]
                th, tw = lit.shape[:2]
                fx, fy = np.clip(uv[:, 0] * tw - .5, 0, tw - 1.001), np.clip(uv[:, 1] * th - .5, 0, th - 1.001)
                ix, iy = fx.astype(int), fy.astype(int)
                gx, gy = (fx - ix)[:, None], (fy - iy)[:, None]
                base = (lit[iy, ix] * (1 - gx) + lit[iy, ix + 1] * gx) * (1 - gy) + (lit[iy + 1, ix] * (1 - gx) + lit[iy + 1, ix + 1] * gx) * gy
            else:
                base = np.full((len(n), 3), .62)
            s, g = np.full(len(n), ambient), np.zeros(len(n))
            for L, k in lights:
                L = np.asarray(L, float) / np.linalg.norm(L)
                s += k * np.maximum((n @ L + .15) / 1.15, 0)
                hv = v + L
                hv /= np.linalg.norm(hv, axis=1)[:, None]
                g += k * np.maximum((n * hv).sum(1), 0) ** 24
            col = (base ** 2.2 * s[:, None] + gloss * g[:, None]) * (1 if tint is None else np.asarray(tint, float))
            img[y0:y1, x0:x1][ok] = np.clip(col, 0, 1) ** (1 / 2.2)
    m = np.isfinite(zb)
    img = img.reshape(h, over, w, over, 3).mean((1, 3))
    return (img * 255 + .5).astype(np.uint8), m.reshape(h, over, w, over).mean((1, 3)) > .5, zb


def splat(cam, w, h, V, T, N, base, over=2, lights=LIGHTS, ambient=.30, gloss=.10, shade=None):
    """the same picture for a fine mesh, much faster: every triangle becomes a few points, the nearest point wins a pixel.
    base: one colour per vertex; shade: 0..1 per vertex (how open the place is), or none"""
    W, H = w * over, h * over
    p, z = cam.px(V)
    p = p * over
    a, b, c = p[T[:, 0]], p[T[:, 1]], p[T[:, 2]]
    face = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1])
    side = np.maximum(np.maximum(np.linalg.norm(b - a, axis=1), np.linalg.norm(c - a, axis=1)), np.linalg.norm(c - b, axis=1))
    front = np.sign(np.median(face[np.argsort(z[T].min(1))[:max(50, len(T) // 50)]]))
    eye = cam.centre()
    v = eye - V
    v /= np.linalg.norm(v, axis=1)[:, None]
    lit, g = np.full(len(V), ambient), np.zeros(len(V))
    for L, k in lights:
        L = np.asarray(L, float) / np.linalg.norm(L)
        lit += k * np.maximum((N @ L + .15) / 1.15, 0)
        hv = v + L
        g += k * np.maximum((N * hv).sum(1) / np.linalg.norm(hv, axis=1), 0) ** 24
    if shade is not None:
        lit, g = lit * shade, g * shade
    col = np.clip(np.asarray(base, float) ** 2.2 * lit[:, None] + gloss * g[:, None], 0, 1)
    img, zb = np.zeros((H * W, 3)), np.full(H * W, np.inf)
    ok = (face * front > 0) & (z[T].min(1) > 1)
    n = np.clip(np.ceil(side * 1.5).astype(int), 1, 60)
    for k in np.unique(n[ok]):
        t = T[ok & (n == k)]
        i, j = np.meshgrid(np.arange(k + 1), np.arange(k + 1), indexing='ij')
        i, j = i[i + j <= k], j[i + j <= k]
        B = np.stack([k - i - j, i, j], 1) / k
        step = max(1, 2000000 // len(i))
        for s in range(0, len(t), step):
            q = t[s:s + step]
            P = np.einsum('ij,tjk->tik', B, p[q]).reshape(-1, 2)
            Z = np.einsum('ij,tj->ti', B, z[q]).ravel()
            C = np.einsum('ij,tjk->tik', B, col[q]).reshape(-1, 3)
            x, y = np.floor(P[:, 0]).astype(int), np.floor(P[:, 1]).astype(int)
            m = (x >= 0) & (x < W) & (y >= 0) & (y < H)
            if not m.any():
                continue
            at, Z, C = (y * W + x)[m], Z[m], C[m]
            o = np.lexsort((Z, at))
            at, Z, C = at[o], Z[o], C[o]
            f = np.append(True, at[1:] != at[:-1])
            at, Z, C = at[f], Z[f], C[f]
            near = Z < zb[at]
            zb[at[near]], img[at[near]] = Z[near], C[near]
    m = np.isfinite(zb).reshape(h, over, w, over).mean((1, 3))
    s = img.reshape(h, over, w, over, 3).sum((1, 3)) / np.maximum(m * over * over, 1)[..., None]
    return (np.clip(s, 0, 1) ** (1 / 2.2) * 255 + .5).astype(np.uint8), m > .5


def edge(m):
    e = np.zeros_like(m)
    e[1:-1, 1:-1] = m[1:-1, 1:-1] & ~(m[:-2, 1:-1] & m[2:, 1:-1] & m[1:-1, :-2] & m[1:-1, 2:])
    return e


def compare(a, b):
    """overlap of two masks, and the mean distance (pixels) from each outline to the other"""
    ea, eb = np.argwhere(edge(a)), np.argwhere(edge(b))
    d = []
    for p, q in ((ea, eb), (eb, ea)):
        for i in range(0, len(p), 500):
            d.append(np.sqrt(((p[i:i + 500, None] - q[None]) ** 2).sum(-1)).min(1))
    d = np.concatenate(d)
    return float((a & b).sum() / max((a | b).sum(), 1)), float(d.mean()), float(np.percentile(d, 95))


def photo(folder, start):
    im = Image.open(glob.glob(os.path.join(folder, start + '*'))[0]).convert('RGBA')
    bg = Image.new('RGBA', im.size, (128, 128, 128, 255))
    bg.alpha_composite(im)
    return bg.convert('RGB')


def view(job, v, cams, toys):
    x0, y0, x1, y1 = v['box']
    k = v['zoom']
    w, h = int((x1 - x0) * k), int((y1 - y0) * k)
    ph = photo(job['photos'], v['photo']).crop((x0, y0, x1, y1)).resize((w, h), Image.LANCZOS)
    cam = photo_cam.Cam(cams[v['camera']]['q']).crop(x0, y0, k)
    img, mask, _ = render(cam, w, h, [toys[t] for t in v['toys']], tint=v.get('tint'), gloss=v.get('gloss', .10))
    mix = np.asarray(ph, float) * .55
    mix[mask] = mix[mask] * .45 + img[mask] * .55
    mix = mix.astype(np.uint8)
    mix[edge(mask)] = (255, 60, 60)
    res = {'view': v['name']}
    mix = Image.fromarray(mix)
    if v.get('outline'):
        tr = Image.new('L', (w, h))
        pts = [((u - x0) * k, (t - y0) * k) for u, t in v['outline']]
        ImageDraw.Draw(tr).polygon(pts, fill=255)
        ImageDraw.Draw(mix).line(pts + pts[:1], fill=(60, 255, 90), width=1)
        o, d, d95 = compare(mask, np.asarray(tr) > 0)
        at = np.mean([toys[t][0].mean(0) for t in v['toys']], 0)
        unit = cam.q[0] / cam.px([at])[1][0]        # pixels per VPX unit there
        res.update(overlap=round(o, 3), mean_off=round(d / unit, 2), off_95=round(d95 / unit, 2), px_per_unit=round(unit / k, 2))
    s = Image.new('RGB', (3 * w + 16, h), (0, 0, 0))
    for i, im in enumerate((ph, Image.fromarray(img), mix)):
        s.paste(im, (i * (w + 8), 0))
    s.save(os.path.join(job['out'], v['name'] + '.jpg'), quality=93)
    return res


if __name__ == '__main__':
    with open(sys.argv[1], encoding='utf-8-sig') as f:
        job = json.load(f)
    with open(job['cameras'], encoding='utf-8-sig') as f:
        cams = json.load(f)['cameras']
    os.makedirs(job['out'], exist_ok=True)
    toys = {k: placed(t) for k, t in job['toys'].items()}
    for v in job['views']:
        print(view(job, v, cams, toys))
