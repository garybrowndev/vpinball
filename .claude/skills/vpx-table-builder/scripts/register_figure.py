"""Find where another manual figure sits on the reference figure: scale + offset, by cross-correlating edge maps.

    python -X utf8 register_figure.py <reference.png> <manual.pdf> <page> <scale min> <scale max> <out.json> [steps]

reference.png: the reference figure at 1 px per VPX unit (render_figure.py output, e.g. manual/pf_switches.png).
The other figure is the page rendered whole; the result maps page points to VPX units: vx = a * px + bx, vy = a * py + by.
Assumes the two figures are the same top-down drawing (Stern reuses one CAD view across the manual), so no rotation.
'scale' is VPX units per page point; try a range around reference width / figure width in points. Prints the best
scale, the offset and the correlation (higher is better; compare against the runner-up scales), writes out.json, and beside it
<out>.png: the page's figure at 1 px per VPX unit, lined up with the reference (Collider-Picture.ps1 reads manual\\pf_rubbers.png,
so register the rubber figure as pf_rubbers.json). Look at the two pictures over each other before using it.
Elvira 2026-12-20: page 38 (rubber locations, a 491 px raster) onto page 17: 3.925. Its picture is 599 pt high, so the scale is 1.12
times table height / picture height (the picture has a margin); 1.0 to 1.25 times that is a range to start with.
"""
import json
import os
import sys

import fitz
import numpy as np
from PIL import Image


def edges(a):
    a = a.astype(np.float32)
    gx = np.abs(np.diff(a, axis=1, prepend=a[:, :1]))
    gy = np.abs(np.diff(a, axis=0, prepend=a[:1, :]))
    e = gx + gy
    e -= e.mean()
    n = np.sqrt((e * e).sum()) or 1.0
    return e / n


def main(ref, pdf, page, smin, smax, out, steps='41'):
    smin, smax, steps = float(smin), float(smax), int(steps)
    work = 0.5                                          # work at half resolution: 1 px = 2 VPU
    R = Image.open(ref).convert('L')
    R = R.resize((int(R.width * work), int(R.height * work)), Image.BILINEAR)
    er = edges(np.asarray(R))
    pg = fitz.open(pdf)[int(page) - 1]
    best = []
    for s in np.linspace(smin, smax, steps):
        z = s * work                                    # page points -> working pixels
        pm = pg.get_pixmap(matrix=fitz.Matrix(z, z), colorspace=fitz.csGRAY)
        P = np.frombuffer(pm.samples, dtype=np.uint8).reshape(pm.height, pm.width)
        ep = edges(P)
        H, W = ep.shape[0] + er.shape[0], ep.shape[1] + er.shape[1]
        F = np.fft.rfft2(ep, (H, W)) * np.conj(np.fft.rfft2(er, (H, W)))
        cc = np.fft.irfft2(F, (H, W))
        iy, ix = np.unravel_index(np.argmax(cc), cc.shape)
        best.append((float(cc[iy, ix]), float(s), int(ix), int(iy)))
    best.sort(reverse=True)
    c, s, ix, iy = best[0]
    # the reference's origin sits at working pixel (ix, iy) of the page render: page point p -> VPX = (p*s*work - i)/work
    a = s
    bx, by = -ix / work, -iy / work
    res = {'a': a, 'bx': bx, 'by': by, 'corr': c, 'runners_up': [(round(b[1], 4), round(b[0], 4)) for b in best[1:4]],
           'about': 'vx = a*px + bx, vy = a*py + by (page points -> VPX units)'}
    json.dump(res, open(out, 'w'), indent=1)
    print('scale %.4f VPU/pt, offset %.1f, %.1f, correlation %.4f; runners-up %s' % (a, bx, by, c, res['runners_up']))
    full = Image.open(ref).size
    pm = pg.get_pixmap(matrix=fitz.Matrix(a, a), colorspace=fitz.csRGB)
    fig = Image.new('RGB', full, 'white')
    fig.paste(Image.frombytes('RGB', (pm.width, pm.height), pm.samples), (round(bx), round(by)))
    png = os.path.splitext(out)[0] + '.png'
    fig.save(png)
    print('figure at 1 px per unit:', png)


if __name__ == '__main__':
    main(*sys.argv[1:])
