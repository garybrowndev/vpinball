"""Ball positions and flipper bats in a video's pixels -> VPX units, speed and heading, and the bats' angles.

    python video_to_vpx.py <title folder> <points.json>

points.json:
    {"lamps":  {"18": [1065.2, 651.0], ...},        lamp number: where its middle is in the video picture, 8 or more
     "pivots": {"L": [996.8, 635.4], "R": [...]},   optional: the two flipper pivots
     "ball":   [[2254.17, 1070.1, 594.3], ...],     optional: time in s, x, y (video_ball.js: VB.points)
     "bats":   {"L up": [[x, y], [x, y]], ...}}     optional, needs both pivots: a bat's two ends (video_ball.js: VB.bats).
                                                    The name starts with L or R. Printed: degrees above the line through
                                                    both pivots. Good to about 2 degrees; check it on the bat at rest

The lamps' places come from the title's lights file (spec `lights_file`), the pivots from its spec. The picture is mapped with
a homography, so it is exact only on the playfield's surface and only between the lamps used: positions outside them are
extrapolated (the script says so), and a ball in the air or on a ramp looks shifted.
"""
import json
import math
import pathlib
import sys

import numpy as np


def normalise(points):
    p = np.array(points, float)
    c = p.mean(0)
    s = math.sqrt(2) / np.linalg.norm(p - c, axis=1).mean()
    return np.array([[s, 0, -s * c[0]], [0, s, -s * c[1]], [0, 0, 1]])


def apply(m, p):
    x, y, w = m @ np.array([p[0], p[1], 1.0])
    return x / w, y / w


def homography(src, dst):
    ts, td = normalise(src), normalise(dst)
    rows = []
    for a, b in zip(src, dst):
        (x, y), (u, v) = apply(ts, a), apply(td, b)
        rows += [[x, y, 1, 0, 0, 0, -u * x, -u * y, -u], [0, 0, 0, x, y, 1, -v * x, -v * y, -v]]
    return np.linalg.inv(td) @ np.linalg.svd(np.array(rows))[2][-1].reshape(3, 3) @ ts


def main():
    title, points = pathlib.Path(sys.argv[1]), json.loads(pathlib.Path(sys.argv[2]).read_text(encoding='utf-8'))
    spec = json.loads((title / 'spec.json').read_text(encoding='utf-8'))
    lights = spec.get('lights_file') or spec.get('table', {}).get('lights_file') or next(title.glob('lights-*.json')).name
    data = json.loads((title / lights).read_text(encoding='utf-8'))
    m = data['map']
    lamps = {}
    for number, x, y, *_ in data['lamps']:
        lamps.setdefault(str(number), (m['cx'] + (float(x) - m['cx_fig']) * m['scale'], m['cy'] + (float(y) - m['cy_fig']) * m['scale']))
    names, src, dst = [], [], []
    for number, p in points['lamps'].items():
        if number not in lamps:
            sys.exit(f'lamp {number} is not in {lights}')
        names.append(number), src.append(p), dst.append(lamps[number])
    flippers = [p for p in spec['parts'] if p.get('type') == 'flipper']
    for side, p in points.get('pivots', {}).items():
        part = (min if side == 'L' else max)(flippers, key=lambda f: f['x'])
        names.append('pivot ' + side), src.append(p), dst.append((part['x'], part['y']))
    if len(src) < 8:
        sys.exit(f'only {len(src)} known points: use 8 or more, spread over the playfield')
    h = homography(src, dst)
    errors = {n: math.dist(apply(h, s), d) for n, s, d in zip(names, src, dst)}
    worst = max(errors, key=errors.get)
    print(f'{len(src)} known points, average error {sum(errors.values()) / len(errors):.1f} units, worst {errors[worst]:.1f} ({worst})')
    top, bottom = min(d[1] for d in dst), max(d[1] for d in dst)
    if points.get('bats'):
        (xl, yl), (xr, yr) = (apply(h, points['pivots'][side]) for side in 'LR')
        level = math.degrees(math.atan2(yl - yr, xr - xl))
        for name, ends in points['bats'].items():
            (xa, ya), (xb, yb) = sorted(apply(h, p) for p in ends)
            angle = math.degrees(math.atan2(ya - yb, xb - xa)) - level
            print(f'bat {name}: {angle if name[0] == "L" else -angle:+.1f} degrees')
    if not points.get('ball'):
        return
    ball = [(t, *apply(h, (x, y))) for t, x, y, *_ in points['ball']]
    for i, (t, x, y) in enumerate(ball):
        step = ''
        if i:
            t0, x0, y0 = ball[i - 1]
            step = f'  {math.dist((x, y), (x0, y0)) / ((t - t0) * 100):5.1f} per 10 ms'
        print(f'{t:9.3f}  {x:5.0f},{y:5.0f}{step}' + ('' if top <= y <= bottom else '  extrapolated'))
    (t0, x0, y0), (t1, x1, y1) = ball[0], ball[-1]
    speed = math.dist((x0, y0), (x1, y1)) / ((t1 - t0) * 100)
    print(f'mean {speed:.1f} VPX units per 10 ms = {speed * 0.1207:.1f} mph; heading {math.degrees(math.atan2(x1 - x0, y0 - y1)):.0f} degrees right of straight up')


if __name__ == '__main__':
    main()
