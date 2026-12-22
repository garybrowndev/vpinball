' ---- MECHANICAL SOUNDS (gen_sounds.py; titles/<set>/sounds.json says which part makes which sound, sound-sets/*.json which file) ----
' Our own code. It must not change how the table plays, so it only reads: it never writes to a ball or a part, never uses Rnd (the
' kicks and VPW's bouncer take their numbers from it) and never asks PlaySound for a random pitch (VPX takes that from the generator
' its physics uses: SoundPlayer.cpp rand_mt_01). An error in here is logged once and switches the sounds off, nothing else.
'
' Where a sound comes from:
'   a coil           BldSndCoil n, e        one call in the coil's SolCallback sub     (trough, kicks, post, gate, lid, target reset)
'   a flipper        BldSndFlip side, f, e  one call in its coil sub
'   an event         BldSndC_<kind>_Hit     a collection per kind of sound: VPX fires it beside the part's own Hit sub, so nothing is hooked twice
'   a moving part    BldSndMoves, 20 ms    where the part is now, against where it was: a motor hums while its part moves, a coil's lid knocks when it gets there
'   everything else  BldSndTimer, 10 ms     the ball's own movement: it turned sharply = it hit a wall, it stopped falling = it landed,
'                                           it rolls, or it is gone = it fell into a hole. The map below says what is at that place.
' Walls have no hit event on purpose. VPX drops a second hit event within half a unit of the last one (collide.cpp FireHitEvent,
' collideex.cpp LineSegSlingshot::Collide), so a wall that reports its hits could swallow a rubber's (its dampener) or a slingshot's.
'
' Place: VPX's PlaySoundAt(name, x, y, z, ...) turns table x and y into left-right and front-back by itself, the same curve the
' AudioPan / AudioFade functions of older tables make by hand (SoundPlayer.cpp Play). VPX has it since 2026-10-05 (b6017d4a0).

Const BldSndBalls = %SND_BALLS%        ' balls that can be on the table at once (the trough's)
Const BldSndCell = %SND_CELL%          ' size of a map cell in VPX units
Const BldSndRows = %SND_ROWS%
Const BldSndCols = %SND_COLS%

Dim BldSndOff : BldSndOff = True   ' until BldSndInit, and after an error: a sound must never stop the game
Dim BldSndVol : BldSndVol = 1      ' F12 "Mechanical sounds"
Dim BldSndRoll : BldSndRoll = 1    ' F12 "Ball rolling sound"
Dim BldSndTick : BldSndTick = 0
Dim BldSndR : BldSndR = CLng(12345)   ' our own random numbers
Dim BldSndLow(%SND_ROWS%), BldSndHigh(%SND_ROWS%), BldSndRamp(%SND_ROWS%)   ' what a ball hits below and above height 50, and what it rolls on up there
Dim BldSndLoop(3)                  ' the rolling sounds: 1 playfield, 2 plastic ramp, 3 steel ramp
' per ball (a slot each): its ID (-1: free), place and velocity at the last tick, the last knock, until when a knock is already played
Dim BldSndId(%SND_BALLS%), BldSndSeen(%SND_BALLS%), BldSndX(%SND_BALLS%), BldSndY(%SND_BALLS%), BldSndVX(%SND_BALLS%), BldSndVY(%SND_BALLS%), BldSndVZ(%SND_BALLS%)
Dim BldSndLastT(%SND_BALLS%), BldSndLastS(%SND_BALLS%), BldSndHeld(%SND_BALLS%), BldSndOn(%SND_BALLS%), BldSndLeft(%SND_BALLS%)
' per moving part: its three sounds (motor: running, starting, stopping; lid: there, back), place, the last place seen and when; since when it runs (0: it rests),
' whether its loop plays, how far the fading out is, how long it may stand before it counts as stopped (ticks), and its own small difference in pitch (Hz)
Dim BldSndMvN, BldSndMvA(%SND_MOVES%), BldSndMvB(%SND_MOVES%), BldSndMvC(%SND_MOVES%), BldSndMvX(%SND_MOVES%), BldSndMvY(%SND_MOVES%), BldSndMvP(%SND_MOVES%), BldSndMvT(%SND_MOVES%)
Dim BldSndMvOn(%SND_MOVES%), BldSndMvLoop(%SND_MOVES%), BldSndMvFade(%SND_MOVES%), BldSndMvHold(%SND_MOVES%), BldSndMvTune(%SND_MOVES%), BldSndMvLid(%SND_MOVES%), BldSndMvTo(%SND_MOVES%), BldSndMvBack(%SND_MOVES%)
Dim BldSndCoilOn(68), BldSndCoilOff(68), BldSndCoilX(68), BldSndCoilY(68), BldSndCoilIs(68), BldSndFlipIs(1), BldSndPullT
%SND_DIMS%

