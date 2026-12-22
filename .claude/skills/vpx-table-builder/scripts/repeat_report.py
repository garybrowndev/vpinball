#!/usr/bin/env python3
"""How well does the same flipper shot repeat (templates/autotest-repeat.vbs, "phys:repeat:" items)?

python -I repeat_report.py <at.log or run folder> [<more>...]

One row per start and setting:
  n        shots that crossed y 1050
  sd1400   spread (standard deviation, VPX units) of where the ball crosses y 1400; sd1050 the same at y 1050
  range    widest pair at y 1050
  start    spread of the ball's x as the bat fires (0 = every shot started from the same state)
  ends     how many different end points (x at y 1050, to 0.001): 1 = every shot was the same
  splits   the ms after firing at which the paths of the shots first differ, and how many different paths there are at the end of the trace
           (45 ms, the whole stroke; 14 ms in runs from before 2026-12-22).
           With the start at 0, a split means the engine itself did something else
  /ms, rough  only where the start varies: how far 1 ms of flip timing moves the ball at y 1050 (straight-line fit against how far
           along its roll the ball was), and the spread left around that line: what timing alone does not explain smoothly
"""
import collections
import os
import re
import statistics as st
import sys

LINE = re.compile(r"Script\.Print 'AT ([\d,]+\.\d+)s REP (\w+) (.*?)'\s*$")


def read(path):
    shots, live, items = {}, collections.OrderedDict(), 0
    with open(path, encoding='utf-8', errors='replace') as f:
        for ln in f:
            m = LINE.search(ln)
            if not m:
                continue
            kind, rest = m[2], m[3]
            if kind == 'begin':
                items += 1
            elif kind == 'live':
                name, vals = rest.split(' ', 1)
                live.setdefault(name, vals)
            elif kind == 'fire':
                i, start, setting, roll, pct, state = rest.split(' ')
                shots[(items, int(i))] = {'start': start, 'set': setting, 'state': [float(v) for v in state.split('=')[1].split(',')], 'roll': int(roll.split('=')[1])}
            elif kind == 'shot':
                f2 = rest.split(' ')
                kv = dict(p.split('=') for p in f2[3:])
                s = shots[(items, int(f2[0]))]
                s['x1400'], s['x1050'] = (None if kv[k] == 'none' else float(kv[k]) for k in ('x1400', 'x1050'))
            elif kind == 'path':
                i, *pts = rest.split(' ')
                shots[(items, int(i))]['path'] = pts
    return shots, live


def fit(ms, x):   # slope and the spread around the straight line
    mx, my = st.mean(ms), st.mean(x)
    sxx = sum((m - mx) ** 2 for m in ms)
    k = sum((m - mx) * (v - my) for m, v in zip(ms, x)) / sxx
    return k, (sum((v - my - k * (m - mx)) ** 2 for m, v in zip(ms, x)) / (len(x) - 2)) ** 0.5


def sd(v):
    return st.stdev(v) if len(v) > 1 else 0.0


def main(paths):
    for p in paths:
        p = os.path.join(p, 'at.log') if os.path.isdir(p) else p
        shots, live = read(p)
        groups = collections.OrderedDict()
        for (item, _), s in shots.items():
            groups.setdefault((item, s['start'].split('@')[0], s['set']), []).append(s)
        print('\n%s: %d shots' % (p, len(shots)))
        print('%-7s %-28s %3s %9s %7s %9s %7s %7s %6s %5s  %-30s %7s %6s' % ('start', 'setting', 'n', 'x1400', 'sd1400', 'x1050', 'sd1050', 'range', 'start', 'ends', 'splits', '/ms', 'rough'))
        for (_, start, name), g in groups.items():
            ok = [s for s in g if s.get('x1050') is not None and s.get('x1400') is not None]
            if not ok:
                print('%-7s %-28s   0 of %d reached y 1050' % (start, name, len(g)))
                continue
            a, b = [s['x1400'] for s in ok], [s['x1050'] for s in ok]
            x0 = [s['state'][0] for s in ok]
            traces = [s['path'] for s in ok if s.get('path')]
            depth = min(len(t) for t in traces)
            split = 'none in %d ms' % depth
            for k in range(depth):
                if len({t[k] for t in traces}) > 1:
                    split = 'at %d ms, %d paths at %d ms' % (k + 1, len({t[depth - 1] for t in traces}), depth)
                    break
            extra = ''
            if sd(x0) > 1e-3 and len(ok) > 3:
                k, rough = fit([s['state'][0] / (st.mean(q['state'][3] for q in ok) / 10) for s in ok], b)   # speeds are units per 10 ms
                extra = '%7.1f %6.1f' % (k, rough)
            print('%-7s %-28s %3d %9.1f %7.2f %9.1f %7.2f %7.1f %6.3f %5d  %-30s %s' % (
                start, name, len(ok), st.mean(a), sd(a), st.mean(b), sd(b), max(b) - min(b), sd(x0), len({round(v, 3) for v in b}), split, extra))
        scans = collections.OrderedDict()   # base_pc2_dt-0.1 and base_pc2_dt0.1: one spot on the bat, fired twice 0.2 ms apart
        for (item, i), s in sorted(shots.items()):
            m = re.match(r'(.*)_pc[\d.]+_dt(-?[\d.]+)$', s['set'])
            if m and s.get('x1050') is not None:
                scans.setdefault(m[1], {}).setdefault((item, i // len({q['set'] for k, q in shots.items() if k[0] == item})), []).append((float(m[2]), s['x1050'], s['state'][0]))
        for name, spots in scans.items():
            d = [(sum(q[2] for q in v) / 2, abs(v[0][1] - v[1][1])) for v in spots.values() if len(v) == 2]
            print('  scan %-26s %d spots, two shots each: at y 1050 they are apart by a median of %.1f, worst %.1f; over 2 units at %d spots (ball x %s)' % (
                name, len(d), st.median(q[1] for q in d), max(q[1] for q in d), sum(q[1] > 2 for q in d), ' '.join('%.0f' % q[0] for q in d if q[1] > 2) or '-'))
        for (_, start, name), g in groups.items():   # few end points: the engine chose between them, so compare the sets, not the averages
            e = collections.Counter(round(s['x1400'], 2) for s in g if s.get('x1400') is not None)
            if 1 < len(e) <= 6 and '_sw' not in name:
                print('  ends %s %s at y 1400: %s' % (start, name, ', '.join('%.2f x%d' % q for q in sorted(e.items()))))
        for name, vals in live.items():            print('  live %s: %s' % (name, vals))


if __name__ == '__main__':
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    main(sys.argv[1:])
