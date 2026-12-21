' ---- AUTOTEST (test builds only: gen_table.py --autotest). Never ship this block. ----
' A timer drives a game with no one at the table and logs each step to vpinball.log as  Script.Print 'AT ...'
' (Debug.Print; on while Global.EnableLog / LogScriptOutput are, their default). Steps, in game seconds:
'   coins on swCoin1, START, then whenever a ball is in play: flips, and the ball moved onto the next item of BldSweep:
'   - "shot:<name>"   the ball fired from a point with a velocity (spec shots)
'   - "flip:<L|R>:<ms>"  a flipper shot: the flipper held up, the ball dropped onto it rolls to the cradle; the flipper
'     drops, and is fired again <ms> later, so it meets the ball at a different point of the bat each time
'   - every switch part (the ball placed to hit it); the VUKs; the outlanes last (they drain it).
' TrackTimer (20 ms) logs the ball's path during shots and flipper shots:  "track on <item>", "TR x,y" ..., "track off".
' scripts/plot_tracks.py draws those paths over the playfield and lists the switches each one closed.
' Stall detector: any ball standing still for 2 s, away from the places a ball rests by design (BldRestSpots, the
' shooter lane, a held flipper), is logged once as "STALL x,y": a dead spot to fix in the spec.
' The harness moves and tracks the ball in play (ATActive), not a ball parked somewhere (r18).
Dim atT0, atStep, atNextFlip, atBallSince, atTargets, atTarget, atLastLog, atNextLaunch, atNoBallSince, atProbe
Dim atTrackUntil, atTrackName, atFlip, atFlipSide, atFlipDelay, atFlipStage, atFlipT, atLastTR, atStill, atRest, atTrackID, atFlipX, atFlipY
Set atStill = CreateObject("Scripting.Dictionary")   ' ball ID -> game second it stopped moving (-1: reported)
atRest = BldRestSpots
atTargets = BldSweep   ' generated from the spec: shots, flipper shots, every switch part, VUKs, outlanes last
atStep = 0 : atTarget = 0 : atBallSince = -1 : atLastLog = 0 : atNextLaunch = 0 : atNoBallSince = 0 : atProbe = 0
atTrackUntil = 0 : atTrackName = "" : atFlip = False : atFlipStage = 0 : atLastTR = "" : atTrackID = -1

Sub AutoTestStart
	Dim t : Set t = AutoTestTimer
	atT0 = GameTime
	t.Interval = 100
	t.Enabled = True
	TrackTimer.Interval = 20
	TrackTimer.Enabled = True
	ATLog "start"
End Sub

Sub ATLog(m)
	Debug.Print "AT " & FormatNumber((GameTime - atT0) / 1000, 2) & "s " & m
End Sub

Function ATRestSpot(bl)
	ATRestSpot = (bl.X >= 860 And bl.Y > 1900)   ' the shooter lane, ball on the plunger
	If atFlip Then ATRestSpot = ATRestSpot Or bl.Y > 1650   ' a flipper shot holds the ball in the cradle
	Dim r : For Each r In atRest
		If Abs(bl.X - r(0)) < 40 And Abs(bl.Y - r(1)) < 40 Then ATRestSpot = True
	Next
End Function

