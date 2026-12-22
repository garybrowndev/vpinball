"""Draw the ball paths an AUTOTEST run logged (templates/autotest.vbs, TrackTimer) and list what each one did.

    python -X utf8 plot_tracks.py <vpinball.log[;more.log]> <background.png> <out stem> [spec.json]

With spec.json, every shot that lists `expect` switches gets PASS or FAIL (missing switches named), and the script
exits 1 on any FAIL. A shot's result must be checked, not read by eye: in M3 r15-r20 the right loop shot never closed
83 and that went unnoticed until Gary played it.

background: a playfield picture at 1 px per VPX unit (the rectified photo, review/photo/le.png, or the figure).
Writes <stem>_shots.png, <stem>_flipL.png, <stem>_flipR.png (one colour per path, start dot, end cross, label) and
prints one line per path: where it started and ended, its highest point (lowest y), and the switches it closed.
Hops ("HOP h at x,y from x,y", the whole run): <stem>_hops.png (take-off -> peak, circle size = height) and a list.
Repeated items (a shot run 3 times): each run must PASS and must not STALL; a summary says per item whether its runs
closed the same switches (consistent) or not. RESCUE lines (balls caught before a drain) are counted.
Only the last run in the log counts: a log can hold several runs (each starts with 'AT 0.00s start').
"""
import json, math
import os
import re
import sys

from PIL import Image, ImageDraw

import shot_ways
import table_places as places

LANE_Y = {'y': 1900}   # below this a ball waits on the plunger: from the spec's own plunger, set by main
AT =re.compile(r"AT ([\d,]+\.\d+)s (.*?)'?\s*$")   # VBScript writes 1,033.52 past 999 s: [\d,] (r74: every line after 999 s was dropped)
COLORS = [(230, 25, 75), (60, 180, 75), (0, 130, 200), (245, 130, 48), (145, 30, 180), (70, 240, 240),
          (240, 50, 230), (210, 245, 60), (250, 190, 212), (0, 128, 128), (170, 110, 40), (128, 0, 0)]


CUPS = []   # 'CUP <name>: ...' lines: how long each ball stayed in the cup at a ramp's end
TRAPPED = []   # 'TRAPPED x,y for n s' lines from every log
SCRIPT_ERRORS = {}   # 'Runtime error ...' text -> count, every log
SMOOTH = {}    # shot -> y above which its path must be free of hard bounces (shots with smooth: true)
ANY = {}       # shot -> switches of which at least one must close (expect_any)

