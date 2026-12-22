"""Where on the flipper each AUTOTEST flipper shot hit the ball, so Gary can make the same shot by hand.

    python -X utf8 flip_contact.py <vpinball.log[;more.log]> <spec.json>

A flipper shot (templates/autotest.vbs) drops the bat at "track on flip:<side>:<ms>" and fires it <ms> later. The ball
position at that moment (from the 20 ms TR samples, interpolated) is measured along the resting bat from the pivot:
0 % = at the pivot, 100 % = at the tip. Prints, per side and delay: the contact point (median over runs), the first
switch the shot reached on each run, and a plain description ("about a third of the way down the bat").
"""
import math
import re
import statistics
import sys
import json

AT = re.compile(r"AT ([\d,]+\.\d+)s (.*?)'?\s*$")   # VBScript writes 1,033.52 past 999 s: [\d,] (r74: every line after 999 s was dropped)


def describe(f):
    if f < 0.15: return 'right at the base'
    if f < 0.3: return 'about a quarter of the way down'
    if f < 0.42: return 'about a third of the way down'
    if f < 0.58: return 'about halfway down'
    if f < 0.72: return 'about two thirds of the way down'
    if f < 0.88: return 'about three quarters of the way down'
    return 'near the tip'


def main(logs, spec):
    s = json.load(open(spec, encoding='utf-8'))
    fl = {('L' if p['name'] == 'LeftFlipper' else 'R'): p for p in s['parts'] if p['type'] == 'flipper'}
    res = {}
    for log in logs.split(';'):
        lines = open(log, encoding='utf-8', errors='replace').read().splitlines()
        cur = None
        pending = None
        for l in lines:
            m = AT.search(l)
            if not m:
                continue
            t, msg = float(m.group(1).replace(',', '')), m.group(2)   # 1,033.52 past 999 s (lesson 47)
            if msg.startswith('track on flip:'):
                side, d = msg[14:].split(':')[:2]
                cur = {'side': side, 'd': int(d.split()[0]), 't0': t, 'pts': [], 'sw': []}
            elif msg.startswith('fire ') and '% down the bat' in msg:   # position-fired shots log the real contact point
                fm = re.match(r'fire (\w) with the ball (-?\d+)% down the bat', msg)
                if fm:
                    pending = int(fm.group(2))
            elif cur and msg.startswith('track off'):
                if 'pending' in dir() and pending is not None:
                    cur['logged_pct'] = pending
                pending = None
                res.setdefault((cur['side'], cur['d']), []).append(cur)
                cur = None
            elif cur:
                tr = re.match(r'TR (-?\d+),(-?\d+)', msg)
                if tr:
                    cur['pts'].append((t, int(tr.group(1)), int(tr.group(2))))
                sw = re.match(r'sw (\d+)', msg)
                if sw:
                    cur['sw'].append(sw.group(1))
    print('(flip:<side>:<n>: n is the refire delay in ms in older runs, the wanted % down the bat in newer ones)')
    for (side, d), runs in sorted(res.items()):
        p = fl[side]
        a = math.radians(float(p['start']))
        ux, uy = math.sin(a), -math.cos(a)            # along the resting bat, pivot to tip
        fr = []
        for r in runs:
            tf = r['t0'] + d / 1000.0
            before = [q for q in r['pts'] if q[0] <= tf]
            after = [q for q in r['pts'] if q[0] >= tf]
            if not before:
                q = after[0] if after else None
            elif not after:
                q = before[-1]
            else:
                b, c = before[-1], after[0]
                k = 0 if c[0] == b[0] else (tf - b[0]) / (c[0] - b[0])
                q = (tf, b[1] + (c[1] - b[1]) * k, b[2] + (c[2] - b[2]) * k)
            if 'logged_pct' in r:
                fr.append(r['logged_pct'] / 100.0)
            elif q:
                fr.append(((q[1] - p['x']) * ux + (q[2] - p['y']) * uy) / float(p['length']))
        firsts = [r['sw'][0] if r['sw'] else '-' for r in runs]
        if fr:
            f = statistics.median(fr)
            print('%s flipper, item %3d: hit %3d%% down the bat (%s), runs %d, first switch %s' % (
                'Left ' if side == 'L' else 'Right', d, round(f * 100), describe(f), len(runs), ' '.join(firsts)))


if __name__ == '__main__':
    main(*sys.argv[1:3])
