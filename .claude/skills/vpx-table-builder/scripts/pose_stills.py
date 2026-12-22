"""Does every moving part move the right way, with its artwork on? VPX stills of a finished build with its motors and coils held in place.

    python -X utf8 pose_stills.py prepare <title> <rev>                a copy of the build whose motors listen to the test: build/<rev>-pose
    python -X utf8 pose_stills.py shoot   <title> <rev> [pose ...]     one off-screen still per pose (about 15 s and one SERVER slot each)
    python -X utf8 pose_stills.py sheet   <title> <rev> <out.jpg> <pose> [pose ...]      stills side by side, with what the table reported

How a part is driven: as the ROM does it, one step earlier than the parts. The copy's motor timer asks ATPoseMech(n) instead of
Controller.GetMech(n), and a coil goes through the table's own SolCallback handler; everything behind that (the walls, the looks block) is the
table's own code, untouched. The build itself is not changed, and the copy is for looking only: never play or install it.

A real game instead of a pose, with the way of a part written down: set AT_POSE to "trace=HouseTurret,HouseStairs" and run Play-Test.ps1 on
<rev>-pose. The ROM drives; at.log gets a TRACE line with the parts' angles and the motors' places every 0.1 s while something moves.
";drain=2" lets the balls of the first two multiballs go but one after 45 s (the test
script never loses a ball), so shots at a lock lead on to the game's third.

Poses: titles/<title>/poses.json
  "poses": {name: {"mech": {"0": 500}, "coil": {"10": 1}, "down": ["sw38"], "open": ["TopRightGate"], "ball": [x, y, h, vx, vy],
                   "at": 1.5, "lamps": "0-0", "view": "crypt"}}
     mech   motor positions as the library reports them; "down" drops a drop target as a ball does; "open" lifts a passive gate;
     do     a line of script run once at "at" seconds; "again": one run every 50 ms from then on (no semicolons in them; atPoseV is a free variable)
     ball   one ball put there at "at" seconds; the picture is taken about 6 s in, so "at" 5.5 catches it on its way
  "views": {name: {"look": [x, y, h], "far": 700, "up": 55, "fov": 25}}      a camera straight in front (toward the player): the point it looks at,
           how far away, how steep above the playfield. No "view": Gary's own camera. VPX's Camera mode cannot turn sideways
  "watch": parts whose state goes into the log at 5 s ("POSE <part> ...")
  "damping": {"sw81": 0.9999}      the copy's spinner keeps turning, so a still shows it at some angle (the log says which)"""
import json
import math
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = r'F:\Spike2\builder'
INVOKE = os.path.join(HERE, '..', '..', 'vpx-table-author', 'shared', 'scripts', 'Invoke-Vpx.ps1')