def parse(log):
    lines = open(log, encoding='utf-8', errors='replace').read().splitlines()
    start = max((i for i, l in enumerate(lines) if 'AT 0.00s start' in l or 'AT 0.0s start' in l), default=0)
    state = {}
    tracks, cur, cradle = [], None, {}
    hops = []
    rescues = []
    gates = {}
    for l in lines[start:]:
        for kind in ('Runtime error', 'Compile error'):   # a script error fails the run (lesson 54: BldExitCheck errored on every call, unseen; r81: a broken script stops the harness)
            if kind in l:
                e = kind + l.split(kind, 1)[1]
                SCRIPT_ERRORS[e.strip()] = SCRIPT_ERRORS.get(e.strip(), 0) + 1
        m = AT.search(l)
        if not m:
            continue
        msg = m.group(2)
        gm = re.match(r'coil (\d+) \S+ open (True|False)', msg)   # a gate the game opens (coil 19): its state while a ball is tracked
        if gm:
            gates[gm.group(1)] = gm.group(2) == 'True'
            if cur is not None:
                cur['gate'].append((float(m.group(1).replace(',', '')), gm.group(1), gates[gm.group(1)]))
        hm = re.match(r'HOP (\d+) at (-?\d+),(-?\d+) from (-?\d+),(-?\d+)', msg)
        if hm:
            hops.append(tuple(int(x) for x in hm.groups()))
        sc = shot_ways.state_change(msg)
        if sc:
            state[sc[0]] = sc[1]
            if cur is not None and sc[1] is True:
                cur['on'].add(sc[0])
        if msg.startswith('track on '):
            cur = {'name': msg[9:], 'pts': [], 'sw': [], 'cradle': cradle.pop('last', None), 'swt': {},
                   'gate': [(0, k, v) for k, v in gates.items()],
                   'on': {k for k, v in state.items() if v is True}}   # coils the game holds: a launch's right way depends on its gate
        elif msg.startswith('track off ') and cur:
            # a ball the game served at the end of the run and nobody launched is not a failed launch (r88 run2, 864.6 s)
            if cur['name'] == 'launch' and not cur.get('fired') and min((y for _, y in cur['pts']), default=0) > LANE_Y['y']:
                print('launch: a ball was served and never launched (no launch button, no plunger coil): not counted')
            else:
                tracks.append(cur)
            cur = None
        elif msg.startswith('cradle '):
            cradle['last'] = msg[7:]
        elif msg.startswith(('TRAPPED', 'NOT BACK', 'EXIT BLOCKED', 'STUCK')):   # trapped balls, balls that never came back, lock exits that kept their ball   # a ball moving but confined to one spot for 8 s (autotest.vbs, lesson 42)
            TRAPPED.append(msg)
        elif msg.startswith('HANGS'):   # longer in a ramp's cup than spec test.cup_max_s: the table's fault, named as such
            TRAPPED.append(msg)
            if cur is not None:
                cur['hang'] = msg
        elif msg.startswith('CUP '):
            CUPS.append(msg)
        elif msg.startswith('STALL') and cur is not None:
            cur['stall'] = msg
        elif msg.startswith('RESCUE'):
            rescues.append(msg)
            if cur is not None:
                cur['rescued'] = True
        elif cur is not None:
            if msg.startswith('Launch (') or re.match(r'coil \d+ auto plunger', msg) or 'lunger pulled' in msg:
                cur['fired'] = True
            t = re.match(r'TR (-?\d+),(-?\d+)(?:,(-?[\d.]+))?', msg)
            if t:
                cur['pts'].append((int(t.group(1)), int(t.group(2))))
                cur.setdefault('tp', []).append((float(m.group(1).replace(',', '')), int(t.group(1)), int(t.group(2))))
                if t.group(3):
                    h = float(t.group(3))
                    if h > cur.get('hmax', (-1,))[0]:
                        cur['hmax'] = (h, int(t.group(1)), int(t.group(2)))
            else:
                s = re.match(r'sw (\d+)', msg)
                if s and s.group(1) not in cur['sw']:
                    cur['sw'].append(s.group(1)); cur['swt'][s.group(1)] = float(m.group(1).replace(',', ''))
    return tracks, hops, rescues


def lock_releases(log, lw):
    """Every time the post drops on locked balls (spec test.lock_watch): (balls locked and by which shot, how many came out, seconds)."""
    locked, out = {}, []
    for l in open(log, encoding='utf-8', errors='replace'):
        m = AT.search(l)
        if not m:
            continue
        t, msg = float(m.group(1).replace(',', '')), m.group(2)
        k = re.match(r'LOCK %s in: ball (\d+) at \S+ after (.*) \(' % lw['name'], msg)
        if k:
            locked[k.group(1)] = k.group(2)
        k = re.match(r'LOCK %s (out|left another way): ball (\d+)' % lw['name'], msg)
        if k:
            how = locked.pop(k.group(2), None)
            if k.group(1) == 'out' and out and k.group(2) in out[-1]['balls'] and t - out[-1]['drop'] < 5:
                out[-1]['out'].append((k.group(2), round(t - out[-1]['t'], 2)))
        if re.match(r'coil %d \S+ True' % lw['coil'], msg) and locked:
            # the game drops the post once per ball, 2.6 s apart (r112gv): the same release while balls of it are still locked
            if out and t - out[-1]['drop'] < 5 and set(locked) <= set(out[-1]['balls']) - {b for b, _ in out[-1]['out']}:
                out[-1]['drop'] = t; out[-1]['drops'] += 1
            else:
                out.append({'t': t, 'drop': t, 'drops': 1, 'balls': dict(locked), 'out': []})
    return out


