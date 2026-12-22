"""Hear and check a table's mechanical sounds without VPX: the real sound script, run by cscript, fed with balls.

    python -I replay_sounds.py --check <pack>                             fixed cases (wall, landing, ramp, hole, coil ...) and the cost per tick
    python -I replay_sounds.py --replay <pack> <at.log> <from s> <to s> <out.wav>
                                                                          a ball path from a suite test's log: which sounds play, and a WAV of them

<pack>: a built pack with sounds (gen_table.py, or gen_sounds.py --patch). The sound block is cut out of its script.vbs and runs unchanged; the
few VPX objects it reads are stand-ins. The replay knows only what the log has: the followed ball every 20 ms (the suite's TR lines), switches
and coils. Other balls, and hits on rings and gates, are not in it. Loudness as VPX makes it: amplitude = square root of the volume
(SoundPlayer.cpp ApplyVolume). Needs ffmpeg for the WAV.
"""
import json, math, os, re, subprocess, sys, tempfile, wave
import numpy as np

STUBS = r'''
Option Explicit
Dim T : T = 0
Class MockBall : Public ID, X, Y, Z, VelX, VelY, VelZ : End Class
Class MockFlipper : Public X, Y, StartAngle, EndAngle, CurrentAngle : End Class
Class MockTimer : Public Interval, Enabled : End Class
Class MockDebug
	Public Sub Print(s) : WScript.Echo T & "|log|" & s : End Sub
End Class
Class MockTable
	Public Function Option_(n, a, b, c, d, u) : Option_ = d : If n = mSlName Then Option_ = mSlider
	End Function
End Class
Dim Debug : Set Debug = New MockDebug
Dim BldSndTimer : Set BldSndTimer = New MockTimer
Dim Table1 : Set Table1 = New MockTable
Dim LeftFlipper, RightFlipper, ActiveBall, mBalls, mQuiet, mSlider, mSlName
mSlName = ""   ' no slider moved: each option's default
Set LeftFlipper = New MockFlipper : Set RightFlipper = New MockFlipper
LeftFlipper.X = %LX% : LeftFlipper.Y = %LY% : LeftFlipper.StartAngle = 121 : LeftFlipper.EndAngle = 72 : LeftFlipper.CurrentAngle = 121
RightFlipper.X = %RX% : RightFlipper.Y = %RY% : RightFlipper.StartAngle = -121 : RightFlipper.EndAngle = -72 : RightFlipper.CurrentAngle = -121
mBalls = Array() : mQuiet = False
Function GetBalls : GetBalls = mBalls : End Function
Function Setting(a, b) : Setting = %DOF% : End Function
Sub PlaySoundAt(n, x, y, z, loops, vol, rp, pitch, same, restart)
	If rp <> 0 Then Err.Raise 5, , "random pitch"
	If Not mQuiet Then WScript.Echo T & "|play|" & n & "|" & Round(x, 1) & "|" & Round(y, 1) & "|" & loops & "|" & Round(vol, 6) & "|" & pitch & "|" & CInt(same) & "|" & CInt(restart)
End Sub
Sub StopSound(n) : If Not mQuiet Then WScript.Echo T & "|stop|" & n
End Sub
'''
RUN = r'''
Function MakeBall(f)
	Dim b, q : q = Split(f, " ") : Set b = New MockBall
	b.ID = CLng(q(0)) : b.X = CDbl(q(1)) : b.Y = CDbl(q(2)) : b.Z = CDbl(q(3)) : b.VelX = CDbl(q(4)) : b.VelY = CDbl(q(5)) : b.VelZ = CDbl(q(6))
	Set MakeBall = b
End Function
Sub SetBalls(s)
	Dim q, i, a() : q = Split(s, ";")
	If s = "" Then mBalls = Array() : Exit Sub
	ReDim a(UBound(q))
	For i = 0 To UBound(q) : Set a(i) = MakeBall(q(i)) : Next
	mBalls = a
End Sub
SetLocale 1033
BldSndInit
Dim fso, ts, ln, p, sb, i, t0
Set fso = CreateObject("Scripting.FileSystemObject") : Set ts = fso.OpenTextFile(WScript.Arguments(0))
Do Until ts.AtEndOfStream
	ln = ts.ReadLine : p = Split(ln, "|") : T = CDbl(p(0))
	Select Case p(1)
		Case "tick" : SetBalls p(2) : BldSndTimer_Timer
		Case "coil" : BldSndCoil CInt(p(2)), (p(3) = "1")
		Case "flip"
			If p(2) = "0" Then BldSndFlip 0, LeftFlipper, (p(3) = "1") Else BldSndFlip 1, RightFlipper, (p(3) = "1")
			If p(3) = "1" Then LeftFlipper.CurrentAngle = 72 : RightFlipper.CurrentAngle = -72
			If p(3) = "0" Then LeftFlipper.CurrentAngle = 121 : RightFlipper.CurrentAngle = -121
		Case "hit" : Set ActiveBall = MakeBall(p(4)) : Set sb = GetRef(p(2)) : sb CInt(p(3))
		Case "bat" : Set ActiveBall = MakeBall(p(3)) : BldSndBat CDbl(p(2))
		Case "balls" : BldSndBallBall MakeBall(p(3)), MakeBall(p(4)), CDbl(p(2))
		Case "plunger" : BldSndPlunger (p(2) = "1")
		Case "pause" : BldSndQuiet
		Case "slider" : mSlName = p(2) : mSlider = CDbl(p(3)) : BldSndOptions
		Case "steel" : For i = 0 To BldSndRows - 1 : BldSndLow(i) = String(BldSndCols, "M") : Next
		Case "cost"   ' p(2) ticks with p(3) balls rolling about
			mQuiet = True
			ReDim q(CInt(p(3)) - 1)
			For i = 0 To UBound(q) : Set q(i) = MakeBall(i & " " & (150 + 100 * i) & " 900 25 9 7 0") : Next
			mBalls = q : t0 = Timer
			For i = 1 To CLng(p(2)) : BldSndTimer_Timer : q(i Mod (UBound(q) + 1)).VelX = q(i Mod (UBound(q) + 1)).VelX + ((i And 1) * 2 - 1) * 3 : Next
			WScript.Echo T & "|cost|" & p(3) & "|" & Round((Timer - t0) * 1000000 / CLng(p(2)), 1) & "|" & BldSndOff
			mQuiet = False
	End Select
Loop
WScript.Echo T & "|end|" & BldSndOff
'''


