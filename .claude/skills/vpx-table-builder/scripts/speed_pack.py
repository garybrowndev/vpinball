"""A test copy of a built table that takes its own picture apart: one thing off (or on) at a time, for Measure-Speed.ps1 -Plan.

    python -X utf8 speed_pack.py --pack <build>/<rev>/pack --out <build>/<new rev>/pack [--step 2500] [--boot 14000] [--hold 30000]

Copies the pack (new folder only) and adds a script block to the copy, nothing else. An AUTOTEST pack is fine too: its test is
switched off. After --boot ms it takes the lamps away
from the ROM, lights all of them, lets one ball roll in a circle on the open playfield, and holds that scene for 8 s. That is the
"base": every run of the same copy has it, so runs that differ only in the table's .ini compare over it. Then it switches one
group per step and back, with the base again after every second step (so a drift shows, and is taken out). Each step writes
"SPD phase <name>" to vpinball.log; speed_report.py --phases cuts the frames by those lines.
Only what a script can switch while the table runs is here (vpinball.idl). Not switchable, so measured by the .ini (-Plan):
the LCD window, motion blur, anti-aliasing and sharpening, the reflection mode. Static parts (solid walls, ramps, rubbers) are
drawn once and cost nothing per frame, so they are left out.

--balls "x,y x,y": no steps at all. The copy keeps its autotest (AUTOTEST pack), and balls lie still at these spots from 1.5 s on. For
lamp-show stills ("still" in a plan, Play-Test -LampShow) of what a setting does to the ball: shadow, reflection, edges.
"""
import argparse, json, os, re, shutil, sys

GROUPS = {   # name -> what it switches; the steps below use them
    'inserts': 'lamps under the playfield (classic lights)', 'bulbs': 'bulbs with halos', 'clear': 'clear ramps, clear walls, pop bumpers',
    'faces': 'lamp faces (windows, dome tops: drawn on top while their lamp is lit)', 'small': 'moving toys, targets, triggers, flippers, gates, spinner, plunger, walls that drop'}
STEPS = ['base', 'ao off', 'ssr off', 'base', 'bloom off', 'reflection off', 'base', 'inserts off', 'bulbs off', 'base', 'fill lights off', 'transmission off', 'base',
         'clear parts off', 'small parts off', 'base', 'lamp faces off', 'small parts not reflected', 'ball shadows on', 'ball shadows off', 'base', 'ao+ssr off', 'ao+reflection off', 'base',
         'ssr+reflection off', 'ao+ssr+reflection off', 'base', 'ball off', 'everything off', 'base']
# steps that would change nothing in this pack are left out (no fill lights, shadows on nowhere, or already on everywhere)


FILL = re.compile(r'F\d')   # the light plan's fill lights (apply_light.py)


def read(pack):
    mats = {}
    for f in os.listdir(os.path.join(pack, 'materials')):
        mats[f[:-5]] = json.load(open(os.path.join(pack, 'materials', f), encoding='utf-8'))
    clear = lambda m: bool(mats.get(m, {}).get('is_opacity_active')) and mats[m].get('opacity', 1) < 0.9999
    g = {k: [] for k in ('inserts', 'bulbs', 'clear', 'clearwall', 'bumper', 'small', 'smallwall', 'faces')}
    for f in sorted(os.listdir(os.path.join(pack, 'parts'))):
        j = json.load(open(os.path.join(pack, 'parts', f), encoding='utf-8')); t = j['$type']; n = j.get('name') or f[:-5]
        if not re.fullmatch(r'[A-Za-z]\w*', n):
            continue
        if t == 'light':
            g['bulbs' if j.get('bulb_light') else 'inserts'].append(n)
        elif t == 'ramp' and j['visible'] and clear(j['material']): g['clear'].append(n)
        elif t == 'surface' and (j['visible'] or j['side_visible']):
            if clear(j['top_material']) or clear(j['side_material']): g['clearwall'].append(n)
            elif j.get('is_droppable') or j.get('droppable'): g['smallwall'].append(n)
        elif t == 'bumper': g['bumper'].append(n)
        elif t == 'primitive' and j.get('visible') and not j.get('use_as_playfield') and n.lower() != 'playfield_mesh':
            if j.get('add_blend') or j.get('lightmap'): g['faces'].append(n)      # a face that glows with its lamp
            elif clear(j.get('material')): g['clear'].append(n)
            elif not j.get('static_rendering'): g['small'].append(n)              # a toy that moves
        elif t in ('hittarget', 'trigger', 'flipper', 'gate', 'spinner', 'plunger') and j.get('visible'): g['small'].append(n)
    return g


