"""Find every shot's aim with short runs, before the suite: which % down the bat to try, and what the tries say.

   python -X utf8 aim_scan.py titles/<id>/spec.json --plan [--step 1] [--each-side 1] [--tries 5] [--old-length 118] [--only "crypt,house"]
   python -X utf8 aim_scan.py titles/<id>/spec.json <build>/<tag> [<build>/<tag> ...] [--json titles/<id>/aims-next.json]

--plan prints the items for Play-Test.ps1 -Scenario, one line per flipper: each shot's present aim and the same number of steps on each side.
--old-length: the bats have become shorter or longer. The same place on the bat is then another %, so the aims are converted first.
Second form: every plain flip: try of those runs (folders under the build that hold run*/at.log), added up per %. A try counts when it closes one of
the shot's ways in order, and the way's first switch was the first one the ball closed at all (the suite's rule). Each shot gets the stretch of
neighbouring % that make at least 80 %, and its middle as the aim. "-" = no aim made it twice in a row: plan more % and look at what it hit instead.
Shots with `at_like` follow the shot they name, and their ways count for it: a drop target stays down after the first hit, and the next ball
goes on to the lock behind it. Left out: what needs something done first (`first`), like the trunk lock. suite_aims.py --start writes the result into
the shot list.
A round at the present aims and one at finer ones round what worked: 11 to 17 min each with a cabinet slot per flipper (Elvira, 2026-12-22).
Throw a run away when its game speed is below 0.95: aims from slow runs were off.
"""
import argparse
import collections
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shot_ways                       # noqa: E402
from suite_aims import low             # noqa: E402

LINE = re.compile(r"AT [\d.,]+s (?:track on (?P<on>.+?)'?\s*$|sw (?P<sw>\d+) (?:on|pulse|in|spin)\b|PHYS flipexit .*?speed=(?P<v>[\d.]+) angle=(?P<a>-?[\d.]+))")
ITEM = re.compile(r'flip:([A-Z]):(-?[\d.]+)')
SECONDS = 8                            # a try, the run's start included: 6.6 to 8.6 in eight runs of 45 to 165 tries


def now(s):
    return s.get('best', s.get('guess', s.get('at')))


def shots_of(spec, only=()):
    return [s for s in spec['suite']['shots'] if not s.get('at_like') and not s.get('first') and (not only or s['name'] in only)]


def plan(spec, a):
    bats = {k: p for k, p in (('L', 'LeftFlipper'), ('R', 'RightFlipper'))}
    length = {p['name']: float(p['length']) for p in spec['parts'] if p['type'] == 'flipper'}
    by = collections.defaultdict(set)
    for s in shots_of(spec, a.only):
        k = s['flipper']
        mid = now(s) * (a.old_length / length[bats[k]] if a.old_length and k in bats else 1)
        lo, hi = s.get('range', [5, 95])
        for i in range(-a.each_side, a.each_side + 1):
            p = round((mid + i * a.step) * 2) / 2
            if lo <= p <= hi:
                by[k].add(p)
    for k in sorted(by):
        items = ["'flip:%s:%g x%d'" % (k, p, a.tries) for p in sorted(by[k])]
        s = len(items) * a.tries * SECONDS + 60
        print('# flipper %s: %d aims, about %d min; -Seconds %d' % (k, len(items), round(s / 60), int(s * 1.25)))
        print(', '.join(items))


def tries(folders):
    """(flipper, %) -> [{'sw': switches in order, 'a': exit angle, 'v': speed}]"""
    T = collections.defaultdict(list)
    for d in folders:
        logs = glob.glob(os.path.join(d, 'run*', 'at.log')) or glob.glob(os.path.join(d, 'at.log'))
        if not logs:
            raise SystemExit('no run*/at.log under %s' % d)
        for f in logs:
            cur = None
            with open(f, encoding='utf-8', errors='replace') as fh:
                for m in filter(None, map(LINE.search, fh)):
                    if m['on']:
                        q = ITEM.match(m['on'].strip("' "))
                        cur = {'sw': [], 'a': None, 'v': None} if q else None
                        if q:
                            T[q[1], float(q[2])].append(cur)
                    elif cur and m['sw']:
                        cur['sw'].append(int(m['sw']))
                    elif cur and cur['a'] is None:
                        cur['a'], cur['v'] = float(m['a']), float(m['v'])
    return T