def block(pack):
    with open(os.path.join(pack, 'script.vbs'), encoding='utf-8') as f:
        s = f.read()
    a, b = s.index("' ---- MECHANICAL SOUNDS"), s.index("' ---- end MECHANICAL SOUNDS")
    out = s[a:b]
    if re.search(r'\bRnd\b(?!\s*\(the)', re.sub(r"'.*", '', out)):
        raise SystemExit('the sound script uses Rnd')
    return out.replace('Table1.Option(', 'Table1.Option_(')      # a VBScript class cannot have a method called Option


def run(pack, events, dof='""'):
    part = lambda n: json.load(open(os.path.join(pack, 'parts', n + '.json'), encoding='utf-8'))['center']
    L, R = part('LeftFlipper'), part('RightFlipper')
    head = STUBS
    for k, v in (('%LX%', L['x']), ('%LY%', L['y']), ('%RX%', R['x']), ('%RY%', R['y']), ('%DOF%', dof)):
        head = head.replace(k, str(v))
    with tempfile.TemporaryDirectory() as d:
        vbs, ev = os.path.join(d, 'replay.vbs'), os.path.join(d, 'events.txt')
        with open(vbs, 'w', encoding='utf-16') as f:
            f.write(head + block(pack) + RUN)
        with open(ev, 'w', encoding='ascii') as f:
            f.write('\n'.join(events) + '\n')
        r = subprocess.run(['cscript.exe', '//nologo', vbs, ev], capture_output=True, text=True, timeout=300)
    if r.returncode or r.stderr.strip():
        raise SystemExit('cscript: ' + (r.stderr or r.stdout)[-600:])
    return [l.split('|') for l in r.stdout.splitlines() if l]


