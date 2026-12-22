"""The pre-install suite's report (Suite-Test.ps1 -> Play-Test.ps1 -Suite -> this): every shot of the shot map hittable
and feeding back where it should, and a ball dropped anywhere finding its way out.

    python -X utf8 suite_report.py <log[;log...]> <background.png> <out folder> <spec.json> <build folder>

Reads the AUTOTEST logs of a suite run (templates/autotest.vbs, AT_SUITE=1):
  AIM <shot> try <n> <phase> pct <p> fired <f> ms <ms> -> HIT|EARLY|LATE|LOST first <sw> path LEFT|RIGHT <d> [drained]
  AIM <shot> window <lo>-<hi> % (<a>-<b> ms ...), width <w> %, centre <c> %, ...   (or NO WINDOW / ABORTED)
  AIM <shot> repeats <h>/<n> at <c> %
  track on aim:<shot>:<try>:<pct>:<phase> ... TR x,y,z ... sw N ... track off       (the path and switches of each try)
  DROP OK <x,y> -> <where> ... / DROP FAIL <x,y> last <x,y> after <s> s
  suite done (<n> items)
A shot passes when its window was found and enough repeats round the window's centre (suite.min_rate, default half) closed the
shot's `made` switches in that order and ended where `end` says: the same aim scatters, so one miss is not a broken shot. The drop sweep passes when every planned point reported DROP OK.
Writes <out>/report.md (shot | window | n/N made | ends where expected | fails, then the drop failures), report.json
(pass, the build's spec and generator hashes from build-info.json: Install-Cabinet.ps1 checks them), aim_<shot>.png
(every try's path: green hit, blue early, red late; the aim point as a cross), drops.png. Exit 1 on any failure.
"""
import datetime
import json
import math
import os
import re
import sys

from PIL import Image, ImageDraw

import shot_ways as W

AT = re.compile(r"AT ([\d,]+\.\d+)s (.*?)'?\s*$")   # 1,033.52 past 999 s (lesson 47)
TRY = re.compile(r'AIM (.+?) try (\d+) (\w+) pct (-?[\d.]+) fired (-?\d+) ms (-?\d+)(?: balls (\d+))? -> (\w+) first (\S+) path (\S+) (\d+)(?: \(([^)]*)\))?( drained)?')
WIN = re.compile(r'AIM (.+?) window (-?[\d.]+)-(-?[\d.]+) % \((-?\d+)-(-?\d+) ms[^)]*\), width ([\d.]+) %, centre (-?[\d.]+) %, holes ([^,]*), (\d+) tries off the pattern(.*)')
REP = re.compile(r'AIM (.+?) repeats (\d+)/(\d+) at (-?[\d.]+) %')
TR = re.compile(r'TR (-?\d+),(-?\d+)(?:,(-?[\d.]+))?(?:,(-?[\d.]+),(-?[\d.]+)(?:,(-?[\d.]+))?)?')
STUCK = re.compile(r'STUCK (\w+) (-?\d+),(-?\d+) after (.+)')
BAD = re.compile(r'AIM (.+?) (NO WINDOW|ABORTED)(.*)')
DROP_OK = re.compile(r'DROP OK (\d+),(\d+) -> (.+?)(?: at (-?\d+),(-?\d+))? in ([\d.,]+) s')
DROP_FAIL = re.compile(r'DROP FAIL (\d+),(\d+) last (-?\d+),(-?\d+) after (\d+) s')
COL = {'HIT': (40, 170, 60), 'EARLY': (30, 110, 230), 'LATE': (220, 40, 40), 'LOST': (130, 130, 130)}


