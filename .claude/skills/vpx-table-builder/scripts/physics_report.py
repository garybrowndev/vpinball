"""Physics test report: VPW physics on against off, from the PHYS lines of a -Physics test build's runs.

    python -X utf8 physics_report.py <build folder> <tag on> <tag off> [out.md]
    python -X utf8 physics_report.py --items <build>/<tag>     (a scenario's items: PASS / FAIL each; Play-Test runs this)

A tag may be several joined with +, later ones winning for the items they ran: "physon1+../r97pp/tapon1" is the full run
with its tap items taken from a rerun of those items alone (Play-Test -Scenario), which may be another build's.

Reads <build>/<tag>/run*/at.log (Play-Test -Tag <tag> -Vpw on|off), <build>/physics-items.json (written by gen_table.py
--physics: each bounce item's part class and the VPW rubber curve) and <build>/pack/parts/<part>.json (the physics VPX
uses). Prints a markdown report (summary first), writes it to out.md (default <build>/physics-report.md), exit 1 if a
check fails.

Checks (m7-physics-plan.md section 3):
  3.2 bounce  COR = speed out / speed in, on the first ms after the hit. Posts and sleeves show the whole 3D speed, because
              VPW's dampener scales the whole velocity and TargetBouncer turns part of it into height; bands, walls and
              targets show the speed along the part's normal, which is what VPX's elasticity acts on. Checked, within 0.05:
              VPW on: posts against the VPW curve, sleeves against 0.85 x the curve. Every other class, and everything with
              VPW off: the speed along the normal against VPX's own e / (1 + falloff * v / 18.53)
              (src/physics/collide.h:65) with the part's values in the pack.
              The dampener's calls are counted (damp=): at least one per post or sleeve hit with VPW on, none with it off.
              A hit more than 12 units from the expected contact fails: the ball hit something else.
  3.3 swing   ms to half way and to the end angle, on and off (report). With VPW on the bat then goes 3 degrees further
              (FlipperTricks) before it settles at the end angle.
  3.4 shots   exit angle and speed per contact point (pct along the bat): mean and spread (report; (!) = spread > 2 deg).
              A shot fired more than 5 % from the wanted point is left out and counted.
  3.5 cradle  a ball dropped onto the held bat must come to rest (speed < 0.2 for 500 ms). Bounces and time: report. VPW on
              bounces a slow ball MORE: FlippersD's curve is 1.1 / 0.99 / 0.99 and Dampenf applies it to a ball leaving the
              bat at under 3.75 (vpw-physics.vbs), so m7-physics-plan.md's "VPW should cut both" was wrong.
      inlane  a ball down the inlane onto the held bat: kept, crossed to the other bat, or down between them (report).
  3.6 catch   VPW on: a ball that lands 0-8 ms after FlipperTricks saw the bat at its end (ct=, CheckLiveCatch's own
              CatchTime), more than 30 from the pivot, is stopped (speed out < 30 % of in). VPW off: fewer than half are (a
              bat bounces off its own stop for a few ms, hitflipper.cpp:404, and a ball that meets it then can stop dead).
  3.7 tap     pass / lane / stay / lost per tap length (report). pass = straight to the other bat; lane = it got there by a lane, off a slingshot or
              late (way= the switches on its way, fly= ms). Logs from before 2026-12-22 have no "lane": their "pass" is only where the ball ended.
  3.9 latency ms from the flipper key to the coil and from release to coil off (report).
Any "result=miss" / "noball" / "nocradle" line, a PHYS line whose vpw= is not the tag's side, a listed physics item with
no line, or a script error in a log fails the report.
"""
import collections
import glob
import json
import math
import os
import re
import statistics
import sys

LINE = re.compile(r'^.*?AT ([\d.,]+)s PHYS (\w+) (\S+)(.*)$')   # times past 999 s read 1,033.52 (lesson 47)
KV = re.compile(r'(\w+)=([^\s\']+)')   # Debug.Print's line ends in a quote: r87ph's vpw=on' was read as "on'"
RUBBER = ('post', 'sleeve', 'pegs')    # the classes VPW dampens
CLASSES = ('post', 'pegs', 'sleeve', 'band', 'metal', 'plastic', 'wood', 'target')
SIDES = ('on', 'off')


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def nums(rows, key):
    return [v for v in (num(r.get(key)) for r in rows) if v is not None]


