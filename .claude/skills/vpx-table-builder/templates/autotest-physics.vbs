' ---- PHYSICS TESTS (test builds only; Build-Table -Physics adds the "phys:" items, m7-physics-plan.md section 3) ----
' Each "phys:" item runs 1 ms at a time from FlipTimer (ATPhysTick) and logs one line per measurement:
'   PHYS <kind> <part|side> key=value ... vpw=on|off
' scripts/physics_report.py reads them. Play-Test -Vpw on|off sets AT_VPW, which forces the F12 "VPW physics" option, so
' the before/after numbers come from one pack. Items (gen_table.py physics_items):
'   phys:cor:<part>:<speed>    a ball fired along the part's normal; speed before and after the hit (bounce, COR)
'   phys:swing:<L|R>           an empty bat fired: ms to half way and to the end angle
'   phys:lat:<L|R>             the flipper key pressed 5 times through Table1_KeyDown: ms from key to the coil (ROM path)
'   phys:inlane:<L|R>:<slow|ramp|gN>  a ball down the inlane (slow from its top, off the ramp, or let go N units before the bat) onto
'                              the held bat: kept on it, or over it. Its path near the bat is logged every 5 ms (INPATH)
' An item named in a scenario may end in options, for this item only: ":e66" = the raised bat at 66 degrees
' (end angle), ":b60" = the bat's elasticity 0.60, ":f30" = the bat's friction 0.30,
' ":u2" = the other bat held up too
'   phys:cradle:<L|R>:<vy>     a ball dropped onto the held bat, half way along it: bounces off it and ms until it is still
'   phys:catch:<L|R>:<ms>      a ball sent onto the bat, the bat fired so it is up <ms> before the ball arrives
'   phys:tap:<L|R>:<ms>        a cradled ball, the bat let down for <ms> and raised again: does it pass straight to the other bat (result=pass),
'                              or get there the long way (result=lane: by a lane, off a slingshot, or too late)
'   phys:path:<name>           a ball put down with a place, speed and roll of its own (spec test.physics.path, usually out of a log) and left
'                              alone until it is in one of path_ends: every knock (speed changed by 2 or more in 1 ms) as HIT ms x,y,z before -> after
'   phys:repeat:...            the same flipper shot many times, one script value changed at a time (autotest-repeat.vbs)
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

' the bat has reached its end. With VPW on that is when FlipperTricks says so (LFCount/RFCount: the start of the live-catch
' window): a fired bat first swings 3 degrees past the end angle, and a ball it meets on the way is shot, not caught (r87ph
' counted from 1 degree before the end angle: "caught" balls left at 38-51)
Function ATBatUp(side)
	Dim fl, e : fl = ATFl(side) : e = BldEosTime(side)
	If e >= 0 Then ATBatUp = (e > 0) Else ATBatUp = (Abs(ATFlObj(side).CurrentAngle) <= Abs(fl(1)) + 0.1)
End Function

' a ball hits this side's bat (generated <side>Flipper_Collide): the live-catch item's first hit after the bat was fired
Sub ATPhysCollide(side, parm)
	If Left(atPhys, 10) <> "phys:catch" Or atPhysStage <> 5 Or side <> atPhysSide Then Exit Sub
	If atPhysD("parm") >= 0 Then Exit Sub
	atPhysD("parm") = parm
	If BldEosTime(side) > 0 Then atPhysD("ct") = GameTime - BldEosTime(side)   ' CheckLiveCatch's CatchTime
End Sub

Sub ATPhysDamp   ' a ring's dampener ran (generated <ring>_Hit, VPW on)
	atPhysD("damp") = atPhysD("damp") + 1
End Sub

Sub ATPhysBegin(tg, bl, s)
	Dim p, v : p = Split(tg(0), ":")
	atPhys = tg(0) : atPhysStage = 0 : atPhysT0 = GameTime : atPhysID = bl.ID : atPhysHold = True : atPhysSide = p(2)
	atPhysX = tg(1) : atPhysY = tg(2) : atPhysVX = tg(3) : atPhysVY = tg(4) : atPhysArg = 0
	If UBound(p) >= 3 Then If IsNumeric(p(3)) Then atPhysArg = CInt(p(3)) Else atPhysArg = p(3)
	ATPhysOpt tg(0), True
	atPhysD.RemoveAll
	atTrackID = bl.ID
	If atStill.Exists(bl.ID) Then atStill.Remove bl.ID
	' off the bats before they go up: the last item's ball was still on one and was shot into the crypt (r93pp: 2 taps lost)
	Dim pk : pk = BldRescue : ATPlace bl, pk(0), pk(1), 0, 0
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
		Case "cradle", "catch", "inlane"
			ATBat atPhysSide, True
			If InStr(tg(0) & ":", ":u2:") > 0 Then ATBat ATOther(atPhysSide), True
		Case "tap"
			ATBat "L", True : ATBat "R", True
		Case "repeat"
			ATRepeatBegin tg
	End Select