def parse(log, R):
    lines = open(log, encoding='utf-8', errors='replace').read().splitlines()
    start = max((i for i, l in enumerate(lines) if 'AT 0.00s start' in l), default=0)
    for l in lines:   # script errors anywhere, load time included (a load-time error stops the harness before 'start'; r81)
        for kind in ('Runtime error', 'Compile error'):
            if kind in l:
                e = (kind + l.split(kind, 1)[1]).strip()
                R['errors'][e] = R['errors'].get(e, 0) + 1
    cur = last = None
    state = {}   # what the game last did with each coil it holds and each motor toy
    for l in lines[start:]:
        m = AT.search(l)
        if not m:
            continue
        msg, at = m.group(2), float(m.group(1).replace(',', ''))
        sc = W.state_change(msg)
        if sc:
            state[sc[0]] = sc[1]
            if cur:
                cur['ev'].append(['c', at, sc[0], sc[1]])
        if msg.startswith('track on '):
            cur = {'name': msg[9:], 'pts': [], 'sw': [], 'ev': [], 'state0': dict(state), 'rescued': False} if msg[9:].startswith('aim:') else None
        elif msg.startswith('track off'):
            if cur:
                if 'caught at the drain' in msg:
                    cur['rescued'] = True
                shot, n, _pct, _phase = cur['name'][4:].rsplit(':', 3)   # aim:<shot>:<try>:<pct>:<phase>
                R['tracks'][(shot, int(n))] = last = cur
            cur = None
        elif msg.startswith('suite done'):
            R['done'] += 1
        elif msg.startswith('RESCUE') and cur:
            cur['rescued'] = True
        elif msg.startswith('AIM '):
            t = TRY.match(msg)
            if t:
                R['tries'].setdefault(t.group(1), []).append({
                    'try': int(t.group(2)), 'phase': t.group(3), 'pct': float(t.group(4)), 'fired': int(t.group(5)),
                    'ms': int(t.group(6)), 'balls': int(t.group(7) or 1), 'result': t.group(8), 'first': t.group(9), 'side': t.group(10),
                    'miss': int(t.group(11)), 'how': t.group(12) or '', 'drained': bool(t.group(13))})
            elif WIN.match(msg):
                w = WIN.match(msg)
                R['window'][w.group(1)] = {'lo': float(w.group(2)), 'hi': float(w.group(3)), 'ms_lo': int(w.group(4)),
                                           'ms_hi': int(w.group(5)), 'width': float(w.group(6)), 'centre': float(w.group(7)), 'holes': w.group(8).strip(),
                                           'odd': int(w.group(9)), 'note': w.group(10).strip(', ')}
            elif REP.match(msg):
                r = REP.match(msg)
                R['repeats'][r.group(1)] = (int(r.group(2)), int(r.group(3)), float(r.group(4)))
            elif BAD.match(msg):
                b = BAD.match(msg)
                R['bad'][b.group(1)] = b.group(2) + b.group(3)
        elif msg.startswith('STUCK '):   # a kicker the game never let its ball out of; the harness freed it
            k = STUCK.match(msg)
            if k:
                R['stuck'].append({'kicker': k.group(1), 'at': (int(k.group(2)), int(k.group(3))), 'after': k.group(4),
                                   'start': start_spot(last, None) if last else None})
        elif msg.startswith('DROP OK'):
            d = DROP_OK.match(msg)
            if d:
                R['drops'][(int(d.group(1)), int(d.group(2)))] = {'ok': True, 'where': d.group(3), 't': float(d.group(6).replace(',', ''))}
        elif msg.startswith('DROP FAIL'):
            d = DROP_FAIL.match(msg)
            if d:
                R['drops'][(int(d.group(1)), int(d.group(2)))] = {'ok': False, 'last': (int(d.group(3)), int(d.group(4))), 't': int(d.group(5))}
        elif cur is not None:
            t = TR.match(msg)
            if t:
                cur['pts'].append((int(t.group(1)), int(t.group(2))))
                cur['ev'].append(['p', at, int(t.group(1)), int(t.group(2)), float(t.group(3) or 0), t.group(4) and float(t.group(4)), t.group(5) and float(t.group(5)), t.group(6) and float(t.group(6))])
            else:
                s = re.match(r'sw (\d+)', msg)
                if s:
                    cur['sw'].append(int(s.group(1)))
                    cur['ev'].append(['s', at, int(s.group(1))])