def read(build, tags):
    """The PHYS lines of a side's run(s): a later tag replaces the items it ran."""
    rows, errs = [], []
    for tag in tags.split('+'):
        new, e = read_one(build, tag)
        ran = {item_name(r) for r in new}
        rows = [r for r in rows if item_name(r) not in ran] + new
        errs += e
    return rows, errs


def read_one(build, tag):
    rows, errs = [], []
    logs = sorted(glob.glob(os.path.join(build, tag, 'run*', 'at.log')))
    if not logs:
        raise SystemExit('no logs in %s' % os.path.join(build, tag))
    for lg in logs:
        with open(lg, encoding='utf-8', errors='replace') as f:
            for line in f:
                if re.search(r'Runtime error|Syntax error|Compile error', line):
                    errs.append('%s: %s' % (os.path.relpath(lg, build), line.strip()[:200]))
                m = LINE.match(line)
                if m:
                    kv = dict(KV.findall(m.group(4)))
                    bare = re.match(r'\s+(-?\d+)\b', m.group(4))
                    kv.update(bare=bare.group(1) if bare else '', kind=m.group(2), who=m.group(3), t=float(m.group(1).replace(',', '')), log=os.path.relpath(lg, build))
                    rows.append(kv)
    return rows, errs


def envelope(curve, v):
    if v <= curve[0][0]:
        return curve[0][1]
    for (x0, y0), (x1, y1) in zip(curve, curve[1:]):
        if v <= x1:
            return y0 + (y1 - y0) * (v - x0) / (x1 - x0)
    return curve[-1][1]


def mean(xs):
    return statistics.mean(xs) if xs else None


def sd(xs):
    return statistics.pstdev(xs) if len(xs) > 1 else 0.0


def f2(v, n=3):
    return '-' if v is None else ('%.*f' % (n, v))


def item_name(r):
    """The test item (test-items.json) a PHYS line came from."""
    arg = {'cor': 'v', 'cradle': 'vy', 'catch': 'off', 'tap': 'ms'}.get(r['kind'])
    if r['kind'] == 'flipexit':
        return 'flip:%s:%s' % (r['who'], r.get('pct'))
    if r['kind'] == 'inlane':
        return 'phys:inlane:%s:%s' % (r['who'], r.get('from'))
    val = r.get(arg) or r['bare']   # "PHYS tap R 80 result=noball" names its value without a key
    return 'phys:%s:%s%s' % (r['kind'], r['who'], ':' + val if val else '')


# what a physics item must do, for a scenario's own verdict (--items): (kind, the PHYS line is good, what good means).
# None = the line says nothing about it (a catch that landed outside the window)
def caught_ok(r):
    ct = num(r.get('ct')) if r.get('vpw') == 'on' else num(r.get('eos_to_hit_ms'))
    if 'vout' not in r or ct is None or not 0 <= ct <= 8 or float(r['dist']) <= 30:
        return None
    return float(r['vout']) < 0.3 * float(r['vin'])


# inlane: on two real machines every ball that came down the inlane onto a held bat went over its tip to the other bat (6 of 6,
# sources 188 and 189); a ball let go just above the bat (g20, g40 ...) is only measured
VERDICTS = {'inlane': (lambda r: None if r.get('from', '').startswith('g') else r.get('result') == 'crossed', 'over the held bat to the other one, as on the real game'),
            'tap': (lambda r: None if r.get('result') == 'pass' and 'way' not in r else r.get('result') == 'pass', 'went straight to the other bat'),   # an old log's pass doesn't say which way
            'cradle': (lambda r: num(r.get('still_ms')) is not None, 'came to rest on the held bat'),
            'catch': (caught_ok, 'stopped, of those that landed 0-8 ms after the bat was up')}


def proof(build, names, vpw):
    """(good, judged) repeats of these physics items over every run of this build folder: the suite's "Ready for Gary" table."""
    good = n = 0
    for tag in sorted({os.path.dirname(os.path.dirname(p)) for p in glob.glob(os.path.join(build, '*', 'run*', 'at.log'))}):
        for r in read_one(*os.path.split(tag))[0]:
            if r['kind'] in VERDICTS and r.get('vpw') == vpw and item_name(r) in names:
                got = VERDICTS[r['kind']][0](r)
                n, good = n + (got is not None), good + bool(got)
    return good, n