def names(var, l):
    """a string of names, in pieces short enough for a script line"""
    out = [f'Dim {var} : {var} = ""']
    for i in range(0, len(l), 12):
        out.append(f'{var} = {var} & "{" ".join(l[i:i + 12])} "')
    return out


def back(a, names_, key, prop):
    """script lines that give every one of these parts its own value of the pack back (one line per value)"""
    by = {}
    for n in names_:
        by.setdefault(json.load(open(os.path.join(a.pack, 'parts', n + '.json'), encoding='utf-8'))[key], []).append(n)
    out = []
    for v, l in by.items():
        for i in range(0, len(l), 12):
            out.append(f'\t\t\t\tSpdProp "{" ".join(l[i:i + 12])}", "{prop}", "{round(v, 4) if isinstance(v, float) else v}"')
    return '\n'.join(out)


def script(g, a):
    small, clear = g['small'] + g['smallwall'], g['clear'] + g['clearwall'] + g['bumper']
    bumper = '\n'.join(back(a, g['bumper'], k, p) for k, p in (('cap_visible', 'CapVisible'), ('base_visible', 'BaseVisible'), ('ring_visible', 'RingVisible'), ('skirt_visible', 'SkirtVisible')))
    s = ["' --- speed test copy (speed_pack.py): takes the picture apart, one step at a time. Never in a real build", 'Dim spdBall, spdI, spdT0', 'spdI = -1']
    for k, l in g.items():
        s += names('spd_' + k, l)
    s += ['Dim spdSteps : spdSteps = ""']
    for x in a.steps: s.append(f'spdSteps = spdSteps & "{x}|"')
    s.append(f'''
Sub SpdProp(l, p, v)   ' property p of every part named in l
	Dim n
	On Error Resume Next
	For Each n In Split(Trim(l), " ")
		If n <> "" Then Execute n & "." & p & " = " & v
		If Err Then Debug.Print "SPD error " & n & "." & p & ": " & Err.Description : Err.Clear
	Next
End Sub
Sub SpdLamps(v)
	SpdProp spd_inserts, "State", v : SpdProp spd_bulbs, "State", v
End Sub
Sub SpdStart   ' the ROM keeps running (its LCD too), but no longer reaches the lamps
	Dim i
	For i = 0 To 260 : Lights(i) = Empty : Next
	SpdLamps 1
	Set spdBall = BallRelease.CreateBall
	BallRelease.Kick 180, 1
	spdT0 = GameTime
	L11.TimerInterval = -1 : L11.TimerEnabled = True
	Debug.Print "SPD start, " & UBound(Split(spdSteps, "|")) & " steps"
	Debug.Print "SPD phase first base"
	vpmTimer.AddTimer {a.hold or 8000}, "SpdNext '"
End Sub
Sub L11_Timer   ' every frame: the ball on its circle, at 1 m/s
	Dim w : w = (GameTime - spdT0) / 1000 * {a.speed} / {a.radius}
	spdBall.X = {a.x} + {a.radius} * Cos(w) : spdBall.Y = {a.y} + {a.radius} * Sin(w) : spdBall.Z = 25
	spdBall.VelX = -Sin(w) * {a.speed / 100:.3f} : spdBall.VelY = Cos(w) * {a.speed / 100:.3f} : spdBall.VelZ = 0
End Sub
Sub SpdOff(s, off)   ' off = True: take it away; False: put it back
	Dim v : v = CStr(Not off)
	Select Case s
		Case "ao off" : If off Then Table1.EnableAO = 0 Else Table1.EnableAO = {a.ao}
		Case "ssr off" : If off Then Table1.EnableSSR = 0 Else Table1.EnableSSR = {a.ssr}
		Case "bloom off" : If off Then Table1.BloomStrength = 0 Else Table1.BloomStrength = {a.bloom}
		Case "reflection off" : If off Then Table1.PlayfieldReflectionStrength = 0 Else Table1.PlayfieldReflectionStrength = {a.refl}
		Case "inserts off" : SpdProp spd_inserts, "Visible", v
		Case "bulbs off" : SpdProp spd_bulbs, "Visible", v
		Case "fill lights off" : SpdProp "{' '.join(n for n in g['bulbs'] if FILL.match(n))}", "Visible", v
		Case "transmission off"
			If off Then
				SpdProp spd_bulbs, "TransmissionScale", 0
			Else
{back(a, g['bulbs'], 'transmission_scale', 'TransmissionScale')}
			End If
		Case "clear parts off"
			SpdProp spd_clear, "Visible", v : SpdProp spd_clearwall, "Visible", v : SpdProp spd_clearwall, "SideVisible", v
			If off Then
				SpdProp spd_bumper, "CapVisible", v : SpdProp spd_bumper, "BaseVisible", v : SpdProp spd_bumper, "RingVisible", v : SpdProp spd_bumper, "SkirtVisible", v
			Else
{bumper}
			End If
		Case "lamp faces off" : SpdProp spd_faces, "Visible", v
		Case "small parts off" : SpdProp spd_small, "Visible", v : SpdProp spd_smallwall, "Visible", v : SpdProp spd_smallwall, "SideVisible", v
		Case "small parts not reflected"
			If off Then
				SpdProp spd_small, "ReflectionEnabled", v : SpdProp spd_smallwall, "ReflectionEnabled", v : SpdProp spd_clear, "ReflectionEnabled", v
				SpdProp spd_clearwall, "ReflectionEnabled", v : SpdProp spd_bumper, "ReflectionEnabled", v
			Else
{back(a, small + clear, 'reflection_enabled', 'ReflectionEnabled')}
			End If
		Case "ball off" : spdBall.Visible = Not off
		Case "ball shadows on", "ball shadows off"
			If off Then
				SpdProp spd_bulbs, "Shadows", Abs(s = "ball shadows on")
			Else
{back(a, g['bulbs'], 'shadows', 'Shadows')}
			End If
		Case "ao+reflection off" : SpdOff "ao off", off : SpdOff "reflection off", off
		Case "ao+ssr off" : SpdOff "ao off", off : SpdOff "ssr off", off
		Case "ssr+reflection off" : SpdOff "ssr off", off : SpdOff "reflection off", off
		Case "ao+ssr+reflection off" : SpdOff "ao+ssr off", off : SpdOff "reflection off", off
		Case "everything off"
			SpdOff "ao+ssr+reflection off", off : SpdOff "bloom off", off : SpdOff "inserts off", off : SpdOff "bulbs off", off
			SpdOff "clear parts off", off : SpdOff "small parts off", off : SpdOff "ball off", off : SpdOff "lamp faces off", off
	End Select
End Sub
Sub SpdNext
	Dim l : l = Split(spdSteps, "|")
	If spdI >= 0 Then SpdOff l(spdI), False
	spdI = spdI + 1
	If spdI >= UBound(l) Then Debug.Print "SPD phase end" : Exit Sub
	SpdOff l(spdI), True
	Debug.Print "SPD phase " & l(spdI)
	vpmTimer.AddTimer {a.step}, "SpdNext '"
End Sub''')
    return '\n'.join(s).replace('\r', '')