B = lambda i, x, y, z=25, vx=0, vy=0, vz=0: '%d %g %g %g %g %g %g' % (i, x, y, z, vx, vy, vz)


def check(pack):
    """Fixed cases: what must be heard, and what must not."""
    bad = []

    def case(name, events, want, never=(), dof='""'):
        out = run(pack, events, dof)
        played = [(o[2], float(o[6])) for o in out if o[1] == 'play']
        logs = [o[2] for o in out if o[1] == 'log' and 'error' in o[2]]
        names = [n for n, _ in played]
        ok = not logs and out[-1][2] == 'False' and all(any(w in n for n in names) for w in want) and not any(w in n for w in never for n in names)
        print('%-4s %-46s %s' % ('ok' if ok else 'BAD', name, ', '.join('%s %.3f' % p for p in dict(played).items())[:150] or '(silent)') + ''.join('  ' + l for l in logs))
        if not ok:
            bad.append(name)
        return out

    def fly(i, pts, t0=0):   # a ball at each 10 ms: (x, y, z, vx, vy, vz)
        return ['%.2f|tick|%s' % (t0 + 0.01 * k, B(i, *p)) for k, p in enumerate(pts)]
    still = [(500, 1200, 25, 0, 0, 0)]
    free = [(500 + 10 * k, 1200, 25, 10, 0, 0) for k in range(8)]
    case('a ball lying still', fly(1, still * 6), [], ['Bld_'])
    case('rolling over the playfield', fly(1, free), ['roll_playfield'], ['hit', 'drop'])
    # against the left outer wall (x 18): from the right at 20, back at 9
    case('into the wooden side rail', fly(1, [(63 + 20 * k, 1500, 25, -20, 0, 0) for k in range(5, -1, -1)] + [(49 + 9 * k, 1500, 25, 9, 0, 0) for k in range(3)]),
         ['pinhit_low'], ['metalhit', 'drop'])
    case('turned in the open: nothing there', fly(1, free[:6] + [(530, 1200, 25, -10, 0, 0)]), ['roll'], ['hit'])
    fall = [(500, 1200, 90 - 0.9 * k * k, 6, 0, -1.75 * k) for k in range(5, 9)]
    case('falling 60 onto the playfield', fly(1, fall + [(550, 1200, 26, 6, 0, 3), (556, 1200, 27, 6, 0, 1.2)]), ['ball_drop'], ['hit'])
    case('rolling down the clear left return', fly(1, [(60, 500 + 12 * k, 140, 0, 12, 0) for k in range(8)]), ['roll_ramp_plastic'], ['roll_playfield', 'roll_ramp_metal'])
    case('up the steel left chute', fly(1, [(182 - k, 440 - 15 * k, 70 + 3 * k, -1, -15, 3) for k in range(6)]), ['roll_ramp_metal'], ['roll_playfield', 'plastic'])
    case('gone: into a hole', fly(1, free[:5]) + ['0.06|tick|'], ['kicker_enter'], ['drain'])
    case('gone: into the drain', fly(1, free[:5]) + ['0.055|hit|BldSndC_drain_Hit|0|' + B(1, 434, 1930, 25, 0, 9), '0.06|tick|'], ['drain'], ['kicker_enter'])
    case('coil 1 on, weak hold, off', ['0|coil|1|1', '0.05|coil|1|1', '0.3|coil|1|0'], ['ballrelease'])
    case('coil 19 on and off', ['0|coil|19|1', '3|coil|19|0'], ['Flipperdown'])
    kick = fly(1, [(97, 984, 25, 0, 0, 0)] * 4) + ['0.035|coil|11|1'] + fly(1, [(110, 970, 25, 27, -29, 0), (137, 941, 25, 27, -29, 0)], 0.04)
    case('the trunk throws a ball: no wall knock', kick, ['popper'], ['metalhit', 'pinhit'])
    case('flipper up and down', ['0|flip|0|1', '0.1|flip|0|1', '0.3|flip|0|0'], ['Flipperup', 'Flipperdown'])
    case('flipper sounds off for a real flipper coil (DOF 1)', ['0|flip|0|1', '0.3|flip|0|0'], [], ['Flipper'], dof='"1"')
    case('a pop bumper', fly(1, [(650, 320, 25, -8, -6, 0)] * 3) + ['0.025|hit|BldSndC_bumper_Hit|0|' + B(1, 645, 316, 25, 14, 11)] + fly(1, [(655, 325, 25, 14, 11, 0)], 0.03), ['bumper'], ['metalhit', 'pinhit'])
    case('a slingshot', fly(1, [(260, 1500, 25, -9, 4, 0)] * 3) + ['0.025|hit|BldSndC_slingshot_left_Slingshot|0|' + B(1, 240, 1510, 25, 20, -6)] + fly(1, [(255, 1505, 25, 20, -6, 0)], 0.03),
         ['left_slingshot'], ['pinhit', 'right_'])
    tgt = fly(1, [(170, 1122, 25, -30, 0, 0)] * 3)
    case('a target, hard', tgt + ['0.025|hit|BldSndC_target_Hit|1|' + B(1, 152, 1122, 25, 15, 0)] + fly(1, [(160, 1122, 25, 15, 0, 0)], 0.03), ['target'], ['metalhit', 'pinhit'])
    case('through a gate at 15', fly(1, [(790, 60, 25, 14, 5, 0)] * 2) + ['0.015|hit|BldSndC_gate_Hit|1|' + B(1, 827, 89, 25, 14, 5)], ['gate'], ['metalhit'])
    case('a rubber ring', fly(1, [(150, 1400, 25, -14, 8, 0)] * 3) + ['0.025|hit|BldSndC_rubber_Hit|13|' + B(1, 118, 1411, 25, 10, 6)] + fly(1, [(125, 1415, 25, 10, 6, 0)], 0.03), ['rubber_hit'], ['metalhit', 'pinhit'])
    case('the drop target falls', ['0|hit|BldSndC_drop_target_down_Dropped|0|' + B(1, 279, 370)], ['kicker_enter'])
    case('the spinner', ['0|hit|BldSndC_spinner_Spin|0|' + B(1, 803, 908)], ['fx_spinner'])
    case('the ball on the bat', fly(1, [(400, 1700, 25, 0, 20, 0)] * 2) + ['0.015|bat|18|' + B(1, 400, 1710, 25, 0, -12)] + fly(1, [(400, 1705, 25, 0, -12, 0)], 0.02), ['flip_hit'], ['metalhit'])
    case('two balls', fly(1, [(400, 1200, 25, 9, 0, 0)] * 2) + ['0.015|balls|14|%s|%s' % (B(1, 400, 1200, 25, -2), B(2, 450, 1200, 25, 9))], ['collide'])
    case('plunger pulled and let go', ['0|plunger|1', '0.5|plunger|0'], ['plungerpull', 'Bld_plunger'])
    case('pause stops the rolling', fly(1, free) + ['0.08|pause'], ['roll'])
    out = run(pack, fly(1, free) + ['0.08|pause'])
    if not any(o[1] == 'stop' for o in out):
        bad.append('pause: no StopSound'); print('BAD  pause: no StopSound')
    # the two F12 sliders: VPX plays the root of a volume, so half must be 6 dB less, not 3; 1 must stay as the set says
    flip = lambda t: ['%g|flip|0|1' % (t + .1), '%g|flip|0|0' % (t + .3)]
    roll = lambda t: ['%.2f|%s' % (t + .1 + float(e.split('|')[0]), e.split('|', 1)[1]) for e in fly(1, free) + ['0.08|tick|']]
    for name, sound, act, steps in (('Mechanical sounds', 'Flipperup', flip, (1, .75, .5, .25, .1, .05, 0)), ('Mechanical sounds', 'roll_playfield', roll, (1, .5, .1)),
                                    ('Ball rolling sound', 'roll_playfield', roll, (2, 1.5, 1, .75, .5, .25, .1, 0)), ('Ball rolling sound', 'Flipperup', flip, (2, 1, .1))):
        vol = lambda ev: {int(float(o[0])): float(o[6]) for o in run(pack, ev) if o[1] == 'play' and sound in o[2]}   # the last one of each step
        base = vol(act(0))[0]
        got = vol([e for k, v in enumerate(steps) for e in ['%d|slider|%s|%g' % (k, name, v)] + act(k)])
        moves = name[0] == 'M' or sound[0] == 'r'      # the rolling slider must leave the flippers alone
        db = [10 * math.log10(got[k] / base) if got.get(k) else -math.inf for k in range(len(steps))]
        ok = all(d == -math.inf if moves and not v else abs(d - (20 * math.log10(v) if moves else 0)) < 0.1 for d, v in zip(db, steps))
        print('%-4s F12 "%s", %s: %s' % ('ok' if ok else 'BAD', name, sound, ', '.join('%g = %s' % (v, 'silent' if d == -math.inf else '%.1f dB' % d) for v, d in zip(steps, db))))
        if not ok:
            bad.append('F12 slider "%s", %s' % (name, sound))
    ride = []
    for k in range(24):   # round an arc of radius 300 at speed 40, all steel: one knock, not twenty
        a = math.pi - 40 / 300 * k
        ride.append((450 + 300 * math.cos(a), 450 - 300 * math.sin(a), 25, 40 * math.sin(a), 40 * math.cos(a), 0))
    n = sum(o[1] == 'play' and 'hit' in o[2] for o in run(pack, ['0|steel'] + fly(1, ride)))
    print('%-4s riding a curve at speed 40 for 0.24 s: %d knock(s)' % ('ok' if n <= 2 else 'BAD', n))
    if n > 2:
        bad.append('curve')
    print('cost of a 10 ms tick, measured in cscript with stand-in balls (VPX adds its own object calls and PlaySoundAt):')
    for o in run(pack, ['0|cost|20000|%d' % k for k in (1, 3, 6)]):
        if o[1] == 'cost':
            print('  %s ball(s): %s microseconds%s' % (o[2], o[3], '' if o[4] == 'False' else '  SOUNDS WENT OFF'))
            if o[4] != 'False':
                bad.append('cost run')
    return bad


