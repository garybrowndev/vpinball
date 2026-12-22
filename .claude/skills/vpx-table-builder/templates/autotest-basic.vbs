' ---- THE BASIC CHECK (gen_table.py: only in test builds of a table without a shot list) ----
' What a table must do before anyone plays it (the install gate, Test-SuiteGate.ps1): the game serves a ball, it can be plunged onto the
' playfield, every flipper follows its button through the game, a ball ends in each drain and the next one is served, and no ball gets
' lost. It runs first, on copy 0 of a suite run (Suite-Test.ps1); the drop sweep follows. suite_report.py reads its lines:
' "BASIC try <item>: ..." and "BASIC ok <item>: ..." or "BASIC FAIL <item>: ...", at the end "BASIC done". An item without a result failed.
Dim atBasic : atBasic = (atSuite And atShard = 0)
Dim atBaStep, atBaSince, atBaTry, atBaI, atBaID, atBaGames, atBaAsked, atBaMs, atBaCount, atBaRest, atBaAgain, atBaAuto, atBaEnd
atBaStep = 0 : atBaSince = 0 : atBaTry = 0 : atBaI = 0 : atBaID = -1 : atBaGames = 0 : atBaAsked = False : atBaMs = 0 : atBaCount = 0 : atBaRest = 0
atBaAgain = False : atBaAuto = False : atBaEnd = 0   ' served again after a drain; the auto plunger was judged; the raised angle

' the index of a ball waiting on the plunger, or -1
Function ATBaLane(b)
	Dim i : ATBaLane = -1
	For i = 0 To UBound(b)
		If b(i).X >= %LANE_X% And b(i).Y > %LANE_Y% And Sqr(b(i).VelX ^ 2 + b(i).VelY ^ 2) < 1 Then ATBaLane = i
	Next
End Function
Function ATBaClosed(n)   ' has this switch closed since the wait began (0: the table has none)
	ATBaClosed = (n = 0) Or atSwAt.Exists(CStr(n))
End Function
Sub ATBaGo(n)
	atBaStep = n : atBaSince = GameTime / 1000 : atBaAsked = False
End Sub
Sub ATBaSay(ok, item, txt)
	ATLog "BASIC " & IIf(ok, "ok ", "FAIL ") & item & ": " & txt
End Sub
Sub ATBaServe   ' wait for a ball in the shooter lane
	If atSwAt.Exists(CStr(BldLaneSwitch)) Then atSwAt.Remove CStr(BldLaneSwitch)
	atBaRest = 0 : ATBaGo 1
End Sub
Sub ATBaFinish
	ATLog "BASIC done"
	atBasic = False : atBallSince = -1 : atNoBallSince = (GameTime - atT0) / 1000 : atLastItem = "" : atTrackID = -1
	If atTargets(0)(0) = "none" Then atTarget = 1   ' no drop sweep in this spec
End Sub