def start_spot(track, made):
    """Where to put a ball to replay a failure (Gary, 2026-12-21: test exactly that scenario, with the ball in the right place):
    60 ms before the last switch that was still right (made[0..], in order), or, when the first one never closed, before the
    ball's first hard bounce; made None = before the last switch of all (a ball its kicker kept). Then back to the last moment
    the ball was flat on the playfield, since a replay starts there (a ball on a ramp has a height). Speeds are VPX's own
    (units per 10 ms), logged with each 20 ms sample; from the positions in older logs."""
    ev = [list(e) for e in track['ev']]
    prev = None
    for e in ev:
        if e[0] == 'p':
            if e[5] is None:
                dt = (e[1] - prev[1]) * 100 if prev else 0
                e[5], e[6] = (round((e[2] - prev[2]) / dt, 1), round((e[3] - prev[3]) / dt, 1)) if dt > 0 else (0.0, 0.0)
            prev = e
    speed = lambda e: math.hypot(e[5], e[6])
    fast = [i for i, e in enumerate(ev) if e[0] == 'p' and speed(e) >= 10]
    if not fast:
        return None
    # off the bat: where it is fastest in the first 160 ms (while the bat still pushes it, it speeds up and turns)
    fly = max([i for i in range(fast[0], len(ev)) if ev[i][0] == 'p'][:8], key=lambda i: speed(ev[i]))

    def bounce(i0):
        # the first sample after i0 where the ball turned more than 20 degrees or lost 40 % of its speed
        a = None
        for i in range(i0, len(ev)):
            b = ev[i]
            if b[0] != 'p':
                continue
            if a and speed(a) > 3:
                c = (a[5] * b[5] + a[6] * b[6]) / (speed(a) * speed(b)) if speed(b) > 0 else -1
                if c < math.cos(math.radians(20)) or speed(b) < 0.6 * speed(a):
                    return i
            a = b
        return None
    good, at = [], None
    if made is None:
        at = next((i for i in range(len(ev) - 1, fly, -1) if ev[i][0] == 's'), None)
    else:
        i = fly
        for m in made:
            j = next((k for k in range(i, len(ev)) if ev[k][0] == 's' and ev[k][2] in W.one_of(m)), None)
            if j is None:
                break
            good.append(ev[j][2])
            at, i = j, j + 1
    after = bounce(fly if at is None else at + 1)
    if at is None:
        at = after if after is not None else len(ev)
    ps = [i for i in range(fly, at) if ev[i][0] == 'p'] or [fly]
    i = ps[max(0, len(ps) - 4)]
    while i > fly and (ev[i][0] != 'p' or ev[i][4] > 3):
        i -= 1
    e = ev[i]
    b = ev[after] if after is not None else None
    return {'x': e[2], 'y': e[3], 'vx': e[5], 'vy': e[6], 'roll': e[7], 'switches': [q[2] for q in ev[:at + 1] if q[0] == 's'][-4:], 'right': good,
            'then': 'turned at %d,%d' % (b[2], b[3]) if b else 'no hard bounce'}


def scenario(name, s, expect):
    """The spot as a Play-Test.ps1 -Scenario argument, ready to paste. Names: letters, digits and spaces only (it splits on : ; |)."""
    return "'%s: %d,%d %g,%g%s x5 expect %s'" % (re.sub(r'[^\w -]+', ' ', name), s['x'], s['y'], s['vx'], s['vy'],
                                                  '' if s.get('roll') is None else ' roll %g' % s['roll'], ' '.join(map(str, expect)))


def follow(track, shot):
    """The way (shot_ways.py) this ball followed or came closest to, given what the game did during the shot."""
    on = {int(k[5:]) for k, v in track['state0'].items() if k.startswith('coil ') and v}
    motors = {k: v for k, v in track['state0'].items() if k.startswith('motor ')}
    first, closed = W.one_of(W.ways(shot)[0]['made'][0]), False
    for e in track['ev']:
        if e[0] == 'c' and e[2].startswith('coil ') and e[3]:
            on.add(int(e[2][5:]))
        elif e[0] == 'c' and e[2].startswith('motor ') and not closed:   # where the toy stood when the ball got there
            motors[e[2]] = e[3]
        elif e[0] == 's' and e[2] in first:
            closed = True
    return W.follow(track['sw'], shot, on, motors)


def still_to_come(spot, made):
    """The switches a replay should close: from the last right one on, leaving out 'any one of these'."""
    return [m for m in made[max(0, len(spot['right']) - 1):] if not isinstance(m, list)]


FLIP = {}   # flipper geometry for end_where(): set by main() from the spec


