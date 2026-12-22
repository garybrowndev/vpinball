' ---- PHYSICS TESTS (test builds only; Build-Table -Physics adds the "phys:" items, m7-physics-plan.md section 3) ----
' Each "phys:" item runs 1 ms at a time from FlipTimer (ATPhysTick) and logs one line per measurement:
'   PHYS <kind> <part|side> key=value ... vpw=on|off
' scripts/physics_report.py reads them. Play-Test -Vpw on|off sets AT_VPW, which forces the F12 "VPW physics" option, so
' the before/after numbers come from one pack. Items (gen_table.py physics_items):
'   phys:cor:<part>:<speed>    a ball fired along the part's normal; speed before and after the hit (bounce, COR)
'   phys:swing:<L|R>           an empty bat fired: ms to half way and to the end angle
'   phys:lat:<L|R>             the flipper key pressed 5 times through Table1_KeyDown: ms from key to the coil (ROM path)
'   phys:cradle:<L|R>:<vy>     a ball down the inlane onto the held bat: bounces off the bat and ms until it is still
'   phys:catch:<L|R>:<ms>      a ball dropped onto the bat, the bat fired so it is up <ms> before the ball arrives
'   phys:tap:<L|R>:<ms>        a cradled ball, the bat let down for <ms> and raised again: does it pass to the other bat
' Flipper shots (flip:<side>:<pct>) also log "PHYS flipexit": the ball's speed and direction as it leaves the bat.
Dim atPhys : atPhys = ""             ' the physics item running ("" = none)
Dim atPhysSkip : atPhysSkip = False  ' the item finished: the next item may take the ball at once (no ATBack wait)
Dim atPhysHold : atPhysHold = False  ' the game's flipper coils may not move the bats while the item moves them
Dim atPhysLat : atPhysLat = ""       ' key-to-coil item: the side whose coil times are recorded
Dim atPhysStage, atPhysT0, atPhysID, atPhysSide, atPhysArg, atPhysX, atPhysY, atPhysVX, atPhysVY, atPhysNx, atPhysNy
Dim atPhysD : Set atPhysD = CreateObject("Scripting.Dictionary")   ' the running item's measurements
Dim atFlipExit : atFlipExit = True   ' a flipper shot's exit is logged once per shot
Dim atFlipFrac : atFlipFrac = 0
' a physics build (any phys: item in this copy's list) skips the both-flippers flip every 3 s: the ROM raised a bat between
' items and the next item's hold kept it up (r84ph: a swing measured from 67 degrees)
Dim atPhysBuild : atPhysBuild = False
Dim atPhysI
For Each atPhysI In atTargets
	If Left(atPhysI(0), 5) = "phys:" Then atPhysBuild = True
Next

Function ATVpwText
	If BldVpwIsOn() Then ATVpwText = "on" Else ATVpwText = "off"
End Function

Sub ATPhysLog(m)
	ATLog "PHYS " & m & " vpw=" & ATVpwText()
End Sub

Function ATBallID(id)   ' the ball with this ID, or Nothing
	Dim b, i : b = GetBalls : Set ATBallID = Nothing
	For i = 0 To UBound(b)
		If b(i).ID = id Then Set ATBallID = b(i)
	Next
End Function

Function ATFl(side)   ' Array(start angle, end angle, pivot x, pivot y, length) of this side's flipper
	Dim fa
	For Each fa In BldFlipAngles
		If fa(0) = side Then ATFl = Array(fa(1), fa(2), fa(3), fa(4), fa(5))
	Next
End Function

Function ATFlObj(side)
	If side = "L" Then Set ATFlObj = LeftFlipper Else Set ATFlObj = RightFlipper
End Function

Function ATOther(side)
	If side = "L" Then ATOther = "R" Else ATOther = "L"
End Function

' the unit normal of the raised bat on its upper side (y < 0). VPX angles: 0 = up, clockwise; the bat points (sin a, -cos a)
Sub ATBatNormal(side, nx, ny)
	Dim fl, a : fl = ATFl(side) : a = fl(1) * 3.14159265 / 180
	nx = Cos(a) : ny = Sin(a)
	If ny > 0 Then nx = -nx : ny = -ny
End Sub

Function ATSpeed(bl)
	ATSpeed = Sqr(bl.VelX ^ 2 + bl.VelY ^ 2)
End Function

Function ATSpeed3(bl)
	ATSpeed3 = Sqr(bl.VelX ^ 2 + bl.VelY ^ 2 + bl.VelZ ^ 2)
