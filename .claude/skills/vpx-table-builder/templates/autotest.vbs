' ---- AUTOTEST (test builds only: gen_table.py --autotest). Never ship this block. ----
' A timer drives a game with no one at the table and logs each step to vpinball.log as  Script.Print 'AT ...'
' (Debug.Print; on while Global.EnableLog / LogScriptOutput are, their default). Steps, in game seconds:
'   coins on swCoin1, START, then whenever a ball is in play: flips, and the ball moved onto the next item of BldSweep:
'   - "shot:<name>"   the ball fired from a point with a velocity (spec shots)
'   - "flip:<L|R>:<pct>"  a flipper shot: the flipper held up, the ball settles in the cradle; the flipper drops, and is
'     fired when the ball has rolled <pct> % of the way from pivot to tip (logged: "fire L with the ball 62% down the bat")
'   - every switch part (the ball placed to hit it); the VUKs; the outlanes last (they drain it).
' TrackTimer (20 ms) logs the ball's path during shots and flipper shots:  "track on <item>", "TR x,y" ..., "track off".
' scripts/plot_tracks.py draws those paths over the playfield and lists the switches each one closed.
' Stall detector: any ball standing still for 2 s, away from the places a ball rests by design (BldRestSpots, the
' shooter lane, a held flipper), is logged once as "STALL x,y": a dead spot to fix in the spec.
' The harness moves and tracks the ball in play (ATActive), not a ball parked somewhere (r18).
' Hop detector: a ball that leaves the playfield by more than 10 units (no ramps yet) is logged when it lands:
' "HOP <peak height> at x,y from x,y" (where it took off and where it peaked). plot_tracks.py maps them (Gary: "major ball hop").
' No drains (Gary, 2026-12-20): a ball about to reach a drain kicker (BldDrainSpots) is put back at BldRescue ("RESCUE"),
' so the game never waits for a new ball. Test builds also have no difficulty spread or scatter (gen_table.py).
' Parallel runs: environment AT_SHARD / AT_SHARDS (set by Play-Test.ps1 -Runs N) give this run every N-th sweep item.
Dim atT0, atStep, atNextFlip, atBallSince, atTargets, atTarget, atLastLog, atNextLaunch, atNoBallSince, atProbe, atHeldSince
Dim atPlungeMs : atPlungeMs = 0   ' a plunge item: pull the manual plunger this long, then let go
Dim atManualUntil : atManualUntil = 0   ' a plunge item holds the ball until then: the test build ignores the ROM's auto launch (r80la: a ball dropped onto the plunger closes switch 22, and the ROM auto-launches a ball that comes back to the lane mid-ball, 0.13 s into a 600 ms pull)
Dim atPlungeGate : atPlungeGate = False   ' a "plunge:<ms>g" item: open the control gate as the ROM does after a real plunge
Dim atTrackUntil, atTrackName, atFlip, atFlipSide, atFlipDelay, atFlipStage, atFlipT, atLastTR, atStill, atRest, atTrackID, atFlipX, atFlipY, atHop, atCradle, atSettle
Set atCradle = CreateObject("Scripting.Dictionary")   ' side -> Array(x, y): where the ball settled in that cradle the first time
Set atHop = CreateObject("Scripting.Dictionary")   ' ball ID -> Array(peak height, peak x, peak y, take-off x, take-off y)
Set atStill = CreateObject("Scripting.Dictionary")   ' ball ID -> game second it stopped moving (-1: reported)
Dim atNotBackItem : atNotBackItem = -1
Dim atListDone : atListDone = False   ' the copy ran its whole list once: it quits VPX (frees the slot)
Dim atLastItem, atItemT0 : atLastItem = "" : atItemT0 = 0   ' the item the ball in play came from (NOT BACK names it)
Dim atAnchor : Set atAnchor = CreateObject("Scripting.Dictionary")   ' ball ID -> Array(x, y, since, reported): the TRAPPED check
atRest = BldRestSpots
atTargets = BldSweep   ' generated from the spec: shots, flipper shots, every switch part, VUKs, outlanes last
Dim atDrains, atRescue, atShard, atShards : atDrains = BldDrainSpots : atRescue = BldRescue
atShard = 0 : atShards = 1
On Error Resume Next
atShard = CInt(CreateObject("WScript.Shell").Environment("PROCESS")("AT_SHARD"))
atShards = CInt(CreateObject("WScript.Shell").Environment("PROCESS")("AT_SHARDS"))
On Error GoTo 0
If atShards < 1 Then atShards = 1 : atShard = 0
If atShards > 1 Then ATShardSplit
' Split by item NAME, not by position: a shot's repeats sit next to each other, so taking every n-th item put the same
' shot on every copy at the same moment (Gary 2026-12-21). Each distinct name goes to one copy, round robin in list order,
' with all its repeats. Shots of one "group" (BldSweepGroup) count as one name: they only work in a row, on one copy. A Sub, so its names stay local: a script-level "Dim atN" was VBScript's Atn (names ignore case)
' and broke VPW's "PI = 4 * Atn(1)" with a Type mismatch at load (r81)
Sub ATShardSplit
	Dim all, k, cnt, grp, g, mine : all = atTargets : cnt = 0 : Set grp = CreateObject("Scripting.Dictionary")
	For k = 0 To UBound(all)
		If Not grp.Exists(BldSweepGroup(all(k)(0))) Then grp.Add BldSweepGroup(all(k)(0)), grp.Count Mod atShards
		If grp(BldSweepGroup(all(k)(0))) = atShard Then cnt = cnt + 1
	Next
	If cnt = 0 Then cnt = 1
	ReDim mine(cnt - 1) : g = 0
	For k = 0 To UBound(all)
		If grp(BldSweepGroup(all(k)(0))) = atShard Then mine(g) = all(k) : g = g + 1
	Next
	If g = 0 Then mine(0) = all(0)
	atTargets = mine