# ---- a test run's log ----
def events_from_log(pack, log, t0, t1):
    ap = {}
    cdir = os.path.join(pack, 'collections')
    for f in os.listdir(cdir):
        if f.startswith('BldSndC_'):
            for i, n in enumerate(json.load(open(os.path.join(cdir, f), encoding='utf-8'))['parts']):
                ap.setdefault(n, []).append((f[8:-5], i))
    ev, tr = [], []
    with open(log, encoding='utf-8', errors='replace') as f:
        for l in f:
            m = re.search(r"Print 'AT ([\d,]+\.\d+)s (.*)'\s*$", l)
            if not m:
                continue
            t, s = float(m[1].replace(',', '')), m[2]
            if not t0 <= t <= t1:
                continue
            q = s[3:].split(',') if s.startswith('TR ') else []
            if len(q) >= 5:
                tr.append((t, float(q[0]), float(q[1]), float(q[2]) + 25, float(q[3]), float(q[4])))
            elif re.match(r'coil \d+ ', s):
                n = s.split()[1]; on = not s.endswith('False')
                ev.append((t, 'coil|%s|%d' % (n, on)))
                if not s.endswith(('True', 'False')):
                    ev.append((t + 0.1, 'coil|%s|0' % n))
            elif re.match(r'(Left|Right)Flipper up|fire [LR] ', s):
                side = 0 if s.startswith(('Left', 'fire L')) else 1
                ev += [(t, 'flip|%d|1' % side), (t + 0.18, 'flip|%d|0' % side)]
            elif s.startswith('RESCUE') or s.startswith('drained'):
                ev.append((t, 'hit|BldSndC_drain_Hit|0'))
            else:
                m = re.match(r'sw \d+ (pulse|on|spin|down) \((\w+)\)', s)
                for kind, i in ap.get(m[2], []) if m else []:
                    e = {'spin': 'Spin', 'down': 'Dropped'}.get(m[1], 'Slingshot' if 'slingshot' in kind else 'Hit')
                    if (e == 'Dropped') == (kind == 'drop_target_down'):
                        ev.append((t, 'hit|BldSndC_%s_%s|%d' % (kind, e, i)))
    if not tr:
        raise SystemExit('no TR lines with speeds there: use a suite run (Suite-Test.ps1)')
    lines, uid = [], 1
    for k, (t, x, y, z, vx, vy) in enumerate(tr):
        nx = tr[k + 1] if k + 1 < len(tr) else None
        vz = (z - tr[k - 1][3]) / max(1, (t - tr[k - 1][0]) * 100) if k and t - tr[k - 1][0] < 0.05 else 0
        lines.append((t, B(uid, x, y, z, vx, vy, vz)))
        if nx is None or nx[0] - t > 0.05 or math.hypot(nx[1] - x, nx[2] - y) > 160:
            lines.append((t + 0.01, ''))       # the followed ball is gone, or put elsewhere by the test
            uid += 1
        else:                                  # the 10 ms in between: before or after the turn, from where the ball got to
            w = (vx - nx[4], vy - nx[5]); ww = w[0] ** 2 + w[1] ** 2
            n = (nx[0] - t) * 100
            a = ((nx[1] - x - nx[4] * n) * w[0] + (nx[2] - y - nx[5] * n) * w[1]) / ww if ww > 1 else n
            v = (vx, vy) if a >= 1 else (nx[4], nx[5])
            px, py = (x + vx, y + vy) if a >= 1 else (x + a * vx + (1 - a) * nx[4], y + a * vy + (1 - a) * nx[5])
            lines.append((t + 0.01, B(uid, px, py, (z + nx[3]) / 2, v[0], v[1], (nx[3] - z) / n)))
    out = []
    for t, s in lines:
        out.append((t, 1, '%.2f|tick|%s' % (t, s)))
    for t, s in ev:
        if s.startswith('hit'):   # the ball as it is just after the hit: the next line of the path
            b = next((q for u, q in lines if u >= t and q), None)
            if '_drain_' in s:   # logged by the test just after it took the ball away: the last ball before that
                t, b = next(((u + 0.005, q) for u, q in reversed(lines) if u <= t and q), (t, None))
            if b is None:
                continue
            s += '|' + b
        out.append((t, 0, '%.2f|%s' % (t, s)))
    return [s for _, _, s in sorted(out, key=lambda e: (e[0], e[1]))]