End Function

Function ATR(v)
	ATR = Round(v, 3)
End Function

Function ATDist(bl, x, y)
	ATDist = Sqr((bl.X - x) ^ 2 + (bl.Y - y) ^ 2)
End Function

' direction of travel in degrees: 0 = up the table, clockwise (VPX's convention), -180..180
Function ATAngle(vx, vy)
	Dim a
	If vy = 0 Then
		If vx >= 0 Then a = 90 Else a = -90
	Else
		a = Atn(vx / -vy) * 180 / 3.14159265
		If vy > 0 Then a = a + 180
		If a > 180 Then a = a - 360
	End If
	ATAngle = a
End Function

Sub ATPlace(bl, x, y, vx, vy)
	bl.X = x : bl.Y = y : bl.Z = 25 : bl.VelX = vx : bl.VelY = vy : bl.VelZ = 0
	bl.AngMomX = 0 : bl.AngMomY = 0 : bl.AngMomZ = 0
End Sub

' the bat at its end angle (within 1 degree)
Function ATBatUp(side)
	Dim fl : fl = ATFl(side)
	ATBatUp = (Abs(ATFlObj(side).CurrentAngle - fl(1)) <= 1)
End Function

Sub ATPhysBegin(tg, bl, s)
	Dim p, v : p = Split(tg(0), ":")
	atPhys = tg(0) : atPhysStage = 0 : atPhysT0 = GameTime : atPhysID = bl.ID : atPhysHold = True : atPhysSide = p(2)
	atPhysX = tg(1) : atPhysY = tg(2) : atPhysVX = tg(3) : atPhysVY = tg(4) : atPhysArg = 0
	If UBound(p) >= 3 Then atPhysArg = CInt(p(3))
	atPhysD.RemoveAll
	atTrackID = bl.ID
	If atStill.Exists(bl.ID) Then atStill.Remove bl.ID
	Select Case p(1)
		Case "cor"
			v = Sqr(atPhysVX ^ 2 + atPhysVY ^ 2)
			atPhysNx = -atPhysVX / v : atPhysNy = -atPhysVY / v   ' from the part toward the ball
			atPhysD("vin") = 0
			ATPlace bl, atPhysX, atPhysY, atPhysVX, atPhysVY
		Case "swing"
			ATPlace bl, atPhysX, atPhysY, 0, 0   ' parked away from the flippers
		Case "lat"
			ATPlace bl, atPhysX, atPhysY, 0, 0
			atPhysHold = False : atPhysLat = atPhysSide : atPhysD("n") = 0 : atPhysD("on") = 0 : atPhysD("off") = 0
		Case "cradle", "catch"
			ATBat atPhysSide, True
		Case "tap"
			ATBat "L", True : ATBat "R", True
	End Select
End Sub

Sub ATPhysEnd
	atPhys = "" : atPhysHold = False : atPhysLat = "" : atPhysSkip = True : atTrackID = -1
	ATBat "L", False : ATBat "R", False
	atBallSince = (GameTime - atT0) / 1000 - 2.9
End Sub

' called by the generated BldSol<side>Flipper: the coil's on/off times for the key-to-coil item
Sub ATPhysCoil(side, e)
	If atPhysLat <> side Then Exit Sub
	If e Then
		If atPhysD("on") = 0 And atPhysStage = 1 Then atPhysD("on") = GameTime
	Else
		If atPhysD("off") = 0 And atPhysStage = 3 Then atPhysD("off") = GameTime
	End If
End Sub

Sub ATPhysTick
	Dim bl, t : Set bl = ATBallID(atPhysID) : t = GameTime - atPhysT0
	If bl Is Nothing Then
		ATPhysLog Replace(Mid(atPhys, 6), ":", " ") & " result=noball"
		ATPhysEnd
		Exit Sub
	End If
	Select Case Split(atPhys, ":")(1)
		Case "cor" : ATPhysCor bl, t
		Case "swing" : ATPhysSwing t
		Case "lat" : ATPhysLatency t
		Case "cradle" : ATPhysCradle bl, t
		Case "catch" : ATPhysCatch bl, t
		Case "tap" : ATPhysTap bl, t
	End Select
End Sub