End Sub
atStep = 0 : atTarget = 0 : atBallSince = -1 : atLastLog = 0 : atNextLaunch = 0 : atNoBallSince = 0 : atProbe = 0
atTrackUntil = 0 : atTrackName = "" : atFlip = False : atFlipStage = 0 : atLastTR = "" : atTrackID = -1
' the skill shot (BldSkillShot), on the last copy: 1 = waiting for the first served ball, 2 = that ball is being plunged, 0 = done
Dim atSkill : atSkill = 0
If BldSkillShot()(0) > 0 And atShard = atShards - 1 Then atSkill = 1

Sub AutoTestStart
	Dim t : Set t = AutoTestTimer
	atT0 = GameTime
	t.Interval = 100
	t.Enabled = True
	TrackTimer.Interval = 20
	TrackTimer.Enabled = True
	FlipTimer.Interval = 1   ' timers fire inside the 1 ms physics loop (ACCURATETIMERS, src/core/stdafx.h)
	FlipTimer.Enabled = True
	ATLog "start (shard " & atShard & " of " & atShards & ", " & (UBound(atTargets) + 1) & " items)"
End Sub

Sub ATLog(m)
	Debug.Print "AT " & FormatNumber((GameTime - atT0) / 1000, 2) & "s " & m
End Sub

Function ATRestSpot(bl)
	ATRestSpot = (bl.X >= 860 And bl.Y > 1900)   ' the shooter lane, ball on the plunger
	If atFlip Then ATRestSpot = ATRestSpot Or bl.Y > 1650   ' a flipper shot holds the ball in the cradle
	' a ball cradled on a flipper (in multiball, balls queue behind the held flipper: r70's 6-ball stalls at 219,1679 /
	' 259,1708 / 308,1720 were the left cradle queue, the cradle point logged at 285,1726): at rest by design
	If bl.Y > 1640 And bl.Y < 1760 And ((bl.X > 180 And bl.X < 330) Or (bl.X > 538 And bl.X < 688)) Then ATRestSpot = True
	Dim r : For Each r In atRest
		If Abs(bl.X - r(0)) < 40 And Abs(bl.Y - r(1)) < 40 Then ATRestSpot = True
	Next
End Function