def still_balls(at):
    """balls that lie still: each one put back on its spot every frame"""
    n = len(at); put = '\n'.join(f'\tstBall({i}).X = {x} : stBall({i}).Y = {y} : stBall({i}).Z = 25 : stBall({i}).VelX = 0 : stBall({i}).VelY = 0 : stBall({i}).VelZ = 0' for i, (x, y) in enumerate(at))
    return f"""' --- still test copy (speed_pack.py --balls): balls that lie still. Never in a real build
Dim stBall({n - 1}), stNum : stNum = 0
Sub StillBall   ' one after the other, so that none is born inside another
	Set stBall(stNum) = BallRelease.CreateBall
	BallRelease.Kick 180, 1
	stBall(stNum).X = 476 : stBall(stNum).Y = 1000 + 60 * stNum : stBall(stNum).Z = 25
	stNum = stNum + 1
	If stNum < {n} Then
		vpmTimer.AddTimer 50, "StillBall '"
	Else
		L11.TimerInterval = -1 : L11.TimerEnabled = True : Debug.Print "STILL {n} balls placed"
	End If
End Sub
Sub L11_Timer
{put}
End Sub"""


def main():
    p = argparse.ArgumentParser(); p.add_argument('--pack', required=True); p.add_argument('--out', required=True)
    p.add_argument('--step', type=int, default=2500); p.add_argument('--boot', type=int, default=14000, help='from 12 s on the game is up and its LCD runs at 60 pictures a second')
    p.add_argument('--still-ao', action='store_true', help="the table's .ini has DynamicAO = 0: ambient occlusion costs nothing per frame, so its steps are left out")
    p.add_argument('--hold', type=int, default=0, help='no steps: only the base, this many ms')
    p.add_argument('--x', type=float, default=476); p.add_argument('--y', type=float, default=1480); p.add_argument('--radius', type=float, default=100)
    p.add_argument('--speed', type=float, default=1852, help='VPX units per second (1852 = 1 m/s)')
    p.add_argument('--balls', help='no steps, the autotest stays: balls lie still at "x,y x,y ..."')
    a = p.parse_args()
    if os.path.exists(a.out): sys.exit(f'exists (new folders only): {a.out}')
    g = read(a.pack); t = json.load(open(os.path.join(a.pack, 'table.json'), encoding='utf-8'))
    a.ssr, a.ao = int(t['enable_SSR']), int(t['enable_AO'])
    a.bloom, a.refl = round(t['bloom_strength'], 4), int(t['playfield_reflection_strength'])
    sh = {json.load(open(os.path.join(a.pack, 'parts', n + '.json'), encoding='utf-8'))['shadows'] for n in g['bulbs']}
    a.steps = [x for x in STEPS if not (x == 'fill lights off' and not any(FILL.match(n) for n in g['bulbs']) or x == 'lamp faces off' and not g['faces'] or x == 'ball shadows on' and sh == {1} or x == 'ball shadows off' and sh <= {0})]
    gone = [n for n, on in (('ssr', a.ssr), ('ao', a.ao and not a.still_ao)) if not on]   # already off in this build: such a step shows nothing
    a.steps = [x for x in a.steps if x == 'everything off' or not set(x.removesuffix(' off').split('+')) & set(gone)]
    if a.hold: a.steps = []
    src = open(os.path.join(a.pack, 'script.vbs'), encoding='utf-8', newline='').read()
    for need in ('BallRelease', 'L11'):
        if not os.path.exists(os.path.join(a.pack, 'parts', need + '.json')): sys.exit(f'the table has no part {need}')
    hook = re.search(r'^\tBuilderInit\r?$', src, re.M)
    if not hook or re.search(r'Sub L11_Timer', src, re.I): sys.exit('script.vbs: no "BuilderInit" call to hook onto, or L11 has a timer already')
    nl = '\r\n' if '\r\n' in src else '\n'
    own = [x for x in ('AutoTestTimer', 'TrackTimer', 'FlipTimer') if os.path.exists(os.path.join(a.pack, 'parts', x + '.json'))]
    quiet = ''.join(f'{x}.Enabled = False : ' for x in own)   # an AUTOTEST build: its test must not start a game
    if quiet: quiet = nl + f"\tvpmTimer.AddTimer 500, \"{quiet}Debug.Print \"\"SPD autotest off\"\" '\""
    if a.balls:
        at = [tuple(float(v) for v in q.split(',')) for q in a.balls.split()]
        src = src[:hook.end()].rstrip('\r') + nl + "\tvpmTimer.AddTimer 1500, \"StillBall '\"" + src[hook.end():].rstrip() + nl + still_balls(at).replace('\n', nl) + nl
        shutil.copytree(a.pack, a.out); open(os.path.join(a.out, 'script.vbs'), 'w', encoding='utf-8', newline='').write(src)
        return print(f'{len(at)} balls that lie still')
    src = src[:hook.end()].rstrip('\r') + nl + f"\tvpmTimer.AddTimer {a.boot}, \"SpdStart '\"" + quiet + src[hook.end():].replace('\r\n', '\n').replace('\n', nl)
    src = src.rstrip() + nl + script(g, a).replace('\n', nl) + nl
    shutil.copytree(a.pack, a.out)
    open(os.path.join(a.out, 'script.vbs'), 'w', encoding='utf-8', newline='').write(src)
    print({k: len(v) for k, v in g.items()}, 'bloom', a.bloom, 'reflection', a.refl)
    print(f'{len(a.steps)} steps; -Plan needs "seconds": {(a.boot + (a.hold or 8000) + len(a.steps) * a.step) / 1000 + 9:.0f}')


if __name__ == '__main__':
    main()