' the ball in play: of the balls on the table, the one that has been still for the shortest time (r18: "ball 1" was a
' ball parked in a dead spot, so placements and paths followed the wrong ball)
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
	Next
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
			Dim p : p = CInt(b(a).X) & "," & CInt(b(a).Y)
			If p <> atLastTR Then atLastTR = p : ATLog "TR " & p
		End If
	End If
	' a flipper shot in progress: 0 settle in the cradle, 1 dropped, 2 fired, 3 released, then tracked to the end
	If atFlip Then
		Select Case atFlipStage
			Case -1   ' the flipper went up 0.3 s ago: now drop the ball onto it (r19: placed at once, the rising bat hit it)
				If s > atFlipT + 0.3 And UBound(b) >= 0 Then
					b(a).X = atFlipX : b(a).Y = atFlipY : b(a).VelX = 0 : b(a).VelY = 0 : b(a).VelZ = 0
					atTrackID = b(a).ID : atFlipT = s : atFlipStage = 0
					If atStill.Exists(b(a).ID) Then atStill.Remove b(a).ID
				End If
			Case 0
				If s > atFlipT + 1.5 Then
					If UBound(b) >= 0 Then ATLog "cradle " & atFlipSide & ": ball at " & CInt(b(a).X) & "," & CInt(b(a).Y)
					ATFlipper atFlipSide, False : atFlipT = s : atFlipStage = 1
					ATTrackStart "flip:" & atFlipSide & ":" & atFlipDelay, 3.5
				End If
			Case 1
				If s >= atFlipT + atFlipDelay / 1000 Then ATFlipper atFlipSide, True : atFlipStage = 2
			Case 2
				If s >= atFlipT + atFlipDelay / 1000 + 0.35 Then ATFlipper atFlipSide, False : atFlipStage = 3
			Case 3
				If atTrackUntil = 0 Then atFlip = False : atTrackID = -1 : atBallSince = s - 2.9   ' the next item right away
		End Select
	End If
End Sub

Sub AutoTestTimer_Timer
	Dim s : s = (GameTime - atT0) / 1000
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
			If s > atNextFlip And Not atFlip Then
				Controller.Switch(swLLFlip) = True : Controller.Switch(swLRFlip) = True
				vpmTimer.AddTimer 250, "If Not atFlip Then Controller.Switch(swLLFlip) = False : Controller.Switch(swLRFlip) = False'"
				atNextFlip = s + 3
			End If
			Dim b : b = GetBalls
			If UBound(b) >= 0 Then
				Dim a : a = ATActive(b)
				atNoBallSince = 0
				If atBallSince < 0 Then atBallSince = s : ATLog "ball on the table (" & (UBound(b) + 1) & ")"
				' a ball waiting in the shooter lane: press the Launch button (swLaunch) every 4 s
				If b(a).X >= 850 And b(a).Y > 1900 And s > atNextLaunch And Not atFlip Then
					Controller.Switch(swLaunch) = True : vpmTimer.AddTimer 200, "Controller.Switch(swLaunch) = False'"
					ATLog "Launch (" & swLaunch & ") with the ball at " & CInt(b(a).X) & "," & CInt(b(a).Y) : atNextLaunch = s + 4
				End If
				' a ball out of the shooter lane for 3 s: put it on the next item
				If s - atBallSince > 3 And Not (b(a).X >= 850 And b(a).Y > 1900) And Not atFlip Then
					Dim tg : tg = atTargets(atTarget Mod (UBound(atTargets) + 1))
					If Left(tg(0), 5) = "flip:" Then   ' the ball is placed by TrackTimer once the flipper is up
						atFlipSide = Mid(tg(0), 6, 1) : atFlipDelay = CInt(Mid(tg(0), 8)) : atFlipX = tg(1) : atFlipY = tg(2)
						ATFlipper atFlipSide, True : atFlip = True : atFlipStage = -1 : atFlipT = s
					Else
						b(a).X = tg(1) : b(a).Y = tg(2) : b(a).VelX = tg(3) : b(a).VelY = tg(4) : b(a).VelZ = 0
						atTrackID = b(a).ID
					End If
					If atStill.Exists(b(a).ID) Then atStill.Remove b(a).ID
					ATLog "ball placed on " & tg(0) & " at " & tg(1) & "," & tg(2)
					atTarget = atTarget + 1 : atBallSince = s - 0.5   ' next placement 2.5 s later (a flipper shot sets its own)
					If Left(tg(0), 5) = "shot:" Then ATTrackStart tg(0), 2.5
					If Not atFlip Then atProbe = s + 1.5
				End If
				' where the placed ball is 1.5 s later (shots: did it go round the orbit, or fall into the shooter lane)
				If atProbe > 0 And s > atProbe Then atProbe = 0 : ATLog "probe: ball at " & CInt(b(a).X) & "," & CInt(b(a).Y)
			Else
				If atBallSince >= 0 Then ATLog "no ball on the table" : atBallSince = -1 : atNoBallSince = s
				If atFlip Then atFlip = False : ATFlipper atFlipSide, False   ' drained during a flipper shot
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
