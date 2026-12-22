' ---- REPEATABILITY (test builds only): the same flipper shot many times, one script value changed at a time ----
' "phys:repeat:<L|R>:<pct>:<starts>:<settings>:<n>" (Play-Test -Scenario; scripts/repeat_report.py reads the REP lines).
' Every start with every setting, in turn, n rounds, so a slow drift hits all of them alike. About 1.5 s a shot (cradle: 3.5 s).
' starts, joined with +:
'   cradle   as the flip: items do it: the ball settles on the raised bat, its x, y and speed are set, not its height and spin
'   roll     the ball held at one exact cradle state (no speed, no spin) until the bat drops
'   pin      as roll, and in the millisecond the bat fires the ball gets one exact state: the first pin shot's own, or
'            pin@x/y/vx/vy/ax/ay/az. What still differs between two such shots comes from the engine or the bat
'   calc     as pin, the state computed for that % (autotest.vbs ATFlipCalc): the one flip: shots get
'   calm     the calc state on an empty bat: the ball stays parked until the bat fires, so the bat has rested 0.5 s with nothing on
'            it. VPW's polarity correction does not see such a ball (its trigger never saw it arrive): compare it with vpw0
' settings, joined with +; each one is base or tokens joined with _:
'   vpw0 / vpw1 the script corrections off / on   st<n> strength   ru<n> ramp-up   eo<n> EOS torque   el<n> elasticity
'   ff<n> flipper friction: these five are set as the bat fires, so the roll before the stroke stays the same (VPW on writes ru, eo
'   and el itself every ms: change those with vpw0)   tf<n> Table1.Friction (the engine read it at load: no effect)
'   fw<n> flipper friction for the whole shot, the roll too
'   se<n> VPW on: the bat's elasticity while it swings up (BldStrokeEl; the spec's table.stroke_elasticity)
'   dt<ms> pin or calc: the ball that many ms further along its roll   z<n> the ball that much higher as the bat fires, so it touches only the bat
'   sw<ms>   pin only: a sweep: each round fires that many ms further along the roll, the middle round at the exact state
'   pc<n>    calc only: a scan along the bat: each round fires n % further down, the middle round at <pct>
'   seedt    Randomize from the clock before the shot instead of the fixed sequence
Dim atRpSe0, atRpC, atRpN, atRpI, atRpPct, atRpStart, atRpSet, atRpRef, atRpPt, atRpTr, atRpK, atRpPX, atRpPY, atRpOrig, atRpVpw0, atRpStill, atRpX1

' the values the engine plays with, read back from the running table
Function ATLive
	Dim f : Set f = LeftFlipper
	ATLive = "difficulty=" & Table1.GlobalDifficulty & "% scatter=" & Table1.Scatter & " default_scatter=" & Table1.DefaultScatter & _
		" friction=" & Round(Table1.Friction, 4) & " L.friction=" & Round(f.Friction, 4) & " L.scatter=" & Round(f.Scatter, 4) & " L.strength=" & f.Strength & _
		" L.rampup=" & Round(f.RampUp, 3) & " L.eostorque=" & Round(f.EOSTorque, 4) & "/" & Round(f.EOSTorqueAngle, 2) & " L.return=" & Round(f.Return, 4) & _
		" L.elasticity=" & Round(f.Elasticity, 4) & "/" & Round(f.ElasticityFalloff, 3) & " L.mass=" & Round(f.Mass, 3) & " L.endangle=" & f.EndAngle & " vpw=" & ATVpwText()
End Function

Sub ATRepeatBegin(tg)
	Dim p, st, se, n : p = Split(tg(0), ":") : n = 0
	atRpPct = CDbl(p(3)) : atRpN = CLng(p(6)) : ReDim atRpC(0)
	For Each se In Split(p(5), "+")
		For Each st In Split(p(4), "+")
			ReDim Preserve atRpC(n) : atRpC(n) = Array(st, se) : n = n + 1
		Next
	Next
	atRpI = -1 : atRpRef = Empty : atRpPt = Empty : atRpVpw0 = BldVpwIsOn()
	Dim f : Set f = LeftFlipper   ' both bats are built alike
	atRpOrig = Array(f.Strength, f.RampUp, f.EOSTorque, f.Elasticity, f.Friction, Table1.Friction)
	ATLog "REP begin " & tg(0) & " " & ATLive()
	ATRepeatNext
End Sub

' one token's kind and number: "st2200" -> "st", 2200
Function ATRpTok(tok, kind, v)
	Dim i : i = 1
	Do While i <= Len(tok)
		If InStr("0123456789.-", Mid(tok, i, 1)) > 0 Then Exit Do
		i = i + 1
	Loop
	kind = Left(tok, i - 1) : v = 0
	If i <= Len(tok) Then v = CDbl(Mid(tok, i))
	ATRpTok = kind
End Function

Function ATRpHas(kind, v)   ' does this shot's setting have that token
	Dim tok, k2, v2 : ATRpHas = False
	For Each tok In Split(atRpSet, "_")
		If ATRpTok(tok, k2, v2) = kind Then ATRpHas = True : v = v2
	Next
End Function

Sub ATRepeatNext   ' the next shot: the values as built, then this setting's own; the bat up
	Dim v, c : atRpI = atRpI + 1
	If atRpI >= atRpN * (UBound(atRpC) + 1) Then
		ATRepeatRestore : ATLog "REP end"
		atItemT0 = (GameTime - atT0) / 1000   ' the item took minutes: without this its ball counts as NOT BACK after 25 s
		ATPhysEnd : Exit Sub
	End If
	c = atRpC(atRpI Mod (UBound(atRpC) + 1)) : atRpStart = c(0) : atRpSet = c(1)
	ATRepeatRestore
	If ATRpHas("vpw", v) Then
		If (v = 1) <> BldVpwIsOn() Then BldVpwForceSet CInt(v)
	End If
	If ATRpHas("fw", v) Then LeftFlipper.Friction = v : RightFlipper.Friction = v
	If ATRpHas("se", v) Then BldStrokeEl = v
	If ATRpHas("tf", v) Then Table1.Friction = v
	If ATRpHas("seedt", v) Then
		Randomize
	Else
		ATSeed
	End If
	ATBat atPhysSide, True
	atPhysStage = 1 : atPhysT0 = GameTime : atRpStill = 0
End Sub

Sub ATRepeatRestore
	Dim f
	If IsEmpty(atRpSe0) Then atRpSe0 = BldStrokeEl
	BldStrokeEl = atRpSe0
	If BldVpwIsOn() <> atRpVpw0 Then BldVpwForceSet IIf(atRpVpw0, 1, 0)
	For Each f In Array(LeftFlipper, RightFlipper)
		f.Strength = atRpOrig(0) : f.Friction = atRpOrig(4)
		If Not BldVpwIsOn() Then f.RampUp = atRpOrig(1) : f.EOSTorque = atRpOrig(2) : f.Elasticity = atRpOrig(3)
	Next
	Table1.Friction = atRpOrig(5)
End Sub

Function ATRpState(bl)
	ATRpState = Round(bl.X, 4) & "," & Round(bl.Y, 4) & "," & Round(bl.Z, 4) & "," & Round(bl.VelX, 5) & "," & Round(bl.VelY, 5) & "," & Round(bl.VelZ, 5) & "," & _
		Round(bl.AngMomX, 4) & "," & Round(bl.AngMomY, 4) & "," & Round(bl.AngMomZ, 4) & "," & Round(ATFlObj(atPhysSide).CurrentAngle, 5)
End Function

Function ATRpCross(bl, y)   ' x where the ball crossed that line in the last ms
	ATRpCross = Round(atRpPX + (bl.X - atRpPX) * (atRpPY - y) / (atRpPY - bl.Y), 4)
End Function

Sub ATPhysRepeat(bl, t)   ' every ms (FlipTimer), before the engine's own step
	Dim v, pk, pv, frac, r, pct : pk = BldRescue
	Select Case atPhysStage
		Case 1   ' the bat rises, the ball parked up the table; then the ball onto the bat
			ATPlace bl, pk(0), pk(1), 0, 0
			If t >= 300 Then
				If atRpStart <> "cradle" And IsArray(atRpPt) Then
					ATPlace bl, atRpPt(0), atRpPt(1), 0, 0 : atPhysStage = 3
				Else
					ATPlace bl, atPhysX, atPhysY, 0, 0 : atPhysStage = 2
				End If
				atPhysT0 = GameTime
			End If
		Case 2   ' settle: still for 0.5 s in a row, as the flip: items
			If ATSpeed(bl) >= 0.05 Then
				atRpStill = 0
			ElseIf atRpStill = 0 Then
				atRpStill = GameTime
			End If
			If (t > 1000 And atRpStill > 0 And GameTime - atRpStill >= 500) Or t > 4000 Then
				If Not IsArray(atRpPt) Then atRpPt = Array(bl.X, bl.Y) : ATLog "REP cradle " & Round(bl.X, 3) & "," & Round(bl.Y, 3) & "," & Round(bl.Z, 3)
				bl.X = atRpPt(0) : bl.Y = atRpPt(1) : bl.VelX = 0 : bl.VelY = 0 : bl.VelZ = 0
				atPhysStage = 3 : atPhysT0 = GameTime
			End If
		Case 3   ' 0.2 s more, then drop the bat
			If atRpStart <> "cradle" Then ATPlace bl, atRpPt(0), atRpPt(1), 0, 0
			If t >= 200 Then ATBat atPhysSide, False : atPhysStage = 4 : atPhysT0 = GameTime : atRpTr = ""
		Case 4   ' fire when the ball is <pct> % down the bat
			If atRpStart = "calm" Then ATPlace bl, pk(0), pk(1), 0, 0
			If t > 0 And (t <= 8 Or (t <= 100 And t Mod 4 = 0) Or t Mod 100 = 0) Then atRpTr = atRpTr & " " & t & ":" & Round(bl.X, 5) & "," & Round(bl.Y, 5) & "," & Round(bl.VelX, 5) & "," & Round(bl.VelY, 5) & "," & Round(ATFlObj(atPhysSide).CurrentAngle, 5)   ' the roll: where do two of them part
			frac = -1
			For Each pv In BldPivots
				If pv(0) = atPhysSide Then frac = ((bl.X - pv(1)) * pv(3) + (bl.Y - pv(2)) * pv(4)) / pv(5)
			Next
			pct = atRpPct : If ATRpHas("pc", v) Then pct = pct + v * (atRpI \ (UBound(atRpC) + 1) - (atRpN - 1) / 2)
			If (frac * 100 >= pct And atRpStart <> "calm") Or t >= 2000 Or (atRpStart = "calm" And t >= 500) Then
				If atRpStart = "calc" Or atRpStart = "calm" Then
					v = 0 : r = ATRpHas("dt", v) : r = ATFlipCalc(atPhysSide, pct, v)
					If IsArray(r) Then ATSetState bl, r Else ATLog "REP no computed state for " & pct & " %"
				ElseIf Left(atRpStart, 3) = "pin" Then
					If Len(atRpStart) > 4 Then
						r = Split(Mid(atRpStart, 5), "/")
						atRpRef = Array(CDbl(r(0)), CDbl(r(1)), CDbl(r(2)), CDbl(r(3)), CDbl(r(4)), CDbl(r(5)), CDbl(r(6)))
					ElseIf Not IsArray(atRpRef) Then
						atRpRef = Array(bl.X, bl.Y, bl.VelX, bl.VelY, bl.AngMomX, bl.AngMomY, bl.AngMomZ)
					End If
					bl.X = atRpRef(0) : bl.Y = atRpRef(1) : bl.Z = 25 : bl.VelX = atRpRef(2) : bl.VelY = atRpRef(3) : bl.VelZ = 0
					bl.AngMomX = atRpRef(4) : bl.AngMomY = atRpRef(5) : bl.AngMomZ = atRpRef(6)
					If ATRpHas("sw", v) Then
						v = v * (atRpI \ (UBound(atRpC) + 1) - (atRpN - 1) / 2)
						bl.X = bl.X + bl.VelX * v / 10 : bl.Y = bl.Y + bl.VelY * v / 10
					End If
					If ATRpHas("dt", v) Then bl.X = bl.X + bl.VelX * v / 10 : bl.Y = bl.Y + bl.VelY * v / 10   ' speeds are units per 10 ms
				End If
				If ATRpHas("z", v) Then bl.Z = 25 + v
				Dim f
				For Each f In Array(LeftFlipper, RightFlipper)
					If ATRpHas("st", v) Then f.Strength = v
					If ATRpHas("ru", v) Then f.RampUp = v
					If ATRpHas("eo", v) Then f.EOSTorque = v
					If ATRpHas("el", v) Then f.Elasticity = v
					If ATRpHas("ff", v) Then f.Friction = v
				Next
				ATLog "REP roll " & atRpI & atRpTr
				ATLog "REP fire " & atRpI & " " & atRpStart & " " & atRpSet & " roll_ms=" & t & " pct=" & Round(frac * 100, 2) & " state=" & ATRpState(bl)
				If atRpI <= UBound(atRpC) Then ATLog "REP live " & atRpSet & " " & ATLive()   ' the first round: what this setting really sets
				ATBat atPhysSide, True
				atPhysStage = 5 : atPhysT0 = GameTime : atRpTr = "" : atRpK = 0 : atRpPX = bl.X : atRpPY = bl.Y : atRpX1 = "none"
			End If
		Case 5   ' the flight: every ms, where it crosses the lines y 1400 and y 1050
			atRpK = atRpK + 1
			If atRpK <= 45 Then atRpTr = atRpTr & " " & Round(bl.X, 4) & "," & Round(bl.Y, 4) & "," & Round(bl.Z, 4) & "," & Round(bl.VelX, 4) & "," & Round(bl.VelY, 4) & "," & Round(ATFlObj(atPhysSide).CurrentAngle, 3)
			If atRpPY > %LINE1_Y% And bl.Y <= %LINE1_Y% Then atRpX1 = ATRpCross(bl, %LINE1_Y%)
			If (atRpPY > %LINE2_Y% And bl.Y <= %LINE2_Y%) Or t > 600 Then
				v = "none"
				If atRpPY > %LINE2_Y% And bl.Y <= %LINE2_Y% Then v = ATRpCross(bl, %LINE2_Y%)
				ATLog "REP shot " & atRpI & " " & atRpStart & " " & atRpSet & " x1400=" & atRpX1 & " x1050=" & v & " ms=" & t & " v=" & Round(bl.VelX, 4) & "," & Round(bl.VelY, 4) & " z=" & Round(bl.Z, 2)
				ATLog "REP path " & atRpI & atRpTr
				ATBat atPhysSide, False : ATPlace bl, pk(0), pk(1), 0, 0
				atPhysStage = 6 : atPhysT0 = GameTime
			End If
			atRpPX = bl.X : atRpPY = bl.Y
		Case 6   ' the bat back at rest, the ball parked
			ATPlace bl, pk(0), pk(1), 0, 0
			If t >= 250 Then ATRepeatNext
	End Select
End Sub
' ---- end REPEATABILITY ----