Class BldSndKind
	Public Names, Hz, HzFull, Vary   ' per file: its name in the table; pitch, pitch at full strength and random spread in Hz (VPX adds them to the file's own rate)
	Public N, Volume, FullAt, From, PerPart, Turn
End Class
Function BldSndNew(names, hz, hzFull, vary, volume, fullAt, from, perPart)
	Dim k : Set k = New BldSndKind
	k.Names = names : k.Hz = hz : k.HzFull = hzFull : k.Vary = vary
	k.N = UBound(names) + 1 : k.Volume = volume : k.FullAt = fullAt : k.From = from : k.PerPart = perPart : k.Turn = 0
	Set BldSndNew = k
End Function

' ---- the calls the table makes ----
Sub BldSndInit   ' last line of Table1_Init
	On Error Resume Next
	BldSndStart
	If Err.Number <> 0 Then BldSndFail "start"
End Sub
Sub BldSndOptions   ' Table1_OptionEvent: two sliders in the F12 menu
	' squared: VPX plays the square root of a volume (SoundPlayer.cpp ApplyVolume), so without it half was only 3 dB less and 0.05 only 13. Now 6 and 26; 1 stays 1,
	' and the rolling ball at 2 is 6 dB louder, not 3 (a fast one is at VPX's limit already and stays as it is)
	BldSndVol = Table1.Option("Mechanical sounds", 0, 1, 0.05, 1, 1) ^ 2
	BldSndRoll = Table1.Option("Ball rolling sound", 0, 2, 0.1, 1, 1) ^ 2
End Sub
Sub BldSndCoil(n, e)
	If BldSndOff Then Exit Sub
	On Error Resume Next
	BldSndDoCoil n, CBool(e)
	If Err.Number <> 0 Then BldSndFail "coil " & n
End Sub
Sub BldSndFlip(side, f, e)   ' side 0 left, 1 right
	If BldSndOff Then Exit Sub
	On Error Resume Next
	BldSndDoFlip side, f, CBool(e)
	If Err.Number <> 0 Then BldSndFail "flipper"
End Sub
Sub BldSndBat(speed)   ' a flipper's Collide: how hard the ball and the bat met
	If BldSndOff Then Exit Sub
	On Error Resume Next
	BldSndKnock BldSnd_flipper_hit, ActiveBall, speed, 3
	If Err.Number <> 0 Then BldSndFail "bat"
End Sub
Sub BldSndBallBall(b1, b2, speed)   ' OnBallBallCollision
	If BldSndOff Then Exit Sub
	On Error Resume Next
	BldSndKeep b2, 1
	BldSndKnock BldSnd_ball_ball, b1, speed, 1
	If Err.Number <> 0 Then BldSndFail "two balls"