' bounce: the last speed toward the part before the hit, and the speed 5 ms after it (the hit event's dampener has run)
Sub ATPhysCor(bl, t)
	Dim vn : vn = bl.VelX * atPhysNx + bl.VelY * atPhysNy   ' > 0: moving away from the part
	If atPhysStage = 0 Then
		If vn < 0 Then
			atPhysD("vin") = -vn : atPhysD("sin") = ATSpeed3(bl)
		ElseIf atPhysD("vin") > 0 Then
			atPhysD("vout1") = vn : atPhysD("hx") = bl.X : atPhysD("hy") = bl.Y : atPhysStage = 1 : atPhysT0 = GameTime
		End If
		If atPhysStage = 0 And t > 1500 Then
			ATPhysLog "cor " & atPhysSide & " v=" & atPhysArg & " result=miss at=" & CInt(bl.X) & "," & CInt(bl.Y)
			ATPhysEnd
		End If
	ElseIf t >= 5 Then
		ATPhysLog "cor " & atPhysSide & " v=" & atPhysArg & " vin=" & ATR(atPhysD("vin")) & " sin=" & ATR(atPhysD("sin")) & _
			" vout1=" & ATR(atPhysD("vout1")) & " vout=" & ATR(vn) & " sout=" & ATR(ATSpeed3(bl)) & " vz=" & ATR(bl.VelZ) & _
			" hit=" & CInt(atPhysD("hx")) & "," & CInt(atPhysD("hy")) & " start=" & CInt(atPhysX) & "," & CInt(atPhysY) & _
			" dir=" & ATR(-atPhysNx) & "," & ATR(-atPhysNy)
		ATPhysEnd
	End If
End Sub

' swing: 300 ms at rest, fire, then the ms to half way and to the end angle, and how far past the end it went
Sub ATPhysSwing(t)
	Dim fl, a : fl = ATFl(atPhysSide) : a = ATFlObj(atPhysSide).CurrentAngle
	Select Case atPhysStage
		Case 0
			If t >= 300 Then
				ATBat atPhysSide, True
				atPhysT0 = GameTime : atPhysStage = 1 : atPhysD("from") = a : atPhysD("half") = -1 : atPhysD("end") = -1 : atPhysD("max") = a
			End If
		Case 1
			If atPhysD("half") < 0 And Abs(a - fl(0)) >= Abs(fl(1) - fl(0)) / 2 Then atPhysD("half") = t
			If atPhysD("end") < 0 And Abs(a - fl(1)) <= 1 Then atPhysD("end") = t
			If Abs(a - fl(0)) > Abs(atPhysD("max") - fl(0)) Then atPhysD("max") = a
			If t >= 250 Then
				ATPhysLog "swing " & atPhysSide & " half_ms=" & atPhysD("half") & " end_ms=" & atPhysD("end") & " from=" & ATR(atPhysD("from")) & _
					" max=" & ATR(atPhysD("max")) & " end=" & fl(1) & " start=" & fl(0)
				ATBat atPhysSide, False
				atPhysT0 = GameTime : atPhysStage = 2
			End If
		Case 2
			If t >= 300 Then ATPhysEnd
	End Select
End Sub

' key to coil: the flipper key through the table's own Table1_KeyDown (core.vbs -> ROM -> BldSol<side>Flipper), 5 presses
Sub ATPhysLatency(t)
	Dim key, onMs, offMs
	If atPhysSide = "L" Then key = LeftFlipperKey Else key = RightFlipperKey
	Select Case atPhysStage
		Case 0
			If t >= 300 Then atPhysD("on") = 0 : atPhysD("off") = 0 : atPhysStage = 1 : atPhysT0 = GameTime : Table1_KeyDown key
		Case 1
			If atPhysD("on") > 0 Or t >= 400 Then atPhysStage = 2
		Case 2
			If t >= 150 Then atPhysStage = 3 : atPhysD("up") = GameTime : Table1_KeyUp key
		Case 3
			If atPhysD("off") > 0 Or GameTime - atPhysD("up") >= 400 Then
				onMs = "none" : offMs = "none"
				If atPhysD("on") > 0 Then onMs = atPhysD("on") - atPhysT0
				If atPhysD("off") > 0 Then offMs = atPhysD("off") - atPhysD("up")
				ATPhysLog "lat " & atPhysSide & " on_ms=" & onMs & " off_ms=" & offMs
				atPhysD("n") = atPhysD("n") + 1
				If atPhysD("n") >= 5 Then
					ATPhysEnd
				Else
					atPhysStage = 0 : atPhysT0 = GameTime - 50   ' next press 250 ms later
				End If
			End If
	End Select
End Sub