End Sub

' the item's name without its scenario options
Function ATPhysBase(n)
	Dim p, k : p = Split(n, ":") : ATPhysBase = p(0)
	For k = 1 To UBound(p)
		If k < 3 Or Not (InStr("ebfu", Left(p(k), 1)) > 0 And IsNumeric(Mid(p(k), 2))) Then ATPhysBase = ATPhysBase & ":" & p(k)
	Next
End Function

' the scenario options of an item, on before it and back after it
Dim atPhysOld : atPhysOld = Array(0, 0, 0)
Sub ATPhysOpt(n, setIt)
	Dim p, k, f, fl : p = Split(n, ":")
	If UBound(p) < 3 Then Exit Sub
	Set f = ATFlObj(p(2)) : fl = ATFl(p(2))
	If setIt Then atPhysOld = Array(f.EndAngle, f.Elasticity, f.Friction)
	For k = 3 To UBound(p)
		If Left(p(k), 1) = "e" And IsNumeric(Mid(p(k), 2)) Then
			If setIt Then
				f.EndAngle = Sgn(fl(1)) * CDbl(Mid(p(k), 2)) : BldVpwEndAngle p(2), f.EndAngle
			Else
				f.EndAngle = atPhysOld(0) : BldVpwEndAngle p(2), fl(1)   ' at rest FlipperTricks keeps the bat's own end 3 degrees further
			End If
		End If
		If Left(p(k), 1) = "b" And IsNumeric(Mid(p(k), 2)) Then
			If setIt Then
				f.Elasticity = CDbl(Mid(p(k), 2)) / 100 : BldVpwElast f.Elasticity
			Else
				f.Elasticity = atPhysOld(1) : BldVpwElast -1
			End If
		End If
		If Left(p(k), 1) = "f" And IsNumeric(Mid(p(k), 2)) Then
			If setIt Then f.Friction = CDbl(Mid(p(k), 2)) / 100 Else f.Friction = atPhysOld(2)
		End If
	Next
End Sub

Sub ATPhysEnd
	ATPhysOpt atPhys, False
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

' a second ball in play (the ROM kicks one out of a lock) rolls onto the held bat and spoils the measurement (r89pi: a "catch"
' hit at 69, no cradle): while an item runs, every other ball is held up the table, unless it is in a kicker or the shooter lane
Sub ATPhysParkOthers(id)
	Dim b, i, r, held, n, pk : b = GetBalls : pk = BldRescue : n = 0
	For i = 0 To UBound(b)
		held = (b(i).ID = id) Or (b(i).X >= %LANE_X% And b(i).Y > %LANE_Y%)
		For Each r In atRest
			If Abs(b(i).X - r(0)) < 40 And Abs(b(i).Y - r(1)) < 40 Then held = True
		Next
		If Not held Then n = n + 1 : ATPlace b(i), pk(0), pk(1) - 70 * n, 0, 0
	Next
End Sub

Sub ATPhysTick
	ATPhysParkOthers atPhysID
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
		Case "inlane" : ATPhysInlane bl, t
		Case "path" : ATPhysPath bl, t
		Case "cradle" : ATPhysCradle bl, t
		Case "catch" : ATPhysCatch bl, t
		Case "tap" : ATPhysTap bl, t
		Case "repeat" : ATPhysRepeat bl, t
	End Select
End Sub