' the ball in play: of the balls on the table, the one that has been still for the shortest time (r18: "ball 1" was a
' ball parked in a dead spot, so placements and paths followed the wrong ball)
' the ball to place is held in a kicker (the game is still holding it, e.g. the crypt): a held ball ignores a new
' position (lesson 15), so the next item would silently not happen (r48: every garage shot after a crypt shot). Wait for
' the game to kick it out, up to 10 s, then place anyway
Function ATHeldWait(bl, s)
	ATHeldWait = False
	If Sqr(bl.VelX ^ 2 + bl.VelY ^ 2) < 0.3 And ATRestSpot(bl) And bl.Y < 1650 Then   ' kickers only: not a ball cradled on a flipper or on the plunger (r49)
		If atHeldSince = 0 Then atHeldSince = s : ATLog "waiting for a held ball at " & CInt(bl.X) & "," & CInt(bl.Y)
		If s - atHeldSince < 10 Then ATHeldWait = True : Exit Function
	End If
	atHeldSince = 0
End Function
' Has the ball in play come back? The next item waits for it (lesson 43: moving the ball on after 3 s hid every ball that
' never came back: the pops trapped half of them for six milestones). Back = down at the flippers and inlanes (y > 1450),
' or resting by design (a lock, a kicker, the plunger). Not back after 25 s: logged as NOT BACK (a report failure) and the
' test moves on so one trap doesn't stop the whole run.
Function ATBack(bl, s)
	ATBack = (bl.Y > 1450) Or ATRestSpot(bl)
	If ATBack Then Exit Function
	If s - atItemT0 > 25 Then
		If atNotBackItem = atItemT0 Then ATBack = True : Exit Function   ' logged once per item (r76 logged it every frame: 147 lines)
		atNotBackItem = atItemT0
		ATLog "NOT BACK " & CInt(bl.X) & "," & CInt(bl.Y) & " after " & Round(s - atItemT0) & " s (" & atLastItem & ")"
		ATBack = True
	End If
End Function
' the tracked ball (a shot's ball) is down at the flippers, or gone: the both-flippers flip may run
Function ATTrackedDown
	Dim b, i : b = GetBalls : ATTrackedDown = True
	For i = 0 To UBound(b)
		If b(i).ID = atTrackID And b(i).Y < 1450 Then ATTrackedDown = False
	Next
End Function
Function ATActive(b)
	Dim i, best, bestT, t, s : best = 0 : bestT = 1E9 : s = (GameTime - atT0) / 1000
	For i = 0 To UBound(b)
		t = 0   ' how long it has been still: 0 when moving, 1E6 once reported as a stall, 5E5 held in a kicker
		If Sqr(b(i).VelX ^ 2 + b(i).VelY ^ 2) < 0.3 And ATRestSpot(b(i)) Then t = 5E5   ' r19: a ball in the crypt VUK was taken for the ball in play
		If atStill.Exists(b(i).ID) Then
			If atStill(b(i).ID) < 0 Then t = 1E6 Else t = t + s - atStill(b(i).ID)
		End If
		If t < bestT Then bestT = t : best = i
	Next
	ATActive = best
End Function

' a flipper shot moves the bat directly (not through the game's button -> coil path, which adds a frame of jitter, r24)
Sub ATBat(side, up)
	Dim f
	If side = "L" Then Set f = LeftFlipper Else Set f = RightFlipper
	If up Then
		f.RotateToEnd
	Else
		f.RotateToStart
	End If
End Sub

Sub ATFlipper(side, onOff)
	If side = "L" Then Controller.Switch(swLLFlip) = onOff Else Controller.Switch(swLRFlip) = onOff
End Sub

Sub ATTrackStart(name, seconds)
	atTrackName = name : atTrackUntil = (GameTime - atT0) / 1000 + seconds : atLastTR = ""
	ATLog "track on " & name
End Sub