def made(t, shots, lane):
    sw = [x for x in t['sw'] if x != lane]
    for w in [w for s in shots for w in shot_ways.ways(s)]:
        want = [m for m in w['made'] if not isinstance(m, str)]          # 'garage in' is a lock, not a switch
        if want and sw and sw[0] in shot_ways.one_of(want[0]) and shot_ways.progress(sw, want)[2] is None:
            return True
    return False


def stretches(d):
    """[[% ...]]: neighbouring tried % (at most 1.5 apart) that make 80 % or more"""
    out, last = [], None
    for p in sorted(d):
        h, n = d[p]
        good = n >= 2 and h >= .8 * n
        if good and last is not None and p - last <= 1.51:
            out[-1].append(p)
        elif good:
            out.append([p])
        last = p if good else None
    return out


def read(spec, a):
    T, lane = tries(a.runs), spec['suite'].get('lane_switch')
    aims, notes, lost = {}, {}, []
    print('| Shot | Bat | Now | New | Works at | Made there | Just outside |\n|:--|:--|--:|--:|:--|:--|:--|')
    for s in shots_of(spec, a.only):
        same = [s] + [x for x in spec['suite']['shots'] if x.get('at_like') == s['name']]
        d = {p: (sum(made(t, same, lane) for t in v), len(v)) for (k, p), v in T.items() if k == s['flipper']}
        good = [g for g in stretches(d)]
        if not good:
            hit = {p: c for p, c in d.items() if c[0]}
            lost.append(s['name'])
            print('| %s | %s | %g | - | nowhere | %s | |' % (s['name'], s['flipper'], now(s), ', '.join('%g: %d of %d' % (p, *hit[p]) for p in sorted(hit)) or 'never'))
            continue
        total = lambda g: (sum(d[p][0] for p in g), sum(d[p][1] for p in g))
        g = max(good, key=lambda g: low(*total(g)))
        aim = round((g[0] + g[-1])) / 2
        if aim not in d and len(g) > 1 and not g[0] <= aim <= g[-1]:
            aim = g[len(g) // 2]
        elif len(g) == 1:
            aim = g[0]
        near = [max((p for p in d if p < g[0]), default=None), min((p for p in d if p > g[-1]), default=None)]
        edge = ', '.join('%g: %d of %d' % (p, *d[p]) for p in near if p is not None and abs(p - aim) < 6)
        where = '%g' % g[0] if len(g) == 1 else '%g to %g' % (g[0], g[-1])
        aims[s['name']] = aim
        notes[s['name']] = '%s: %d of %d. %s' % (where, *total(g), edge)
        print('| %s | %s | %g | %g | %s | %d of %d | %s |' % (s['name'], s['flipper'], now(s), aim, where, *total(g), edge))
    if a.json:
        about = 'Aims from aim_scan.py, runs: %s. In %% down the bat, the middle of the stretch that works. suite_aims.py <spec> --start <this file> --write puts them into the shot list' % ', '.join(os.path.relpath(r, os.path.dirname(os.path.dirname(os.path.abspath(r)))).replace('\\', '/') for r in a.runs)
        with open(a.json, 'w', encoding='utf-8', newline='\n') as f:
            json.dump({'_about': about, '_made': notes, '_not_found': ', '.join(lost) or 'none', **aims}, f, indent=2, ensure_ascii=False)
            f.write('\n')
        print('written: ' + a.json)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('spec'); p.add_argument('runs', nargs='*'); p.add_argument('--plan', action='store_true')
    p.add_argument('--step', type=float, default=1); p.add_argument('--each-side', type=int, default=1); p.add_argument('--tries', type=int, default=5)
    p.add_argument('--old-length', type=float); p.add_argument('--only', type=lambda t: [x.strip() for x in t.split(',')], default=[]); p.add_argument('--json')
    a = p.parse_args()
    with open(a.spec, encoding='utf-8') as f:
        spec = json.load(f)
    if a.plan == bool(a.runs):
        p.error('either --plan or the folders of finished runs')
    plan(spec, a) if a.plan else read(spec, a)


if __name__ == '__main__':
    main()