def verdicts(run):
    """One line per physics item of one run folder: with VPW on, PASS when every repeat did what VERDICTS says."""
    rows, errs = read_one(*os.path.split(os.path.abspath(run)))
    by, bad = collections.defaultdict(list), len(errs)
    # how long a tap has to be is a question, not a duty: a length the title doesn't ask for (spec suite.ready) is only measured
    try:
        ready = json.load(open(os.path.join(os.path.dirname(os.path.abspath(run)), 'spec.json'), encoding='utf-8'))['suite']['ready']
        taps = {n for it in ready for n in it.get('phys', []) if n.startswith('phys:tap:')}
    except (OSError, KeyError, ValueError):
        taps = set()
    for r in rows:
        if r['kind'] != 'flipexit':
            by[(item_name(r), r.get('vpw'))].append(r)
    for (name, vpw), rs in by.items():
        kind = rs[0]['kind']
        if kind not in VERDICTS:
            print('DONE %s (VPW %s): %d line(s), see physics_report.py' % (name, vpw, len(rs))); continue
        got = [x for x in map(VERDICTS[kind][0], rs) if x is not None]
        ok = bool(got) and all(got)
        word = 'PASS' if ok else 'FAIL'
        if not got and kind in ('inlane', 'tap'):
            ok, word = True, 'MEASURED'
        if kind == 'tap' and taps and name not in taps:
            ok, word = True, 'MEASURED'
        if vpw == 'off':   # the switch only has to turn VPW's catch off (3.6); how the rest plays without VPW is measured, not judged
            ok = kind != 'catch' or (bool(got) and sum(got) * 2 < len(got))
            word = 'MEASURED' if kind != 'catch' else 'PASS (off: most must bounce)' if ok else 'FAIL (off: most must bounce)'
        bad += not ok
        more = '; '.join(' '.join('%s=%s' % (k, r[k]) for k in ('result', 'way', 'fly', 'v_at_bat', 'other_pct', 'at', 'still_ms', 'ct', 'vin', 'vout') if k in r) for r in rs)
        print('%s %s (VPW %s): %d of %d %s   [%s]' % (word, name, vpw, sum(got), len(got), VERDICTS[kind][1], more))
    if not by:
        print('FAIL: no physics lines in %s' % run); bad += 1
    for e in errs:
        print('FAIL script error: %s' % e)
    return 1 if bad else 0


