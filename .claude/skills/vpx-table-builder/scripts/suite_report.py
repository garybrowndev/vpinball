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
Ends with "Ready for Gary" (Gary, 2026-12-21: "there should really never be a time when you tell me to test something and it
doesn't work because you should have already tested it"): every item of `suite.ready` with its proof on this build folder, made
with a real flipper or the plunger with VPW physics on. No proof, too few tries or too low a rate = not ready.
Writes <out>/report.md (shot | window | n/N made | ends where expected | fails, then the drop failures), report.json
(pass, the build's spec and generator hashes from build-info.json: Install-Cabinet.ps1 checks them), aim_<shot>.png
(every try's path: green hit, blue early, red late; the aim point as a cross), drops.png. Exit 1 on any failure.
"""
import datetime
import glob
import json
import math
import os
import re
import sys

from PIL import Image, ImageDraw

import physics_report
import shot_ways as W
import table_places as places

BASIC = re.compile(r'BASIC (try|ok|FAIL) ((?:flipper|drain):\w+|\w+): (.*)')   # templates/autotest-basic.vbs
AT =re.compile(r"AT ([\d,]+\.\d+)s (.*?)'?\s*$")   # 1,033.52 past 999 s (lesson 47)
TRY = re.compile(r'AIM (.+?) try (\d+) (\w+) pct (-?[\d.]+) fired (-?\d+) ms (-?\d+)(?: balls (\d+))? -> (\w+) first (\S+) path (\S+) (\d+)(?: \(([^)]*)\))?( drained)?')
WIN = re.compile(r'AIM (.+?) window (-?[\d.]+)-(-?[\d.]+) % \((-?\d+)-(-?\d+) ms[^)]*\), width ([\d.]+) %, centre (-?[\d.]+) %, holes ([^,]*), (\d+) tries off the pattern(.*)')
COIL_OUT = re.compile(r'coil (\d+) \S+ out, balls \d+')
VPW = re.compile(r'(?:BLD )?VPW physics (?:forced )?(on|off)\b')
MOVE = re.compile(r'AIM (.+?) recentre (-?[\d.]+) -> (-?[\d.]+) %')
SECOND = re.compile(r'AIM (.+?) second series (-?[\d.]+) -> (-?[\d.]+) %')
BUMP = re.compile(r'AIM (.+?) try (\d+) bumped: ')
UNREADY = re.compile(r'AIM (.+?) try (\d+) not ready: coil (\d+)')
CUP = re.compile(r'CUP (.+?): ([\d.]+) s in the cup, (?:([\d.]+) s to switch (\d+)|switch (\d+) not closed)')
HANG = re.compile(r'HANGS in the (.+?), ([\d.]+) s')
CUP_MAX = {'s': 2.0}   # spec test.cup_max_s, set by main
REP = re.compile(r'AIM (.+?) repeats (\d+)/(\d+) at (-?[\d.]+) %')
TR = re.compile(r'TR (-?\d+),(-?\d+)(?:,(-?[\d.]+))?(?:,(-?[\d.]+),(-?[\d.]+)(?:,(-?[\d.]+))?)?')
STUCK = re.compile(r'STUCK (\w+) (-?\d+),(-?\d+) after (.+)')
NOWIN = re.compile(r'AIM (.+?) (found no window: .*)')
BAD = re.compile(r'AIM (.+?) (NO WINDOW|ABORTED)(.*)')
DROP_OK = re.compile(r'DROP OK (\d+),(\d+) -> (.+?)(?: at (-?\d+),(-?\d+))? in ([\d.,]+) s')
DROP_FAIL = re.compile(r'DROP FAIL (\d+),(\d+) last (-?\d+),(-?\d+) after (\d+) s')
COL = {'HIT': (40, 170, 60), 'EARLY': (30, 110, 230), 'LATE': (220, 40, 40), 'LOST': (130, 130, 130)}


def wall(line):
    m = re.match(r'\ufeff?\d{4}-\d\d-\d\d (\d\d):(\d\d):(\d\d)\.(\d{3})', line)
    return int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3]) + int(m[4]) / 1000 if m else None


def log_holes(lines, run, R):
    """VPX deletes its log at 5 MB and starts a new one, and lines can get lost there (r155m610 run0: 2.2 s). Play-Test.ps1 marks each join, 'nothing lost' when
    it could still read the deleted file. Any other join (a new file starts with a byte order mark) is a hole; its length is what the clock says at most.
    A try number that is missing means a try was lost, not that it never ran."""
    at, item, last = None, '', {}
    for i, l in enumerate(lines):
        if i and l.startswith('\ufeff') and 'nothing lost' not in lines[i - 1]:
            a, b = next((w for w in map(wall, reversed(lines[max(0, i - 5):i])) if w is not None), None), wall(l)
            R['holes'].append({'run': run, 'at': at, 'item': item, 's': round((b - a) % 86400, 1) if None not in (a, b) else None})
        m = AT.search(l)
        if not m:
            continue
        at = float(m.group(1).replace(',', ''))
        p = re.match(r'(?:ball placed on|track on) (\S.*?)(?: at -?\d+,-?\d+)?$', m.group(2))
        if p:
            item = p.group(1)
        t = re.match(r'AIM (.+?) try (\d+) ', m.group(2))
        if t:
            name, n = t.group(1), int(t.group(2))
            if n > last.get(name, 0) + 1:
                R['lost'].append({'run': run, 'shot': name, 'tries': list(range(last.get(name, 0) + 1, n))})
            last[name] = n


def parse(log, R):
    lines = open(log, encoding='utf-8', errors='replace').read().splitlines()
    log_holes(lines, os.path.basename(os.path.dirname(log)), R)
    start = max((i for i, l in enumerate(lines) if 'AT 0.00s start' in l), default=0)
    for l in lines:   # script errors anywhere, load time included (a load-time error stops the harness before 'start'; r81)
        for kind in ('Runtime error', 'Compile error'):
            if kind in l:
                e = (kind + l.split(kind, 1)[1]).strip()
                R['errors'][e] = R['errors'].get(e, 0) + 1
    cur = last = None
    base = {}   # a shot every copy runs has the same try numbers in every log: 100 more per log
    vpw = None   # the last of these lines counts (Play-Test -Vpw off comes after the table's own)
    for l in lines:
        m = AT.search(l)
        v = VPW.match(m.group(2)) if m else None
        if v:
            vpw = v.group(1) == 'on'
    if any('Application path: ' in l and '\\vpx-pinned' in l for l in lines[:400]):   # Play-Test.ps1's own copy of VPX = SERVER
        R['server'].add(log)
    lamps = R['lamps'].setdefault(log, [])   # the same with the lamps the scenario item 'lamps 183 187' watches: ('flash', 183), ('first', '25,26,27'), ('play', name)
    stream = R['stream'].setdefault(log, [])   # (time, switch number or 'coil N' or ('item', name)) of the whole run, in order

    def key(shot):
        if shot not in base:
            base[shot] = 100 * R['logs_of'].get(shot, 0)
            R['logs_of'][shot] = R['logs_of'].get(shot, 0) + 1
        return base[shot]
    state = {}   # what the game last did with each coil it holds and each motor toy
    after = []   # switches a scenario closed first, as if hit ('... after 25 26 27')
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
        out = COIL_OUT.match(msg)   # a kicker letting its ball go: "coil 11 Trunk out, balls 2"
        sw = re.match(r'sw (\d+) (?:on|pulse|in|spin|down)\b', msg)
        if out or (sc and sc[0].startswith('coil ') and sc[1]):
            stream.append((at, 'coil ' + out.group(1) if out else sc[0]))
            lamps.append(stream[-1])
        elif sw:
            stream.append((at, int(sw.group(1))))
            lamps.append(stream[-1])
        fl = re.match(r'FLASH (\d+) ', msg)
        if fl:
            lamps.append((at, ('flash', int(fl.group(1)))))
        gone = re.match(r'LOCK (\S+) left another way', msg)   # taken out by hand (older harness) or fallen out: it is no longer in
        if gone:
            stream.append((at, '%s gone' % gone.group(1)))
        lk = re.match(r'LOCK (\S+) (in|out): ball', msg)   # the lock watch (spec test.lock_watch): 'garage in', 'garage out'
        if lk:
            stream.append((at, '%s %s' % lk.groups()))
            if cur and lk.group(2) == 'in':   # proof of a lock shot: a switch can also be closed by the next ball the game serves
                cur['sw'].append('%s in' % lk.group(1))
        if msg.startswith('first: switches '):
            after = [int(n) for n in re.findall(r'\d+', msg.split(' closed', 1)[0])]
            lamps.append((at, ('first', ','.join(map(str, after)))))
        if msg.startswith('track on '):
            cur = {'name': msg[9:], 'pts': [], 'sw': [], 'ev': [], 'state0': dict(state), 'rescued': False, 'vpw': vpw, 'log': log, 'after': after}
            after = []
            R['plays'].append(cur)
            stream.append((at, ('item', cur['name'])))
            lamps.append((at, ('play', cur['name'])))
        elif msg.startswith('track off'):
            if cur:
                if 'caught at the drain' in msg:
                    cur['rescued'] = True
                if cur['name'].startswith('aim:'):
                    last = cur
                    shot, n, _pct, _phase = cur['name'][4:].rsplit(':', 3)   # aim:<shot>:<try>:<pct>:<phase>
                    R['tracks'][(shot, key(shot) + int(n))] = cur
            cur = None
        elif msg.startswith('suite done'):
            R['done'] += 1
        elif msg.startswith(('BASIC ', 'drained in ')):
            basic_line(msg, R['basic'])
        elif msg.startswith('RESCUE') and cur:
            cur['rescued'] = True
        elif msg.startswith('AIM '):
            t = TRY.match(msg)
            if t:
                R['tries'].setdefault(t.group(1), []).append({
                    'try': key(t.group(1)) + int(t.group(2)), 'phase': t.group(3), 'pct': float(t.group(4)), 'fired': int(t.group(5)),
                    'ms': int(t.group(6)), 'balls': int(t.group(7) or 1), 'result': t.group(8), 'first': t.group(9), 'side': t.group(10),
                    'miss': int(t.group(11)), 'how': t.group(12) or '', 'drained': bool(t.group(13)), 'log': log})
            elif WIN.match(msg):
                w = WIN.match(msg)
                R['window'][w.group(1)] = {'lo': float(w.group(2)), 'hi': float(w.group(3)), 'ms_lo': int(w.group(4)),
                                           'ms_hi': int(w.group(5)), 'width': float(w.group(6)), 'centre': float(w.group(7)), 'holes': w.group(8).strip(),
                                           'odd': int(w.group(9)), 'note': w.group(10).strip(', ')}
            elif MOVE.match(msg):   # the repeats start anew at a better %: the ones before were still searching
                r = MOVE.match(msg)
                for x in R['tries'].get(r.group(1), []):
                    if x['phase'] == 'rep' and x['log'] == log:
                        x['phase'] = 'near'
                R['moved'][r.group(1)] = float(r.group(3))
            elif SECOND.match(msg):   # half or fewer made the whole path: a second series at another aim. The first one is kept, to be shown
                r = SECOND.match(msg)
                for x in R['tries'].get(r.group(1), []):
                    if x['phase'] == 'rep' and x['log'] == log:
                        x['phase'] = 'rep1'
                R['second'][r.group(1)] = (float(r.group(2)), float(r.group(3)))
            elif BUMP.match(msg):   # another ball knocked this one on the bat: shot again, not judged
                R['bumped'][BUMP.match(msg).group(1)] = R['bumped'].get(BUMP.match(msg).group(1), 0) + 1
            elif UNREADY.match(msg):   # the game was not ready for the shot (the trunk's lid was shut): shot again, not judged
                R['unready'].setdefault(UNREADY.match(msg).group(1), []).append(UNREADY.match(msg).group(3))
            elif REP.match(msg):
                r = REP.match(msg)
                R['repeats'][r.group(1)] = (int(r.group(2)), int(r.group(3)), float(r.group(4)))
            elif NOWIN.match(msg):   # judged at the spec's own aim instead
                R['nowin'][NOWIN.match(msg).group(1)] = NOWIN.match(msg).group(2)
            elif BAD.match(msg):
                b = BAD.match(msg)
                R['bad'][b.group(1)] = b.group(2) + b.group(3)
        elif msg.startswith('STUCK '):   # a kicker the game never let its ball out of; the harness freed it
            k = STUCK.match(msg)
            if k:
                R['stuck'].append({'kicker': k.group(1), 'at': (int(k.group(2)), int(k.group(3))), 'after': k.group(4),
                                   'start': start_spot(last, None) if last else None})
        elif CUP.match(msg):   # how long a ball stayed in the cup at a ramp's end
            c = CUP.match(msg)
            R['cups'].append((c.group(1), float(c.group(2)), float(c.group(3)) if c.group(3) else None))
        elif HANG.match(msg):   # longer than spec test.cup_max_s
            h = HANG.match(msg)
            R['hangs'].append((h.group(1), float(h.group(2)), msg))
            if cur:
                cur['hang'] = (h.group(1), float(h.group(2)), msg)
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
                if s and int(s.group(1)) != FLIP.get('lane'):
                    cur['sw'].append(int(s.group(1)))
                    cur['ev'].append(['s', at, int(s.group(1))])


def basic_line(msg, B):
    """The basic check of a table without a shot list (templates/autotest-basic.vbs). A drain counts only when its own part took the ball."""
    if msg.startswith('drained in '):
        B.setdefault('_drained', []).append(msg.split()[2])
        return
    m = BASIC.match(msg)
    if not m:
        return
    word, item, seen = m.groups()
    if word == 'try':
        B['_drained'] = []
        return
    ok = word == 'ok'
    if ok and item.startswith('drain:') and item[6:] not in B.get('_drained', []):
        ok, seen = False, seen + ', but not in this drain (%s)' % (', '.join(B.get('_drained', [])) or 'no drain saw it')
    if item not in B or not ok:   # one failure stays, whatever comes after it
        B[item] = {'ok': ok, 'seen': seen}


def basic_table(planned, B):
    """(markdown, list for report.json, names of the failed items). An item the log says nothing about failed."""
    res = [{'item': n, 'what': planned[n], 'pass': B.get(n, {}).get('ok', False), 'seen': B.get(n, {}).get('seen', 'never got that far')} for n in planned]
    md = ['', '## Basic check: %d of %d' % (sum(r['pass'] for r in res), len(res)), '',
          'This table has no shot list yet. Before an install every line here has to pass, and the run may have no script errors (SKILL.md, "Pre-install suite").', '',
          '| Item | What it must do | Result | Seen |', '|:--|:--|:--|:--|'] + ['| %s | %s | %s | %s |' % (r['item'], r['what'], 'PASS' if r['pass'] else '**FAIL**', r['seen']) for r in res]
    return md, res, [r['item'] for r in res if not r['pass']]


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
    at = places.places(spec)   # the same places the harness of this title has
    FLIP['lane_x'], FLIP['back_y'], FLIP['off_y'], FLIP['bats_y'] = at['LANE_X'], at['BACK_Y'], at['LINE1_Y'], at['BATS_Y']   # Elvira: 850, 1450, 1400, 1660
    FLIP['lane'] = places.lane_switch(spec)   # the shooter lane's switch: a served ball, not the shot
    FLIP['words'] = {k: places.flipper_word(spec, k) for k in places.flippers(spec)}
    l, r = places.main_pair(spec)

    def tip(p, a):
        a = math.radians(float(p[a]))
        return p['x'] + float(p['length']) * math.sin(a), p['y'] - float(p['length']) * math.cos(a)
    FLIP['up'] = (min(tip(l, 'end')[1], tip(r, 'end')[1]), tip(l, 'end')[0] + 25, tip(r, 'end')[0] - 25)
    FLIP['down'] = (min(tip(l, 'start')[1], tip(r, 'start')[1]) - 40, tip(l, 'start')[0] + 25, tip(r, 'start')[0] - 25)
    FLIP['switch_at'] = {p['switch']: (p['x'], p['y']) for p in spec['parts'] if isinstance(p.get('switch'), int) and 'x' in p and 'y' in p}
    FLIP['outer'] = (l['x'] - 130, r['x'] + 130)   # beyond the inlanes at flipper height: the outlanes


def x_at(pts, y):
    """Where the path last came down through height y, or None."""
    x = None
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if y0 < y <= y1:
            x = x0 + (x1 - x0) * (y - y0) / (y1 - y0)
    return x


def arrival(pts):
    """The first time the ball comes back down to the bats, which is when a player plays it: 'flippers' = it touched a bat or came
    down over one, 'down the middle' = between them, None = it never got there. The test doesn't flip, so what a ball does after it
    bounced off a resting bat says nothing (rs17-ready: right orbits landed on the left bat, bounced to the sling, then drained).
    Returns that and the x where it first touched a bat, else where it was seen. The touch counts for the side: r192m71's balls out of the pops
    met the right bat near its middle, slid off it and turned on the left one, and were counted as the left flipper's."""
    i = next((k for k, p in enumerate(pts) if p[1] < FLIP['off_y']), None)   # it left the bat it was shot from
    if i is None:
        return None, None
    up = None   # where it came down through the raised tips' height
    touch, fall = None, 0   # x at the first touch: at the bats' height the ball loses more than half of its speed downwards

    def between(x):
        return up is not None and FLIP['up'][1] <= up <= FLIP['up'][2] and FLIP['down'][1] <= x <= FLIP['down'][2]
    for (x0, y0), (x1, y1) in zip(pts[i:], pts[i + 1:]):
        inside = FLIP['outer'][0] < x0 < FLIP['outer'][1]
        if touch is None and inside and y0 > FLIP['bats_y'] and fall > 8 and y1 - y0 < fall / 2:
            touch = x0
        fall = y1 - y0
        if y0 > FLIP['bats_y'] and y0 - y1 > 200:   # not a bounce: the test caught it at the drain and put it back up the table
            return (None if not inside else 'down the middle' if between(x0) else 'flippers'), x0 if touch is None else touch
        if y0 > FLIP['bats_y'] and y1 <= y0 and inside:   # turned on a bat (the slings end above that)
            return 'flippers', x0 if touch is None else touch
        if y0 < FLIP['up'][0] <= y1:
            up = x0 + (x1 - x0) * (FLIP['up'][0] - y0) / (y1 - y0)
        h = FLIP['down'][0]
        if y0 < h <= y1:
            x = x0 + (x1 - x0) * (h - y0) / (y1 - y0)
            return (None if not FLIP['outer'][0] < x < FLIP['outer'][1] else 'down the middle' if between(x) else 'flippers'), x if touch is None else touch
    return None, None


def first_arrival(pts):
    return arrival(pts)[0]


def carried_on(pts):
    """A scenario's path stops at y 1450, above the bats (autotest.vbs ATBack); the suite's goes on to the bats. This carries such a path on:
    the last speed sideways, the last speed and gain downwards (samples are 20 ms apart). r155m610: 4 of 12 left orbits came out of the pops
    at the right and rolled between the bats, but their cut paths were counted as back at the flippers."""
    if len(pts) < 7 or not FLIP['back_y'] - 20 <= pts[-1][1] < FLIP['up'][0]:
        return pts
    last = pts[-6:]
    dx = (last[-1][0] - last[0][0]) / 5
    dys = [b[1] - a[1] for a, b in zip(last, last[1:])]
    dy, gain = dys[-1], max(0, (dys[-1] - dys[0]) / 4)
    if min(dys) <= 0:
        return pts
    pts, (x, y) = list(pts), last[-1]
    while y < FLIP['down'][0] + 10:
        dy += gain
        x, y = x + dx, y + dy
        pts.append((x, y))
    return pts


def end_where(track):
    """Where a try's ball ended. The flippers stay down between tries, so a ball that comes back always drains in the end:
    'flippers' = it came down where a player can flip it; 'down the middle' = between the bats, out of reach of both."""
    if not track['pts']:
        return 'no path'
    x, y = track['pts'][-1]
    if x >= FLIP['lane_x'] and y > FLIP['back_y']:
        return 'shooter lane'
    first = first_arrival(track['pts'] if track['rescued'] else carried_on(track['pts']))
    if first:
        return first
    if track['rescued']:
        if not FLIP['outer'][0] < x < FLIP['outer'][1]:
            return 'outlane'
        gaps = [(x_at(track['pts'], h), a, b) for h, a, b in (FLIP['up'], FLIP['down'])]
        if all(g is not None and a <= g <= b for g, a, b in gaps):
            return 'down the middle'
        return 'flippers'
    return 'flippers' if y > FLIP['off_y'] else 'stopped at %d,%d' % (x, y)   # 50 above back_y: the last 20 ms sample can be ~20 short


def end_ok(track, made_at, end):
    return any(e in track['sw'][made_at:] if e != 'flippers' else end_where(track) == 'flippers' for e in end)

def new_run():
    return {'basic': {}, 'tracks': {}, 'tries': {}, 'window': {}, 'repeats': {}, 'bad': {}, 'drops': {}, 'done': 0, 'errors': {}, 'stuck': [],
            'plays': [], 'stream': {}, 'lamps': {}, 'holes': [], 'lost': [], 'nowin': {}, 'logs_of': {}, 'moved': {}, 'second': {}, 'bumped': {}, 'unready': {}, 'use': {}, 'cups': [], 'hangs': [], 'server': set()}


def judged(tr, shot, way=None):
    """One real shot for the ready table: None = it doesn't count for this way (the game was in another state), else
    (did it close the proof switch first, did it follow the whole path and end where it should)."""
    on = {int(k[5:]) for k, v in tr['state0'].items() if k.startswith('coil ') and v} | {int(e[2][5:]) for e in tr['ev'] if e[0] == 'c' and e[2].startswith('coil ') and e[3]}
    motors = {k: v for k, v in tr['state0'].items() if k.startswith('motor ')}
    if way:
        w = next(w for w in W.ways(shot) if w.get('name') == way)
        if not W.holds(w.get('when'), on, motors):
            return None
        shot = {'made': w['made'], 'end': w.get('end', ['flippers']), 'avoid': w.get('avoid', [])}
    w, _, at, miss = follow(tr, shot)
    first = tr['sw'][:1] and tr['sw'][0] in W.one_of(w['made'][0])
    return bool(first), bool(first and miss is None and not any(a in tr['sw'][at + 1:] for a in w.get('avoid', [])) and end_ok(tr, at, w.get('end', ['flippers'])))


def feeds_table(su, R, more):
    """Where balls come back that left the pops (or another place) by a lane: suite.feeds = [{name, from: [65, 66, 67], by: 81, end: 'right flipper', min: 0.8,
    tries: 10}]. Counts every followed ball of this build folder that closed a `from` switch and after the last of them `by`, whatever shot it came from:
    left orbits, skill shots, plunges. r155m610: those rolled between the bats, on video a real ball reaches the right flipper 9 of 9."""
    rows, res, bad = [], [], []
    mid = sum(FLIP['outer']) / 2
    for f in su.get('feeds', []):
        n, src = {}, {}
        for tr in {id(x): x for x in list(R['plays']) + more['plays']}.values():
            sw = tr['sw']
            k = max((i for i, s in enumerate(sw) if s in f['from']), default=None)
            if k is None or f['by'] not in sw[k + 1:] or not tr['pts'] or tr['name'].startswith('shot:'):
                continue
            at = max((i for i, e in enumerate(tr['ev']) if e[0] == 's' and e[2] in f['from']), default=0)   # before that the ball lay on a bat to be shot
            pts = [(e[2], e[3]) for e in tr['ev'][at:] if e[0] == 'p']
            sw_at = FLIP['switch_at'].get(f['by'])   # the ball itself must come by: a spinner goes on turning after the ball that went up (r194m71: two right orbits)
            if sw_at and not any(math.hypot(x - sw_at[0], y - sw_at[1]) < 60 for x, y in pts):
                continue
            where, x = arrival(pts if tr['rescued'] else carried_on(pts))
            where = 'path cut short' if x is None else 'outlane' if where is None else where if where != 'flippers' else 'left flipper' if x < mid else 'right flipper'
            n[where] = n.get(where, 0) + 1
            kind = tr['name'].split(':')[1] if tr['name'].startswith('aim:') else tr['name']
            src[kind] = src.get(kind, 0) + 1
        cut = n.pop('path cut short', 0)   # the path ended higher up (its item was over, another ball was followed): says nothing about the lane
        total, good = sum(n.values()), n.get(f['end'], 0)
        ok = total >= f.get('tries', 10) and good >= f.get('min', 0.8) * total
        if total and good < f.get('min', 0.8) * total:
            bad.append('%s: %d of %d balls reach the %s' % (f['name'], good, total, f['end']))
        rows.append('| %s | %s | %d/%d | %s | %s | %s |' % (f['name'], f['end'], good, total, ', '.join('%s %d' % kv for kv in sorted(n.items(), key=lambda kv: -kv[1])) + (', path cut short %d' % cut if cut else '') or '-',
                    ', '.join('%s %d' % kv for kv in sorted(src.items(), key=lambda kv: -kv[1])) or '-', 'PASS' if ok else 'too few balls' if total < f.get('tries', 10) else '**FAIL**'))
        res.append({'name': f['name'], 'end': f['end'], 'good': good, 'balls': total, 'where': n, 'from_shots': src, 'pass': ok})
    if not rows:
        return [], [], []
    return ['', '## Where balls come back', '', 'Every followed ball of this build that came that way, whatever shot it was. Where it first reaches the bats counts.', '',
            '| Way | Should reach | Balls | Where they went | Shots they came from | Result |', '|:--|:--|:--|:--|:--|:--|'] + rows, res, bad


def lamp_after(seq, lp):
    """Did the lamp light each time? One bool per start in this log: `start` = 'first 25,26,27' (switches the test closed) or a play's name
    ('skill:d51'); then the first of `after` (a switch, 'coil 10') before the next start; then the lamp within `within` seconds.
    A start without its `after` is no try (the ball missed the lane, the game kept the lid shut). A log without this lamp's flashes at all
    is left out: it wasn't watched there."""
    if not any(t == ('flash', lp['lamp']) for _, t in seq):
        return []
    kind = ('first', lp['start'][6:]) if lp['start'].startswith('first ') else ('play', lp['start'])
    res = []
    for i, (_, tok) in enumerate(seq):
        if tok != kind:
            continue
        for j in range(i + 1, len(seq)):
            if isinstance(seq[j][1], tuple) and seq[j][1][0] == kind[0]:   # the next start
                break
            if seq[j][1] in lp['after']:
                res.append(any(t == ('flash', lp['lamp']) and 0 <= at - seq[j][0] <= float(lp.get('within', 2)) for at, t in seq[j:j + 400]))
                break
    return res


def other_runs(build, used):
    """Every other run in this build folder (a lane's scenarios, physics items), without the load check."""
    more = new_run()
    for log in sorted(glob.glob(os.path.join(build, '*', 'run*', 'at.log'))):
        if os.path.abspath(log).lower() not in used and os.sep + 'loadcheck' + os.sep not in log:
            parse(log, more)
    return more


def own_aim(s, R):
    """The % down the bat the suite judged this shot at: the spec's fixed one, else that of the series that counts."""
    n = s['name']
    if s.get('at') is not None:
        return s['at']
    if n in R['repeats'] and R['use'].get(n, 'rep') == 'rep':
        return R['repeats'][n][2]
    return R['second'][n][0] if n in R['second'] else None


def ready_table(su, R, build, more):
    """Every item Gary will be asked to try, with its proof on this build folder. Counts real flipper strokes and plunges
    only (aim:, flip:, plunge:), never a placed ball (shot:), with VPW physics on. Other runs under build/<Rev>/ count too."""
    shots = {s['name']: s for s in su['shots']}
    plunges = {p['item']: p for p in su.get('plunges', [])}
    streams = list(R['stream'].values()) + list(more['stream'].values())
    rows, res = [], []
    rate_min, need0 = float(su.get('min_rate', 0.5)), int(su.get('repeat', 5))
    for it in su.get('ready', []):
        need, note, got = int(it.get('tries', need0)), '', []   # got: (proof switch first, whole path) of each real try
        how, lamps_bad = '-', False
        if it.get('missing'):
            note = it['missing']
        elif it.get('shot'):
            s = shots[it['shot']]
            how = '%s flipper, a test stroke' % FLIP['words'][s['flipper']]
            how += ', the test opens the gate' if s.get('gate') else ', switches %s closed first' % ' '.join(map(str, s['first'])) if s.get('first') else ''
            at = s.get('at')
            w = R['window'].get(s['name'])
            tr = [R['tracks'].get((s['name'], t['try'])) for t in R['tries'].get(s['name'], []) if t['phase'] == R['use'].get(s['name'], 'rep')]
            # more tries of the same = within 1 % of the aim the suite's own series had, not the whole window: the crypt's reaches 85 % with holes
            # in it, and right orbits shot at 81.9 % counted as crypt misses (r155m610)
            aim = own_aim(s, R)
            band = (aim - 1, aim + 1) if aim is not None else None
            # and nearer to it than to another shot's aim from the same bat: ten shots at 86 % for target 26 counted as target 25's, whose aim was 87 % (r206m72)
            near = [a for a in (own_aim(o, R) for o in su['shots'] if o['flipper'] == s['flipper'] and not o.get('gate') and not o.get('targets_up') and o.get('first', []) == s.get('first', [])) if a is not None]
            series = {}   # (log, aim) -> its tries: a lane's -Scenario 'flip:R:48 x5' on this build
            for p in more['plays']:
                m = re.match(r'flip:([A-Z]):(-?[\d.]+)$', p['name'])
                if m and m.group(1) == s['flipper'] and not s.get('gate') and not s.get('targets_up') and p['after'] == s.get('first', []):   # not where the suite sets the gate or the targets itself: a lane's plain stroke may meet them the other way
                    series.setdefault((p['log'], float(m.group(2))), []).append(p)
                    pct = float(m.group(2))
                    if band and band[0] <= pct <= band[1] and abs(pct - aim) <= min(abs(pct - a) for a in near + [aim]):
                        tr.append(p)
            off = sum(1 for x in tr if x and not x['vpw'])
            got = [g for g in (judged(x, s, it.get('way')) for x in tr if x and x['vpw']) if g]
            note = '%d tries without VPW physics left out' % off if off else ''
            if not w and at is None and s['name'] not in R['nowin']:
                note = 'its window was not found'
            if len(got) < need or sum(g[1] for g in got) < rate_min * len(got):
                # the suite aimed badly: the newest series at one aim, long enough to be a proof by itself, counts instead; the note keeps the suite's own result
                for (log, pct), xs in sorted(series.items(), key=lambda kv: os.path.getmtime(kv[0][0]), reverse=True):
                    own = [g for g in (judged(x, s, it.get('way')) for x in xs if x['vpw']) if g]
                    if len(own) >= need and sum(g[1] for g in own) >= rate_min * len(own):
                        if got:
                            note = '; '.join(x for x in (note, "the suite's own aim gave %d/%d" % (sum(g[1] for g in got), len(got))) if x)
                        got, how = own, how + ' at %g %%' % pct
                        break
        elif it.get('play'):
            how = 'plunger, pulled to a depth'
            p = plunges[it['play']]
            for x in R['plays'] + more['plays']:
                if x['name'] == it['play'] and x['vpw']:
                    right = W.progress(x['sw'], p['made'])[2] is None and not any(a in x['sw'] for a in p.get('avoid', []))
                    got.append((right, right))
        elif it.get('phys'):   # physics items (Play-Test -Scenario 'phys:tap:L:70 x5'): physics_report.py says which repeats are good
            how = 'physics item, VPW %s' % it.get('vpw', 'on')
            good_n, n_ = physics_report.proof(build, it['phys'], it.get('vpw', 'on'))
            if it.get('must_fail'):   # with VPW off its live catch must be gone: a repeat that is not stopped is the good one
                good_n = n_ - good_n
            got = [(k < good_n, k < good_n) for k in range(n_)]
        elif it.get('lamps'):   # a lamp the ROM lights for something the ball did (Play-Test -Scenario 'skill d51 x4', ..., 'lamps 183 187')
            how, note = 'lamps, watched while the game plays', []
            for lp in it['lamps']:
                # judged on the cabinet only: a SERVER with a full processor misses short flashes the cabinet shows (lamp 187 over eight runs: cabinet 20 of 20,
                # SERVER 16 of 20; r206m72 the same hour 4 of 4 and 1 of 4). SERVER's tries are named, not counted
                runs = [(log in x['server'], lamp_after(seq, lp)) for x in (R, more) for log, seq in x['lamps'].items()]
                hits = [h for server, hs in runs if not server for h in hs]
                left = [h for server, hs in runs if server for h in hs]
                got += [(h, h) for h in hits]
                note.append('lamp %d %d/%d' % (lp['lamp'], sum(hits), len(hits)) + (' (on SERVER %d/%d, not counted)' % (sum(left), len(left)) if left else ''))
                lamps_bad = lamps_bad or len(hits) < need or not all(hits)   # each lamp needs its own proof, and a lamp never misses by chance
            note = ', '.join(note)
        elif it.get('event'):   # what the game does by itself once the balls are in: each time it fires that coil
            how = 'after flipper shots'
            for st in streams:
                last, placed, since = None, False, []
                for i, (at, tok) in enumerate(st):
                    if isinstance(tok, tuple):
                        placed = placed or tok[1].startswith('shot:')
                    elif tok != it['event']:
                        m = re.match(r'(\S+) (out|gone)$', str(tok))
                        if m and m.group(1) + ' in' in since:   # it left again before the game let the balls go
                            since.remove(m.group(1) + ' in')
                        else:
                            since.append(tok)
                    if tok != it['event'] or (last is not None and 0 <= at - last < 12):
                        continue
                    last = at
                    full = W.progress(since, it.get('after', []))[2] is None   # the balls are in; the game also fires these coils at start-up, empty
                    since = []
                    if not full:
                        continue
                    if placed:
                        note = 'one with placed balls left out'
                    else:
                        after = []
                        for a2, t2 in st[i:]:
                            if a2 < at or a2 > at + 15:
                                break
                            if not isinstance(t2, tuple):
                                after.append(t2)
                        ok = W.progress(after, it['made'])[2] is None
                        got.append((True, ok))
                    placed = False
        n, first, whole = len(got), sum(g[0] for g in got), sum(g[1] for g in got)
        ok = n >= need and whole / n >= rate_min and not lamps_bad and not R['errors']
        if not ok and not it.get('missing'):
            why = 'not run' if not n else '%d of %d tries needed' % (n, need) if n < need else 'made too seldom' if whole / n < rate_min else 'each lamp must light every time, %d times' % need if lamps_bad else 'script errors'
            note = '; '.join(x for x in (why, note) if x)
        path = '-' if not first else 'yes' if whole == first else '%d of %d' % (whole, first)
        rows.append('| %s | %s | %s | %s | %s | %s |' % (it['ask'], it['item'], how, '%d/%d' % (whole, n) if n else '-', path, 'yes' + (' (%s)' % note if note else '') if ok else '**no**: ' + note))
        res.append({'asked': it.get('asked', True), 'ask': it['ask'], 'item': it['item'], 'how': how, 'hits': whole, 'tries': n, 'whole_path': path, 'ready': ok, 'note': note})
    asks = []
    for r in res:
        if r['ask'] not in asks + ['-'] and r['asked']:   # "asked": false = proven, but no question for him any more
            asks.append(r['ask'])
    good = [a for a in asks if all(r['ready'] for r in res if r['ask'] == a)]
    md = ['', '## Ready for Gary', '', 'Only what has a passing proof on this build, with a real flipper or plunger and VPW physics on. Hits = the whole path, start to end.', '',
          '| Question | Item | How it was made | Hits / tries | Follows the whole path | Ready |', '|:--|:--|:--|:--|:--|:--|'] + rows + [
          '', 'Ask him: ' + (', '.join(good) or 'nothing yet') + '. Not yet: ' + (', '.join(a for a in asks if a not in good) or 'none') + '.']
    return md, res


def hung(h):
    """A ball over the cup's time limit: did it hang (the table's fault), or only wobble and come out by itself? r155m610: 1.05 s (two bounces and
    once round the ring) and 1.01 s (back up the return rail first), both moving all the time. Still there after 5 s, or over twice the limit = it hangs."""
    return 'still there' in h[2] or h[1] > 2 * CUP_MAX['s']


def judge_reps(name, s, reps, R):
    """One series of repeats of a shot: (made, made and ended right, what went wrong as text, (what, try) of each failed repeat)."""
    made_ok = end_ok_n = 0
    why, wrong = [], []
    for t in reps:
        tr = R['tracks'].get((name, t['try']))
        if not tr:
            why.append('try %d: no path logged' % t['try'])
            continue
        way, _, at, miss = follow(tr, s)
        called = ' (%s)' % way['name'] if way.get('name') else ''
        if tr.get('hang') and hung(tr['hang']):
            why.append('try %d: hangs in the %s, %.1f s' % ((t['try'],) + tr['hang'][:2]))
            wrong.append(('hangs in the %s' % tr['hang'][0], t))
            continue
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
    return made_ok, end_ok_n, why, wrong


def main(logs, bg, out, spec_path, build):
    spec = json.load(open(spec_path, encoding='utf-8'))
    su = spec.get('suite', {})
    set_flippers(spec)
    CUP_MAX['s'] = float(spec.get('test', {}).get('cup_max_s', 2))
    os.makedirs(out, exist_ok=True)
    R = new_run()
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
    planned_basic = {k[6:]: v for k, v in items.items() if k.startswith('basic:')}
    bats = places.flippers(spec)
    for name in planned_aims:
        s = shots[name]
        side = s['flipper']
        L = float(bats[side]['length'])
        w = R['window'].get(name)
        tries = R['tries'].get(name, [])
        need = int(su.get('repeat', 5))
        first = [t for t in tries if t['phase'] == 'rep1']   # a first series that made half or fewer; it still counts if that is enough
        reps = [t for t in tries if t['phase'] == 'rep']
        two = ''
        if first:
            res = [judge_reps(name, s, g, R) for g in (first, reps)]
            use = 0 if len(first) >= need and res[0][1] >= min_rate * len(first) else 1
            R['use'][name] = ('rep1', 'rep')[use]
            at_ = (R['second'][name][0], R['repeats'].get(name, (0, 0, R['second'][name][1]))[2])   # % of the first and the second series
            two = 'judged by the %s series, at %g %%; the %s series, at %g %%, made %d/%d' % (
                ('first', 'second')[use], at_[use], ('second', 'first')[use], at_[1 - use], res[1 - use][1], len((first, reps)[1 - use]))
            reps = (first, reps)[use]
        made_ok, end_ok_n, why, wrong = judge_reps(name, s, reps, R)
        if two:
            why.insert(0, two)
        n = len(reps)
        # search tries that completed the whole shot, not only its first switch
        full = sorted({t['pct'] for t in tries if t['result'] == 'HIT' and (name, t['try']) in R['tracks'] and follow(R['tracks'][(name, t['try'])], s)[3] is None})
        if len(W.ways(s)[0]['made']) > 1:
            why.append('whole shot completed at %s' % (' '.join('%g' % p for p in full) + ' %' if full else 'no contact point tried'))
        if name in R['bad']:
            why.insert(0, R['bad'][name])
        elif name in R['nowin']:
            why.insert(0, R['nowin'][name])
        elif not w and s.get('at') is None:
            why.insert(0, 'search did not finish (%d tries logged)' % len(tries))
        elif n < need:
            why.insert(0, 'only %d of %d repeats ran' % (n, need))
        rate = end_ok_n / n if n else 0.0   # made AND ended right
        fixed = s.get('at') is not None or name in R['nowin']   # no search: repeats at a given % (shots that change the game)
        ok = (bool(w) or fixed) and n >= need and rate >= min_rate and name not in R['bad']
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
        win = ('%g-%g %% (%d-%d ms), centre %g' % (w['lo'], w['hi'], w['ms_lo'], w['ms_hi'], w['centre'])) if w else 'fixed at %g %%' % s['at'] if s.get('at') is not None else '-'
        width = ('%g %% = %.1f units' % (w['width'], w['width'] * L / 100)) if w else '-'
        if name in R['moved']:
            why.append('repeats moved to %g %%' % R['moved'][name])
        if name in R['bumped']:
            why.append('%d tries bumped by another ball and shot again' % R['bumped'][name])
        if name in R['unready']:
            why.append('%d tries with coil %s off, shot again' % (len(R['unready'][name]), R['unready'][name][0]))
        if w and w['note']:
            why.append(w['note'])
        if w and w['holes'] not in ('', 'none'):
            why.append('misses inside the window at %s %%' % w['holes'])
        if w and w['odd']:
            why.append('%d tries off the early/late pattern' % w['odd'])
        rows.append('| %s | %s | %s | %s | %d/%d | %d/%d | %s | %s |' % (
            name, FLIP['words'][side], win, width, made_ok, n, end_ok_n, n, word, '; '.join(why) or '-'))
        shot_res.append({'name': name, 'flipper': side, 'pass': ok, 'required': need_it, 'window': w, 'made': made_ok, 'ended': end_ok_n, 'repeats': n, 'rate': round(rate, 2),
                         'tries': len(tries), 'why': why, 'start': start, 'second': R['second'].get(name)})
        draw_aim(bg, os.path.join(out, 'aim_%s.png' % re.sub(r'\W+', '_', name)), s, tries, R['tracks'], name)
    # drops
    dfail, dmiss = [], []
    for p in planned_drops:
        d = R['drops'].get(p)
        if d is None:
            dmiss.append(p)
        elif not d['ok']:
            dfail.append((p, d))
    bmd, basic, bbad = basic_table(planned_basic, R['basic']) if planned_basic else ([], [], [])
    if bbad:
        fails.append('basic check: ' + ' '.join(bbad))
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
    for name in sorted({h[0] for h in R['hangs'] if hung(h)}):
        hs = [h[1] for h in R['hangs'] if h[0] == name and hung(h)]
        fails.append('%d balls hang in the %s, up to %.1f s' % (len(hs), name, max(hs)))
    if R['errors']:
        fails.append('%d script errors' % sum(R['errors'].values()))
    if R['lost']:
        fails.append('%d tries lost in a hole of the log (they ran, but nobody saw how): %s' % (sum(len(x['tries']) for x in R['lost']), ', '.join(sorted({x['shot'] for x in R['lost']}))))
    more = other_runs(build, {os.path.abspath(l).lower() for l in logs.split(';')})
    fmd, feeds, fbad = feeds_table(su, R, more)
    fails += fbad
    if R['done'] < nlogs:
        fails.append('incomplete: %d of %d runs reached "suite done"' % (R['done'], nlogs))
    info_p = os.path.join(build, 'build-info.json')
    info = json.load(open(info_p, encoding='utf-8')) if os.path.exists(info_p) else {}
    md = ['# Pre-install suite: %s %s' % (spec['table'].get('file_stem', ''), os.path.basename(build.rstrip('\\/'))), '']
    if R['errors']:   # loud: a broken script means the results below are not the table's (r81: the harness never started)
        md += ['**RUN BROKEN: %d script errors** (listed at the end). The shot and drop results do not mean what they say.' % sum(R['errors'].values()), '']
    md += ['**%s**%s' % ('PASS' if not fails else 'FAIL', (': ' + ', '.join(fails)) if fails else '')] + bmd
    md += ['', 'No shots in the spec yet.'] if not rows else ['',
          '## Shots (window = %% down the bat, pivot 0 %%, and ms after the bat dropped; then %d shots at its centre and 0.5 %% either side, twice as many if one misses, and once more at the best other aim if half or fewer were made; PASS = at least %g %% of them made and ended right)' % (int(su.get('repeat', 5)), 100 * min_rate), '',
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
        md += ['', ('Never ran, or lost in a hole of the log (below): ' if R['holes'] else 'Never ran: ') + ' '.join('%d,%d' % p for p in dmiss)]
    if R['stuck']:
        md += ['', '## Balls the game never let out (freed by the test after 10 s)', '', '| Kicker | At | Item |', '|:--|:--|:--|'] + [
            '| %s | %d,%d | %s |' % ((k['kicker'],) + tuple(k['at']) + (k['after'],)) for k in R['stuck']]
    if R['holes'] or R['lost']:
        md += ['', '## Holes in the log', '', 'VPX starts a new log at 5 MB, and the test can miss the last lines of the old one. What was lost there is unknown, not "not run".', '']
        md += ['- %s: up to %s s after %s s, during %s' % (h['run'], h['s'], h['at'], h['item'] or 'the start') for h in R['holes']]
        md += ['- %s: %s, try %s is not in the log' % (x['run'], x['shot'], ' '.join(map(str, x['tries']))) for x in R['lost']]
        if not R['lost']:
            md += ['', 'No try number is missing.']
    if R['errors']:
        md += ['', '## Script errors', ''] + ['- %d x %s' % (n, e) for e, n in sorted(R['errors'].items(), key=lambda kv: -kv[1])]
    cup_max = CUP_MAX['s']
    if R['cups'] or R['hangs']:
        md += ['', '## Time in the cups at the ramps\' ends', '', 'From getting into the cup to falling below height 20, and to the inlane switch behind it. Longer than %g s to the switch (`test.cup_max_s`) but out by itself = it wobbles. Over %g s, or still there after 5 s = it hangs, a failure.' % (cup_max, 2 * cup_max), '',
               '| Cup | Balls | In the cup: shortest, middle, longest | To the switch: shortest, middle, longest | Switch missed | Wobbles | Hangs |', '|:--|:--|:--|:--|:--|:--|:--|']
        three = lambda v: '%.2f, %.2f, %.2f s' % (min(v), sorted(v)[len(v) // 2], max(v)) if v else '-'
        for name in sorted({c[0] for c in R['cups']} | {h[0] for h in R['hangs']}):
            cs = [c for c in R['cups'] if c[0] == name]
            md.append('| %s | %d | %s | %s | %d | %s | %s |' % (name, len(cs), three([c[1] for c in cs]), three([c[2] for c in cs if c[2] is not None]), sum(c[2] is None for c in cs),
                      *(', '.join('%.1f s' % h[1] for h in R['hangs'] if h[0] == name and hung(h) == bad) or 'none' for bad in (False, True))))
    md += ['', 'Images: `aim_<shot>.png` (each try\'s path: green hit, blue early, red late, grey not judged; thick = the repeats; '
           'cross = aim point), `drops.png` (green = found a way out, red = did not, with a line to where it was last).']
    md += fmd
    ready = []
    if su.get('ready'):
        rmd, ready = ready_table(su, R, build, more)
        md += rmd
    open(os.path.join(out, 'report.md'), 'w', encoding='utf-8').write('\n'.join(md) + '\n')
    rep = {'pass': not fails, 'fails': fails, 'basic': basic, 'script_errors': sum(R['errors'].values()), 'build': os.path.basename(build.rstrip('\\/')), 'created': datetime.datetime.now().isoformat(timespec='seconds'),
           'spec_sha256': info.get('spec_sha256'), 'generator_sha256': info.get('generator_sha256'), 'shots': shot_res,
           'drops': {'planned': len(planned_drops), 'failed': [{'at': p, 'last': d['last']} for p, d in dfail], 'not_run': dmiss},
           'stuck': R['stuck'], 'ready': ready, 'feeds': feeds, 'cups': R['cups'], 'hangs': [h[:2] for h in R['hangs'] if hung(h)], 'wobbles': [h[:2] for h in R['hangs'] if not hung(h)], 'cup_max_s': cup_max,
           'log_holes': R['holes'], 'lost_tries': R['lost']}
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