Sub TrackTimer_Timer
	Dim s : s = (GameTime - atT0) / 1000
	Dim b : b = GetBalls
	Dim i, bl
	For i = 0 To UBound(b)
		Set bl = b(i)
		If Sqr(bl.VelX ^ 2 + bl.VelY ^ 2) < 0.3 And Not ATRestSpot(bl) Then
			If Not atStill.Exists(bl.ID) Then
				atStill(bl.ID) = s
			ElseIf atStill(bl.ID) >= 0 And s - atStill(bl.ID) > 2 Then
				ATLog "STALL " & CInt(bl.X) & "," & CInt(bl.Y) & " (ball " & bl.ID & ", " & (UBound(b) + 1) & " on the table)" : atStill(bl.ID) = -s
			End If
		ElseIf atStill.Exists(bl.ID) Then
			atStill.Remove bl.ID
		End If
		' TRAPPED: moving, but inside a 120-unit circle for 8 s (a ball bouncing between pops forever, lesson 39); a ball at a
		' place it rests by design (locks, kickers, the plunger) is not trapped
		If ATRestSpot(bl) Then
			If atAnchor.Exists(bl.ID) Then atAnchor.Remove bl.ID
		ElseIf Not atAnchor.Exists(bl.ID) Then
			atAnchor(bl.ID) = Array(bl.X, bl.Y, s, False)
		Else
			Dim an : an = atAnchor(bl.ID)
			If (bl.X - an(0)) ^ 2 + (bl.Y - an(1)) ^ 2 > 120 ^ 2 Then
				atAnchor(bl.ID) = Array(bl.X, bl.Y, s, False)
			ElseIf s - an(2) > 8 And Not an(3) Then
				ATLog "TRAPPED " & CInt(an(0)) & "," & CInt(an(1)) & " for " & Round(s - an(2)) & " s (ball " & bl.ID & ", " & (UBound(b) + 1) & " on the table)"
				atAnchor(bl.ID) = Array(an(0), an(1), an(2), True)
			End If
		End If
		Dim dr : For Each dr In atDrains   ' about to drain: back into play
			If (bl.X - dr(0)) ^ 2 + (bl.Y - dr(1)) ^ 2 < dr(2) ^ 2 Then
				ATLog "RESCUE from " & CInt(bl.X) & "," & CInt(bl.Y)
				If bl.ID = atTrackID And atTrackUntil > 0 Then atTrackUntil = 0 : ATLog "track off " & atTrackName & " (caught at the drain)"
				bl.X = atRescue(0) : bl.Y = atRescue(1) : bl.Z = bl.Radius : bl.VelX = 0 : bl.VelY = 0 : bl.VelZ = 0   ' on the playfield (r27: a false HOP 50 at the rescue point)
				If atHop.Exists(bl.ID) Then atHop.Remove bl.ID
				Exit For
			End If
		Next
		Dim h : h = bl.Z - bl.Radius   ' height of the ball's bottom above the playfield
		If h > 10 Then
			If Not atHop.Exists(bl.ID) Then atHop(bl.ID) = Array(h, bl.X, bl.Y, bl.X, bl.Y)
			If h > atHop(bl.ID)(0) Then atHop(bl.ID) = Array(h, bl.X, bl.Y, atHop(bl.ID)(3), atHop(bl.ID)(4))
		ElseIf h < 3 And atHop.Exists(bl.ID) Then
			Dim hp : hp = atHop(bl.ID)
			ATLog "HOP " & CInt(hp(0)) & " at " & CInt(hp(1)) & "," & CInt(hp(2)) & " from " & CInt(hp(3)) & "," & CInt(hp(4))
			atHop.Remove bl.ID
		End If
	Next
	ATLampWatch
	If atSkill = 2 Then   ' the plunged ball has left the plunger (and switch 22): on to the top lane, before it meets another switch
		For i = 0 To UBound(b)
			If b(i).ID = atTrackID And b(i).X >= 850 And b(i).Y < 1880 Then
				Dim sk : sk = BldSkillShot : atSkill = 0
				b(i).X = sk(1) : b(i).Y = sk(2) : b(i).Z = b(i).Radius : b(i).VelX = 0 : b(i).VelY = 3 : b(i).VelZ = 0
				atLastItem = "skill:" & sk(0) : atItemT0 = s
				ATLog "ball placed on skill:" & sk(0) & " at " & sk(1) & "," & sk(2)
			End If
		Next
	End If
	Dim a : a = 0
	If UBound(b) >= 0 Then a = ATActive(b)
	' the ball being tracked (a shot or a flipper shot): followed by its ID, whatever other balls do
	For i = 0 To UBound(b)
		If b(i).ID = atTrackID Then a = i
	Next
	' the ball's path, one line per 20 ms while it moves (a repeated position is not logged again)
	If atTrackUntil > 0 Then
		If s > atTrackUntil Then
			atTrackUntil = 0 : ATLog "track off " & atTrackName : If Not atFlip Then atTrackID = -1
		ElseIf UBound(b) >= 0 Then
			Dim p : p = CInt(b(a).X) & "," & CInt(b(a).Y) & "," & FormatNumber(b(a).Z - b(a).Radius, 1)   ' x, y, height above the playfield
			If p <> atLastTR Then atLastTR = p : ATLog "TR " & p
		End If
	End If