End Sub
Sub BldSndPlunger(down)   ' the plunger key (a real plunger on the cabinet makes its own noise; its ball is heard by the tick)
	If BldSndOff Then Exit Sub
	On Error Resume Next
	If down Then
		BldSndPlay BldSnd_plunger_pull, 0, BldSndPlX, BldSndPlY, 1
	Else
		StopSound BldSnd_plunger_pull.Names(0)
		BldSndPlay BldSnd_plunger_release, 0, BldSndPlX, BldSndPlY, 1
		BldSndPullT = BldSndTick
	End If
	If Err.Number <> 0 Then BldSndFail "plunger"
End Sub
Sub BldSndQuiet   ' Table1_Paused: VPX pauses the music, not a loop (player.cpp)
	If BldSndOff Then Exit Sub
	BldSndLoopsStop
End Sub
Sub BldSndTimer_Timer
	If BldSndOff Then Exit Sub
	On Error Resume Next
	BldSndStep
	If Err.Number <> 0 Then BldSndFail "tick"
End Sub

' ---- inside ----
Sub BldSndFail(where)   ' one line in vpinball.log (the log review looks for "Runtime error"), then silence
	Debug.Print "BLD sounds off. Runtime error in the sounds (" & where & "): " & Err.Number & " " & Err.Description
	BldSndOff = True
	Err.Clear
	BldSndTimer.Enabled = False
	On Error Resume Next
	BldSndLoopsStop   ' or a loop would go on for ever
End Sub
Sub BldSndLoopsStop
	Dim i
	For i = 0 To BldSndBalls - 1 : BldSndRollStop i : Next
	For i = 0 To BldSndMvN - 1
		If Not BldSndMvLid(i) Then BldSndHumStop i : BldSndMvOn(i) = 0
	Next
End Sub
Sub BldSndStart
	Dim i
	For i = 0 To BldSndRows - 1
		BldSndLow(i) = String(BldSndCols, ".") : BldSndHigh(i) = BldSndLow(i) : BldSndRamp(i) = BldSndLow(i)
	Next
	For i = 0 To BldSndBalls - 1 : BldSndId(i) = -1 : BldSndOn(i) = 0 : Next
	BldSndPullT = -1000 : BldSndMvN = 0
	BldSndData
	' a coil the cabinet has for real (DOF): the player's setting says whether its sound plays too (1: the coil only)
	BldSndDof "DOFFlippers", Array(BldSnd_flipper_up, BldSnd_flipper_down)
	BldSndDof "DOFContactors", Array(BldSnd_bumper, BldSnd_slingshot_left, BldSnd_slingshot_right, BldSnd_trough, BldSnd_autoplunger, BldSnd_kick, BldSnd_coil_on, BldSnd_coil_off, BldSnd_clunk_on, BldSnd_clunk_off)
	BldSndDof "DOFGear", Array(BldSnd_motor_run, BldSnd_motor_start, BldSnd_motor_stop, BldSnd_motor_small_run, BldSnd_motor_small_start, BldSnd_motor_small_stop)
	BldSndDof "DOFDropTargets", Array(BldSnd_drop_target_down, BldSnd_drop_target_up)
	BldSndOff = False
	BldSndTimer.Interval = 10
	BldSndTimer.Enabled = True
	Debug.Print "BLD sounds on: " & BldSndSet
End Sub
Sub BldSndDof(name, kinds)
	Dim v, k
	v = Setting("Controller", name)
	If v <> "1" Then Exit Sub
	For Each k In kinds : k.N = 0 : Next
End Sub
Sub BldSndMap(row, low, high, ramp)   ' BldSndData: one row of the three maps
	BldSndLow(row) = low : BldSndHigh(row) = high : BldSndRamp(row) = ramp
End Sub
Sub BldSndAt(n, x, y, kOn, kOff)   ' BldSndData: a coil's sounds and place
	Set BldSndCoilOn(n) = kOn : Set BldSndCoilOff(n) = kOff
	BldSndCoilX(n) = x : BldSndCoilY(n) = y : BldSndCoilIs(n) = False
End Sub

