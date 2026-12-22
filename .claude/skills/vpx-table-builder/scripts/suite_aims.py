"""The suite's aims, measured: which % down the bat makes each shot best, and the shot list set to it.
   python -X utf8 suite_aims.py titles/<id>/spec.json <build folder> [<build folder> ...] [--write]
   python -X utf8 suite_aims.py titles/<id>/spec.json --start titles/<id>/aims-next.json [--write]
First form: every judged try of the builds' suites (the "AIM <shot> try .. pct .." lines of <build>/*/run*/at.log). For each % the tries within 0.5 of
it count together; the best is the one with the highest lower bound (Wilson, 95 %), so 4 of 4 doesn't beat 24 of 32. Second form: aims from elsewhere
(a flipper test), as the place where the next search starts.
Without --write it only prints. With it, suite.shots gets the new `guess` (and `best`, where a shot has one). A shot with a fixed `at` and `at_like`
takes the aim of the shot it names: the same path, tried far more often. Its own tries count for that shot too.
After a change of the flippers: --start, build, suite, suite_aims.py --write, build, suite (that one is for the install). The spec's hash changes,
so never write between the tested build and its install.
"""
import collections
import glob
import json
import math
import os
import re
import sys

TRY = re.compile(r"AIM (.+?) try \d+ \w+ pct (-?[\d.]+) (.*?)'?\s*$")


def low(h, n, z=1.96):
    """Lower end of the 95 % range of a rate (Wilson)."""
    if not n:
        return 0.0
    p = h / n
    return (p + z * z / (2 * n) - z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / (1 + z * z / n)


def tries(builds):
    T = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0]))
    for b in builds:
        for f in glob.glob(os.path.join(b, '*', 'run*', 'at.log')):
            with open(f, encoding='utf-8', errors='replace') as fh:
                for line in fh:
                    m = TRY.search(line)
                    if m and 'bumped' not in m[3]:
                        c = T[m[1]][float(m[2])]
                        c[0] += m[3].endswith('whole')
                        c[1] += 1
    return T


def around(d, p):
    v = [c for q, c in d.items() if abs(q - p) < 0.51]
    return sum(c[0] for c in v), sum(c[1] for c in v)


def span(t, name):
    """Where the text of one shot starts and ends in the spec."""
    a = t.rindex('{', 0, t.index('"name": "%s"' % name, t.index('"suite": {')))
    d = 0
    for k in range(a, len(t)):
        d += {'{': 1, '}': -1}.get(t[k], 0)
        if not d:
            return a, k + 1


def main():
    args = [a for a in sys.argv[1:] if a != '--write']
    spec_path, write = args[0], '--write' in sys.argv
    with open(spec_path, encoding='utf-8', newline='') as f:
        text = f.read()
    shots = json.loads(text)['suite']['shots']
    now = {s['name']: s.get('best', s.get('at', s.get('guess'))) for s in shots}
    new, why = {}, {}
    if '--start' in args:
        with open(args[args.index('--start') + 1], encoding='utf-8') as f:
            new = {k: v for k, v in json.load(f).items() if not k.startswith('_')}
        for k in new:
            if k not in now:
                raise SystemExit('no shot "%s" in the shot list' % k)
            why[k] = 'given'
    else:
        T = tries(args[1:])
        for s in shots:
            if s.get('at_like'):
                for p, c in T.get(s['name'], {}).items():
                    q = T[s['at_like']][p]
                    q[0] += c[0]
                    q[1] += c[1]
        for s in shots:
            d = T.get(s['name'])
            if s.get('at_like') or not d:
                continue
            best = max(sorted(d), key=lambda p: (low(*around(d, p)), -abs(p - now[s['name']])))
            h, n = around(d, best)
            h0, n0 = around(d, now[s['name']])
            why[s['name']] = '%d of %d there, %d of %d at the old one' % (h, n, h0, n0)
            new[s['name']] = best if h and n >= 5 and low(h, n) > low(h0, n0) + 0.03 else now[s['name']]
    for s in shots:
        like = s.get('at_like')
        if like and s['name'] not in new:
            new[s['name']], why[s['name']] = new.get(like, now[like]), 'as ' + like
    print('| Shot | Now | New | Why |\n|:--|--:|--:|:--|')
    for s in shots:
        n = s['name']
        print('| %s | %g | %s | %s |' % (n, now[n], '%g' % new[n] if n in new and new[n] != now[n] else 'same' if n in new else '-', why.get(n, 'no tries')))
        if n in new and new[n] != now[n]:
            lo, hi = s.get('range', [5, 95])
            if not lo <= new[n] <= hi:
                raise SystemExit('%s: %g is outside its range %g to %g' % (n, new[n], lo, hi))
            a, e = span(text, n)
            one = text[a:e]
            for k in ('guess', 'best', 'at'):
                one = re.sub(r'("%s": )-?[\d.]+' % k, lambda m: m[1] + '%g' % new[n], one, count=1)
            text = text[:a] + one + text[e:]
    json.loads(text)
    if write:
        with open(spec_path, 'w', encoding='utf-8', newline='') as f:
            f.write(text)
        print('written: ' + spec_path)


if __name__ == '__main__':
    main()