End Sub

Sub FlipTimer_Timer
	If Not atFlip Then Exit Sub
	Dim s : s = (GameTime - atT0) / 1000
	Dim b : b = GetBalls
	Dim i, a : a = 0
	If UBound(b) >= 0 Then a = ATActive(b)
	For i = 0 To UBound(b)
		If b(i).ID = atTrackID Then a = i
	Next
	' a flipper shot in progress: 0 settle in the cradle, 1 dropped, 2 fired, 3 released, then tracked to the end
	If atFlip Then
		Select Case atFlipStage
			Case -1   ' the flipper went up 0.3 s ago: now drop the ball onto it (r19: placed at once, the rising bat hit it)
				If s > atFlipT + 0.3 And UBound(b) >= 0 Then
					b(a).X = atFlipX : b(a).Y = atFlipY : b(a).VelX = 0 : b(a).VelY = 0 : b(a).VelZ = 0
					atTrackID = b(a).ID : atFlipT = s : atFlipStage = 0
					If atStill.Exists(b(a).ID) Then atStill.Remove b(a).ID
				End If
			Case 0   ' settle: wait until the ball has stopped (at most 4 s), then put it exactly at this side's cradle point
				Dim still : still = False   ' still for 0.5 s in a row (r27: a ball rocking on the bat was still for an instant at each turn)
				If UBound(b) >= 0 Then
					If Sqr(b(a).VelX ^ 2 + b(a).VelY ^ 2) < 0.05 Then
						If atSettle = 0 Then atSettle = s
						still = (s - atSettle >= 0.5)
					Else
						atSettle = 0
					End If
				End If
				Dim near, pv : near = False
				If UBound(b) >= 0 Then
					For Each pv In BldPivots
						If pv(0) = atFlipSide And (b(a).X - pv(1)) ^ 2 + (b(a).Y - pv(2)) ^ 2 < 90 ^ 2 Then near = True   ' the cradle is at the bat's base (r28: the right ball rests ~76 from its pivot)
					Next
				End If
				If s > atFlipT + 4 And Not near Then   ' the ball never settled on this flipper: skip this shot (r26: a drained, rescued ball was taken for the cradle)
					ATLog "cradle " & atFlipSide & " failed: ball at " & CInt(b(a).X) & "," & CInt(b(a).Y) & ", shot skipped"
					ATBat atFlipSide, False : atFlip = False : atTrackID = -1 : atBallSince = s - 2.9
				ElseIf (s > atFlipT + 1.0 And still And near) Or (s > atFlipT + 4 And near) Then
					If UBound(b) >= 0 Then
						If Not atCradle.Exists(atFlipSide) Then atCradle(atFlipSide) = Array(b(a).X, b(a).Y) : ATLog "cradle " & atFlipSide & " point set to " & Round(b(a).X, 1) & " " & Round(b(a).Y, 1)
						b(a).X = atCradle(atFlipSide)(0) : b(a).Y = atCradle(atFlipSide)(1) : b(a).VelX = 0 : b(a).VelY = 0 : b(a).VelZ = 0
						ATLog "cradle " & atFlipSide & ": ball at " & CInt(b(a).X) & "," & CInt(b(a).Y) & IIf(still, "", " (still moving after 4 s)")
					End If
					atFlipT = s : atFlipStage = 5 : atSettle = 0
				End If
			Case 5   ' 0.2 s with the ball pinned at the cradle point, then drop the bat
				If s > atFlipT + 0.2 Then
					ATBat atFlipSide, False : atFlipT = s : atFlipStage = 1
					ATTrackStart "flip:" & atFlipSide & ":" & atFlipDelay, 30
				End If
			Case 1   ' fire when the ball has rolled atFlipDelay % of the way down the dropped bat (or after 2 s)
				Dim pv2, frac : frac = -1
				If UBound(b) >= 0 Then
					For Each pv2 In BldPivots
						If pv2(0) = atFlipSide Then frac = ((b(a).X - pv2(1)) * pv2(3) + (b(a).Y - pv2(2)) * pv2(4)) / pv2(5)
					Next
				End If
				If frac * 100 >= atFlipDelay Or s >= atFlipT + 2 Then
					ATBat atFlipSide, True : atFlipStage = 2 : atFlipT = s : atItemT0 = s
					ATLog "fire " & atFlipSide & " with the ball " & Round(frac * 100) & "% down the bat (wanted " & atFlipDelay & "%)"
				End If
			Case 2
				If s >= atFlipT + 0.35 Then ATBat atFlipSide, False : atFlipStage = 3
			Case 3
				If s >= atFlipT + 0.6 Then atFlip = False : atBallSince = s - 2.9   ' the next item once this ball is back (ATBack); its path is followed until then
		End Select
	End If