' path: see the list above. The flippers stay down
Sub ATPhysPath(bl, t)
	Dim e, r : r = ""
	If atPhysStage = 0 Then
		If t >= 300 Then
			e = BldPhysStart(ATPhysBase(atPhys))
			ATPlace bl, atPhysX, atPhysY, atPhysVX, atPhysVY : bl.Z = e(0) : bl.VelZ = e(1) : ATSpin bl, e(2)
			atPhysT0 = GameTime : atPhysStage = 1 : atPhysD("n") = 0
			ATTrackStart atPhys, 60
		End If
		Exit Sub
	End If
	If t > 1 Then
		If Sqr((bl.VelX - atPhysD("vx")) ^ 2 + (bl.VelY - atPhysD("vy")) ^ 2) >= 2 Then
			atPhysD("n") = atPhysD("n") + 1
			ATLog "HIT " & t & " " & Round(bl.X, 1) & "," & Round(bl.Y, 1) & "," & Round(bl.Z, 1) & " " & Round(atPhysD("vx"), 2) & "," & Round(atPhysD("vy"), 2) & " -> " & Round(bl.VelX, 2) & "," & Round(bl.VelY, 2)
		End If
	End If
	atPhysD("vx") = bl.VelX : atPhysD("vy") = bl.VelY
	For Each e In BldPathEnds
		If r = "" And bl.X >= e(1) And bl.Y >= e(2) And bl.X < e(3) And bl.Y < e(4) Then r = e(0)
	Next
	If r = "" And t > BldPathMs Then r = "time"
	If r <> "" Then
		atTrackUntil = 0 : ATLog "track off " & atPhys
		ATPhysLog "path " & Mid(atPhys, 11) & " result=" & Replace(r, " ", "_") & " ms=" & t & " hits=" & atPhysD("n") & " at=" & CInt(bl.X) & "," & CInt(bl.Y)
		ATPhysEnd
	End If
End Sub

' bounce: the last speed toward the part before the hit, and the first after it: vout1 along the normal, sout1 in 3D. The hit
' event (dampener, TargetBouncer) has run by then; 5 ms later (vout, sout) gravity has taken 0.1, 3 % of a slow ball's speed
Sub ATPhysCor(bl, t)
	Dim vn : vn = bl.VelX * atPhysNx + bl.VelY * atPhysNy   ' > 0: moving away from the part
	If atPhysStage = 0 Then
		If vn < 0 Then
			atPhysD("vin") = -vn : atPhysD("sin") = ATSpeed3(bl)
		ElseIf atPhysD("vin") > 0 Then
			atPhysD("vout1") = vn : atPhysD("sout1") = ATSpeed3(bl) : atPhysD("hx") = bl.X : atPhysD("hy") = bl.Y : atPhysStage = 1 : atPhysT0 = GameTime
		End If
		If atPhysStage = 0 And t > 1500 Then
			ATPhysLog "cor " & atPhysSide & " v=" & atPhysArg & " result=miss at=" & CInt(bl.X) & "," & CInt(bl.Y)
			ATPhysEnd
		End If
	ElseIf t >= 5 Then
		ATPhysLog "cor " & atPhysSide & " v=" & atPhysArg & " vin=" & ATR(atPhysD("vin")) & " sin=" & ATR(atPhysD("sin")) & _
			" vout1=" & ATR(atPhysD("vout1")) & " sout1=" & ATR(atPhysD("sout1")) & " vout=" & ATR(vn) & " sout=" & ATR(ATSpeed3(bl)) & " vz=" & ATR(bl.VelZ) & _
			" hit=" & CInt(atPhysD("hx")) & "," & CInt(atPhysD("hy")) & " start=" & CInt(atPhysX) & "," & CInt(atPhysY) & _
			" dir=" & ATR(-atPhysNx) & "," & ATR(-atPhysNy) & " damp=" & CInt(atPhysD("damp"))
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

' how far along this side's bat a ball that touches it is (0 pivot, 1 tip), or -1: it doesn't touch the bat (its round tip counts
' as 1). The bat's half width runs from 20.6 at the pivot to 11.8 at the tip
Function ATBatTouch(bl, side)
	Dim fl, a, dx, dy, t : fl = ATFl(side) : a = ATFlObj(side).CurrentAngle * 3.14159265 / 180
	dx = Sin(a) : dy = -Cos(a) : t = ((bl.X - fl(2)) * dx + (bl.Y - fl(3)) * dy) / fl(4)
	If t < 0 Then t = 0
	If t > 1 Then t = 1
	ATBatTouch = -1
	If ATDist(bl, fl(2) + dx * t * fl(4), fl(3) + dy * t * fl(4)) < 25 + 20.6 - 8.8 * t + 1.5 Then ATBatTouch = t
End Function