RATE = 48000


def pcm(path, cache={}):
    if path not in cache:
        r = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-ac', '1', '-ar', str(RATE), '-f', 'f32le', '-'], capture_output=True, check=True)
        cache[path] = np.frombuffer(r.stdout, np.float32)
    return cache[path]


def rate_of(path):
    import gen_sounds
    return gen_sounds.sample_rate(path)


def render(pack, out, t0, t1, wav, width=952.0):
    """The calls as VPX plays them: amplitude = sqrt(volume), pitch = an offset to the file's own rate, left-right from x."""
    files = {os.path.splitext(f)[0]: os.path.join(pack, 'sounds', f) for f in os.listdir(os.path.join(pack, 'sounds')) if not f.endswith('.json')}
    n = int((t1 - t0 + 3) * RATE)
    mix = {'hits': np.zeros((n, 2), np.float32), 'rolling': np.zeros((n, 2), np.float32)}
    lanes = {}
    peaks = {}
    for o in out:
        if o[1] == 'stop':
            lanes.setdefault(o[2], []).append((float(o[0]), 0, 0, 0.5))
        if o[1] != 'play':
            continue
        t, name, x, loops, vol, pitch = float(o[0]), o[2], float(o[3]), int(o[5]), float(o[6]), float(o[7])
        if loops < 0:
            lanes.setdefault(name, []).append((t, math.sqrt(min(1, vol)), pitch, x / width))
            continue
        a = pcm(files[name]); f = 1 + pitch / rate_of(files[name])
        s = np.interp(np.arange(0, len(a) - 1, f), np.arange(len(a)), a) * math.sqrt(min(1, vol))
        i = int((t - t0) * RATE)
        s = s[:max(0, n - i)]
        r = min(1, max(0, x / width))
        mix['hits'][i:i + len(s), 0] += s * math.cos(r * math.pi / 2)
        mix['hits'][i:i + len(s), 1] += s * math.sin(r * math.pi / 2)
        peaks[name] = max(peaks.get(name, 0), float(np.abs(s).max() if len(s) else 0))
    for name, q in lanes.items():
        a = pcm(files[name]); hz = rate_of(files[name])
        amp, f, pan = np.zeros(n, np.float32), np.ones(n, np.float32), np.full(n, 0.5, np.float32)
        for (t, v, p, r), nx in zip(q, q[1:] + [(q[-1][0] + 0.02, 0, 0, 0.5)]):
            i, j = int((t - t0) * RATE), int((nx[0] - t0) * RATE)
            amp[i:j] = v; f[i:j] = 1 + p / hz; pan[i:j] = r
        amp = np.convolve(amp, np.ones(480) / 480, 'same')
        s = a[(np.cumsum(f) % (len(a) - 1)).astype(int)] * amp
        mix['rolling'][:, 0] += s * np.cos(pan * math.pi / 2); mix['rolling'][:, 1] += s * np.sin(pan * math.pi / 2)
        peaks[name] = float(np.abs(s).max())
    both = mix['hits'] + mix['rolling']
    db = lambda v: 20 * math.log10(max(float(v), 1e-6))
    print('loudest: %.1f dB (above 0 it would clip in VPX too); hits %.1f dB, rolling %.1f dB' % (db(np.abs(both).max()), db(np.abs(mix['hits']).max()), db(np.abs(mix['rolling']).max())))
    for k, v in sorted(peaks.items(), key=lambda kv: -kv[1]):
        print('  %-40s %6.1f dB' % (k, db(v)))
    y = (np.clip(both, -1, 1) * 32767).astype('<i2')
    with wave.open(wav, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(RATE); w.writeframes(y.tobytes())
    print('wrote', wav, '%.1f s' % (n / RATE))


def replay(pack, log, t0, t1, wav):
    ev = events_from_log(pack, log, t0, t1)
    out = run(pack, ev)
    off = [o for o in out if o[1] == 'log' and 'error' in o[2]]
    count = {}
    for o in out:
        if o[1] == 'play' and o[5] != '-1':
            count[o[2]] = count.get(o[2], 0) + 1
    ticks = sum('|tick|' in e for e in ev)
    calls = sum(o[1] in ('play', 'stop') for o in out)
    print('%d ticks, %d sound calls (%.2f per tick), one-shots: %s' % (ticks, calls, calls / max(1, ticks), ', '.join('%s x%d' % kv for kv in sorted(count.items(), key=lambda kv: -kv[1]))))
    for o in out:
        if o[1] == 'play' and o[5] != '-1':
            print('  %8.2f  %-26s at %4.0f,%4.0f  volume %.3f' % (float(o[0]), o[2], float(o[3]), float(o[4]), float(o[6])))
    render(pack, out, t0, t1, wav)
    return off


if __name__ == '__main__':
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    a = sys.argv[1:]
    if len(a) == 2 and a[0] == '--check':
        bad = check(a[1])
        print('all cases ok' if not bad else 'FAILED: ' + ', '.join(bad))
    elif len(a) == 6 and a[0] == '--replay':
        bad = replay(a[1], a[2], float(a[3]), float(a[4]), a[5])
    else:
        raise SystemExit(__doc__)
    sys.exit(1 if bad else 0)
