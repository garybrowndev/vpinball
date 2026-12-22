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
A shot passes when its window was found and every repeat at the window's centre closed the shot's `made` switches in
that order and ended where `end` says. The drop sweep passes when every planned point reported DROP OK.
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

AT = re.compile(r"AT ([\d,]+\.\d+)s (.*?)'?\s*$")   # 1,033.52 past 999 s (lesson 47)
TRY = re.compile(r'AIM (.+?) try (\d+) (\w+) pct ([\d.]+) fired (-?\d+) ms (-?\d+)(?: balls (\d+))? -> (\w+) first (\S+) path (\S+) (\d+)(?: \(([^)]*)\))?( drained)?')
WIN = re.compile(r'AIM (.+?) window ([\d.]+)-([\d.]+) % \((-?\d+)-(-?\d+) ms[^)]*\), width ([\d.]+) %, centre ([\d.]+) %, holes ([^,]*), (\d+) tries off the pattern(.*)')
REP = re.compile(r'AIM (.+?) repeats (\d+)/(\d+) at ([\d.]+) %')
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
    cur = None
    for l in lines[start:]:
        m = AT.search(l)
        if not m:
            continue
        msg = m.group(2)
        if msg.startswith('track on '):
            cur = {'name': msg[9:], 'pts': [], 'sw': [], 'rescued': False} if msg[9:].startswith('aim:') else None
        elif msg.startswith('track off'):
            if cur:
                if 'caught at the drain' in msg:
                    cur['rescued'] = True
                shot, n, _pct, _phase = cur['name'][4:].rsplit(':', 3)   # aim:<shot>:<try>:<pct>:<phase>
                R['tracks'][(shot, int(n))] = cur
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
                R['stuck'].append({'kicker': k.group(1), 'at': (int(k.group(2)), int(k.group(3))), 'after': k.group(4)})
        elif msg.startswith('DROP OK'):
            d = DROP_OK.match(msg)
            if d:
                R['drops'][(int(d.group(1)), int(d.group(2)))] = {'ok': True, 'where': d.group(3), 't': float(d.group(6).replace(',', ''))}
        elif msg.startswith('DROP FAIL'):
            d = DROP_FAIL.match(msg)
            if d:
                R['drops'][(int(d.group(1)), int(d.group(2)))] = {'ok': False, 'last': (int(d.group(3)), int(d.group(4))), 't': int(d.group(5))}
        elif cur is not None:
            t = re.match(r'TR (-?\d+),(-?\d+)', msg)
            if t:
                cur['pts'].append((int(t.group(1)), int(t.group(2))))
            else:
                s = re.match(r'sw (\d+)', msg)
                if s:
                    cur['sw'].append(int(s.group(1)))


def in_order(sw, made):
    """Index of the last `made` switch if they all closed in that order, else (None, the first one missing)."""
    i = -1
    for m in made:
        try:
            i = sw.index(m, i + 1)
        except ValueError:
            return None, m
    return i, None


FLIP = {}   # flipper geometry for where_back(): set by main() from the spec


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
    fails, rows, shot_res = [], [], []
    blen = {p['name']: float(p['length']) for p in spec['parts'] if p['type'] == 'flipper'}
    for name in planned_aims:
        s = shots[name]
        side = s['flipper']
        L = blen['LeftFlipper' if side == 'L' else 'RightFlipper']
        w = R['window'].get(name)
        tries = R['tries'].get(name, [])
        reps = [t for t in tries if t['phase'] == 'rep']
        made_ok = end_ok_n = 0
        why = []
        for t in reps:
            tr = R['tracks'].get((name, t['try']))
            if not tr:
                why.append('try %d: no path logged' % t['try'])
                continue
            at, miss = in_order(tr['sw'], s['made'])
            if at is None:
                why.append('try %d: switch %s never closed in order (closed %s)' % (t['try'], miss, ' '.join(map(str, tr['sw'])) or '-'))
                continue
            made_ok += 1
            bad = [a for a in s.get('avoid', []) if a in tr['sw'][at + 1:]]   # switches that must not close after the shot (right loop: not the inlane)
            if bad:
                why.append('try %d: closed %s after the shot' % (t['try'], ' '.join(map(str, bad))))
            elif end_ok(tr, at, s.get('end', ['flippers'])):
                end_ok_n += 1
            else:
                why.append('try %d: ended %s, not %s' % (t['try'], end_where(tr), ' or '.join(map(str, s.get('end', ['flippers'])))))
        n = len(reps)
        # search tries that completed the whole shot, not only its first switch
        full = sorted({t['pct'] for t in tries if (name, t['try']) in R['tracks'] and in_order(R['tracks'][(name, t['try'])]['sw'], s['made'])[0] is not None})
        if len(s['made']) > 1:
            why.append('whole shot completed at %s' % (' '.join('%g' % p for p in full) + ' %' if full else 'no contact point tried'))
        need = int(su.get('repeat', 5))
        if name in R['bad']:
            why.insert(0, R['bad'][name])
        elif not w:
            why.insert(0, 'search did not finish (%d tries logged)' % len(tries))
        elif n < need:
            why.insert(0, 'only %d of %d repeats ran' % (n, need))
        ok = bool(w) and n >= need and made_ok == n and end_ok_n == n and name not in R['bad']
        if not ok:
            fails.append('shot ' + name)
        win = ('%g-%g %% (%d-%d ms), centre %g' % (w['lo'], w['hi'], w['ms_lo'], w['ms_hi'], w['centre'])) if w else '-'
        width = ('%g %% = %.1f units' % (w['width'], w['width'] * L / 100)) if w else '-'
        if w and w['note']:
            why.append(w['note'])
        if w and w['holes'] not in ('', 'none'):
            why.append('misses inside the window at %s %%' % w['holes'])
        if w and w['odd']:
            why.append('%d tries off the early/late pattern' % w['odd'])
        rows.append('| %s | %s | %s | %s | %d/%d | %d/%d | %s | %s |' % (
            name, 'left' if side == 'L' else 'right', win, width, made_ok, n, end_ok_n, n, 'PASS' if ok else 'FAIL', '; '.join(why) or '-'))
        shot_res.append({'name': name, 'flipper': side, 'pass': ok, 'window': w, 'made': made_ok, 'ended': end_ok_n, 'repeats': n,
                         'tries': len(tries), 'why': why})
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
          '## Shots (window = %% down the bat, pivot 0 %%, and ms after the bat dropped; then %d shots at its centre)' % int(su.get('repeat', 5)), '',
          '| Shot | Flipper | Window | Width | Made | Ends where expected | Result | Fails |', '|:--|:--|:--|:--|:--|:--|:--|:--|'] + rows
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