' inlane: the bat held up, a ball down the inlane onto it. Kept = still on the bat; crossed = over its tip onto the other bat (where
' on it: other_pct, 100 = its tip); drain = over its tip and down between the bats; away = gone up the table. v_at_bat = its speed 60 units above the pivot; top = the furthest it got from the pivot (the tip is at the bat's length)
Sub ATPhysInlane(bl, t)
	Dim fl, r, st, tb : fl = ATFl(atPhysSide) : r = "" : tb = -1
	If atPhysStage = 0 Then
		If t >= 300 Then
			st = BldPhysStart(ATPhysBase(atPhys))
			ATPlace bl, atPhysX, atPhysY, atPhysVX, atPhysVY : bl.Z = st(0) : bl.VelZ = st(1) : ATSpin bl, st(2)
			atPhysT0 = GameTime : atPhysStage = 1 : atPhysD("still") = -1 : atPhysD("v") = -1 : atPhysD("top") = 0 : atPhysD("p") = 0
		End If
		Exit Sub
	End If
	If atPhysD("v") < 0 And bl.Y > fl(3) - 60 Then atPhysD("v") = ATSpeed(bl)   ' its speed as it reaches the bat
	If atPhysD("v") >= 0 And ATDist(bl, fl(2), fl(3)) > atPhysD("top") Then atPhysD("top") = ATDist(bl, fl(2), fl(3))
	If bl.Y > %INPATH_Y% And t >= atPhysD("p") Then
		atPhysD("p") = t + 5
		ATLog "INPATH " & t & " " & Round(bl.X, 1) & "," & Round(bl.Y, 1) & "," & Round(bl.Z, 1) & " v " & Round(bl.VelX, 2) & "," & Round(bl.VelY, 2) & "," & Round(bl.VelZ, 2) & _
			" spin " & Round(bl.AngMomX, 1) & "," & Round(bl.AngMomY, 1) & "," & Round(bl.AngMomZ, 1) & " bat " & Round(ATFlObj(atPhysSide).CurrentAngle, 1)
	End If
	If ATSpeed(bl) < 0.2 And ATDist(bl, fl(2), fl(3)) < fl(4) Then
		If atPhysD("still") < 0 Then atPhysD("still") = t
		If t - atPhysD("still") >= 300 Then r = "kept"
	Else
		atPhysD("still") = -1
	End If
	If atPhysD("v") >= 0 And r = "" Then
		tb = ATBatTouch(bl, ATOther(atPhysSide))
		If tb >= 0 And tb < 0.97 Then r = "crossed"
		If bl.Y > fl(3) + 100 Then r = "drain"
	End If
	If r = "" And (t > 8000 Or (atPhysD("v") >= 0 And bl.Y < %AWAY_Y%)) Then r = "away"
	If r <> "" Then
		ATPhysLog "inlane " & atPhysSide & " from=" & Mid(atPhys, 15) & " result=" & r & " v_at_bat=" & ATR(atPhysD("v")) & " top=" & CInt(atPhysD("top")) & _
			" length=" & CInt(fl(4)) & " other_pct=" & CInt(tb * 100) & " ms=" & t & " at=" & CInt(bl.X) & "," & CInt(bl.Y)
		ATPhysEnd
	End If
End Sub

' cradle: the bat held up, a ball dropped onto it. A bounce = moving onto the bat (normal speed < -0.5), then off
' it (> 0.5) near the bat. Still = speed < 0.2 for 500 ms (still_ms counts from the ball's placement); tremble = its top speed
' in those 500 ms: a ball on a held bat never quite stops in VPX, VPW on or off (r89pj: below 0.05 for 500 ms in 14 of 24)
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
	If ATSpeed(bl) < 0.2 Then
		If atPhysD("still") < 0 Then atPhysD("still") = t : atPhysD("trem") = 0
		If ATSpeed(bl) > atPhysD("trem") Then atPhysD("trem") = ATSpeed(bl)
		If t - atPhysD("still") >= 500 Then
			ATPhysLog "cradle " & atPhysSide & " vy=" & atPhysArg & " bounces=" & atPhysD("b") & " rebound_max=" & ATR(atPhysD("reb")) & _
				" still_ms=" & atPhysD("still") & " tremble=" & ATR(atPhysD("trem")) & " at=" & CInt(bl.X) & "," & CInt(bl.Y)
			ATPhysEnd
		End If
	Else
		atPhysD("still") = -1
	End If
	If atPhys <> "" And t > 8000 Then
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
				atPhysD("parm") = -1 : atPhysD("ct") = "none" : atPhysD("lvx") = atPhysVX : atPhysD("lvy") = atPhysVY : atPhysD("bat") = ATFlObj(atPhysSide).CurrentAngle
				atPhysD("fire") = atPhysD("tcal") - atPhysD("tsw") - atPhysArg : atPhysD("fired") = -1 : atPhysD("eos") = -1 : atPhysD("onto") = False
			End If
		Case 5
			If atPhysD("fired") < 0 And t >= atPhysD("fire") Then ATBat atPhysSide, True : atPhysD("fired") = t
			If atPhysD("fired") >= 0 And atPhysD("eos") < 0 And ATBatUp(atPhysSide) Then atPhysD("eos") = t
			Dim hitNow : hitNow = (Sqr((bl.VelX - atPhysD("lvx")) ^ 2 + (bl.VelY - atPhysD("lvy")) ^ 2) > 1)   ' a jump in speed (gravity adds 0.02 a tick)
			If Not hitNow Then   ' the bat's angle, and its speed in degrees per ms (> 0: still swinging up), just before the hit
				atPhysD("vin") = ATSpeed(bl) : atPhysD("batv") = Abs(atPhysD("bat")) - Abs(ATFlObj(atPhysSide).CurrentAngle) : atPhysD("bat") = ATFlObj(atPhysSide).CurrentAngle
			End If
			atPhysD("lvx") = bl.VelX : atPhysD("lvy") = bl.VelY
			If hitNow Then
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
					" vx=" & ATR(bl.VelX) & " vy=" & ATR(bl.VelY) & " dist=" & CInt(atPhysD("dist")) & " ct=" & atPhysD("ct") & " parm=" & ATR(atPhysD("parm")) & " bat=" & ATR(atPhysD("bat")) & " batv=" & ATR(atPhysD("batv"))
				ATPhysEnd
			End If
	End Select