' cradle: the bat held up, a ball down the inlane onto it. A bounce = moving onto the bat (normal speed < -0.5), then off
' it (> 0.5) near the bat. Still = speed < 0.05 for 500 ms (still_ms counts from the ball's placement)
Sub ATPhysCradle(bl, t)
	Dim nx, ny, vn, fl, near
	If atPhysStage = 0 Then
		If t >= 300 Then
			ATPlace bl, atPhysX, atPhysY, atPhysVX, atPhysVY
			atPhysT0 = GameTime : atPhysStage = 1 : atPhysD("onto") = False : atPhysD("b") = 0 : atPhysD("reb") = 0 : atPhysD("still") = -1
		End If
		Exit Sub
	End If
	ATBatNormal atPhysSide, nx, ny : fl = ATFl(atPhysSide)
	vn = bl.VelX * nx + bl.VelY * ny
	near = (ATDist(bl, fl(2), fl(3)) < fl(4) + 40)
	If vn < -0.5 Then atPhysD("onto") = True
	If vn > 0.5 And atPhysD("onto") And near Then atPhysD("b") = atPhysD("b") + 1 : atPhysD("onto") = False
	If near And vn > atPhysD("reb") Then atPhysD("reb") = vn
	If ATSpeed(bl) < 0.05 Then
		If atPhysD("still") < 0 Then atPhysD("still") = t
		If t - atPhysD("still") >= 500 Then
			ATPhysLog "cradle " & atPhysSide & " vy=" & atPhysArg & " bounces=" & atPhysD("b") & " rebound_max=" & ATR(atPhysD("reb")) & _
				" still_ms=" & atPhysD("still") & " at=" & CInt(bl.X) & "," & CInt(bl.Y)
			ATPhysEnd
		End If
	Else
		atPhysD("still") = -1
	End If
	If atPhys <> "" And t > 6000 Then
		ATPhysLog "cradle " & atPhysSide & " vy=" & atPhysArg & " bounces=" & atPhysD("b") & " rebound_max=" & ATR(atPhysD("reb")) & _
			" still_ms=none at=" & CInt(bl.X) & "," & CInt(bl.Y)
		ATPhysEnd
	End If
End Sub

' live catch. 1: the bat up, the ball dropped onto it: ms from placement to the hit (tcal). 2-3: the ball parked, the empty
' bat fired: ms to the end angle (tsw). 4-5: the ball dropped again with the bat down, the bat fired at tcal - tsw - <ms>
' so it is up <ms> before the ball arrives. Logged 50 ms after the hit: speed in and out, and ms from bat up to the hit
Sub ATPhysCatch(bl, t)
	Dim nx, ny, vn, fl, park : ATBatNormal atPhysSide, nx, ny : fl = ATFl(atPhysSide) : park = BldRescue
	vn = bl.VelX * nx + bl.VelY * ny
	Select Case atPhysStage
		Case 0
			If t >= 300 Then ATPlace bl, atPhysX, atPhysY, atPhysVX, atPhysVY : atPhysT0 = GameTime : atPhysStage = 1 : atPhysD("onto") = False
		Case 1
			If vn < 0 Then atPhysD("onto") = True
			If vn >= 0 And atPhysD("onto") Then
				atPhysD("tcal") = t : ATBat atPhysSide, False : ATPlace bl, park(0), park(1), 0, 0 : atPhysT0 = GameTime : atPhysStage = 2
			ElseIf t > 1500 Then
				ATPhysLog "catch " & atPhysSide & " off=" & atPhysArg & " result=miss (calibration) at=" & CInt(bl.X) & "," & CInt(bl.Y)
				ATPhysEnd
			End If
		Case 2
			If t >= 400 Then ATBat atPhysSide, True : atPhysT0 = GameTime : atPhysStage = 3
		Case 3
			If ATBatUp(atPhysSide) Or t >= 200 Then atPhysD("tsw") = t : ATBat atPhysSide, False : atPhysT0 = GameTime : atPhysStage = 4
		Case 4
			If t >= 350 Then
				ATPlace bl, atPhysX, atPhysY, atPhysVX, atPhysVY : atPhysT0 = GameTime : atPhysStage = 5
				atPhysD("fire") = atPhysD("tcal") - atPhysD("tsw") - atPhysArg : atPhysD("fired") = -1 : atPhysD("eos") = -1 : atPhysD("onto") = False
			End If
		Case 5
			If atPhysD("fired") < 0 And t >= atPhysD("fire") Then ATBat atPhysSide, True : atPhysD("fired") = t
			If atPhysD("fired") >= 0 And atPhysD("eos") < 0 And ATBatUp(atPhysSide) Then atPhysD("eos") = t
			If vn < 0 Then atPhysD("onto") = True : atPhysD("vin") = ATSpeed(bl)
			If vn >= 0 And atPhysD("onto") Then
				atPhysD("hit") = t : atPhysD("dist") = Abs(bl.X - fl(2)) : atPhysT0 = GameTime : atPhysStage = 6
			ElseIf t > 1500 Then
				ATPhysLog "catch " & atPhysSide & " off=" & atPhysArg & " result=miss at=" & CInt(bl.X) & "," & CInt(bl.Y)
				ATPhysEnd
			End If
		Case 6
			If t >= 50 Then
				Dim e2h : e2h = "none"
				If atPhysD("eos") >= 0 Then e2h = atPhysD("hit") - atPhysD("eos")
				ATPhysLog "catch " & atPhysSide & " off=" & atPhysArg & " eos_to_hit_ms=" & e2h & " fire_to_hit_ms=" & (atPhysD("hit") - atPhysD("fired")) & _
					" tcal=" & atPhysD("tcal") & " tsw=" & atPhysD("tsw") & " vin=" & ATR(atPhysD("vin")) & " vout=" & ATR(ATSpeed(bl)) & _
					" vx=" & ATR(bl.VelX) & " vy=" & ATR(bl.VelY) & " dist=" & CInt(atPhysD("dist"))
				ATPhysEnd
			End If
	End Select