Sub BldSndMotorAt(i, kRun, kStart, kStop, x, y, hold, tune)   ' BldSndData: a part a motor moves
	Set BldSndMvA(i) = kRun : Set BldSndMvB(i) = kStart : Set BldSndMvC(i) = kStop
	BldSndMvX(i) = x : BldSndMvY(i) = y : BldSndMvHold(i) = hold : BldSndMvTune(i) = tune
	BldSndMvP(i) = Empty : BldSndMvOn(i) = 0 : BldSndMvLoop(i) = False : BldSndMvFade(i) = 0 : BldSndMvLid(i) = False
	If BldSndMvN <= i Then BldSndMvN = i + 1
End Sub
Sub BldSndLidAt(i, kOn, kOff, x, y, there, back)   ' BldSndData: a part a coil moves, and its two ends
	Set BldSndMvA(i) = kOn : Set BldSndMvB(i) = kOff
	BldSndMvX(i) = x : BldSndMvY(i) = y : BldSndMvTo(i) = there : BldSndMvBack(i) = back
	BldSndMvP(i) = Empty : BldSndMvLid(i) = True
	If BldSndMvN <= i Then BldSndMvN = i + 1
End Sub

Sub BldSndPlay(k, part, x, y, v)   ' one sound at a place; v: 0 to 1, how much of the kind's volume
	Dim i, vol
	If k.N = 0 Then Exit Sub
	vol = k.Volume * v * BldSndVol
	If vol < 0.0003 Then Exit Sub   ' more than 35 dB down
	If k.PerPart Then
		i = part Mod k.N
	Else
		i = k.Turn : k.Turn = (i + 1) Mod k.N
	End If
	BldSndR = (BldSndR * 171 + 11213) Mod 53125
	PlaySoundAt k.Names(i), x, y, 0, 1, vol, 0, CLng(k.Hz(i) + k.Vary(i) * (BldSndR / 26562.5 - 1)), False, True
End Sub
Function BldSndLoud(k, s)   ' a hit of strength s, 0 to 1. VPX takes the square root, so what is heard grows in step with the hit
	BldSndLoud = 0
	If s < k.From Then Exit Function
	If s >= k.FullAt Then BldSndLoud = 1 : Exit Function
	BldSndLoud = (s / k.FullAt) ^ 2
End Function
Function BldSndSlot(id)
	Dim i
	For i = 0 To BldSndBalls - 1
		If BldSndId(i) = id Then BldSndSlot = i : Exit Function
	Next
	BldSndSlot = -1
End Function
Sub BldSndKeep(b, ticks)   ' what moves this ball now is already heard: the tick must not take it for a wall
	Dim i : i = BldSndSlot(b.ID)
	If i >= 0 Then If BldSndHeld(i) < BldSndTick + ticks Then BldSndHeld(i) = BldSndTick + ticks
End Sub
Sub BldSndKeepNear(x, y, r, ticks)
	Dim i
	For i = 0 To BldSndBalls - 1
		If BldSndId(i) >= 0 Then
			If Abs(BldSndX(i) - x) < r And Abs(BldSndY(i) - y) < r Then BldSndHeld(i) = BldSndTick + ticks
		End If
	Next
End Sub
Function BldSndAgain(i, s)   ' the same knock still going on: quiet for 60 ms, and as long as the ball rides along a curved wall, unless it gets harder
	Dim ago : ago = BldSndTick - BldSndLastT(i)
	BldSndAgain = (ago < 6 And s < 1.5 * BldSndLastS(i))
	If Not BldSndAgain Then BldSndLastS(i) = s
	If Not BldSndAgain Or ago < 3 Then BldSndLastT(i) = BldSndTick   ' pushed again within 20 ms = riding