End Sub

' the lane and slingshot switches closed since the test second t0: a ball that passes from bat to bat closes none of them
Function ATTapWay(t0)
	Dim n : ATTapWay = ""
	For Each n In Split("%TAP_WAY%", " ")
		If atSwAt.Exists(n) Then
			If atSwAt(n) >= t0 Then ATTapWay = ATTapWay & "," & n
		End If
	Next
	ATTapWay = Mid(ATTapWay, 2)
End Function

' tap pass: both bats up, the ball dropped into this side's cradle; the bat let down for <ms> and raised again;
' pass = the ball went straight to the other bat, lane = it got there the long way: it closed a lane's or a slingshot's switch (way=) or took
' longer than %TAP_FLY_MS% ms (fly= from the bat raised to the ball on the other one), stay = still on this one after 3 s, lost = below the flippers or away
' up the table. Until 2026-12-22 every ball that ended on the other bat was a pass: 34 of M7.2's 38 at 90 ms had come down the far inlane (lesson 119)
Sub ATPhysTap(bl, t)
	Dim fl, fo, r, way : fl = ATFl(atPhysSide) : fo = ATFl(ATOther(atPhysSide))
	Select Case atPhysStage
		Case 0
			If t >= 300 Then ATPlace bl, atPhysX, atPhysY, atPhysVX, atPhysVY : atPhysT0 = GameTime : atPhysStage = 1 : atPhysD("still") = -1
		Case 1
			If ATSpeed(bl) < 0.2 And ATDist(bl, fl(2), fl(3)) < fl(4) Then
				If atPhysD("still") < 0 Then atPhysD("still") = t
				If t - atPhysD("still") >= 300 Then ATBat atPhysSide, False : atPhysT0 = GameTime : atPhysStage = 2 : atPhysD("cx") = bl.X : atPhysD("cy") = bl.Y : atPhysD("t0") = (GameTime - atT0) / 1000 : ATTrackStart atPhys, 10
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
			r = "" : way = ATTapWay(atPhysD("t0"))
			If ATDist(bl, fo(2), fo(3)) < fo(4) And bl.Y < fo(3) + 20 Then
				r = "pass" : If way <> "" Or t > %TAP_FLY_MS% Then r = "lane"
			ElseIf bl.Y > fl(3) + 35 Then   ' before the harness takes it off the drain (ATDrains, about 50 below the pivots)
				r = "lost"
			ElseIf t >= 3000 Then
				If ATDist(bl, fl(2), fl(3)) < fl(4) + 20 Then r = "stay" Else r = "lost"
			End If
			If r <> "" Then
				atTrackUntil = 0 : ATLog "track off " & atPhys
				If way = "" Then way = "none"
				ATPhysLog "tap " & atPhysSide & " ms=" & atPhysArg & " result=" & r & " way=" & way & " fly=" & t & " at=" & CInt(bl.X) & "," & CInt(bl.Y) & " cradle=" & CInt(atPhysD("cx")) & "," & CInt(atPhysD("cy"))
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
