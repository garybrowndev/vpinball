"""Does a moving looks part cut through something on its way? Offline, no VPX: a finished pack's own movement code, swept through its whole travel.

    python -X utf8 check_moves.py <pack folder> [--deep 1.5] [--steps 24] [--only name,name*] [--known <file>|none]

The looks block of script.vbs (BldLooksTimer_Timer) is read and calculated here for every motor position, coil and spinner angle, so the parts
stand exactly where the table puts them. Then every triangle of a moving part is tested against every triangle near it that VPX draws: the still
parts, and the moving ones at the same moment. Listed: which pair, how deep (how far a triangle's shorter end sticks through the other's
plane, VPX units), where, and from which position to which. "touches at rest": the pair already meets where the ROM parks the part; that is how
hinges and stacked plates look, and only what goes deeper than that is worth a look. pose_stills.py takes the picture.
Not covered: VPX's own gates, targets and walls that drop straight down. Exit 1 when a pair goes deeper than --deep beyond its rest.

Known cuts: titles/<set>/moves-known.json (the title whose work_folder is in the pack's path) lists cuts somebody looked at and left, each with
its reason: {"pair": [moving, other], "within": [[x, y, h], [x, y, h]], "deep": most, "why": "..."}. Only that place counts as known: the same
pair somewhere else, or deeper than "deep", is listed and fails again. --known none shows everything."""
import fnmatch
import glob
import json
import math
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pack_view as pv   # noqa: E402

AXIS = {'rotx': 'prim_rot1_x', 'roty': 'prim_rot1_y', 'rotz': 'prim_rot1_z', 'transx': 'prim_trans_x', 'transy': 'prim_trans_y', 'transz': 'prim_trans_z'}


class Block:
    """the looks timer as [(source, [(limit, inclusive, [(part, field, c, a, k)])])]"""

    def __init__(self, text):
        m = re.search(r'(?ms)^Sub BldLooksTimer_Timer\s*$(.*?)^End Sub', text)
        if not m:
            raise SystemExit('the script moves no looks part')
        self.runs, self.names, cur = [], set(), None
        for q in re.finditer(r'(?m)^\tIf a > (\S+) Then a = \S+\s*$(?:\s*^.*$){1,2}?\s*^\tHwFlapA_\w+ = a : (\w+)\.RotZ = -a', text):     # a spring flap, up to its widest
            self.runs.append({'by': 'spinner flap ' + q[2], 'part': (q[2], AXIS['rotz']), 'times': -float(q[1]) / 360})
            self.names.add(q[2])
        for line in (x.strip() for x in m[1].splitlines()):
            if q := re.match(r'v = BldMechPos\((\d+)\) : If IsEmpty\(v\) Then v = (\S+)', line):
                cur = {'by': 'motor ' + q[1], 'rest': float(q[2]), 'rows': []}
                self.runs.append(cur)
            elif q := re.match(r'If BldCoil(\d+) Then v = (\S+) Else v = (\S+)', line):
                cur = {'by': 'coil ' + q[1], 'on': float(q[2]), 'off': float(q[3]), 'rows': []}
                self.runs.append(cur)
            elif q := re.match(r'(?:Else)?If v (<=?) (\S+) Then', line):
                cur['rows'].append((float(q[2]), q[1] == '<=', []))
            elif line == 'Else' and cur and cur['by'].startswith('motor'):
                cur['rows'].append((math.inf, True, []))
            elif q := re.match(r'(\w+)\.(\w+) = BldLooksPos\(\d+\)$', line):
                cur['part'] = (q[1], AXIS[q[2].lower()])
                self.names.add(q[1])
            elif q := re.match(r'(\w+)\.(\w+) = BldTurnA(\d+)$', line):     # a motor that only turns one way: any angle
                self.runs.append({'by': 'turn %s' % q[3], 'part': (q[1], AXIS[q[2].lower()]), 'times': 1.})
                self.names.add(q[1])
            elif q := re.match(r'(\w+)\.(\w+) = (\w+)\.CurrentAngle \* (\S+)', line):
                self.runs.append({'by': 'spinner ' + q[3], 'part': (q[1], AXIS[q[2].lower()]), 'times': float(q[4])})
                self.names.add(q[1])
            elif q := re.match(r'(\w+)\.(\w+) = (-?[\d.]+)(?: \+ \(v - (-?[\d.]+)\) \* \(?(-?[\d.e+-]+)\)?)?$', line):
                cur['rows'][-1][2].append((q[1], AXIS[q[2].lower()], float(q[3]), float(q[4] or 0), float(q[5] or 0)))
                self.names.add(q[1])

    def sources(self):
        return sorted({r['by'] for r in self.runs})

    def knots(self, by):
        """the positions worth looking at: rest first"""
        k = [r for r in self.runs if r['by'] == by]
        if by.startswith('coil'):
            return [0., 1.]
        if by.startswith(('spinner', 'turn')):
            return [0., 360.]
        lim = sorted({x for r in k for x, _, _ in r['rows'] if x < math.inf})
        return [lim[0], lim[-1]]

    def at(self, by, v):
        """{part: {field: value}} with this motor at v"""
        out = {}
        for r in self.runs:
            if r['by'] != by:
                continue
            if 'part' in r:
                n, f = r['part']
                out.setdefault(n, {})[f] = r['off'] + v * (r['on'] - r['off']) if 'on' in r else v * r['times']
                continue
            for lim, eq, do in r['rows']:
                if v < lim or eq and v == lim:
                    for n, f, c, a, k in do:
                        out.setdefault(n, {})[f] = c + (v - a) * k
                    break
        return out