def path_speeds(t, limit=70):
    """'x,y:speed' along one path; a step that loses over 15% of the speed is marked '!' (the ball hit something there)."""
    out, last = [], 0
    for a, b in zip(t.get('tp', []), t.get('tp', [])[1:]):
        if b[0] <= a[0]:
            continue
        v = math.hypot(b[1] - a[1], b[2] - a[2]) / (b[0] - a[0]) / 100
        out.append('%d,%d:%.0f%s' % (a[1], a[2], v, '!' if last > 5 and v < 0.85 * last else ''))
        last = v
    return out[:limit] + (['... %d more' % (len(out) - limit)] if len(out) > limit else [])


def draw(tracks, bg, path):
    im = Image.open(bg).convert('RGB')
    im = Image.blend(im, Image.new('RGB', im.size, 'white'), 0.45)
    d = ImageDraw.Draw(im)
    for k, t in enumerate(tracks):
        c = COLORS[k % len(COLORS)]
        if len(t['pts']) > 1:
            d.line(t['pts'], fill=c, width=4)
        if t['pts']:
            (x0, y0), (x1, y1) = t['pts'][0], t['pts'][-1]
            d.ellipse([x0 - 8, y0 - 8, x0 + 8, y0 + 8], outline=c, width=3)
            d.line([x1 - 9, y1 - 9, x1 + 9, y1 + 9], fill=c, width=4)
            d.line([x1 - 9, y1 + 9, x1 + 9, y1 - 9], fill=c, width=4)
            top = min(t['pts'], key=lambda q: q[1])
            d.text((top[0] + 10, top[1] - 6), t['name'].split(':', 1)[1], fill=c)
    im.save(path)