Sub ATBasicStep(s)
	Dim b, k, i, t, f, bl, fl, dr : b = GetBalls : t = GameTime / 1000 : k = ATBaLane(b)
	Select Case atBaStep
		Case 0
			ATLog "BASIC try trough: waiting for the first ball" : ATBaServe
		Case 1   ' a served ball: at rest in the lane for 1 s, its switch closed
			If k < 0 Then
				atBaRest = 0
				For i = 0 To UBound(b)   ' a ball save: the game launches the new ball at once, it never rests in the lane (not one just made at the trough's exit)
					If b(i).X < %LANE_X% And b(i).Y < %BACK_Y% And atBaCount > 0 And Not atSent.Exists(b(i).ID) Then k = i
				Next
				If k >= 0 Then
					atBaID = b(k).ID : atBaCount = atBaCount + 1
					If Not atBaAgain And atBaGames = 0 Then atBaAgain = True : ATBaSay True, "next_ball", "served and launched by the game within " & FormatNumber(t - atBaSince, 1) & " s of the drain"
					If Not atBaAuto Then atBaAuto = True : ATBaSay True, "auto_plunger", "launched by the game itself, ball at " & CInt(b(k).X) & "," & CInt(b(k).Y)
					atBaGames = 0 : atBaTry = 0 : ATBaGo 6 : Exit Sub
				End If
				If t - atBaSince > 25 And atBaCount = 0 Then   ' still booting, or no credit: coins and START again
					ATBaNewGame "trough"
				ElseIf t - atBaSince > 45 Then   ' the bonus count takes a while; longer than that, the game is over
					ATBaNewGame "next_ball"
				End If
				Exit Sub
			End If
			If atBaRest = 0 Then atBaRest = t
			If t - atBaRest < 1 Then Exit Sub
			Set bl = b(k) : atBaID = bl.ID
			If atBaCount = 0 Then
				ATBaSay ATBaClosed(BldLaneSwitch), "trough", "ball at rest at " & CInt(bl.X) & "," & CInt(bl.Y) & ", lane switch " & BldLaneSwitch & IIf(ATBaClosed(BldLaneSwitch), " closed", " never closed")
			ElseIf Not atBaAgain And atBaGames = 0 Then
				atBaAgain = True : ATBaSay True, "next_ball", "served " & FormatNumber(atBaRest - atBaSince, 1) & " s after the drain, " & bsTrough.Balls & " balls left in the trough"
			End If
			atBaCount = atBaCount + 1 : atBaGames = 0 : atBaTry = 0
			If atBaCount = 1 Then
				ATBaGo 2
			ElseIf Not atBaAuto Then
				ATBaGo 3
			Else
				ATBaGo 6
			End If
		Case 2, 3   ' out of the lane: 2 the way a player does it, 3 with the coil, as the game does for a ball save
			f = IIf(atBaStep = 2, "plunger", "auto_plunger")
			Set bl = ATBallID(atBaID)
			If bl Is Nothing Then
				ATBaSay False, f, "the ball is gone" : atBaAuto = atBaAuto Or atBaStep = 3 : ATBaServe : Exit Sub
			End If
			If bl.X < %LANE_X% And bl.Y < %BACK_Y% And atBaTry = 0 And atBaStep = 2 Then
				ATPlace bl, BldPark()(0), BldPark()(1) + 340, 0, 0   ' the game launched it before the plunger's turn: back into the lane
			ElseIf bl.X < %LANE_X% And bl.Y < %BACK_Y% Then
				ATBaSay True, f, "ball on the playfield at " & CInt(bl.X) & "," & CInt(bl.Y) & IIf(atBaTry = 0, ", launched by the game itself", ", try " & atBaTry)
				atBaI = IIf(atBaStep = 2, 0, atBaI) : atBaTry = 0
				If atBaStep = 2 Then
					ATBaGo 4
				Else
					atBaAuto = True : ATBaGo 6
				End If
			ElseIf Not atBaAsked Then
				If atBaTry >= 3 Then
					ATBaSay False, f, "still in the lane at " & CInt(bl.X) & "," & CInt(bl.Y) & " after 3 tries"
					atBaTry = 0
					If atBaStep = 2 Then
						ATBaGo 4
					Else
						atBaAuto = True : ATBaGo 6
					End If
					Exit Sub
				End If
				atBaTry = atBaTry + 1 : ATBaGo atBaStep : atBaAsked = True
				If atBaStep = 3 Then
					ATLog "BASIC try auto_plunger: the coil's own handler" : atManualUntil = 0 : BldSolAutoPlunger True
				ElseIf BldBasicManual Then
					ATLog "BASIC try plunger: pulled for 1.2 s" : atManualUntil = s + 4 : BldPlungerKey True : vpmTimer.AddTimer 1200, "BldPlungerKey False'"
				Else
					ATLog "BASIC try plunger: Launch (" & swLaunch & ")" : BldPlungerKey True : vpmTimer.AddTimer 250, "BldPlungerKey False'"
				End If
			ElseIf t - atBaSince > 6 And k >= 0 Then
				atBaAsked = False   ' back on the plunger, or it never moved: once more
			ElseIf t - atBaSince > 15 Then
				atBaAsked = False
			End If
		Case 4   ' a flipper: the ball up in the middle (the drains give it back meanwhile), then the button
			If atBaI > UBound(BldBasicFlips) Then atBaI = 0 : ATBaGo 6 : Exit Sub
			fl = BldBasicFlips()(atBaI)
			If Not atBaAsked Then
				Set bl = ATBallID(atBaID)
				If Not bl Is Nothing Then ATPlace bl, atRescue(0), atRescue(1), 0, 0
				ATBaGo 4 : atBaAsked = True
			ElseIf t - atBaSince > 0.3 Then
				If fl(1) = 0 Then
					ATBaSay False, "flipper:" & fl(0), "spike2.vbs has no button for it in this game" : atBaI = atBaI + 1 : ATBaGo 4 : Exit Sub
				End If
				atBaEnd = BldFlipObj(fl(0)).EndAngle : atBaTry = atBaTry + 1
				ATLog "BASIC try flipper:" & fl(0) & ": button " & fl(1)
				ATBaGo 5 : atBaMs = GameTime : Controller.Switch(fl(1)) = True
			End If
		Case 5   ' the bat up within 1 s, then the button let go and the bat down within 1 s
			fl = BldBasicFlips()(atBaI) : Set f = BldFlipObj(fl(0))
			If Not atBaAsked Then
				If Abs(f.CurrentAngle - atBaEnd) <= 4 Then
					atBaAsked = True : atBaMs = GameTime - atBaMs : atBaSince = t : Controller.Switch(fl(1)) = False
				ElseIf t - atBaSince > 1 Then
					Controller.Switch(fl(1)) = False
					If atBaTry < 3 Then
						ATBaGo 4   ' the game may have had the flippers off for a moment
					Else
						ATBaSay False, "flipper:" & fl(0), "button " & fl(1) & ": the bat stays at " & Round(f.CurrentAngle, 1) & ", it should reach " & atBaEnd
						atBaI = atBaI + 1 : atBaTry = 0 : ATBaGo 4
					End If
				End If
			ElseIf Abs(f.CurrentAngle - f.StartAngle) <= 4 Then
				ATBaSay True, "flipper:" & fl(0), "button " & fl(1) & ": up within " & atBaMs & " ms, down again"
				atBaI = atBaI + 1 : atBaTry = 0 : ATBaGo 4
			ElseIf t - atBaSince > 1 Then
				ATBaSay False, "flipper:" & fl(0), "button " & fl(1) & " let go, but the bat stays at " & Round(f.CurrentAngle, 1)
				atBaI = atBaI + 1 : atBaTry = 0 : ATBaGo 4
			End If
		Case 6   ' the ball to the next drain
			If atBaI > UBound(BldBasicDrains) Then ATBaGo 8 : Exit Sub
			dr = BldBasicDrains()(atBaI) : Set bl = ATBallID(atBaID)
			If bl Is Nothing Then ATBaServe : Exit Sub
			ATLog "BASIC try drain:" & dr(0) & ": ball " & bl.ID & " let go at " & dr(1) & "," & dr(2)
			atSent(bl.ID) = True : ATPlace bl, dr(1), dr(2), 0, 3 : ATBaGo 7
		Case 7   ' gone: which drain took it is in the log ("drained in <name>")
			dr = BldBasicDrains()(atBaI) : Set bl = ATBallID(atBaID)
			If bl Is Nothing Then
				ATBaSay True, "drain:" & dr(0), "the ball is gone after " & FormatNumber(t - atBaSince, 1) & " s"
				atBaI = atBaI + 1
				If atBaI > UBound(BldBasicDrains) And atBaAgain And atBaAuto Then
					ATBaGo 8
				Else
					ATBaServe
				End If
			ElseIf t - atBaSince > 10 Then
				ATBaSay False, "drain:" & dr(0), "after 10 s the ball is at " & CInt(bl.X) & "," & CInt(bl.Y)
				atBaI = atBaI + 1 : ATBaGo 6   ' the same ball goes to the next one
			End If
		Case 8   ' every ball accounted for
			i = bsTrough.Balls + BldLockedBalls + UBound(b) + 1
			If i = BldBasicBalls Or t - atBaSince > 5 Then
				ATBaSay (i = BldBasicBalls), "ball_count", bsTrough.Balls & " in the trough, " & (UBound(b) + 1) & " on the table, " & BldLockedBalls & " in locks: " & i & " of " & BldBasicBalls
				ATBaFinish
			End If
	End Select
End Sub
Sub ATBaNewGame(item)   ' no ball: coins and START again, three times at most
	atBaGames = atBaGames + 1
	If atBaGames > 3 Then
		ATBaSay False, item, "no ball in the shooter lane, 3 new games started" : ATBaFinish : Exit Sub
	End If
	ATLog "BASIC no ball in the lane after " & CInt(GameTime / 1000 - atBaSince) & " s: new game" : atManualUntil = 0 : ATNewGame : ATBaServe
End Sub
' ---- end BASIC CHECK ----