def tris(p, pack):
    T = [V[I] for _, V, _, _, I, *_ in pv.shapes(p, pack) if len(I)]
    T = np.concatenate(T) if T else np.zeros((0, 3, 3))
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    return T[np.linalg.norm(n, axis=1) > 1e-6]


def known_cuts(pack, file):
    """[{pair, within, deep, why}] for this pack"""
    if file == 'none':
        return []
    if not file:
        way = os.path.abspath(pack).lower().replace('\\', '/').split('/')
        for q in glob.glob(os.path.join(HERE, '..', 'titles', '*', 'spec.json')):
            with open(q, encoding='utf-8-sig') as f:
                if str(json.load(f).get('table', {}).get('work_folder', '')).lower() in way:
                    file = os.path.join(os.path.dirname(q), 'moves-known.json')
        if not file or not os.path.exists(file):
            return []
    with open(file, encoding='utf-8-sig') as f:
        K = json.load(f)['cuts']
    for k in K:
        if not k.get('why') or len(k['pair']) != 2:
            raise SystemExit('%s: a known cut needs a pair and its reason: %s' % (file, k))
    return K


def poke(A, B, known=()):
    """edges of A through triangles of B: (depth, place) of the deepest that isn't known"""
    best = (0., None)
    n = np.cross(B[:, 1] - B[:, 0], B[:, 2] - B[:, 0])
    n /= np.linalg.norm(n, axis=1)[:, None]
    for i in range(3):
        P, Q = A[:, i], A[:, (i + 1) % 3]
        d0, d1 = ((P - B[:, 0]) * n).sum(1), ((Q - B[:, 0]) * n).sum(1)
        k = np.flatnonzero(d0 * d1 < 0)
        if not len(k):
            continue
        X = P[k] + (Q[k] - P[k]) * (d0[k] / (d0[k] - d1[k]))[:, None]
        ok = np.ones(len(k), bool)
        for j in range(3):
            a, b = B[k, j], B[k, (j + 1) % 3]
            ok &= (np.cross(b - a, X - a) * n[k]).sum(1) > 1e-6
        if ok.any():
            d = np.minimum(abs(d0[k]), abs(d1[k])) * ok
            for q in known:
                lo, hi = np.array(q['within'], float)
                there = (d > 0) & (d <= q['deep']) & (X >= lo - .5).all(1) & (X <= hi + .5).all(1)
                if there.any():
                    q['met'] = max(q.get('met', 0.), float(d[there].max()))
                    d[there] = 0.
            m = int(d.argmax())
            if d[m] > best[0]:
                best = (float(d[m]), X[m])
    return best