def main(log, bg, stem, spec=None):
    tracks, hops, rescues = [], [], []
    if spec:
        LANE_Y['y'] = places.places(json.load(open(spec, encoding='utf-8')))['LANE_Y']
    for one in log.split(';'):   # several parallel runs: their logs joined with ';'
        t, h, r = parse(one)
        tracks += t; hops += h; rescues += r
    expect, reach, launch = {}, {}, None
    if spec:
        expect = {'shot:' + s['name']: [str(x) for x in s['expect']] for s in json.load(open(spec, encoding='utf-8')).get('shots', []) if s.get('expect')}
        # expect_any: the shot passes if it closes at least one of these (the garage: the lock 39-41, or through to the orbit 32)
        for s_ in json.load(open(spec, encoding='utf-8')).get('shots', []):
            if s_.get('smooth'):
                SMOOTH['shot:' + s_['name']] = s_.get('smooth_until_y', 1000)
        anyx = {'shot:' + s['name']: [str(x) for x in s['expect_any']] for s in json.load(open(spec, encoding='utf-8')).get('shots', []) if s.get('expect_any')}
        for k, v in anyx.items():
            expect.setdefault(k, []); ANY[k] = v
        reach = {'shot:' + s['name']: s['reach_y'] for s in json.load(open(spec, encoding='utf-8')).get('shots', []) if s.get('reach_y') is not None}
        # plunges with required switches (a full plunge must reach the left orbit: #47)
        pexp = json.load(open(spec, encoding='utf-8')).get('plunge_tests', {}).get('expect', {})
        expect.update({'plunge:' + ms: [str(x) for x in sw] for ms, sw in pexp.items()})
        for ms, sw in json.load(open(spec, encoding='utf-8')).get('plunge_tests', {}).get('expect_any', {}).items():   # the top lanes: 63 or 64
            expect.setdefault('plunge:' + ms, []); ANY['plunge:' + ms] = [str(x) for x in sw]
        sks = json.load(open(spec, encoding='utf-8')).get('test', {}).get('skill_switch')
        if sks:   # the skill shot: the plunged ball's first switch is that top lane
            expect['skill:%d' % sks] = [str(sks)]
        le = json.load(open(spec, encoding='utf-8')).get('test', {}).get('launch_expect')
        launch = json.load(open(spec, encoding='utf-8')).get('test', {}).get('launch_ways')   # what is right depends on whether the game opened the gate (rules.md D5)
        if launch:
            expect['launch'] = []
        elif le:   # every ball the game launched itself must reach these (the skill-shot gate path)
            expect['launch'] = [str(x) for x in le]
        cases = json.load(open(spec, encoding='utf-8')).get('scenario', {})   # Play-Test -Scenario: item name -> its switches ([] = just run it)
        expect.update({k: [str(x) for x in (v or [])] for k, v in cases.items()})
    groups = {'shots': [t for t in tracks if t['name'].startswith('shot:')]}
    for k in sorted({t['name'][5] for t in tracks if t['name'].startswith('flip:')}):   # one picture per flipper: L, R, and U ... for more
        groups['flip' + k] = [t for t in tracks if t['name'].startswith('flip:' + k)]
    for g, ts in groups.items():
        if ts:
            draw(ts, bg, '%s_%s.png' % (stem, g))
    for t in tracks:
        p = t['pts']
        if not p:
            print('%-16s no movement logged' % t['name'])
            continue
        top = min(p, key=lambda q: q[1])
        hm = t.get('hmax')
        print('%-16s start %4d,%-4d end %4d,%-4d highest %4d,%-4d switches %s%s%s' % (
            t['name'], p[0][0], p[0][1], p[-1][0], p[-1][1], top[0], top[1], ' '.join(t['sw']) or '-',
            ('  max height %.1f at %d,%d' % hm) if hm and hm[0] > 0.5 else '',
            ('   (cradle: %s)' % t['cradle']) if t['cradle'] else ''))
        if spec and t['name'] in cases:   # the path of a scenario, with the speed (VPX units per 10 ms) between points
            print('    ' + ' '.join(path_speeds(t)))
    if spec:
        # a ball riding a ramp is high, not hopping: drop hops that take off within a ramp's footprint (its centreline
        # plus half its widest width and 30 units, so the climb onto the flap counts too)
        def seg_d(px, py, a, b):
            ax, ay, bx, by = a[0], a[1], b[0], b[1]
            L = (bx - ax) ** 2 + (by - ay) ** 2
            t = 0 if L == 0 else max(0, min(1, ((px - ax) * (bx - ax) + (py - ay) * (by - ay)) / L))
            return ((px - ax - t * (bx - ax)) ** 2 + (py - ay - t * (by - ay)) ** 2) ** 0.5
        ramps = [(r['points'], max(r.get('width_bottom', 80), r.get('width_top', 80)) / 2 + 30)
                 for r in json.load(open(spec, encoding='utf-8'))['parts'] if r['type'] == 'ramp']
        on = lambda x, y: any(min(seg_d(x, y, p[i], p[i + 1]) for i in range(len(p) - 1)) <= w for p, w in ramps)
        n0 = len(hops)
        hops = [h for h in hops if not on(h[3], h[4])]
        if n0 != len(hops):
            print('%d high points on ramps (not hops)' % (n0 - len(hops)))
    if hops:
        im = Image.open(bg).convert('RGB')
        im = Image.blend(im, Image.new('RGB', im.size, 'white'), 0.45)
        d = ImageDraw.Draw(im)
        for h, x, y, fx, fy in hops:
            c = (230, 25, 75) if h >= 25 else (245, 130, 48)
            d.line([(fx, fy), (x, y)], fill=c, width=3)
            r = 6 + h // 3
            d.ellipse([x - r, y - r, x + r, y + r], outline=c, width=3)
            d.text((x + r + 2, y - 6), str(h), fill=c)
        im.save('%s_hops.png' % stem)
    print('%d hops over 10 units' % len(hops))
    for h, x, y, fx, fy in sorted(hops, reverse=True)[:15]:
        print('  HOP %3d at %4d,%-4d from %4d,%d' % (h, x, y, fx, fy))
    fails = 0
    listed, up = None, os.path.dirname(os.path.abspath(log.split(';')[0]))   # this build's items (gen_table's test-items.json, above the run folders)
    for _ in range(4):
        if os.path.exists(os.path.join(up, 'test-items.json')):
            ti = json.load(open(os.path.join(up, 'test-items.json'), encoding='utf-8')); listed = set(ti['items'])   # item name -> its sentence
            break
        up = os.path.dirname(up)
    # flipper_shots.checks: a flipper shot that gets into a lane must finish it. {"side": "L", "at_pct": [80, 82], "enters":
    # [81, 83], "expect": [32]}: every such shot whose first switches are 81 then 83 must close 32 without a hard bounce, and
    # at least one must get in. A shot that hits a target instead says nothing about the lane, so it is only counted.
    for c in (json.load(open(spec, encoding='utf-8')).get('flipper_shots', {}).get('checks', []) if spec else []):
        names = ['flip:%s:%d' % (c['side'], q) for q in c['at_pct']]
        runs = [t for t in tracks if t['name'] in names]
        if not runs:
            print('NOT RUN flipper check %s' % c['name']); fails += 1; continue
        ent = [str(x) for x in c['enters']]
        inside = [t for t in runs if [w for i, w in enumerate(t['sw']) if w not in t['sw'][:i]][:len(ent)] == ent]
        ok = shut_n = 0
        for t in inside:
            want, any_, state = c.get('expect', []), c.get('expect_any'), ''
            gr = c.get('gate_by_rom')   # the game decides: was its gate open 0.2 s after `after`, when the ball gets there?
            if gr:
                at = t['swt'].get(str(gr['after']), 0) + 0.2
                shut = not ([v for q, k, v in t['gate'] if k == str(gr['coil']) and q <= at] or [False])[-1]
                state = ', gate %s' % ('shut' if shut else 'open'); shut_n += shut
                want, any_ = ([], gr['shut_any']) if shut else (gr['open'], None)
            miss = [str(w) for w in want if str(w) not in t['sw']]
            if any_ and not any(str(w) in t['sw'] for w in any_):
                miss.append('any of ' + ' '.join(map(str, any_)))
            ml = c.get('max_step_loss')   # no single 20 ms step on the way up the lane may lose more than this (a hit on a corner)
            if ml:
                tp = t.get('tp', []); v = []
                for a, b in zip(tp, tp[1:]):
                    if 0 < b[0] - a[0] <= 0.05:
                        v.append((math.hypot(b[1] - a[1], b[2] - a[2]) / (b[0] - a[0]) / 100, b[1], b[2]))
                    if v and b[2] < ml['y'][0]:
                        break   # only the way up
                # the step that contains a bounce measures the chord, not the speed: r90se, 34 -> 24 -> 30 on a wall the ball only
                # grazed; and a frame that hangs logs a step of almost nothing (r90se, 28 -> 1 -> 19 -> 27 with no hit). A real
                # loss stays, so the speed after a step is the best of it and the next two
                for k, ((v0, _, y0), (v1, x, y)) in enumerate(zip(v, v[1:])):
                    v1 = max(q[0] for q in v[k + 1:k + 4])
                    if v0 > 8 and v1 < (1 - ml['pct'] / 100.0) * v0 and ml['y'][0] <= y <= ml['y'][1] and y0 <= ml['y'][1]:
                        miss.append('a hit at %d,%d (speed %.0f -> %.0f)' % (x, y, v0, v1)); break
            ok += not miss
            print('%s %s (%s%s): %s' % ('FAIL' if miss else 'PASS', c['name'], t['name'], state, 'missing ' + ', '.join(miss) if miss else 'closed ' + ' '.join(w for i, w in enumerate(t['sw']) if w not in t['sw'][:i])))
        print('%s %s: %d of %d shots got in, %d of those went all the way' % ('PASS' if inside and ok == len(inside) else 'FAIL', c['name'], len(inside), len(runs), ok))
        if c.get('gate_by_rom'):
            print('     %s: the gate was shut for %d of the %d that got in' % (c['name'], shut_n, len(inside)))
        fails += max(1, len(inside) - ok) if not inside or ok < len(inside) else 0
    for name, want in expect.items():
        runs = [t for t in tracks if t['name'] == name]
        if not runs:
            physics = listed and ti.get('physics', any(n.startswith('phys:') for n in listed))   # a -Physics build has no skill shot either
            if listed is None or name in listed or not name.startswith(('shot:', 'plunge:') + (('skill:',) if physics else ())):   # a build with only some items (test.only, -Physics)
                print('NOT RUN %s' % name); fails += 1
            continue
        for k, t in enumerate(runs):
            miss, shown = [w for w in want if w not in t['sw']], ' '.join(want)
            if name in ANY and not any(w in t['sw'] for w in ANY[name]):
                miss.append('none of ' + ' '.join(ANY[name]))
            if name == 'launch' and launch:
                way, _, _, gone = shot_ways.follow([int(x) for x in t['sw']], {'ways': launch}, {int(k[5:]) for k in t['on'] if k.startswith('coil ')})
                shown = '%s: %s' % (way['name'], shot_ways.text(way['made']))
                if gone is not None:
                    miss.append(' or '.join(map(str, shot_ways.one_of(gone))))
            top = min((q[1] for q in t['pts']), default=99999)
            if name in reach and top > reach[name]:   # a shot can also require its path to get this far up the table
                miss.append('path never above y %d (highest y %d)' % (reach[name], top))
            if name in SMOOTH:   # a guided path (an orbit) must not bounce: no step that loses 40% of the speed (M6.8)
                tp = t.get('tp', []); v = []
                for a, b in zip(tp, tp[1:]):
                    dt = b[0] - a[0]
                    if dt > 0:
                        v.append((math.hypot(b[1] - a[1], b[2] - a[2]) / dt / 1000, b[1], b[2]))
                for (v0, _, _), (v1, x, y) in zip(v, v[1:]):
                    if v0 > 0.5 and v1 < 0.6 * v0 and y < SMOOTH[name]:
                        miss.append('hard bounce at %d,%d (speed %.1f -> %.1f)' % (x, y, v0, v1)); break
            if 'hang' in t:   # its switch came late or never because of that: one fault, by its name
                miss = []
            bad = bool(miss) or 'stall' in t or 'hang' in t
            print('%s %s run %d: expect %s%s%s' % ('FAIL' if bad else 'PASS', name, k + 1, shown,
                  ('  missing ' + ' '.join(miss)) if miss else '', '  ' + t['hang'] if 'hang' in t else '  ' + t['stall'] if 'stall' in t else ''))
            fails += bad
    lw = json.load(open(spec, encoding='utf-8')).get('test', {}).get('lock_watch') if spec else None
    for one in log.split(';') if lw else []:   # a full lock must empty: every ball out through its lane
        for r in lock_releases(one, lw):
            full, all_out = len(r['balls']) >= lw['balls'], len(r['out']) == len(r['balls'])
            print('%s %s lock release at %.1f s: %d locked (by %s), %d out%s, %d drop(s) of the post' % ('     ' if not full else 'PASS' if all_out else 'FAIL', lw['name'], r['t'],
                  len(r['balls']), ', '.join(r['balls'].values()), len(r['out']), ' within %.1f s' % r['out'][-1][1] if r['out'] else '', r['drops']))
            fails += full and not all_out
    # repeats: did each item's runs do the same thing?
    by = {}
    for t in tracks:
        by.setdefault(t['name'], []).append(t)
    print('consistency (same first switch on every run; later switches, e.g. pops, may differ):')
    for name, ts in by.items():
        if len(ts) > 1:
            sets = [' '.join(sorted(t['sw'], key=int)) or '-' for t in ts]
            firsts = [t['sw'][0] if t['sw'] else '-' for t in ts]   # the shot itself: what the ball reached first
            same = len(set(firsts)) == 1
            stalls = sum('stall' in t for t in ts)
            print('  %-8s %-18s first hit %-18s all: %s%s' % ('same' if same else 'VARIES', name, ' '.join(firsts), ' | '.join(sets), ('  STALL x%d' % stalls) if stalls else ''))
    for msg in CUPS:
        print('  ' + msg)
    for msg in TRAPPED:   # any ball stuck bouncing in one place is a failure, whichever item it came from
        print('FAIL ' + msg)
    fails += len(TRAPPED)
    for msg, n in sorted(SCRIPT_ERRORS.items()):
        print('FAIL script error x%d: %s' % (n, msg))
    fails += len(SCRIPT_ERRORS)
    print('%d balls caught before a drain (RESCUE)' % len(rescues))
    print('%d paths' % len(tracks))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:5]))
