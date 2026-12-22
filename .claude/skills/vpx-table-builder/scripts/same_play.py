"""Does a build that only looks different still play the same? The live half of the short proof (Test-SamePlay.ps1 runs it).

    python -X utf8 same_play.py make <tested build> <out list> [--shots 3] [--drops 40]
    python -X utf8 same_play.py compare|again <spec.json> <out folder> --ref <run folder> <run folder> --new <run folder> [<run folder>]

Why not hit rates: 10 shots a side can't tell 80 % from 60 %, and two runs of one table differ as much as two repeats in one run (the flipper
picks one of a few end points at random: r132e74, median 14 units apart at y 1050). A ball PLACED with a given speed is different: in a test
build with fixed randomness it runs the same path every time (the other balls are held in the air: the names start with "solo"), 0 to 1 unit apart after half a second, in other runs too (rp8, r157ln, r145rr).

make: takes real flipper shots, plunges and drops from the tested build's suite and writes each as a placed ball, from the moment it had left the
bat or the plunger: made and missed shots, so the balls cross the ramps, the house, the crypt, the garage and the orbits as they do in play.
compare: the tested table ran the list twice, the new build once (or twice). For each ball: how long do two runs stay within TOL units? Every
path splits up some time (pops, slings, a grazed post), so the question is only who splits first. A ball is "odd" for one run when the
others still agree with each other at the moment it leaves them. With nothing changed, each run is the odd one equally often.
A big change makes the new build the odd one too often. A small one touches one or two balls of a hundred and drowns in that total (rs48: an old
lane corner put back, 2.2 units, p 0.17), so those balls run again in more runs of both builds, and `again` judges each ball by itself.
"""
import collections
import glob
import itertools
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import suite_report as s   # noqa: E402

TOL = 5.0      # units: a path that is this far off has met something else (rounded samples and the timer's phase give up to 1)
LEAD = 0.06    # s: the others must agree this much longer (three samples)
WINDOW = 0.06  # s: a ball is compared with the other's line this long before and after