def set_flippers(spec):
    """Where a ball passes between the bats without either one able to touch it: tip to tip less a ball radius (25) on each
    side, at the raised tips' height and just above the resting tips (the harness catches the ball right below them)."""
    f = {p['name']: p for p in spec['parts'] if p['type'] == 'flipper'}
    l, r = f['LeftFlipper'], f['RightFlipper']

    def tip(p, a):
        a = math.radians(float(p[a]))
        return p['x'] + float(p['length']) * math.sin(a), p['y'] - float(p['length']) * math.cos(a)
    FLIP['up'] = (min(tip(l, 'end')[1], tip(r, 'end')[1]), tip(l, 'end')[0] + 25, tip(r, 'end')[0] - 25)
    FLIP['down'] = (min(tip(l, 'start')[1], tip(r, 'start')[1]) - 40, tip(l, 'start')[0] + 25, tip(r, 'start')[0] - 25)
    FLIP['outer'] = (l['x'] - 130, r['x'] + 130)   # beyond the inlanes at flipper height: the outlanes


def x_at(pts, y):
    """Where the path last came down through height y, or None."""
    x = None
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if y0 < y <= y1:
            x = x0 + (x1 - x0) * (y - y0) / (y1 - y0)
    return x


def end_where(track):
    """Where a try's ball ended. The flippers stay down between tries, so a ball that comes back always drains in the end:
    'flippers' = it came down where a player can flip it; 'down the middle' = between the bats, out of reach of both."""
    if not track['pts']:
        return 'no path'
    x, y = track['pts'][-1]
    if x >= 850 and y > 1450:
        return 'shooter lane'
    if track['rescued']:
        if not FLIP['outer'][0] < x < FLIP['outer'][1]:
            return 'outlane'
        gaps = [(x_at(track['pts'], h), a, b) for h, a, b in (FLIP['up'], FLIP['down'])]
        if all(g is not None and a <= g <= b for g, a, b in gaps):
            return 'down the middle'
        return 'flippers'
    return 'flippers' if y > 1400 else 'stopped at %d,%d' % (x, y)   # back = y > 1450; the last 20 ms sample can be ~20 short


def end_ok(track, made_at, end):
    return any(e in track['sw'][made_at:] if e != 'flippers' else end_where(track) == 'flippers' for e in end)