POSE = r'''
' ---- POSE (pose_stills.py: a copy for pictures only, never the table that is played) ----
Dim atPose : Set atPose = CreateObject("Scripting.Dictionary")
Dim atPoseNext, atPoseLast, atPoseV : atPoseNext = 0
Dim atPoseRead, atPoseAct, atPoseSaid : atPoseRead = False : atPoseAct = False : atPoseSaid = False
Sub ATPoseGet
	Dim w, i, p : atPoseRead = True
	w = Split(CStr(CreateObject("WScript.Shell").Environment("PROCESS")("AT_POSE")), ";")
	For i = 0 To UBound(w)
		p = Split(w(i), "=", 2) : If UBound(p) = 1 Then atPose(p(0)) = p(1)
	Next
End Sub
Function ATPoseMech(n)
	If Not atPoseRead Then ATPoseGet
	If Not atPoseAct And GameTime > 1000 * CDbl("0" & atPose("at")) Then atPoseAct = True : ATPoseDo
	If atPoseAct And n = 0 And atPose.Exists("again") Then Execute atPose("again")
	If Not atPoseSaid And GameTime > 5000 Then atPoseSaid = True : ATPoseSay
	If atPose.Exists("trace") And GameTime >= atPoseNext Then atPoseNext = GameTime + 100 : ATPoseTrace : If atPose.Exists("drain") Then ATPoseDrain
	If atPose.Exists("bot") And GameTime >= atBotTick Then atBotTick = GameTime + 100 : ATBot
	If atPose.Exists("mech" & n) Then ATPoseMech = CDbl(atPose("mech" & n)) Else ATPoseMech = Controller.GetMech(n)
	If n = 3 And atPose.Exists("bot") Then If ATPoseMech <> atBotRaw Then atBotRaw = ATPoseMech : ATLog "M3 " & atBotRaw & " drawn " & Round(HouseTurret.RotZ, 1)   ' every 50 ms
End Function
' "drain" (with a trace, in a real game): 45 s after each of the first <drain> multiballs began, its balls but one go down the drain, so the game can
' have the next one. A multiball begins with three balls in play; a ball the game saves and serves again is drained too
Dim atPoseMulti, atPoseSince, atPoseShut, atPoseFew : atPoseMulti = 0 : atPoseSince = 0 : atPoseShut = 0 : atPoseFew = 0
Sub ATPoseDrain
	Dim b, i, n, k : b = GetBalls : n = 0 : k = -1
	If atPoseShut > 0 And GameTime > atPoseShut Then atPoseShut = 0 : atDrains = BldDrainSpots
	For i = 0 To UBound(b)
		If Not ATInLock(b(i)) And Not (b(i).X >= 850 And b(i).Y > 1900) Then
			n = n + 1 : If b(i).ID <> atTrackID Then k = i
		End If
	Next
	If atPoseSince = 0 Then
		If n >= 3 Then atPoseSince = GameTime : atPoseFew = 0 : atPoseMulti = atPoseMulti + 1 : ATLog "TRACE multiball " & atPoseMulti & ": " & n & " balls"
		Exit Sub
	End If
	If n >= 2 Then
		atPoseFew = 0
	ElseIf atPoseFew = 0 Then
		atPoseFew = GameTime
	ElseIf GameTime > atPoseFew + 8000 Then
		atPoseSince = 0 : ATLog "TRACE multiball " & atPoseMulti & " is over"
	End If
	If n < 2 Or atPoseMulti > CInt(atPose("drain")) Or GameTime < atPoseSince + 45000 Or atPoseShut > 0 Or k < 0 Then Exit Sub
	atDrains = Array() : atPoseShut = GameTime + 2500
	ATLog "TRACE one of " & n & " balls drains" : ATPlace b(k), atPoseSpot(0), atPoseSpot(1) - 60, 0, 12
End Sub
' "bot" (with a trace, in a real game): plays toward one mode with real balls, each put in front of a shot at a shot's speed, so the game sees only
' switches that balls close. "party": the house until three haunts were played and House Party begins (three balls or more), then the other shots;
' the house again once the turret has run for 22 s. "attic": takes over at the third multiball (with drain=2): all shots, and the house every
' 1.6 s while the turret turns. The motor's stands are written down (TURRET stood), and the copy quits when it has seen enough of them
Dim atBotRaw : atBotRaw = -1
Dim atBotTick, atBotShot, atBotK, atBotM, atBotMoved, atBotRun, atBotOn, atBotLane, atBotHouse, atBotStood, atBotSaid, atBotMulti, atBotEnd
atBotTick = 0 : atBotShot = 0 : atBotK = 0 : atBotM = -1 : atBotMoved = -99 : atBotRun = 0 : atBotOn = False : atBotLane = 0 : atBotHouse = 0 : atBotSaid = True : atBotMulti = 0 : atBotEnd = 0
Set atBotStood = CreateObject("Scripting.Dictionary")
Function ATBotRow(n)
	Dim r : ATBotRow = Empty
	For Each r In atTargets
		If r(0) = "shot:" & n Then ATBotRow = r
	Next
End Function
Sub ATBot
	Dim s, b, i, n, k, m, r, w, o, names : s = (GameTime - atT0) / 1000
	If atStep < 3 Or atEnding > 0 Then Exit Sub
	m = BldMechPos(3) : If IsEmpty(m) Then m = 0
	If m <> atBotM Then
		If s - atBotMoved > 4 Then atBotRun = s : ATLog "BOT the turret starts from " & atBotM
		atBotM = m : atBotMoved = s : atBotSaid = False
	ElseIf Not atBotSaid And s - atBotMoved > 0.6 Then
		o = 60 - (CInt(m / 90) Mod 4) : atBotSaid = True : atBotStood(o) = atBotStood(o) + 1
		ATLog "TURRET stood at " & m & " = switch " & o & " (" & atBotStood(o) & "), drawn at " & Round(HouseTurret.RotZ, 1)
	End If
	b = GetBalls : n = 0 : k = -1
	For i = 0 To UBound(b)
		If b(i).X >= 850 And b(i).Y > 1700 Then
			If Abs(b(i).VelY) < 0.5 And s > atBotLane + 4 Then atBotLane = s : Controller.Switch(swLaunch) = True : vpmTimer.AddTimer 200, "Controller.Switch(swLaunch) = False'"
		ElseIf Not ATInLock(b(i)) Then
			n = n + 1
			If Not ATRestSpot(b(i)) And b(i).Y > 600 And b(i).Z < 60 Then
				If k < 0 Then
					k = i
				ElseIf b(i).Y > b(k).Y Then
					k = i
				End If
			End If
		End If
	Next
	If atPose("bot") = "attic" And atPoseMulti < 3 Then Exit Sub
	If n >= 3 And atBotMulti = 0 Then atBotMulti = s : ATLog "BOT " & atPose("bot") & " began: " & n & " balls"
	If UBound(b) < 0 Or atBallSince < 0 Then Exit Sub
	atBallSince = s : atNextFlip = s + 3   ' the test script's own list waits
	If atBotEnd > 0 Then
		If s > atBotEnd Then atBotEnd = s + 99 : ATLog "BOT done" : QuitPlayer 2
		Exit Sub
	End If
	o = IIf(atPose("bot") = "attic", 1, 2)
	If atBotMulti > 0 And atBotStood(57) >= o And atBotStood(58) >= o And atBotStood(59) >= o And atBotHouse >= 6 And s > atBotMoved + 8 Then atBotEnd = s + 6 : Exit Sub
	If k < 0 Then Exit Sub
	w = (s - atBotMoved < 2)   ' the turret is turning, or stands for a moment on its way
	If atBotMulti = 0 Then
		If s < atBotShot + 6 Then Exit Sub
		names = Array("house")
	ElseIf w And (atPose("bot") = "attic" Or s > atBotRun + 22) Then
		If s < atBotShot + IIf(atPose("bot") = "attic", 1.6, 2.4) Then Exit Sub
		names = Array("house") : atBotHouse = atBotHouse + 1
	Else
		If s < atBotShot + 1.6 Then Exit Sub
		names = Array("left orbit", "left ramp", "right ramp", "right loop", "gar", "crypt") : If Not w Then names = Array("left orbit", "left ramp", "right ramp", "house", "right loop", "gar", "crypt")
	End If
	atBotK = atBotK + 1 : r = ATBotRow(names(atBotK Mod (UBound(names) + 1)))
	If IsEmpty(r) Then Exit Sub
	For i = 0 To UBound(b)
		If i <> k And (b(i).X - r(1)) ^ 2 + (b(i).Y - r(2)) ^ 2 < 3600 Then Exit Sub   ' another ball lies there
	Next
	atBotShot = s : ATLog "BOT ball " & b(k).ID & " to " & r(0) & ", " & n & " in play, turret " & m & ", drawn " & Round(HouseTurret.RotZ, 1)
	ATPlace b(k), r(1), r(2), r(3), r(4)
End Sub
Dim atPoseSpot : atPoseSpot = BldDrainSpots()(0)
Sub ATPoseDo
	Dim k, v, b
	For Each k In atPose.Keys
		v = atPose(k)
		If Left(k, 4) = "coil" Then ATLog "POSE coil " & Mid(k, 5) & " " & v : Execute SolCallback(CInt(Mid(k, 5))) & " " & CStr(CBool(CInt(v)))
		If Left(k, 4) = "down" Then Execute Mid(k, 5) & ".IsDropped = True"
		If k = "do" Then Execute v
		If Left(k, 4) = "open" Then Execute Mid(k, 5) & ".Open = True"
		If k = "ball" Then
			v = Split(v, ",")
			Set b = @KICKER@.CreateSizedBallWithMass(25, 1) : @KICKER@.Kick 0, 0.01
			b.X = CDbl(v(0)) : b.Y = CDbl(v(1)) : b.Z = CDbl(v(2)) : b.VelX = CDbl(v(3)) : b.VelY = CDbl(v(4)) : b.VelZ = 0
		End If
	Next
End Sub
Sub ATPoseTrace   ' where these parts and the motors stand, every 0.1 s while something moves
	Dim p, s, i : s = ""
	For Each p In Split(atPose("trace"), ",") : s = s & " " & p & " RotX=" & Round(Eval(p & ".RotX"), 1) & " RotZ=" & Round(Eval(p & ".RotZ"), 1) : Next
	For i = 0 To UBound(BldMechPos) : s = s & " mech" & i & "=" & BldMechPos(i) : Next
	If s <> atPoseLast Then atPoseLast = s : ATLog "TRACE" & s
End Sub
Sub ATPoseSay
	On Error Resume Next
@SAY@
End Sub
' ---- end POSE ----
'''
SAY = {'primitive': ('RotX', 'RotY', 'RotZ', 'TransX', 'TransY', 'TransZ', 'Visible'), 'surface': ('IsDropped', 'Collidable'), 'hittarget': ('IsDropped',),
       'gate': ('CurrentAngle', 'Open'), 'spinner': ('CurrentAngle',), 'ramp': ('Collidable',), 'flipper': ('CurrentAngle',), 'plunger': ('Position',),
       'light': ('State',), 'kicker': ('Enabled',)}