def main(build, tag_on, tag_off=None, out=None):
    if build == '--items':
        return verdicts(tag_on)
    items = json.load(open(os.path.join(build, 'physics-items.json'), encoding='utf-8'))
    listed = list(json.load(open(os.path.join(build, 'test-items.json'), encoding='utf-8'))['items'])   # item name -> its sentence
    curve = items['curve']
    data, fails, summ, body, mistimed = {}, [], [], [], {}
    say = body.append

    def fail(section, text):
        fails.append('%s: %s' % (section, text))

    for label, tag in zip(SIDES, (tag_on, tag_off)):
        rows, errs = read(build, tag)
        # a flipper shot fired with the ball more than 5 % from where it was wanted (the machine fell behind: game time ran on
        # while the ball hardly moved, r93pp fired a 75 % shot at -3 %) says nothing about that contact point
        off_time = [r for r in rows if r['kind'] == 'flipexit' and abs(float(r['at_pct']) - float(r['pct'])) > 5]
        rows = [r for r in rows if r not in off_time]
        mistimed[label] = len(off_time)
        for e in errs:
            fail('script error', e)
        bad = [r for r in rows if r.get('vpw') != label]
        if bad:
            fail('wrong side', '%s: %d PHYS line(s) say vpw=%s, not %s (AT_VPW not applied?)' % (tag, len(bad), bad[0].get('vpw'), label))
        done = {item_name(r) for r in rows}
        lost = sorted({n for n in listed if n.startswith(('phys:', 'flip:'))} - done)
        if lost:
            fail('not run', '%s: %d item(s) have no result: %s' % (tag, len(lost), ', '.join(lost[:12]) + (' ...' if len(lost) > 12 else '')))
        for r in rows:
            if r.get('result') in ('miss', 'noball', 'nocradle'):
                fail(r['kind'], '%s (vpw %s): result=%s at %s (%s)' % (item_name(r), label, r['result'], r.get('at', '?'), r['log']))
        data[label] = rows

    def pick(label, kind, who=None, **eq):
        return [r for r in data[label] if r['kind'] == kind and (who is None or r['who'] == who) and all(num(r.get(k)) == v for k, v in eq.items())]

    def values(kind, who, key):
        return sorted({int(r[key]) for lab in SIDES for r in data[lab] if r['kind'] == kind and r['who'] == who and key in r})

    # 3.2 bounce
    say('## Bounce (COR)')
    say('')
    say('COR = speed out / speed in, on the first ms after the hit: the whole 3D speed for posts and sleeves, the speed along the normal for '
        'bands, walls and targets. "Normal" = the same along the part\'s normal only. Expected: with VPW on, posts the VPW curve and '
        'sleeves 0.85 x it (checked on COR); otherwise VPX\'s own e / (1 + falloff x v / 18.53) (checked on Normal: a rolling ball\'s '
        'spin becomes a short kick along the rubber, which is in the 3D speed and not in the formula). Pass: within 0.05. "Up" = the vertical '
        'speed after the hit (TargetBouncer).')
    say('')
    say('| Part | Class | e / falloff | Speed | VPW | n | Speed in | COR | Normal | Expected | Diff | Up | Check |')
    say('|:--|:--|:--|--:|:--|--:|--:|--:|--:|--:|--:|--:|:--|')
    agg = collections.defaultdict(list)   # (class, speed, label) -> (cor, expected, up, dampener calls, hits)
    for part, meta in items['cor'].items():
        with open(os.path.join(build, 'pack', 'parts', part + '.json'), encoding='utf-8') as f:
            pj = json.load(f)
        e, fo, cls = float(pj.get('elasticity', 0)), float(pj.get('elasticity_falloff', 0)), meta['class']
        k_in, k_out = ('sin', 'sout1') if cls in RUBBER else ('vin', 'vout1')
        for v in values('cor', part, 'v'):
            for label in SIDES:
                good = []
                for r in pick(label, 'cor', part, v=v):
                    if k_out not in r or not float(r[k_in]) > 0:
                        continue
                    hx, hy = map(float, r['hit'].split(','))
                    if math.hypot(hx - meta['contact'][0], hy - meta['contact'][1]) > 12:
                        fail('bounce', '%s v=%d vpw %s: hit at %s, expected %.0f,%.0f, the ball hit something else (%s)' % (part, v, label, r['hit'], *meta['contact'], r['log']))
                    else:
                        good.append(r)
                if not good:
                    continue
                vin = mean(nums(good, k_in))
                cor = mean([float(r[k_out]) / float(r[k_in]) for r in good])
                normal = mean([float(r['vout1']) / float(r['vin']) for r in good])
                exp, got = e / (1 + fo * vin / 18.53), normal
                if label == 'on' and cls in RUBBER:
                    got = cor
                    exp = envelope(curve, vin) * (items.get('sleeve_coef', 0.85) if cls == 'sleeve' else 1)
                calls = sum(int(r.get('damp', 0)) for r in good)
                up = mean([abs(float(r['vz'])) for r in good])
                why = []
                if abs(got - exp) > 0.05:
                    why.append('COR %.3f, expected %.3f' % (got, exp))
                if label == 'on' and cls in RUBBER and any(int(r.get('damp', 0)) < 1 for r in good):
                    why.append('a hit the dampener did not see')
                if (label == 'off' or cls not in RUBBER) and calls:
                    why.append('%d dampener call(s), expected none' % calls)
                for w in why:
                    fail('bounce', '%s (%s) v=%d vpw %s: %s' % (part, cls, v, label, w))
                agg[(cls, v, label)].append((cor, exp, up, calls, len(good)))
                say('| %s | %s | %.3g / %.3g | %d | %s | %d | %s | %s | %s | %s | %+.3f | %s | %s |' % (
                    part, cls, e, fo, v, label, len(good), f2(vin, 2), f2(cor), f2(normal), f2(exp), got - exp, f2(up, 2), '**FAIL**' if why else 'pass'))
    say('')
    bounce = ['| Class | Speed | VPW on | expected | VPW off | expected | Up on / off |', '|:--|--:|--:|--:|--:|--:|--:|']
    for cls in CLASSES:
        for v in sorted({k[1] for k in agg if k[0] == cls}):
            on, off = agg.get((cls, v, 'on'), []), agg.get((cls, v, 'off'), [])
            col = lambda rows, i: mean([x[i] for x in rows])
            bounce.append('| %s | %d | %s | %s | %s | %s | %s / %s |' % (cls, v, f2(col(on, 0)), f2(col(on, 1)), f2(col(off, 0)), f2(col(off, 1)), f2(col(on, 2), 1), f2(col(off, 2), 1)))
    calls = {lab: (sum(x[3] for k, xs in agg.items() if k[0] in RUBBER and k[2] == lab for x in xs), sum(x[4] for k, xs in agg.items() if k[0] in RUBBER and k[2] == lab for x in xs)) for lab in SIDES}
    summ.append(('Dampener calls / post and sleeve hits', '%d / %d' % calls['on'], '%d / %d' % calls['off']))

    # 3.3 swing
    say('## Flipper swing (empty bat)')
    say('')
    say('| Side | VPW | n | ms to half way | ms to end angle | Furthest angle |')
    say('|:--|:--|--:|--:|--:|--:|')
    sw = {}
    for side in 'LR':
        for label in SIDES:
            rs = pick(label, 'swing', side)
            ends = [x for x in nums(rs, 'end_ms') if x >= 0]
            if len(ends) < len(rs):
                fail('swing', '%s vpw %s: the bat never reached its end angle in %d of %d runs' % (side, label, len(rs) - len(ends), len(rs)))
            sw[(side, label)] = mean(ends)
            say('| %s | %s | %d | %s | %s | %s |' % (side, label, len(rs), f2(mean([x for x in nums(rs, 'half_ms') if x >= 0]), 1), f2(mean(ends), 1), f2(mean(nums(rs, 'max')), 2)))
    summ.append(('Flipper swing to the end angle, ms (L / R)', *['%s / %s' % (f2(sw[('L', lab)], 0), f2(sw[('R', lab)], 0)) for lab in SIDES]))
    say('')

    # 3.4 flipper shots
    say('## Flipper shots: exit angle and speed by contact point')
    say('')
    say('Angle: direction of travel as the ball leaves the bat, degrees, 0 = up the table, clockwise. Spread = standard deviation; (!) over 2 degrees. '
        'Left out because the bat fired more than 5 %% from the wanted point: %d with VPW on, %d with it off.' % (mistimed['on'], mistimed['off']))
    say('')
    say('| Side | Pct | VPW on: n | angle | spread | speed | VPW off: n | angle | spread | speed |')
    say('|:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|')
    speeds = {lab: [] for lab in SIDES}
    spreads = {lab: [] for lab in SIDES}
    ends = {}
    for side in 'LR':
        for pct in values('flipexit', side, 'pct'):
            cells = []
            for label in SIDES:
                rs = pick(label, 'flipexit', side, pct=pct)
                an, sp = nums(rs, 'angle'), nums(rs, 'speed')
                speeds[label] += sp
                if len(an) > 1:
                    spreads[label].append(sd(an))
                if an:
                    ends.setdefault((side, label), []).append((pct, mean(an)))
                cells.append('%d | %s | %s%s | %s' % (len(rs), f2(mean(an), 1), f2(sd(an), 2), ' (!)' if sd(an) > 2 else '', f2(mean(sp), 1)))
            say('| %s | %d | %s | %s |' % (side, pct, cells[0], cells[1]))
    say('')
    for side in 'LR':
        summ.append(('Shot angle, %s flipper, first to last contact point' % ('left' if side == 'L' else 'right'),
                     *['%.0f° at %d%% to %.0f° at %d%%' % (e[0][1], e[0][0], e[-1][1], e[-1][0]) if e else '-' for e in (ends.get((side, lab)) for lab in SIDES)]))
    summ.append(('Flipper shot speed, mean / fastest', *['%s / %s' % (f2(mean(speeds[lab]), 1), f2(max(speeds[lab], default=None), 1)) for lab in SIDES]))
    summ.append(('Angle spread of repeated shots, mean degrees', *[f2(mean(spreads[lab]), 1) for lab in SIDES]))

    # 3.5 cradle
    say('## Cradle: a ball dropped onto the held bat')
    say('')
    say('Still = speed under 0.2 for 500 ms. VPW on makes a slow ball bounce more, by design: its flipper curve (FlippersD 1.1 / 0.99 / 0.99) '
        'applies to a ball leaving the bat at under 3.75.')
    say('')
    say('| Side | Drop speed | VPW | n | Bounces | Biggest rebound | ms until still | Tremble |')
    say('|:--|--:|:--|--:|--:|--:|--:|--:|')
    cb, cs = {lab: [] for lab in SIDES}, {lab: [] for lab in SIDES}
    for side in 'LR':
        for vy in values('cradle', side, 'vy'):
            b = {}
            for label in SIDES:
                rs = pick(label, 'cradle', side, vy=vy)
                st = nums(rs, 'still_ms')
                if len(st) < len(rs):
                    fail('cradle', '%s vy=%d vpw %s: the ball never came to rest in %d of %d run(s)' % (side, vy, label, len(rs) - len(st), len(rs)))
                b[label] = mean(nums(rs, 'bounces'))
                cb[label] += nums(rs, 'bounces')
                cs[label] += st
                say('| %s | %d | %s | %d | %s | %s | %s | %s |' % (side, vy, label, len(rs), f2(b[label], 1), f2(mean(nums(rs, 'rebound_max')), 2), f2(mean(st), 0), f2(max(nums(rs, 'tremble'), default=None), 2)))
    summ.append(('Cradle: bounces, ms until still (means)', *['%s, %s' % (f2(mean(cb[lab]), 1), f2(mean(cs[lab]), 0)) for lab in SIDES]))
    say('')
    say('### A ball down the inlane onto the held bat')
    say('')
    say('Slow: from the top of the inlane. Ramp: off the ramp return. Kept: it stayed on the bat.')
    say('')
    say('| Side | From | VPW | n | Speed at the bat | Kept on the bat | Over to the other bat | Down between them |')
    say('|:--|:--|:--|--:|--:|--:|--:|--:|')
    kept = {}
    for side in 'LR':
        for start in ('slow', 'ramp'):
            for label in SIDES:
                rs = [r for r in pick(label, 'inlane', side) if r.get('from') == start]
                k, x = (sum(r.get('result') == what for r in rs) for what in ('kept', 'crossed'))
                kept[(start, label)] = tuple(map(sum, zip(kept.get((start, label), (0, 0)), (x, len(rs)))))
                say('| %s | %s | %s | %d | %s | %d | %d | %d |' % (side, start, label, len(rs), f2(mean(nums(rs, 'v_at_bat')), 1), k, x, sum(r.get('result') in ('drain', 'over') for r in rs)))
    summ.append(('Inlane ball over a held bat to the other one: slow / off the ramp', *['%d of %d / %d of %d' % (kept[('slow', lab)] + kept[('ramp', lab)]) for lab in SIDES]))
    say('')

    # 3.6 live catch
    say('## Live catch')
    say('')
    say('The bat is fired so it is up about `off` ms before the ball lands. ct = CheckLiveCatch\'s own clock: ms from the bat at its end '
        'to the hit ("-": the bat was still moving, so the ball was shot). VPW stops a ball in the first 8 ms, lets it bounce a little up to 16 ms. '
        'With VPW off a bat still bounces off its own stop for a few ms ("Bat speed" not 0), and what a ball does then changes by the ms.')
    say('')
    say('| Side | off ms | VPW | Bat at its end -> hit, ms | ct | Bat speed, deg/ms | Hit speed | Speed in | Speed out | Out / in |')
    say('|:--|--:|:--|--:|--:|--:|--:|--:|--:|--:|')
    caught, window = {'on': 0, 'off': 0}, {'on': 0, 'off': 0}
    for side in 'LR':
        for off in values('catch', side, 'off'):
            for label in SIDES:
                for r in [r for r in pick(label, 'catch', side, off=off) if 'vout' in r]:
                    clock = num(r.get('ct')) if label == 'on' else num(r['eos_to_hit_ms'])
                    vin, vout, dist = float(r['vin']), float(r['vout']), float(r['dist'])
                    ratio = vout / vin if vin > 0 else None
                    if clock is not None and 0 <= clock <= 8 and dist > 30:
                        window[label] += 1
                        if ratio is not None and ratio < 0.3:
                            caught[label] += 1
                        elif label == 'on':
                            fail('live catch', '%s off=%d: hit %g ms after the bat was up and not stopped (%.1f in, %.1f out)' % (side, off, clock, vin, vout))
                    say('| %s | %d | %s | %s | %s | %s | %s | %s | %s | %s |' % (side, off, label, r['eos_to_hit_ms'].replace('none', '-'), r.get('ct', '-').replace('none', '-'),
                                                                                f2(num(r.get('batv')), 2), f2(num(r.get('parm')), 1), f2(vin, 1), f2(vout, 1), f2(ratio, 2)))
    say('')
    if window['on'] == 0:
        fail('live catch', 'no VPW-on ball landed 0-8 ms after the bat was up (change catch_offsets)')
    if window['off'] == 0:
        fail('live catch', 'no VPW-off ball landed 0-8 ms after the bat was up (change catch_offsets)')
    if caught['off'] * 2 >= max(window['off'], 1):
        fail('live catch', 'VPW off stopped %d of %d balls: the off switch does not turn the catch off' % (caught['off'], window['off']))
    summ.append(('Live catch: balls stopped, landing 0-8 ms after the bat is up', *['%d of %d' % (caught[lab], window[lab]) for lab in SIDES]))

    # 3.7 tap pass
    say('## Tap pass: cradled ball, bat let down for N ms')
    say('')
    say('| Side | ms | VPW on: pass / lane / stay / lost | VPW off: pass / lane / stay / lost |')
    say('|:--|--:|:--|:--|')
    tot = {lab: collections.Counter() for lab in SIDES}
    for side in 'LR':
        for ms in values('tap', side, 'ms'):
            cells = []
            for label in SIDES:
                c = collections.Counter(r['result'] for r in pick(label, 'tap', side, ms=ms))
                tot[label] += c
                cells.append('%d / %d / %d / %d' % (c['pass'], c['lane'], c['stay'], c['lost']))
            say('| %s | %d | %s | %s |' % (side, ms, *cells))
    summ.append(('Tap pass: pass / lane / stay / lost', *['%d / %d / %d / %d' % (tot[lab]['pass'], tot[lab]['lane'], tot[lab]['stay'], tot[lab]['lost']) for lab in SIDES]))
    say('')

    # 3.9 latency
    say('## Flipper key to coil (through the game ROM)')
    say('')
    say('| Side | VPW | presses | key -> coil on, ms (mean / min / max) | release -> coil off, ms (mean / min / max) | no coil |')
    say('|:--|:--|--:|:--|:--|--:|')
    three = lambda xs: '%s / %s / %s' % (f2(mean(xs), 1), f2(min(xs, default=None), 0), f2(max(xs, default=None), 0))
    lat = {lab: [] for lab in SIDES}
    for side in 'LR':
        for label in SIDES:
            rs = pick(label, 'lat', side)
            none = sum(1 for r in rs if r['on_ms'] == 'none')
            if none:
                fail('latency', '%s vpw %s: no coil for %d of %d key presses' % (side, label, none, len(rs)))
            lat[label] += nums(rs, 'on_ms')
            say('| %s | %s | %d | %s | %s | %d |' % (side, label, len(rs), three(nums(rs, 'on_ms')), three(nums(rs, 'off_ms')), none))
    summ.append(('Key to coil, ms (mean / min / max)', *[three(lat[lab]) for lab in SIDES]))
    say('')

    head = ['# Physics tests: VPW physics on vs off', '',
            'Build `%s`; runs `%s` (on) and `%s` (off). Generated by `scripts/physics_report.py`.' % (os.path.basename(os.path.normpath(build)), tag_on, tag_off), '',
            '## Summary', '', '| Measure | VPW on | VPW off |', '|:--|:--|:--|']
    head += ['| %s | %s | %s |' % s for s in summ]
    head += ['', 'Bounce (COR) per part class; "expected" is VPW\'s rubber curve for posts and sleeves with VPW on, else VPX\'s formula:', ''] + bounce + ['']
    head += ['## Checks', ''] + (['%d failed:' % len(fails), ''] + ['- ' + x for x in fails] if fails else ['All pass.']) + ['']
    text = '\n'.join(head + body) + '\n'
    out = out or os.path.join(build, 'physics-report.md')
    with open(out, 'w', encoding='utf-8') as f:
        f.write(text)
    print(text)
    print('written:', out)
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:]))