End Sub

Function IIf(cond, a, b)
	If cond Then IIf = a Else IIf = b
End Function

' Lamp watch (scripts/check_lamps.py reads it): the first time the ROM lights each light part (core.vbs sets the parts in
' Lights(n) to lamp n's level), log the part as the table has it: "LAMP <n> <name> <x>,<y> s=<level>". Not its colours:
' Color / ColorFull are OLE_COLOR (unsigned), which VBScript cannot hold ("Variable uses an Automation type not supported",
' r83lp1); check_lamps.py reads them from the built .vpx's round-trip pack.
' The check compares that with the lights file: every playfield lamp must light, at its drawn place, in its colours.
' Polled every 20 ms (TrackTimer), only the parts not seen yet: the ROM strobes some flashers 33 ms on, 33 ms off (lamp 187).
Dim atLampLeft : Set atLampLeft = Nothing   ' light name -> Array(lamp number, the part): the parts not lit yet
Sub ATLampWatch
	Dim n, o, k
	If atLampShow <> "" Then Exit Sub   ' a lamp show lights them itself: nothing to learn about the ROM
	If atLampLeft Is Nothing Then
		Set atLampLeft = CreateObject("Scripting.Dictionary")
		For Each n In BldLampNums
			If IsArray(Lights(n)) Then
				For Each o In Lights(n) : atLampLeft.Add o.Name, Array(n, o) : Next
			End If
		Next
	End If
	For Each k In atLampLeft.Keys
		Set o = atLampLeft(k)(1)
		If o.State > 0 Then
			ATLog "LAMP " & atLampLeft(k)(0) & " " & k & " " & Round(o.X, 1) & "," & Round(o.Y, 1) & " s=" & Round(o.State, 3)
			atLampLeft.Remove k
		End If
	Next
End Sub

' Lamp show (Play-Test -LampShow, one run per range; environment AT_LAMPSHOW): pictures of the lamps in place. While the ROM
' still boots (3 s to 12 s, before the coins; it drives no lamp then) each range of lamp numbers is lit by the script in
' turn for an equal share of the time, then all go dark. For looking only: that run's lamp watch is off.
Dim atLampShow, atShowAt : atShowAt = -1
On Error Resume Next
atLampShow = CStr(CreateObject("WScript.Shell").Environment("PROCESS")("AT_LAMPSHOW"))
On Error GoTo 0
Sub ATLampShowStep(s)
	Dim r, i, n, o, on1, ab
	If atLampShow = "" Or atShowAt = 999 Or s < 3 Then Exit Sub
	r = Split(atLampShow, ",") : i = Int((s - 3) / (9 / (UBound(r) + 1)))
	If i > UBound(r) Then i = 999
	If i = atShowAt Then Exit Sub
	atShowAt = i
	If i < 999 Then ab = Split(r(i), "-") : ATLog "lamp show: " & r(i) Else ATLog "lamp show: off"
	For Each n In BldLampNums
		on1 = 0
		If i < 999 Then
			If n >= CInt(ab(0)) And n <= CInt(ab(UBound(ab))) Then on1 = 1
		End If
		If IsArray(Lights(n)) Then
			For Each o In Lights(n) : o.State = on1 : Next
		End If
	Next
End Sub