def load(p):
    return json.load(open(p, encoding='utf-8'))


def places(title, rev):
    t = os.path.join(HERE, '..', 'titles', title)
    root = os.path.join(WORK, load(os.path.join(t, 'spec.json'))['table']['work_folder'])
    return load(os.path.join(t, 'poses.json')), os.path.join(root, 'build', rev), os.path.join(root, 'build', rev + '-pose')


def pwsh(*a, env=None):
    return subprocess.run(['pwsh', '-NoProfile', '-File', *a], capture_output=True, text=True, encoding='utf-8', errors='replace', env=env)


def prepare(title, rev):
    J, src, dst = places(title, rev)
    if os.path.exists(dst):
        raise SystemExit(dst + ' is there already: delete it first')
    shutil.copytree(os.path.join(src, 'pack'), os.path.join(dst, 'pack'))
    f = os.path.join(dst, 'pack', 'script.vbs')
    s = open(f, encoding='utf-8-sig', newline='').read()
    s, n = re.subn(r'\bController\.GetMech\(', 'ATPoseMech(', s)
    if not n:
        raise SystemExit('the script asks for no motor')
    say = []
    for w in J['watch']:
        p = load(os.path.join(dst, 'pack', 'parts', w + '.json'))
        say.append('\tATLog "POSE %s" & %s' % (w, ' & '.join('" %s=" & %s.%s' % (k, w, k) for k in SAY[p['$type']])))
    s = s.rstrip() + '\r\n' + POSE.replace('@KICKER@', J['kicker']).replace('@SAY@', '\n'.join(say)).replace('\r\n', '\n').replace('\n', '\r\n')
    open(f, 'w', encoding='utf-8', newline='').write(s)
    for w, d in J.get('damping', {}).items():
        q = os.path.join(dst, 'pack', 'parts', w + '.json')
        p = load(q)
        p['damping'] = d
        json.dump(p, open(q, 'w', encoding='utf-8'), indent=1)
    vpx = [x for x in os.listdir(src) if x.endswith('AUTOTEST.vpx')][0]
    r = pwsh(INVOKE, '-Command', 'Convert', '-Source', os.path.join(dst, 'pack'), '-Dest', os.path.join(dst, vpx), '-PrefPath', os.path.join(dst, 'pref'))
    print(r.stdout[-600:])
    for x in os.listdir(src):
        if x.startswith(vpx[:-4]) and x.endswith(('.ini', '.nix')) or x == 'test-items.json':
            shutil.copy(os.path.join(src, x), dst)
    if not os.path.exists(os.path.join(dst, vpx)):
        raise SystemExit('convert failed')
    print('%d motor reads redirected: %s' % (n, os.path.join(dst, vpx)))