def cut(A, B, known=()):
    if not len(A) or not len(B):
        return 0., None
    la, ha, lb, hb = A.min(1), A.max(1), B.min(1), B.max(1)
    A, la, ha = (q[(la <= hb.max(0)).all(1) & (ha >= lb.min(0)).all(1)] for q in (A, la, ha))
    if not len(A):
        return 0., None
    B, lb, hb = (q[(lb <= ha.max(0)).all(1) & (hb >= la.min(0)).all(1)] for q in (B, lb, hb))
    best = (0., None)
    for s in range(0, len(A), 400):
        i, j = np.nonzero((la[s:s + 400, None] <= hb[None]).all(-1) & (ha[s:s + 400, None] >= lb[None]).all(-1))
        if len(i):
            for q in (poke(A[s:s + 400][i], B[j], known), poke(B[j], A[s:s + 400][i], known)):
                best = max(best, q, key=lambda v: v[0])
    return best


def main(a):
    def opt(n, d):
        if n not in a:
            return d
        i = a.index(n)
        v = a[i + 1]
        del a[i:i + 2]
        return v
    deep, steps, only, file = float(opt('--deep', 1.5)), int(opt('--steps', 24)), opt('--only', ''), opt('--known', '')
    known = known_cuts(a[0], file)
    pack = pv.load_pack(a[0])
    B = Block(open(os.path.join(a[0], 'script.vbs'), encoding='utf-8-sig').read())
    glow = lambda p: p['$type'] == 'primitive' and p['add_blend'] and p['lightmap']
    still = {}
    for n, p in pack['parts'].items():
        if n not in B.names and p['$type'] not in ('light', 'timer', 'trigger', 'kicker', 'ball', 'flasher') and not glow(p):
            T = tris(p, pack)
            if len(T):
                still[n] = T
    bad = []
    for by in B.sources():
        lo, hi = B.knots(by)
        V = np.linspace(lo, hi, steps + 1)
        who = sorted(n for n in B.at(by, lo) if not only or any(fnmatch.fnmatchcase(n, x) for x in only.split(',')))
        who = [n for n in who if not glow(pack['parts'][n])]
        seen = {}
        for v in V:
            now = {n: tris({**pack['parts'][n], **q}, pack) for n, q in B.at(by, float(v)).items() if n in who}
            for i, n in enumerate(who):
                for m, T in [*still.items(), *((k, now[k]) for k in who[i + 1:])]:
                    d, x = cut(now[n], T, [q for q in known if q['pair'] == [n, m]])
                    if d > .05:
                        seen.setdefault((n, m), []).append((float(v), d, x))
        print('%s, %g to %g: %s' % (by, lo, hi, ', '.join(who) or '(lamps only)'))
        for (n, m), L in sorted(seen.items(), key=lambda q: -max(x[1] for x in q[1])):
            rest = next((d for v, d, _ in L if v == V[0]), 0.)
            v, d, x = max(L, key=lambda q: q[1])
            say = '   %-14s through %-22s %5.1f deep at %s, position %g (seen from %g to %g)%s' % (
                n, m, d, ','.join('%.0f' % c for c in x), v, L[0][0], L[-1][0], ', touches at rest %.1f' % rest if rest else '')
            if d > rest + deep:
                bad.append(say)
                print(say)
            elif d > deep:
                print(say + ' - no deeper than at rest')
    for q in known:
        if 'met' in q:
            print('known: %s through %s, %.1f deep (up to %g allowed there). %s' % (*q['pair'], q['met'], q['deep'], q['why']))
        elif not only:
            print('known, but not there any more, take it out of the list: %s through %s' % tuple(q['pair']))
    print('%d pairs go deeper than %g beyond their rest%s' % (len(bad), deep, ', beside the %d known cuts' % sum('met' in q for q in known) if known else ''))
    return 1 if bad else 0


if __name__ == '__main__':
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1:]))