def main(logs, bg, out, spec_path, build):
    spec = json.load(open(spec_path, encoding='utf-8'))
    su = spec.get('suite', {})
    set_flippers(spec)
    os.makedirs(out, exist_ok=True)
    R = {'tracks': {}, 'tries': {}, 'window': {}, 'repeats': {}, 'bad': {}, 'drops': {}, 'done': 0, 'errors': {}, 'stuck': []}
    nlogs = 0
    for log in logs.split(';'):
        if os.path.exists(log):
            parse(log, R)
            nlogs += 1
    items = json.load(open(os.path.join(build, 'test-items.json'), encoding='utf-8')).get('items', {})
    planned_aims = [k[4:] for k in items if k.startswith('aim:')]
    planned_drops = [tuple(int(v) for v in k[5:].split(',')) for k in items if k.startswith('drop:')]
    shots = {s['name']: s for s in su.get('shots', [])}
    fails, rows, shot_res, starts = [], [], [], []
    min_rate = float(su.get('min_rate', 0.5))
    blen = {p['name']: float(p['length']) for p in spec['parts'] if p['type'] == 'flipper'}
    for name in planned_aims:
        s = shots[name]
        side = s['flipper']
        L = blen['LeftFlipper' if side == 'L' else 'RightFlipper']
        w = R['window'].get(name)
        tries = R['tries'].get(name, [])
        reps = [t for t in tries if t['phase'] == 'rep']
        made_ok = end_ok_n = 0
        why, wrong = [], []   # wrong: (what went wrong, try) of each failed repeat
        for t in reps:
            tr = R['tracks'].get((name, t['try']))
            if not tr:
                why.append('try %d: no path logged' % t['try'])
                continue
            way, _, at, miss = follow(tr, s)
            called = ' (%s)' % way['name'] if way.get('name') else ''
            if t['result'] != 'HIT' and tr['sw']:   # a bounce into the shot is not the shot: the proof switch must come first
                why.append('try %d: hit %s first, not %s' % (t['try'], t['first'], s['made'][0]))
                wrong.append(('hit %s first' % t['first'], t))
                continue
            if miss is not None:
                miss = ' or '.join(map(str, W.one_of(miss)))
                why.append('try %d: switch %s never closed in order%s (closed %s)' % (t['try'], miss, called, ' '.join(map(str, tr['sw'])) or '-'))
                wrong.append(('never closed %s' % miss, t))
                continue
            made_ok += 1
            bad = [a for a in way.get('avoid', []) if a in tr['sw'][at + 1:]]   # switches that must not close after the shot (right loop: not the inlane)
            if bad:
                why.append('try %d: closed %s after the shot' % (t['try'], ' '.join(map(str, bad))))
                wrong.append(('closed %s after the shot' % ' '.join(map(str, bad)), t))
            elif end_ok(tr, at, way.get('end', ['flippers'])):
                end_ok_n += 1
            else:
                why.append('try %d: ended %s, not %s' % (t['try'], end_where(tr), ' or '.join(map(str, way.get('end', ['flippers'])))))
                wrong.append(('ended ' + end_where(tr).split(' at ')[0], t))
        n = len(reps)
        # search tries that completed the whole shot, not only its first switch
        full = sorted({t['pct'] for t in tries if t['result'] == 'HIT' and (name, t['try']) in R['tracks'] and follow(R['tracks'][(name, t['try'])], s)[3] is None})
        if len(W.ways(s)[0]['made']) > 1:
            why.append('whole shot completed at %s' % (' '.join('%g' % p for p in full) + ' %' if full else 'no contact point tried'))
        need = int(su.get('repeat', 5))
        if name in R['bad']:
            why.insert(0, R['bad'][name])
        elif not w:
            why.insert(0, 'search did not finish (%d tries logged)' % len(tries))
        elif n < need:
            why.insert(0, 'only %d of %d repeats ran' % (n, need))
        rate = end_ok_n / n if n else 0.0   # made AND ended right
        ok = bool(w) and n >= need and rate >= min_rate and name not in R['bad']
        word = 'PASS' if ok and rate == 1 else 'PASS, scatters' if ok else 'FAIL' if s.get('required', True) else 'not made (not required)'
        start = None
        need_it = s.get('required', True)   # a shot players can make but nobody has to (a backhand): shown, never a failure
        if not ok and need_it:
            fails.append('shot ' + name)
            # where to start the next fix from: the most common failure of the repeats; with none, the search's nearest miss
            if wrong:
                kinds = [k for k, _ in wrong]
                kind = max(kinds, key=kinds.count)
                t = next(t for k, t in wrong if k == kind)
                kind = '%s (%d of %d repeats)' % (kind, kinds.count(kind), n)
            else:
                near = sorted((t for t in tries if t['result'] != 'HIT' and (name, t['try']) in R['tracks']), key=lambda t: t['miss'])
                t, kind = (near[0], 'nearest miss of the search') if near else (None, None)
            tr = R['tracks'][(name, t['try'])] if t else None
            made = follow(tr, s)[0]['made'] if t else []
            sp = start_spot(tr, made if t['result'] == 'HIT' else []) if t else None   # a miss: before its first bounce
            if sp:
                start = dict(sp, what=kind, scenario=scenario(name, sp, still_to_come(sp, made)), **{'try': t['try'], 'pct': t['pct']})
                starts.append('| %s | `%s` | %s | %s | try %d at %g %%: %s | %s |' % (
                    name, start['scenario'], ' '.join(map(str, sp['switches'])) or '-', ' '.join(map(str, sp['right'])) or '-', t['try'], t['pct'], kind, sp['then']))
        win = ('%g-%g %% (%d-%d ms), centre %g' % (w['lo'], w['hi'], w['ms_lo'], w['ms_hi'], w['centre'])) if w else '-'
        width = ('%g %% = %.1f units' % (w['width'], w['width'] * L / 100)) if w else '-'
        if w and w['note']:
            why.append(w['note'])
        if w and w['holes'] not in ('', 'none'):
            why.append('misses inside the window at %s %%' % w['holes'])
        if w and w['odd']:
            why.append('%d tries off the early/late pattern' % w['odd'])
        rows.append('| %s | %s | %s | %s | %d/%d | %d/%d | %s | %s |' % (
            name, 'left' if side == 'L' else 'right', win, width, made_ok, n, end_ok_n, n, word, '; '.join(why) or '-'))
        shot_res.append({'name': name, 'flipper': side, 'pass': ok, 'required': need_it, 'window': w, 'made': made_ok, 'ended': end_ok_n, 'repeats': n, 'rate': round(rate, 2),
                         'tries': len(tries), 'why': why, 'start': start})
        draw_aim(bg, os.path.join(out, 'aim_%s.png' % re.sub(r'\W+', '_', name)), s, tries, R['tracks'], name)
    # drops
    dfail, dmiss = [], []
    for p in planned_drops:
        d = R['drops'].get(p)
        if d is None:
            dmiss.append(p)
        elif not d['ok']:
            dfail.append((p, d))
    if dfail or dmiss:
        fails.append('drops')
    draw_drops(bg, os.path.join(out, 'drops.png'), planned_drops, R['drops'])
    wheres = {}
    for d in R['drops'].values():
        if d['ok']:
            k = d['where'].split(' (')[0]
            wheres[k] = wheres.get(k, 0) + 1
    seen = set()   # one start spot per kicker that kept a ball
    for k in R['stuck']:
        if k['start'] and k['kicker'] not in seen:
            seen.add(k['kicker'])
            starts.append('| %s kept the ball | `%s` | %s | - | during %s | %s |' % (
                k['kicker'], scenario(k['kicker'] + ' kept the ball', k['start'], k['start']['switches'][-1:]), ' '.join(map(str, k['start']['switches'])) or '-', k['after'], k['start']['then']))
    for p, d in dfail:
        starts.append('| drop %d,%d | `%s` | - | - | let go at rest | last seen %d,%d |' % (p + ("'drop %d %d: %d,%d 0,0 x3'" % (p + p),) + d['last']))
    if R['stuck']:
        fails.append('%d balls stuck in %s' % (len(R['stuck']), ', '.join(sorted({k['kicker'] for k in R['stuck']}))))
    if R['errors']:
        fails.append('%d script errors' % sum(R['errors'].values()))
    if R['done'] < nlogs:
        fails.append('incomplete: %d of %d runs reached "suite done"' % (R['done'], nlogs))
    info_p = os.path.join(build, 'build-info.json')
    info = json.load(open(info_p, encoding='utf-8')) if os.path.exists(info_p) else {}
    md = ['# Pre-install suite: %s %s' % (spec['table'].get('file_stem', ''), os.path.basename(build.rstrip('\\/'))), '']
    if R['errors']:   # loud: a broken script means the results below are not the table's (r81: the harness never started)
        md += ['**RUN BROKEN: %d script errors** (listed at the end). The shot and drop results do not mean what they say.' % sum(R['errors'].values()), '']
    md += [
          '**%s**%s' % ('PASS' if not fails else 'FAIL', (': ' + ', '.join(fails)) if fails else ''), '',
          '## Shots (window = %% down the bat, pivot 0 %%, and ms after the bat dropped; then %d shots at its centre and 0.5 %% either side, twice as many if one misses; PASS = at least %g %% of them made and ended right)' % (int(su.get('repeat', 5)), 100 * min_rate), '',
          '| Shot | Flipper | Window | Width | Made | Ends where expected | Result | Fails |', '|:--|:--|:--|:--|:--|:--|:--|:--|'] + rows
    if starts:
        md += ['', '## Start spots: replay just the part that went wrong', '',
               'Paste one into `Play-Test.ps1 -Title .. -Rev .. -Copies 1 -Tag <new> -Scenario <this>`: ball position, speed (VPX units per 10 ms) and roll on '
               'the playfield, 60 ms before the last switch that was still right, or before the first bounce. `expect` = the switches still to come.', '',
               '| Failure | -Scenario | Last switches | Right so far | From | Then |', '|:--|:--|:--|:--|:--|:--|'] + starts
    md += ['', '## Drop sweep: %d points, %d reached a way out, %d did not, %d never ran' % (
        len(planned_drops), sum(1 for p in planned_drops if R['drops'].get(p, {}).get('ok')), len(dfail), len(dmiss)), '',
        'Ways out: ' + (', '.join('%s %d' % kv for kv in sorted(wheres.items(), key=lambda kv: -kv[1])) or '-'), '']
    if dfail:
        md += ['| Dropped at | Last seen |', '|:--|:--|'] + ['| %d,%d | %d,%d after %d s |' % (p + d['last'] + (d['t'],)) for p, d in dfail]
    if dmiss:
        md += ['', 'Never ran: ' + ' '.join('%d,%d' % p for p in dmiss)]
    if R['stuck']:
        md += ['', '## Balls the game never let out (freed by the test after 10 s)', '', '| Kicker | At | Item |', '|:--|:--|:--|'] + [
            '| %s | %d,%d | %s |' % ((k['kicker'],) + tuple(k['at']) + (k['after'],)) for k in R['stuck']]
    if R['errors']:
        md += ['', '## Script errors', ''] + ['- %d x %s' % (n, e) for e, n in sorted(R['errors'].items(), key=lambda kv: -kv[1])]
    md += ['', 'Images: `aim_<shot>.png` (each try\'s path: green hit, blue early, red late, grey not judged; thick = the repeats; '
           'cross = aim point), `drops.png` (green = found a way out, red = did not, with a line to where it was last).']
    open(os.path.join(out, 'report.md'), 'w', encoding='utf-8').write('\n'.join(md) + '\n')
    rep = {'pass': not fails, 'fails': fails, 'build': os.path.basename(build.rstrip('\\/')), 'created': datetime.datetime.now().isoformat(timespec='seconds'),
           'spec_sha256': info.get('spec_sha256'), 'generator_sha256': info.get('generator_sha256'), 'shots': shot_res,
           'drops': {'planned': len(planned_drops), 'failed': [{'at': p, 'last': d['last']} for p, d in dfail], 'not_run': dmiss},
           'stuck': R['stuck']}
    json.dump(rep, open(os.path.join(out, 'report.json'), 'w', encoding='utf-8'), indent=1)
    print('\n'.join(md))
    return 1 if fails else 0