End Function
Sub BldSndKnock(k, b, s, ticks)   ' ball b met a part that reports it, with strength s
	Dim i : i = BldSndSlot(b.ID)
	If i < 0 Then Exit Sub
	If BldSndHeld(i) < BldSndTick + ticks Then BldSndHeld(i) = BldSndTick + ticks
	If BldSndAgain(i, s) Then Exit Sub
	BldSndPlay k, 0, b.X, b.Y, BldSndLoud(k, s)
End Sub
Sub BldSndHit(k, b)   ' a part's Hit: as hard as the ball's velocity changed since the last tick
	Dim i : i = BldSndSlot(b.ID)
	If i < 0 Or BldSndOff Then Exit Sub
	BldSndKnock k, b, Sqr((b.VelX - BldSndVX(i)) ^ 2 + (b.VelY - BldSndVY(i)) ^ 2), 1
End Sub
Sub BldSndPass(k, b)   ' the ball pushes through a gate: as loud as it is fast
	If BldSndOff Then Exit Sub
	BldSndPlay k, 0, b.X, b.Y, BldSndLoud(k, Sqr(b.VelX ^ 2 + b.VelY ^ 2))
End Sub

Sub BldSndDoCoil(n, e)
	Dim k
	If e = BldSndCoilIs(n) Then Exit Sub   ' a Spike 2 coil goes from full power to a weak hold: still on
	BldSndCoilIs(n) = e
	If e Then Set k = BldSndCoilOn(n) Else Set k = BldSndCoilOff(n)
	If e Then BldSndKeepNear BldSndCoilX(n), BldSndCoilY(n), 60, 3
	BldSndPlay k, 0, BldSndCoilX(n), BldSndCoilY(n), 1
End Sub
Sub BldSndDoFlip(side, f, e)
	Dim up
	If e = BldSndFlipIs(side) Then Exit Sub
	BldSndFlipIs(side) = e
	up = (f.CurrentAngle - f.StartAngle) / (f.EndAngle - f.StartAngle)   ' where the bat is: 0 at rest, 1 up
	If up < 0 Then up = 0
	If up > 1 Then up = 1
	BldSndKeepNear f.X, f.Y, 150, 6   ' the balls it throws
	If e Then
		BldSndPlay BldSnd_flipper_up, side, f.X, f.Y, 1 - 0.7 * up
	ElseIf up > 0.1 Then
		BldSndPlay BldSnd_flipper_down, side, f.X, f.Y, up
	End If
End Sub

Sub BldSndStep   ' every 10 ms: each ball against what it did 10 ms ago
	Dim bl, i, id, x, y, z, vx, vy, vz, dx, dy, dz, w, m
	BldSndTick = BldSndTick + 1
	For Each bl In GetBalls
		id = bl.ID : i = BldSndSlot(id)
		x = bl.X : y = bl.Y : vx = bl.VelX : vy = bl.VelY : vz = bl.VelZ
		If i < 0 Then
			i = BldSndSlot(-1)
			If i >= 0 Then BldSndId(i) = id : BldSndLastT(i) = -1000 : BldSndLastS(i) = 0 : BldSndHeld(i) = BldSndTick + 3 : BldSndLeft(i) = False : dz = 0
		Else
			dx = vx - BldSndVX(i) : dy = vy - BldSndVY(i) : dz = vz - BldSndVZ(i)
			w = dx * dx + dy * dy
			If w > 4 And BldSndTick > BldSndHeld(i) Then BldSndWall i, x, y, vx, vy, dx, dy, w, bl.Z
			If dz > 2 And BldSndVZ(i) < -2 Then BldSndLand x, y, bl.Z, dz
		End If
		If i >= 0 Then
			BldSndSeen(i) = BldSndTick : BldSndX(i) = x : BldSndY(i) = y : BldSndVX(i) = vx : BldSndVY(i) = vy : BldSndVZ(i) = vz
			If (BldSndTick + i) And 1 Then   ' the rolling sound follows the ball every 20 ms
				w = vx * vx + vy * vy : m = 0
				If w > 1 And dz > -1.2 Then   ' losing 1.75 each tick = falling free, it touches nothing
					z = bl.Z
					If z < 30 Then
						If z > 0 Then m = 1
					Else
						m = InStr("PM", BldSndCellAt(BldSndRamp, x, y)) : If m > 0 Then m = m + 1
					End If
				End If
				If BldSndOn(i) <> m Then BldSndRollStop i
				If m > 0 Then BldSndRollOn i, m, x, y, Sqr(w)
			End If
		End If
	Next
	For i = 0 To BldSndBalls - 1
		If BldSndId(i) >= 0 And BldSndSeen(i) <> BldSndTick Then   ' gone: down a hole, unless a drain already said so
			BldSndRollStop i
			If Not BldSndLeft(i) Then BldSndPlay BldSnd_hole, 0, BldSndX(i), BldSndY(i), 1
			BldSndId(i) = -1
		End If
	Next
	If BldSndTick And 1 Then BldSndMoves
