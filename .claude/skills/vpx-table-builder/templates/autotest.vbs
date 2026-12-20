' ---- AUTOTEST (test builds only: gen_table.py --autotest). Never ship this block. ----
' A timer drives a game with no one at the table and logs each step to vpinball.log as  Script.Print 'AT ...'
' (Debug.Print; on while Global.EnableLog / LogScriptOutput are, their default). Steps, in game seconds:
'   coins on swCoin1, START, then whenever a ball is in play: flips, and the ball moved onto a target switch
'   (every switch part in the spec, BldSweep) so each one is hit at least once; the outlanes drain it.
Dim atT0, atStep, atNextFlip, atBallSince, atTargets, atTarget, atLastLog, atNextLaunch, atNoBallSince, atProbe
atTargets = BldSweep   ' generated from the spec: every switch part and shot, outlanes last
atStep = 0 : atTarget = 0 : atBallSince = -1 : atLastLog = 0 : atNextLaunch = 0 : atNoBallSince = 0 : atProbe = 0

Sub AutoTestStart
	Dim t : Set t = AutoTestTimer
	atT0 = GameTime
	t.Interval = 100
	t.Enabled = True
	ATLog "start"
End Sub

Sub ATLog(m)
	Debug.Print "AT " & FormatNumber((GameTime - atT0) / 1000, 1) & "s " & m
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
			If s > atNextFlip Then
				Controller.Switch(swLLFlip) = True : Controller.Switch(swLRFlip) = True
				vpmTimer.AddTimer 250, "Controller.Switch(swLLFlip) = False : Controller.Switch(swLRFlip) = False'"
				atNextFlip = s + 3
			End If
			Dim b : b = GetBalls
			If UBound(b) >= 0 Then
				atNoBallSince = 0
				If atBallSince < 0 Then atBallSince = s : ATLog "ball on the table (" & (UBound(b) + 1) & ")"
				' a ball waiting in the shooter lane: press the Launch button (swLaunch) every 4 s
				If b(0).X >= 850 And s > atNextLaunch Then
					Controller.Switch(swLaunch) = True : vpmTimer.AddTimer 200, "Controller.Switch(swLaunch) = False'"
					ATLog "Launch (" & swLaunch & ") with the ball at " & CInt(b(0).X) & "," & CInt(b(0).Y) : atNextLaunch = s + 4
				End If
				' a ball out of the shooter lane for 3 s: put it on the next target
				If s - atBallSince > 3 And b(0).X < 850 Then
					Dim tg : tg = atTargets(atTarget Mod (UBound(atTargets) + 1))
					b(0).X = tg(1) : b(0).Y = tg(2) : b(0).VelX = tg(3) : b(0).VelY = tg(4) : b(0).VelZ = 0
					ATLog "ball placed on " & tg(0) & " at " & tg(1) & "," & tg(2)
					atTarget = atTarget + 1 : atBallSince = s - 0.5   ' next placement 2.5 s later
					atProbe = s + 1.5
				End If
				' where the placed ball is 1.5 s later (shots: did it go round the orbit, or fall into the shooter lane)
				If atProbe > 0 And s > atProbe Then atProbe = 0 : ATLog "probe: ball 1 at " & CInt(b(0).X) & "," & CInt(b(0).Y)
			Else
				If atBallSince >= 0 Then ATLog "no ball on the table" : atBallSince = -1 : atNoBallSince = s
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