def opt(name, default):
    return type(default)(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else default


def logs_of(folder):
    return sorted(glob.glob(os.path.join(folder, 'run*', 'at.log')))


def leaves(track, below=None):
    """The first sample after the bat or the plunger let the ball go (where it is fastest in the first 160 ms), flat on the playfield."""
    p = [e for e in track['ev'] if e[0] == 'p' and e[5] is not None]
    k = next((i for i, e in enumerate(p) if math.hypot(e[5], e[6]) >= 10), None)
    if k is None:
        return None
    if below:   # a plunge: well up the lane, not where the next served ball lies (rs48: the two met at once)
        return next((e for e in p[k:] if e[3] < below and abs(e[4]) < 3), None)
    e = max(p[k:k + 9], key=lambda e: math.hypot(e[5], e[6]))
    return e if abs(e[4]) < 3 else None


def make(build, out):
    spec = json.load(open(os.path.join(build, 'spec.json'), encoding='utf-8'))
    s.set_flippers(spec)
    R = s.new_run()
    for l in logs_of(os.path.join(build, 'suite1')):
        s.parse(l, R)
    per, rows, seen = opt('--shots', 3), [], set()
    for shot in spec['suite']['shots']:
        name, picked = shot['name'], []
        tries = [t for t in R['tries'].get(name, []) if (name, t['try']) in R['tracks']]
        hits = [t for t in tries if t['result'] == 'HIT']
        near = sorted((t for t in tries if t['result'] in ('EARLY', 'LATE')), key=lambda t: t['miss'])
        ready = ' after %s wait 1' % ' '.join(map(str, shot['first'])) if shot.get('ready_coil') else ''   # the trunk's lid
        for t in hits[-(per - 1):] + near[:1] + hits[:per]:   # made shots, the nearest miss (it hits what stands beside the shot), more made ones
            e = leaves(R['tracks'][(name, t['try'])])
            spot = e and (e[2], e[3], e[5], e[6])
            if e and spot not in seen and len(picked) < per:
                seen.add(spot)
                picked.append("solo %s %d: %d,%d %g,%g roll %g x1%s" % (re.sub(r'[^\w -]+', ' ', name), len(picked) + 1, *spot, e[7] or 0, ' gate' if shot.get('gate') else ready))
        rows += picked
    for item in sorted({p['name'] for p in R['plays'] if p['name'].startswith('plunge:')}):
        e = next((e for e in (leaves(p, 1750) for p in R['plays'] if p['name'] == item) if e), None)
        if e:
            rows.append('solo %s: %d,%d %g,%g roll %g x1%s' % (item.replace(':', ' '), e[2], e[3], e[5], e[6], e[7] or 0, ' gate' if item.endswith('g') else ''))
    drops = sorted(tuple(map(int, k[5:].split(','))) for k in json.load(open(os.path.join(build, 'test-items.json'), encoding='utf-8'))['items'] if k.startswith('drop:'))
    n = min(opt('--drops', 40), len(drops))
    for i in range(n):
        x, y = drops[int((i + 0.5) * len(drops) / n)]
        rows.append('solo drop %d %d: %d,%d 0,0 x1' % (x, y, x, y))
    open(out, 'w', encoding='utf-8').write('\n'.join(rows) + '\n')
    print('%d balls: %d from shots, %d plunges, %d drops -> %s' % (len(rows), len([r for r in rows if not r.startswith(('solo drop', 'solo plunge'))]), len([r for r in rows if r.startswith('solo plunge')]), n, out))


def balls(folder):
    """{name with its repeat: (path [(t, x, y, h)], what the game's motors and coils did, switches)} of one run."""
    R = s.new_run()
    for l in logs_of(folder):
        s.parse(l, R)
    if R['errors']:
        raise SystemExit('script errors in %s: %s' % (folder, R['errors']))
    out, n = {}, collections.Counter()
    for p in R['plays']:
        if not p['name'].startswith('shot:'):
            continue
        n[p['name']] += 1
        ev = [e for e in p['ev'] if e[0] == 'p']
        if len(ev) < 3:
            continue
        t0 = ev[0][1]
        state = {k: v for k, v in p['state0'].items()}
        out['%s #%d' % (p['name'][5:], n[p['name']])] = {
            'path': [(e[1] - t0, e[2], e[3], e[4]) for e in ev], 'state': state,
            'did': [(e[1] - t0, e[2], e[3]) for e in p['ev'] if e[0] == 'c'], 'sw': [(e[1] - t0, e[2]) for e in p['ev'] if e[0] == 's']}
    return out


def at(path, t):
    for a, b in zip(path, path[1:]):
        if a[0] <= t <= b[0]:
            f = (t - a[0]) / (b[0] - a[0]) if b[0] > a[0] else 0
            return tuple(a[i] + f * (b[i] - a[i]) for i in (1, 2, 3))
    return None


def off_line(p, path, t):
    """How far p is from the line the other ball drew around the same moment (WINDOW s either side)."""
    best = math.inf
    for a, b in zip(path, path[1:]):
        if b[0] < t - WINDOW or a[0] > t + WINDOW:
            continue
        d = [b[i] - a[i] for i in (1, 2, 3)]
        n = sum(v * v for v in d)
        f = max(0.0, min(1.0, sum((p[i] - a[i + 1]) * d[i] for i in range(3)) / n)) if n else 0.0
        best = min(best, math.dist(p, [a[i + 1] + f * d[i] for i in range(3)]))
    return best


def split(a, b):
    """(when one ball leaves the line the other draws by more than TOL, or inf; how long both were followed). The line, not the clock: a ball does 50
    units in 10 ms, and two runs sample it up to 20 ms apart (rs47: "split" after 0.02 s, on the same line)."""
    end = min(a['path'][-1][0], b['path'][-1][0]) - WINDOW
    when = math.inf
    for x, y in ((a, b), (b, a)):
        for q in x['path']:
            if q[0] > end or q[0] >= when:
                break
            if off_line(q[1:], y['path'], q[0]) > TOL:
                when = q[0]
                break
    return when, max(end, 0.0)


TOYS = {}      # 'motor 0' / 'coil 19' -> the points of the parts it moves (toys_of)
NEAR = 150     # units from such a part: there its position can be why two balls part


def toys_of(spec):
    pts = {p['name']: (p.get('points') or [[p.get('x', 0), p.get('y', 0)]]) for p in spec['parts'] if p.get('name')}
    for m in spec.get('motors', []):
        TOYS['motor %d' % m['mech']] = [q for a in m.get('actions', []) for q in pts.get(a.split(':', 1)[1], [])]
    for m in spec.get('mechs', []):
        TOYS['coil %d' % m['coil']] = [q for n in [m.get('part')] + m.get('targets', []) for q in pts.get(n, [])]
    for l in spec.get('locks', []):
        for e in l.get('entries', []):
            if 'coil' in e.get('enable', {}):
                TOYS['coil %d' % e['enable']['coil']] = pts.get(e['part'], [])


def game_differs(a, b, t):
    """Does a toy near the ball stand another way in the two runs at t? The crypt door says nothing about a ball in the left orbit."""
    def state(r):
        st = dict(r['state'])
        for w, k, v in r['did']:
            if w <= t:
                st[k] = v
        return st
    x, y, p = state(a), state(b), at(a['path'], t) or a['path'][-1][1:]
    return any(bool(x.get(k)) != bool(y.get(k)) or (k.startswith('motor') and x.get(k) != y.get(k)) for k, q in TOYS.items()
               if any(math.dist(c[:2], p[:2]) < NEAR for c in q))


def compare(spec_path, out, refs, news):
    spec = json.load(open(spec_path, encoding='utf-8'))
    s.set_flippers(spec)
    toys_of(spec)
    os.makedirs(out, exist_ok=True)
    runs = [('tested %d' % (i + 1), balls(f)) for i, f in enumerate(refs)] + [('new %d' % (i + 1), balls(f)) for i, f in enumerate(news)]
    names = [n for n in runs[0][1] if all(n in r[1] for r in runs)]
    lost = sorted({n for r in runs for n in r[1]} - set(names))
    odd, rows, agree, far, diff_game, cover = collections.Counter(), [], [], 0.0, [], collections.Counter()
    for n in names:
        b = [r[1][n] for r in runs]
        cut = {(i, j): split(b[i], b[j]) for i in range(len(b)) for j in range(i + 1, len(b))}
        first = min(v[0] for v in cut.values())
        agree.append(min(first, min(v[1] for v in cut.values())))
        P = [p for p in b[0]['path'] if p[0] <= agree[-1]]
        far += sum(math.dist(p[1:3], q[1:3]) for p, q in zip(P, P[1:]))
        for w in {w for t, w in b[0]['sw'] if t <= agree[-1]}:
            cover[w] += 1
        if first == math.inf:
            continue
        for i in range(len(b)):
            mine = [v for k, v in cut.items() if i in k]
            rest = [v for k, v in cut.items() if i not in k]
            leaves_at = max(v[0] for v in mine)   # it has left every other run by then
            if leaves_at == math.inf or not rest or min(min(v) for v in rest) < leaves_at + LEAD:
                continue
            if any(game_differs(b[i], b[j], leaves_at) for j in range(len(b)) if j != i):
                diff_game.append((n, runs[i][0], leaves_at))
                continue
            odd[runs[i][0]] += 1
            p, q = at(b[i]['path'], leaves_at), at(b[(i + 1) % len(b)]['path'], leaves_at)
            rows.append((runs[i][0], leaves_at, n, p, q))
    new = sum(v for k, v in odd.items() if k.startswith('new'))
    total = sum(odd.values())
    share = len(news) / len(runs)
    p = sum(math.comb(total, k) * share ** k * (1 - share) ** (total - k) for k in range(new, total + 1)) if total else 1.0
    same = p >= 0.01
    agree.sort()
    md = ['# Does it play the same?', '', '**%s**' % ('SAME: the new build leaves the others no more often than the tested table leaves itself' if same else 'DIFFERENT: the new build leaves the others too often'), '',
          '- %d balls placed the same way in %d runs (tested table %d, new build %d)%s' % (len(names), len(runs), len(refs), len(news), '; %d not in every run: %s' % (len(lost), ', '.join(lost[:8])) if lost else ''),
          '- all runs stay within %g units for %.2f s in the middle (shortest %.2f, longest %.2f), %d units of path together' % (TOL, agree[len(agree) // 2], agree[0], agree[-1], far),
          '- one run leaves while the others still agree: %s' % (', '.join('%s %d' % (r[0], odd[r[0]]) for r in runs)),
          '- with nothing changed, the new build is the odd one %d or more times of %d with a chance of %.3f (below 0.01 = different)' % (new, total, p),
          '- a toy beside the ball stood another way (crypt door, house blade, stairs, trunk lid, garage post, control gate): %d balls, not counted' % len(diff_game),
          '- switches closed while all still agreed: %s' % ' '.join('%s (%d)' % (k, v) for k, v in sorted(cover.items(), key=lambda kv: str(kv[0]).zfill(4)))]
    if rows:
        md += ['', '| Odd one | After | Ball | It is at | The others are at |', '|:--|--:|:--|:--|:--|'] + [
            '| %s | %.2f s | %s | %s | %s |' % (r, t, n, '-' if a is None else '%d,%d height %d' % a, '-' if c is None else '%d,%d height %d' % c) for r, t, n, a, c in sorted(rows, key=lambda r: (not r[0].startswith('new'), r[1]))]
    open(os.path.join(out, 'same-play.md'), 'w', encoding='utf-8').write('\n'.join(md) + '\n')
    json.dump({'same': same, 'balls': len(names), 'odd': dict(odd), 'p': p, 'agree_middle_s': agree[len(agree) // 2], 'path': far, 'rows': [[r, t, n] for r, t, n, *_ in rows]},
              open(os.path.join(out, 'same-play.json'), 'w', encoding='utf-8'), indent=1)
    print('\n'.join(md))
    if '--list' in sys.argv:   # the balls where the new build was the odd one, for the second round: a real difference comes back in every run
        src = {l.split(':')[0]: l.strip() for l in open(opt('--list', ''), encoding='utf-8') if l.strip()}
        again = [src[n.split(' #')[0]] for r, t, n, *_ in rows if r.startswith('new') and t < CAP and n.split(' #')[0] in src]
        open(os.path.join(out, 'again.txt'), 'w', encoding='utf-8').write('\n'.join(again) + '\n')
        print('again.txt: %d balls' % len(again))
    return 0 if same else 1


CAP = 3.0      # s: how long two balls stay together after that says nothing more


def again(spec_path, out, refs, news):
    """The second round, ball by ball over independent runs of both builds (a run can settle on one of two paths and repeat it three times, so
    repeats inside one run count for little: rs47). For each ball: how long do two runs of the same build stay together, how long two of different
    builds? If the builds are alike, the names could be swapped: every way to deal the runs into two groups of these sizes is tried, and the real
    one must be the most divided of all, by 0.2 s at least. One such ball is a real difference, and it says where."""
    spec = json.load(open(spec_path, encoding='utf-8'))
    s.set_flippers(spec)
    toys_of(spec)
    runs = [balls(f) for f in refs + news]
    nr = len(refs)
    md, real = ['', '## The odd balls again: %d runs of the tested table, %d of the new build' % (nr, len(news)), '',
                '| Ball | Same build together for | Across the builds | More divided dealings | It parts at | Verdict |', '|:--|--:|--:|--:|:--|:--|'], 0
    names = sorted(set.intersection(*[{k.split(' #')[0] for k in r} for r in runs[1:]]) if len(runs) > 1 else [])
    for n in names:
        b = [next((r[k] for k in r if k.split(' #')[0] == n), None) for r in runs]
        if None in b:
            continue
        N = range(len(b))
        T = {(i, j): min(CAP, *split(b[i], b[j])) for i in N for j in N if i < j}
        mean = lambda v: sum(v) / len(v) if v else 0.0

        def gap(g):
            return mean([v for (i, j), v in T.items() if (i in g) == (j in g)]) - mean([v for (i, j), v in T.items() if (i in g) != (j in g)])
        mine = frozenset(range(nr))
        deals = {frozenset(c) for c in itertools.combinations(N, nr)}
        if 2 * nr == len(b):   # equal groups: each dealing twice
            deals = {min(d, frozenset(N) - d, key=sorted) for d in deals}
            mine = min(mine, frozenset(N) - mine, key=sorted)
        more = sum(gap(d) >= gap(mine) - 1e-9 for d in deals if d != mine)
        cross = sorted(v for (i, j), v in T.items() if (i < nr) != (j < nr))[-1]
        toy = sum(game_differs(b[i], b[j], T[i, j]) for i, j in T if (i < nr) != (j < nr)) * 2 > sum((i < nr) != (j < nr) for i, j in T)
        bad = more == 0 and gap(mine) >= 0.2 and not toy
        real += bad
        where = at(b[-1]['path'], min(v for (i, j), v in T.items() if (i < nr) != (j < nr)))
        md.append('| %s | %.2f s | %.2f s | %d of %d | %s | %s |' % (n, mean([v for (i, j), v in T.items() if (i < nr) == (j < nr)]), mean([v for (i, j), v in T.items() if (i < nr) != (j < nr)]),
                  more, len(deals) - 1, '%d,%d height %d' % where if where else '-', '**a real difference**' if bad else 'a toy stood another way' if more == 0 and toy else 'chance'))
    md += ['', '**%s**' % ('DIFFERENT: %d balls really run another way' % real if real else 'SAME: no ball tells the two builds apart')]
    open(os.path.join(out, 'same-play.md'), 'a', encoding='utf-8').write('\n'.join(md) + '\n')
    print('\n'.join(md))
    return 1 if real else 0


if __name__ == '__main__':
    if sys.argv[1] == 'make':
        make(sys.argv[2], sys.argv[3])
    else:
        v = sys.argv[4:]
        i, j = v.index('--ref'), v.index('--new')
        end = next((k for k in range(j + 1, len(v)) if v[k].startswith('--')), len(v))
        sys.exit((again if sys.argv[1] == 'again' else compare)(sys.argv[2], sys.argv[3], v[i + 1:j], v[j + 1:end]))