Sub AutoTestTimer_Timer
	Dim s : s = (GameTime - atT0) / 1000
	ATLampShowStep s
	Select Case atStep
		Case 0
			If s > 12 Then
				Dim i : For i = 0 To 3 : vpmTimer.AddTimer 300 * i, "vpmTimer.PulseSw swCoin1'" : Next
				ATLog "4 coins on " & swCoin1 : atStep = 1
			End If
		Case 1
			If s > 16 Then Controller.Switch(swStartButton) = True : ATLog "START down (" & swStartButton & ")" : atStep = 2
		Case 2
			If s > 16.4 Then Controller.Switch(swStartButton) = False : ATLog "START up" : atStep = 3 : atNextFlip = s + 2 : atNoBallSince = s   ' no ball 15 s after START (the game was still booting, r12): coin up and START again
		Case 3
			' both flippers every 3 s, except during a flipper shot (it holds one flipper itself)
			If s > atNextFlip And Not atFlip And (atTrackUntil = 0 Or ATTrackedDown()) Then   ' flip while the tracked ball is down: tracks now last until the ball comes back (r70: balls piled up at the flippers)
				Controller.Switch(swLLFlip) = True : Controller.Switch(swLRFlip) = True
				vpmTimer.AddTimer 250, "If Not atFlip Then Controller.Switch(swLLFlip) = False : Controller.Switch(swLRFlip) = False'"
				atNextFlip = s + 3
			End If
			Dim b : b = GetBalls
			If UBound(b) >= 0 Then
				Dim a : a = ATActive(b)
				atNoBallSince = 0
				If atBallSince < 0 Then atBallSince = s : ATLog "ball on the table (" & (UBound(b) + 1) & ")"
				' the first served ball on the copy with the skill shot: a full pull of the plunger, then the top lane (TrackTimer)
				If atSkill = 1 And b(a).X >= 850 And b(a).Y > 1900 And Not atFlip And atPlungeMs = 0 Then atSkill = 2 : atPlungeMs = 600 : atManualUntil = s + 4
				' a ball waiting in the shooter lane: press the Launch button (swLaunch) every 4 s
				If b(a).X >= 850 And b(a).Y > 1900 And atPlungeMs > 0 And s > atBallSince + 1 Then
					BldPlungerKey True : vpmTimer.AddTimer atPlungeMs, "BldPlungerKey False'"
					ATLog "plunge: pulled " & atPlungeMs & " ms with the ball at " & CInt(b(a).X) & "," & CInt(b(a).Y) : atManualUntil = s + atPlungeMs / 1000 + 1
					If atPlungeGate Then   ' open the gate the way the ROM does after a real plunge (m6-rom-probe: 0.08 s after, held 3.1 s)
						Dim gt : gt = BldGateTimes
						vpmTimer.AddTimer atPlungeMs + gt(0), "BldTestGate True'" : vpmTimer.AddTimer atPlungeMs + gt(0) + gt(1), "BldTestGate False'"
						ATTrackStart "plunge:" & atPlungeMs & "g", 30
					Else
						If atSkill = 2 Then ATTrackStart "skill:" & BldSkillShot()(0), 30 Else ATTrackStart "plunge:" & atPlungeMs, 30
					End If
					atTrackID = b(a).ID : atItemT0 = s : atPlungeGate = False
					atNextLaunch = s + 6 + atPlungeMs / 1000 : atBallSince = s + atPlungeMs / 1000 + 3 : atPlungeMs = 0   ' no new placement until the plunged ball has had 6 s (r57: the next item took it mid-flight)
				ElseIf b(a).X >= 850 And b(a).Y > 1900 And s > atNextLaunch And Not atFlip And atPlungeMs = 0 Then
					Controller.Switch(swLaunch) = True : vpmTimer.AddTimer 200, "Controller.Switch(swLaunch) = False'"
					ATLog "Launch (" & swLaunch & ") with the ball at " & CInt(b(a).X) & "," & CInt(b(a).Y) : atNextLaunch = s + 4
					' follow a ball the game served and launched itself: only then does the game open the control gate for the
					' skill shot (a ball placed in the lane by the test gets no gate, r73), so this is where "full plunge goes
					' round to the left orbit" can be checked
					If atTrackUntil = 0 Then ATTrackStart "launch", 12 : atTrackID = b(a).ID
					atBallSince = s + 5   ' no placement for 8 s: r74's one launch that fired was put on the next item 0.1 s later
				End If
				' a ball out of the shooter lane for 3 s: put it on the next item
				If s - atBallSince > 3 And Not (b(a).X >= 850 And b(a).Y > 1900) And Not atFlip And Not ATHeldWait(b(a), s) And ATBack(b(a), s) Then
					If atTrackUntil > 0 Then atTrackUntil = 0 : ATLog "track off " & atTrackName   ' the last item's path ends once its ball is back
					' the copy's list is done (every item once, with its repeats): end VPX so the test slot frees for someone else (Gary
					' 2026-12-21: copies kept repeating their list until their time was up, holding a slot)
					If atTarget > UBound(atTargets) Then
						If Not atListDone Then atListDone = True : ATLog "list done: all " & (UBound(atTargets) + 1) & " items run, quitting to free the slot" : vpmTimer.AddTimer 3000, "QuitPlayer 2'"
						Exit Sub
					End If
					Dim tg : tg = atTargets(atTarget Mod (UBound(atTargets) + 1))
					atLastItem = tg(0) : atItemT0 = s
					If Left(tg(0), 5) = "flip:" Then   ' the ball is placed by TrackTimer once the flipper is up
						atFlipSide = Mid(tg(0), 6, 1) : atFlipDelay = CInt(Mid(tg(0), 8)) : atFlipX = tg(1) : atFlipY = tg(2)
						ATBat atFlipSide, True : atFlip = True : atFlipStage = -1 : atFlipT = s
					Else
						b(a).X = tg(1) : b(a).Y = tg(2) : b(a).VelX = tg(3) : b(a).VelY = tg(4) : b(a).VelZ = 0 : b(a).Z = 25   ' on the playfield: a ball taken off a ramp kept its height and flew over the next switch (r51)
						atTrackID = b(a).ID
					End If
					If atStill.Exists(b(a).ID) Then atStill.Remove b(a).ID
					ATLog "ball placed on " & tg(0) & " at " & tg(1) & "," & tg(2)
					atTarget = atTarget + 1 : atBallSince = s - 0.5   ' next placement 2.5 s later (a flipper shot sets its own)
					If Left(tg(0), 5) = "shot:" Then ATTrackStart tg(0), 30   ' followed until the ball is back (ATBack), not 2.5 s
					If Left(tg(0), 7) = "plunge:" Then   ' the ball sits on the plunger; the lane branch above pulls and fires it
						Dim pg : pg = Mid(tg(0), 8) : atPlungeGate = (Right(pg, 1) = "g")
						If atPlungeGate Then pg = Left(pg, Len(pg) - 1)
						atPlungeMs = CLng(pg) : atTrackID = -1 : atManualUntil = s + 3 + atPlungeMs / 1000
					End If
					' a right orbit the ROM would open the control gate for (0.06 s after switch 83): open it for the shot
					If BldShotGate(tg(0)) Then BldTestGate True : vpmTimer.AddTimer 4000, "BldTestGate False'"
					BldShotPrep tg(0)   ' drop targets the shot needs down (spec shots targets_down)
					If Left(tg(0), 6) = "dwell:" Then ATTrackStart tg(0), 20 : atBallSince = s + 17   ' left alone 20 s: does it ever leave (TRAPPED check)
					If Not atFlip Then atProbe = s + 1.5
				End If
				' where the placed ball is 1.5 s later (shots: did it go round the orbit, or fall into the shooter lane)
				If atProbe > 0 And s > atProbe Then atProbe = 0 : ATLog "probe: ball at " & CInt(b(a).X) & "," & CInt(b(a).Y)
			Else
				If atBallSince >= 0 Then ATLog "no ball on the table" : atBallSince = -1 : atNoBallSince = s
				If atFlip Then atFlip = False : ATBat atFlipSide, False   ' drained during a flipper shot
				' game over (no ball for 15 s): coin up and start another, so the sweep goes on where it stopped
				If atNoBallSince > 0 And s - atNoBallSince > 15 Then ATLog "no ball for 15 s: new game" : atNoBallSince = 0 : atT0 = GameTime - 11500 : atStep = 0 : atNextLaunch = 0 : atNextFlip = 0 : atLastLog = 0
			End If
			If s - atLastLog > 10 Then
				atLastLog = s
				If UBound(b) >= 0 Then ATLog "alive, balls " & (UBound(b) + 1) & ", ball 1 at " & CInt(b(0).X) & "," & CInt(b(0).Y) Else ATLog "alive, no ball"
			End If
	End Select
End Sub
' ---- end AUTOTEST ----