End Sub
Sub BldSndMoves   ' every 20 ms: each moving part against where it was
	Dim i, p
	For i = 0 To BldSndMvN - 1
		p = BldSndMoveAt(i)
		If Not IsEmpty(p) Then
			If IsEmpty(BldSndMvP(i)) Then BldSndMvP(i) = p   ' the first look
			If BldSndMvLid(i) Then
				If p <> BldSndMvP(i) Then
					BldSndMvP(i) = p
					If Abs(p - BldSndMvTo(i)) < 0.01 Then BldSndPlay BldSndMvA(i), 0, BldSndMvX(i), BldSndMvY(i), 1
					If Abs(p - BldSndMvBack(i)) < 0.01 Then BldSndPlay BldSndMvB(i), 0, BldSndMvX(i), BldSndMvY(i), 1
				End If
			Else
				BldSndMotor i, p
			End If
		End If
	Next
End Sub
Sub BldSndMotor(i, p)
	Dim n
	If p <> BldSndMvP(i) Then
		BldSndMvP(i) = p : BldSndMvT(i) = BldSndTick
		If BldSndMvOn(i) = 0 Then   ' it starts. The file has the first 0.2 s, the loop comes in under it from 60 to 160 ms
			BldSndHumStop i
			BldSndMvOn(i) = BldSndTick
			BldSndPlay BldSndMvB(i), i, BldSndMvX(i), BldSndMvY(i), 1
		End If
	End If
	If BldSndMvOn(i) > 0 Then
		If BldSndTick - BldSndMvT(i) < BldSndMvHold(i) Then
			n = BldSndTick - BldSndMvOn(i)
			If n > 6 And (n <= 16 Or n Mod 20 = 0) Then BldSndHum i, (n - 6) / 10   ' at full strength only every 0.2 s: the F12 slider may have moved
		Else   ' it stands: the file has the running down, and the loop goes out under it
			BldSndPlay BldSndMvC(i), i, BldSndMvX(i), BldSndMvY(i), 1
			BldSndMvOn(i) = 0
			If BldSndMvLoop(i) Then BldSndMvFade(i) = 3
		End If
	ElseIf BldSndMvFade(i) > 0 Then
		BldSndMvFade(i) = BldSndMvFade(i) - 1
		If BldSndMvFade(i) = 0 Then BldSndHumStop i Else BldSndHum i, BldSndMvFade(i) / 3
	End If
End Sub
Sub BldSndHum(i, part)   ' the loop of motor i, at a part of its strength (squared: VPX plays the root)
	Dim k, v : Set k = BldSndMvA(i)
	If k.N = 0 Then Exit Sub
	If part > 1 Then v = 1 Else v = part * part
	PlaySoundAt k.Names(0) & i, BldSndMvX(i), BldSndMvY(i), 0, -1, k.Volume * v * BldSndVol, 0, CLng(k.Hz(0) + BldSndMvTune(i)), True, False
	BldSndMvLoop(i) = True