def ini(J, pose, dst, base, table):
    """the test settings with this pose's camera"""
    v = J['views'].get(pose.get('view'))
    t = open(base, encoding='utf-8-sig').read()
    if v:
        (x, y, h), e = v['look'], math.radians(v['up'])
        cy, cz = y + v['far'] * math.cos(e), h + v['far'] * math.sin(e)
        w, b = table['width'], table['height']
        new = {'Mode': 1, 'FOV': v.get('fov', 25), 'LookAt': 100 * (b - (y - h / math.tan(e))) / b, 'PlayerX': x - w / 2, 'PlayerY': cy - b, 'PlayerZ': cz,
               'ScaleX': 1, 'ScaleY': 1, 'ScaleZ': 1, 'Layback': 0, 'Rotation': 0}
        for k, q in new.items():
            t, n = re.subn(r'(?m)^ViewCab%s = .*$' % k, 'ViewCab%s = %.4f' % (k, q) if k != 'Mode' else 'ViewCabMode = 1', t)
            if not n:
                raise SystemExit('%s has no ViewCab%s' % (base, k))
    open(dst, 'w', encoding='utf-8').write(t)
    return dst


def shoot(title, rev, only):
    J, src, dst = places(title, rev)
    table = load(os.path.join(src, 'spec.json'))['table']
    todo = [n for n in J['poses'] if not only or n in only]
    lost = [n for n in only if n not in J['poses']]
    if lost:
        raise SystemExit('no pose ' + ', '.join(lost))
    run, bad = {}, []

    def finish(n):
        out = run.pop(n).communicate()[0]
        p = os.path.join(dst, n, 'run0', 'lamps_%s.png' % J['poses'][n].get('lamps', '0-0'))
        print('%-22s %s' % (n, p if os.path.exists(p) else 'FAILED\n' + out[-800:]), flush=True)
        if not os.path.exists(p):
            bad.append(n)
    os.makedirs(os.path.join(dst, 'ini'), exist_ok=True)
    for n in todo:
        q = J['poses'][n]
        shutil.rmtree(os.path.join(dst, n), ignore_errors=True)
        w = ['mech%s=%s' % kv for kv in q.get('mech', {}).items()] + ['coil%s=%s' % kv for kv in q.get('coil', {}).items()] + ['down%s=1' % k for k in q.get('down', [])]
        w += ['open%s=1' % k for k in q.get('open', [])] + (['ball=' + ','.join(map(str, q['ball']))] if 'ball' in q else []) + ['at=%s' % q.get('at', 1.5)] + [k + '=' + q[k] for k in ('do', 'again') if k in q]
        i = ini(J, q, os.path.join(dst, 'ini', n + '.ini'), J['ini'], table)
        while len(run) >= J.get('at_once', 2):
            finish(next(iter(run)))
        run[n] = subprocess.Popen(['pwsh', '-NoProfile', '-File', os.path.join(HERE, 'Play-Test.ps1'), '-Title', title, '-Rev', rev + '-pose', '-Tag', n, '-LampShow', q.get('lamps', '0-0'), '-Ini', i],
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace', env={**os.environ, 'AT_POSE': ';'.join(w)})
    while run:
        finish(next(iter(run)))
    print('%d stills, %d failed' % (len(todo) - len(bad), len(bad)))
    if bad:
        sys.exit(1)


def said(dst, n):
    f = os.path.join(dst, n, 'run0', 'pref', 'vpinball.log')
    t = open(f, encoding='utf-8', errors='replace').read() if os.path.exists(f) else ''
    return [m[1].strip().strip('"') for m in re.finditer(r'AT [\d.,]+s (?:test: )?POSE (.*)', t)]


def sheet(title, rev, out, names):
    from PIL import Image, ImageDraw
    J, _, dst = places(title, rev)
    T = []
    for n in names:
        n, _, crop = n.partition('@')
        im = Image.open(os.path.join(dst, n, 'run0', 'lamps_%s.png' % J['poses'][n].get('lamps', '0-0'))).convert('RGB')
        if crop:
            im = im.crop([int(v) for v in crop.split(',')])
        im = im.resize((int(im.width * 900 / im.height), 900), 1)
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, im.width, 22], fill=(0, 0, 0))
        d.text((4, 5), n, fill=(255, 255, 0))
        T.append(im)
        print(n, '|', ' | '.join(x for x in said(dst, n) if x.split(' ')[0] in J['poses'][n].get('show', J['watch'])))
    W = Image.new('RGB', (sum(t.width + 6 for t in T), 900))
    x = 0
    for t in T:
        W.paste(t, (x, 0))
        x += t.width + 6
    W.save(out, quality=90)
    print(out, W.size)


if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) >= 3 and a[0] == 'prepare':
        prepare(a[1], a[2])
    elif len(a) >= 3 and a[0] == 'shoot':
        shoot(a[1], a[2], a[3:])
    elif len(a) >= 5 and a[0] == 'sheet':
        sheet(a[1], a[2], a[3], a[4:])
    else:
        raise SystemExit(__doc__)