def faded(bg):
    im = Image.open(bg).convert('RGB')
    return Image.blend(im, Image.new('RGB', im.size, 'white'), 0.5)


def draw_aim(bg, path, s, tries, tracks, name):
    im = faded(bg)
    d = ImageDraw.Draw(im)
    for t in tries:
        tr = tracks.get((name, t['try']))
        if not tr or len(tr['pts']) < 2:
            continue
        d.line(tr['pts'], fill=COL.get(t['result'], COL['LOST']), width=5 if t['phase'] == 'rep' else 2)
    ax, ay = s['aim']
    d.line([ax - 18, ay - 18, ax + 18, ay + 18], fill=(0, 0, 0), width=4)
    d.line([ax - 18, ay + 18, ax + 18, ay - 18], fill=(0, 0, 0), width=4)
    d.text((ax + 22, ay - 8), s['name'], fill=(0, 0, 0))
    im.save(path)


def draw_drops(bg, path, planned, drops):
    im = faded(bg)
    d = ImageDraw.Draw(im)
    for p in planned:
        r = drops.get(p)
        x, y = p
        if r is None:
            d.ellipse([x - 9, y - 9, x + 9, y + 9], outline=(130, 130, 130), width=3)
        elif r['ok']:
            d.ellipse([x - 7, y - 7, x + 7, y + 7], fill=(40, 170, 60))
        else:
            lx, ly = r['last']
            d.line([x, y, lx, ly], fill=(220, 40, 40), width=3)
            d.ellipse([x - 11, y - 11, x + 11, y + 11], outline=(220, 40, 40), width=4)
            d.line([lx - 10, ly - 10, lx + 10, ly + 10], fill=(220, 40, 40), width=4)
            d.line([lx - 10, ly + 10, lx + 10, ly - 10], fill=(220, 40, 40), width=4)
            d.text((x + 13, y - 6), '%d,%d' % p, fill=(150, 0, 0))
    im.save(path)


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:6]))