End Sub
Sub BldSndHumStop(i)
	If BldSndMvLoop(i) Then StopSound BldSndMvA(i).Names(0) & i
	BldSndMvLoop(i) = False : BldSndMvFade(i) = 0
End Sub
Function BldSndCellAt(map, x, y)
	Dim r, c
	BldSndCellAt = "."
	r = Int(y / BldSndCell) : c = Int(x / BldSndCell)
	If r < 0 Or c < 0 Or r >= BldSndRows Or c >= BldSndCols Then Exit Function
	BldSndCellAt = Mid(map(r), c + 1, 1)
End Function
Sub BldSndWall(i, x, y, vx, vy, dx, dy, w, z)   ' the ball turned: find where it touched and what is there
	Dim s, a, px, py, c
	s = Sqr(w)
	' the part of the last 10 ms before the hit: place now = place then + a x old velocity + (1 - a) x new velocity
	a = -((x - BldSndX(i) - vx) * dx + (y - BldSndY(i) - vy) * dy) / w
	If a < 0 Then a = 0
	If a > 1 Then a = 1
	px = BldSndX(i) + a * BldSndVX(i) - 25 * dx / s   ' the ball's edge on the far side of the way it was pushed
	py = BldSndY(i) + a * BldSndVY(i) - 25 * dy / s
	If z < 50 Then c = BldSndCellAt(BldSndLow, px, py) Else c = BldSndCellAt(BldSndHigh, px, py)
	If c = "." Then Exit Sub
	If BldSndAgain(i, s) Then Exit Sub
	Select Case c
		Case "M" : BldSndPlay BldSnd_metal, 0, px, py, BldSndLoud(BldSnd_metal, s)
		Case "P" : BldSndPlay BldSnd_plastic, 0, px, py, BldSndLoud(BldSnd_plastic, s)
		Case "W" : BldSndPlay BldSnd_wood, 0, px, py, BldSndLoud(BldSnd_wood, s)
		Case "A" : BldSndPlay BldSnd_apron, 0, px, py, BldSndLoud(BldSnd_apron, s)
		Case "L" : If BldSndTick - BldSndPullT > 30 Then BldSndPlay BldSnd_plunger_release, 0, px, py, BldSndLoud(BldSnd_metal, s)   ' a real plunger: no key
	End Select
End Sub
Sub BldSndLand(x, y, z, s)   ' the ball fell and stopped falling
	If z < 35 Then
		BldSndPlay BldSnd_ball_drop, 0, x, y, BldSndLoud(BldSnd_ball_drop, s)
	Else
		Select Case BldSndCellAt(BldSndRamp, x, y)
			Case "P" : BldSndPlay BldSnd_plastic, 0, x, y, BldSndLoud(BldSnd_plastic, s)
			Case "M" : BldSndPlay BldSnd_metal, 0, x, y, BldSndLoud(BldSnd_metal, s)
		End Select
	End If
End Sub
Sub BldSndRollOn(i, m, x, y, v)   ' a loop per ball: "usesame" and no restart, so each call only moves it and sets loudness and pitch
	Dim k, l
	Set k = BldSndLoop(m)
	If k.N = 0 Then Exit Sub
	l = BldSndLoud(k, v)
	PlaySoundAt k.Names(0) & i, x, y, 0, -1, k.Volume * l * BldSndVol * BldSndRoll, 0, CLng(k.Hz(0) + (k.HzFull(0) - k.Hz(0)) * Sqr(l)), True, False
	BldSndOn(i) = m
End Sub
Sub BldSndRollStop(i)
	If BldSndOn(i) > 0 Then StopSound BldSndLoop(BldSndOn(i)).Names(0) & i
	BldSndOn(i) = 0
End Sub

' ---- this table's data, from sounds.json, the sound set and the spec's walls and ramps ----
%SND_DATA%
' ---- end MECHANICAL SOUNDS ----