End Sub

' tap pass: both bats up, the ball down the inlane into this side's cradle; the bat let down for <ms> and raised again;
' 3 s later the ball is in the other cradle (pass), still in this one (stay), or elsewhere (lost)
Sub ATPhysTap(bl, t)
	Dim fl, fo, r : fl = ATFl(atPhysSide) : fo = ATFl(ATOther(atPhysSide))
	Select Case atPhysStage
		Case 0
			If t >= 300 Then ATPlace bl, atPhysX, atPhysY, atPhysVX, atPhysVY : atPhysT0 = GameTime : atPhysStage = 1 : atPhysD("still") = -1
		Case 1
			If ATSpeed(bl) < 0.05 And ATDist(bl, fl(2), fl(3)) < fl(4) Then
				If atPhysD("still") < 0 Then atPhysD("still") = t
				If t - atPhysD("still") >= 300 Then ATBat atPhysSide, False : atPhysT0 = GameTime : atPhysStage = 2 : atPhysD("cx") = bl.X : atPhysD("cy") = bl.Y
			Else
				atPhysD("still") = -1
			End If
			If atPhysStage = 1 And t > 5000 Then
				ATPhysLog "tap " & atPhysSide & " ms=" & atPhysArg & " result=nocradle at=" & CInt(bl.X) & "," & CInt(bl.Y)
				ATPhysEnd
			End If
		Case 2
			If t >= atPhysArg Then ATBat atPhysSide, True : atPhysT0 = GameTime : atPhysStage = 3
		Case 3
			If t >= 3000 Then
				If ATDist(bl, fo(2), fo(3)) < fo(4) + 20 Then
					r = "pass"
				ElseIf ATDist(bl, fl(2), fl(3)) < fl(4) + 20 Then
					r = "stay"
				Else
					r = "lost"
				End If
				ATPhysLog "tap " & atPhysSide & " ms=" & atPhysArg & " result=" & r & " at=" & CInt(bl.X) & "," & CInt(bl.Y) & " cradle=" & CInt(atPhysD("cx")) & "," & CInt(atPhysD("cy"))
				ATPhysEnd
			End If
	End Select
End Sub

' a flipper shot (flip:<side>:<pct>): the ball's speed and direction as it leaves the bat (past the tip, or 200 ms after the fire)
Sub ATFlipExitCheck(bl, s)
	If atFlipExit Then Exit Sub
	Dim fl : fl = ATFl(atFlipSide)
	If ATDist(bl, fl(2), fl(3)) > fl(4) + 40 Or s >= atFlipT + 0.2 Then
		atFlipExit = True
		ATPhysLog "flipexit " & atFlipSide & " pct=" & atFlipDelay & " at_pct=" & Round(atFlipFrac * 100) & " speed=" & ATR(ATSpeed(bl)) & _
			" angle=" & Round(ATAngle(bl.VelX, bl.VelY), 2) & " ms=" & Round((s - atFlipT) * 1000) & " pos=" & CInt(bl.X) & "," & CInt(bl.Y)
	End If
End Sub
' ---- end PHYSICS TESTS ----
