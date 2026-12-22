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
' "plunge:d42": pulled slowly until the ball has gone 42 down, then let go. The ball rolls back with the plunger, so its launch
' speed follows that depth; a pull timed in ms ends a frame early or late and gave 28 or 42 for the same 375 ms (r90sd)
Dim atPlungeTo, atPlungeY, atPlungeT, atPlungeBall, atPlungeLabel : atPlungeTo = 0 : atPlungeY = 0
Dim atManualUntil : atManualUntil = 0   ' a plunge item holds the ball until then: the test build ignores the ROM's auto launch (r80la: a ball dropped onto the plunger closes switch 22, and the ROM auto-launches a ball that comes back to the lane mid-ball, 0.13 s into a 600 ms pull)
Dim atPlungeGate : atPlungeGate = False   ' a "plunge:<ms>g" item: open the control gate as the ROM does after a real plunge
Dim atTrackUntil, atTrackName, atFlip, atFlipSide, atFlipDelay, atFlipStage, atFlipT, atLastTR, atStill, atRest, atTrackID, atFlipX, atFlipY, atHop, atCradle, atSettle
Set atCradle = CreateObject("Scripting.Dictionary")   ' side -> Array(x, y): where the ball settled in that cradle the first time
Set atHop = CreateObject("Scripting.Dictionary")   ' ball ID -> Array(peak height, peak x, peak y, take-off x, take-off y)
Set atStill = CreateObject("Scripting.Dictionary")   ' ball ID -> game second it stopped moving (-1: reported)
Dim atNotBackItem : atNotBackItem = -1
Dim atRollTick : atRollTick = 0
Dim atListDone : atListDone = False   ' the copy ran its whole list once: it quits VPX (frees the slot)
Dim atLastItem, atItemT0 : atLastItem = "" : atItemT0 = 0   ' the item the ball in play came from (NOT BACK names it)
Dim atAnchor : Set atAnchor = CreateObject("Scripting.Dictionary")   ' ball ID -> Array(x, y, since, reported): the TRAPPED check
atRest = BldRestSpots
atTargets = BldSweep   ' generated from the spec: shots, flipper shots, every switch part, VUKs, outlanes last
Dim atDrains, atRescue, atShard, atShards : atDrains = BldDrainSpots : atRescue = BldRescue
Dim atVpwEnv : atVpwEnv = ""
Dim atSuite : atSuite = False   ' AT_SUITE=1 (Suite-Test.ps1): run the pre-install suite (BldSuite) instead of the sweep
atShard = 0 : atShards = 1
On Error Resume Next
atShard = CInt(CreateObject("WScript.Shell").Environment("PROCESS")("AT_SHARD"))
atShards = CInt(CreateObject("WScript.Shell").Environment("PROCESS")("AT_SHARDS"))
atVpwEnv = CStr(CreateObject("WScript.Shell").Environment("PROCESS")("AT_VPW"))   ' Play-Test -Vpw on|off: 1 / 0
Dim atScenario : atScenario = "" & CreateObject("WScript.Shell").Environment("PROCESS")("AT_SCENARIO")
atSuite = (CreateObject("WScript.Shell").Environment("PROCESS")("AT_SUITE") = "1")
On Error GoTo 0
Dim atCaseRoll : Set atCaseRoll = CreateObject("Scripting.Dictionary")   ' scenario -> how much the placed ball already rolls (0 slides, 1 rolls)
Dim atCaseGate : Set atCaseGate = CreateObject("Scripting.Dictionary")   ' scenarios that open the control gate as the ball is placed
Dim atCaseFirst : Set atCaseFirst = CreateObject("Scripting.Dictionary")   ' scenario -> Array("25,26,27", seconds): switches to close before the ball is placed
Dim atFine : atFine = Empty
Dim atCaseCoil : Set atCaseCoil = CreateObject("Scripting.Dictionary")   ' scenario -> a coil to pulse 1 s after the ball is placed (13: the garage lock post drops)
Dim atCaseNew : Set atCaseNew = CreateObject("Scripting.Dictionary")   ' scenarios that each start in a new game (the option "newgame"): what a game offers once, like the lit house
Dim atNewReady : atNewReady = -1   ' the list position whose new game was started
Dim atEnding, atEmptySince : atEnding = 0 : atEmptySince = 0   ' second the old game was ended (slam tilt): its balls drain, no rescue
Dim atSeen : Set atSeen = CreateObject("Scripting.Dictionary")     ' every ball met so far: a new one beside a lock's exit was just let go
Dim atFollow : Set atFollow = CreateObject("Scripting.Dictionary")   ' ball -> Array(lock, second it came out): its path is logged for 6 s
Dim atFlipRetry : atFlipRetry = 0   ' how often this flipper shot was tried again because the ball did not settle on the bat
Dim atCaseReady : atCaseReady = -1   ' the list position whose first switches were closed
Dim atSkillAsk : atSkillAsk = 1   ' skill shots to make (last copy): one in a sweep, as many as the scenario "skill xN" says, else none
Dim atSkillTo, atSkillNext : atSkillTo = 0 : atSkillNext = 0   ' "skill d51 xN": how far the plunger is pulled for the game's own ball, which then finds the lane by itself; not again before that second
Dim atFlashOf : Set atFlashOf = CreateObject("Scripting.Dictionary")   ' scenario "lamps 183 187": lamp number -> second it was last lit; each new flash is logged
If atSuite Then atTargets = BldSuite
If atScenario <> "" Then ATScenarioList atScenario
If atShards < 1 Then atShards = 1 : atShard = 0
' ---- the pre-install suite (Suite-Test.ps1). Two kinds of item:
' "aim:<shot>": the shot map's shot (BldAim) on its flipper. Each try is a flipper shot fired at a % down the bat; the try
'   is a HIT when the first switch the ball closes is the shot's proof switch. A miss is EARLY or LATE from its path
'   (AimMeasure: which side of the aim point the ball passes on its real path, or its heading at its first bounce), as a
'   later hit sends the ball further across. The search halves the range until it hits, bisects to each edge of the window
'   (0.5 % apart), tries the points inside (holes), then repeats the middle of the longest run of hits. Logged as "AIM ..."
'   lines; every try is a track "aim:<shot>:<try>:<pct>:<phase>", which suite_report.py checks.
' "drop:x,y": a ball let go at x,y; it must reach a drain, a kicker or lock, the shooter lane, or the bottom (inlanes,
'   flippers) within BldDropLimit s: "DROP OK <x,y> -> <where>" or "DROP FAIL <x,y> last <x,y>".
' After the last item: "suite done" (Play-Test.ps1 -Suite then closes that copy).
Dim atAimName, atAimPhase, atAimTry, atAimPct, atAimMissLo, atAimMissHi, atAimHitMin, atAimHitMax, atAimRep, atAimRepHits
Dim atAimArmed, atAimFired, atAimFirstSw, atAimFire, atAimFireT, atAimP1, atAimP2, atAimMs, atAimFiredPct, atAimMsLo, atAimMsHi
Dim atFireState : atFireState = ""
Dim atAimRes, atAimU, atAimLast, atBackSince, atAimBalls, atCrowdSince, atFreed : atBackSince = 0 : atCrowdSince = 0 : atFreed = False
Dim atLastSw : atLastSw = 0
Dim atAimOdd, atAimSkips, atAimTries, atAimCentre, atTrackRescued, atDropOn, atDropT0, atDropWhere, atDropY0, atDropSkipBack, atSuiteDone, atAimNear, atAimMoved, atAimSet, atAimReady : atAimSet = False : atAimReady = False
' for the second series: every judged try as Array(%, how far right of the aim point it passed, whole path made, first switch made)
Dim atAimShots, atAimSeq, atAimWhole, atAimRepWhole, atAimSecond : atAimSeq = "" : atAimWhole = False : atAimRepWhole = 0 : atAimSecond = 0
Dim atAimMsSeen : Set atAimMsSeen = CreateObject("Scripting.Dictionary")   ' Array(flipper, %, ms from the bat's drop to the stroke) of every try of this copy
Dim atCoilOn : Set atCoilOn = CreateObject("Scripting.Dictionary")   ' coil number (text) -> on: what the game last did with each coil it holds
Dim atAimAsk, atAimCoilOk : atAimAsk = 0 : atAimCoilOk = True   ' a shot with a ready coil: how often its first switches were closed for this try; was the coil on at the stroke
' A ball coming off a ramp drops through the cup at its end and rolls on to its switch: back only after 1 s on the playfield (r146nx: taken away 0.23 s
' before inlane switch 5). One that stays within 40 units above height 20 for 5 s hangs there: "STUCK height_<h> x,y after <item>", a failure
Dim atHighAt : atHighAt = -99   ' second the shot's ball was last above height 20
Dim atHang : Set atHang = CreateObject("Scripting.Dictionary")   ' ball ID -> Array(x, y, since) of a ball up there
' A cup at a ramp's end (spec test.ramp_cups) must let its ball through. Every stay is timed: "CUP <name>: 0.10 s in the cup, 0.33 s to switch 5"; one
' longer than BldCupMax seconds, from the moment the ball gets there to its switch, is the table's fault: "HANGS in the <name>, 2.3 s"
Dim atCup : Set atCup = CreateObject("Scripting.Dictionary")   ' ball ID -> Array(cup, second it got there, second it fell below height 20; 0 = still in)
Dim atSwAt : Set atSwAt = CreateObject("Scripting.Dictionary")   ' switch number (text) -> second it last closed
' a lock behind a post lets its balls go one by one (r146nx s2: 2.6 s apart): the next item waits until they are out (ATReleasing)
Dim atFullAt, atReleaseAt, atOutAt : atFullAt = -99 : atReleaseAt = -99 : atOutAt = -99
Dim atHoldSince, atLockHeld, atLockSeen : atLockSeen = -99 : atHoldSince = 0 : atLockHeld = False   ' a lock still holds a ball (ATHoldOn; the empty table)
atAimName = "" : atAimArmed = False : atAimFired = False : atAimFirstSw = -1 : atTrackRescued = False
atDropOn = False : atDropSkipBack = False : atSuiteDone = False : atDropWhere = ""
If atShards > 1 Then ATShardSplit
' Scenarios given at run time (Play-Test.ps1 -Scenario; Gary 2026-12-21: put the ball in the right place, run just that a few
' times, track the path). AT_SCENARIO = rows split by |, fields by ; : name;x;y;vx;vy;roll;repeats;gate;first switches;wait;coil. A row without x is an
' item this build already has ("flip:R:75"; any flip:<side>:<percent>, plunge:<ms>[g] or plunge:d<depth>[g] works). They replace the build's own list
Sub ATScenarioList(txt)
	Dim r, f, k, n, hit, lst, all, lp : all = atTargets : n = -1 : ReDim lst(0) : atSkillAsk = 0
	For Each r In Split(txt, "|")
		f = Split(r, ";") : hit = Empty
		If f(0) = "skill" Then
			atSkillAsk = CInt(f(6))
			If f(1) <> "" Then atSkillTo = CDbl(f(1))
		ElseIf f(0) = "fine" Then
			atFine = Array(CDbl(f(1)), CDbl(f(2)), CDbl(f(3)), CDbl(f(4)))
		ElseIf f(0) = "lamps" Then
			For Each lp In Split(f(8), ",") : atFlashOf(CInt(lp)) = -99 : Next
		ElseIf f(1) <> "" Then
			hit = Array("shot:" & f(0), CDbl(f(1)), CDbl(f(2)), CDbl(f(3)), CDbl(f(4)))
			atCaseRoll(hit(0)) = CDbl(f(5))
		Else
			For k = 0 To UBound(all)
				If all(k)(0) = f(0) Then
					hit = all(k)
				ElseIf IsEmpty(hit) And Left(f(0), 7) = "plunge:" And Left(all(k)(0), 7) = "plunge:" Then
					hit = Array(f(0), all(k)(1), all(k)(2), 0, 0)
				ElseIf IsEmpty(hit) And Left(f(0), 5) = "flip:" And Left(all(k)(0), 7) = Left(f(0), 7) Then
					hit = Array(f(0), all(k)(1), all(k)(2), 0, 0)
				ElseIf IsEmpty(hit) And Left(f(0), 12) = "phys:repeat:" And Left(all(k)(0), 7) = "flip:" & Mid(f(0), 13, 1) & ":" Then
					hit = Array(f(0), all(k)(1), all(k)(2), 0, 0)   ' where the flip: items drop the ball onto that bat
				End If
			Next
			If IsEmpty(hit) And Left(f(0), 5) = "phys:" Then   ' a physics item: every test build can run one
				For Each lp In BldPhys
					If lp(0) = ATPhysBase(f(0)) Then hit = Array(f(0), lp(1), lp(2), lp(3), lp(4))
				Next
			End If
		End If
		If f(0) = "skill" Or f(0) = "lamps" Or f(0) = "fine" Then
			' not a list item
		ElseIf IsEmpty(hit) Then
			Debug.Print "AT 0.00s SCENARIO not in this build: " & f(0)
		Else
			If f(7) = "1" Then atCaseGate(hit(0)) = True
			If f(8) <> "" Then atCaseFirst(hit(0)) = Array(f(8), CDbl(f(9)))
			If UBound(f) >= 10 Then If f(10) <> "" Then atCaseCoil(hit(0)) = CInt(f(10))
			If UBound(f) >= 11 Then If f(11) = "1" Then atCaseNew(hit(0)) = True
			For k = 1 To CInt(f(6))
				n = n + 1 : ReDim Preserve lst(n) : lst(n) = hit
			Next
		End If
	Next
	If n >= 0 Then atTargets = lst
End Sub
' the game's own handler for a coil, called the way the ROM would (the scenario option "coil N")
Dim atCoilN : atCoilN = 0
' The control gate, opened by the test for atGateHold ms. A shut timer left from the item before must not shut it again: r90se's
' 450 ms plunge lost its gate 0.12 s in, to the timer of the flipper shot before it, and dropped into the top lanes
Dim atGateHold, atGateUntil : atGateHold = 3000 : atGateUntil = 0
Sub ATGateOpen
	BldTestGate True : atGateUntil = GameTime + atGateHold : vpmTimer.AddTimer atGateHold, "ATGateShut'"
End Sub
Sub ATGateShut
	If GameTime >= atGateUntil - 20 Then BldTestGate False
End Sub
Sub ATCoil(e)
	If SolCallback(atCoilN) = "" Then ATLog "ATCoil: no handler for coil " & atCoilN : Exit Sub
	Execute SolCallback(atCoilN) & " " & CStr(CBool(e))
End Sub
' Split by item NAME, not by position: a shot's repeats sit next to each other, so taking every n-th item put the same
' shot on every copy at the same moment (Gary 2026-12-21). Each distinct name goes to one copy, round robin in list order,
' with all its repeats. Shots of one "group" (BldSweepGroup) count as one name: they only work in a row, on one copy. A Sub, so its names stay local: a script-level "Dim atN" was VBScript's Atn (names ignore case)
' and broke VPW's "PI = 4 * Atn(1)" with a Type mismatch at load (r81)
' The suite gives each name to the copy with the least work so far (round robin left copy 0 with 26 min and copy 3 with 18, r170m611).
' Seconds measured on r155m610 and r170m611: a searched shot about 250, one at a known % 95, a plunge depth 80, a drop 1.4
Sub ATShardSplit
	Dim all, k, cnt, grp, g, mine, busy, c, least, q : all = atTargets : cnt = 0 : Set grp = CreateObject("Scripting.Dictionary")
	ReDim busy(atShards - 1)
	If atSuite Then
		For k = 0 To UBound(all)
			If Left(all(k)(0), 7) = "plunge:" And Not grp.Exists(BldSweepGroup(all(k)(0))) Then grp.Add BldSweepGroup(all(k)(0)), 0 : busy(0) = busy(0) + 80   ' copy 0 always runs on the cabinet (Play-Test.ps1): SERVER runs the game's CPU too slowly for the plunger's timing
		Next
	End If
	For k = 0 To UBound(all)
		If Not grp.Exists(BldSweepGroup(all(k)(0))) Then
			least = grp.Count Mod atShards
			If atSuite And Not BldEveryCopy(all(k)(0)) Then
				least = 0
				For c = 1 To atShards - 1
					If busy(c) < busy(least) Then least = c
				Next
				q = BldAim(all(k)(0))
				If IsEmpty(q) Then
					busy(least) = busy(least) + 1.4
				ElseIf q(8) = -999 Then
					busy(least) = busy(least) + 250
				Else
					busy(least) = busy(least) + 95
				End If
			End If
			grp.Add BldSweepGroup(all(k)(0)), least
		End If
		If grp(BldSweepGroup(all(k)(0))) = atShard Or (atSuite And BldEveryCopy(all(k)(0))) Then cnt = cnt + 1   ' every copy: what a game offers once (the lit house)
	Next
	If cnt = 0 Then cnt = 1
	ReDim mine(cnt - 1) : g = 0
	For k = 0 To UBound(all)
		If grp(BldSweepGroup(all(k)(0))) = atShard Or (atSuite And BldEveryCopy(all(k)(0))) Then mine(g) = all(k) : g = g + 1
	Next
	If g = 0 Then mine(0) = all(0)
	atTargets = mine
End Sub
atStep = 0 : atTarget = 0 : atBallSince = -1 : atLastLog = 0 : atNextLaunch = 0 : atNoBallSince = 0 : atProbe = 0
atTrackUntil = 0 : atTrackName = "" : atFlip = False : atFlipStage = 0 : atLastTR = "" : atTrackID = -1
' the skill shot (BldSkillShot), on the last copy: 1 = waiting for a served ball, 2 = that ball is being plunged, 0 = done
Dim atSkill : atSkill = 0
If BldSkillShot()(0) > 0 And atShard = atShards - 1 And Not atSuite And atSkillAsk > 0 Then atSkill = 1

Sub AutoTestStart
	Dim t : Set t = AutoTestTimer
	atT0 = GameTime
	t.Interval = 100
	t.Enabled = True
	TrackTimer.Interval = 20
	TrackTimer.Enabled = True
	FlipTimer.Interval = 1   ' timers fire inside the 1 ms physics loop (ACCURATETIMERS, src/core/stdafx.h)
	FlipTimer.Enabled = True
	If atVpwEnv = "0" Or atVpwEnv = "1" Then BldVpwForceSet CInt(atVpwEnv)   ' the F12 "VPW physics" option forced for this copy
	ATLog "LIVE " & ATLive() & " random=" & IIf(BldRealRandom, "real", "fixed")   ' what the engine really plays with
	ATLog "start (shard " & atShard & " of " & atShards & ", " & (UBound(atTargets) + 1) & " items)"
End Sub

' the script's random numbers start again at every item, so an item gets the same ones wherever it stands in the list; Rnd with a
' negative number first is what makes Randomize 0 repeat. A -RealRandom build keeps them as in the real table
Sub ATSeed
	If Not BldRealRandom Then Rnd -1 : Randomize 0
End Sub

Dim atByTest : atByTest = False   ' a coil handler the test itself runs (ATPost): its log line must not count as the game's coil
Sub ATLog(m)
	Debug.Print "AT " & FormatNumber((GameTime - atT0) / 1000, 2) & "s " & IIf(atByTest, "test: ", "") & m
	If atByTest Then Exit Sub
	If Left(m, 5) = "coil " And (Right(m, 5) = " True" Or Right(m, 6) = " False") Then atCoilOn(Split(m, " ")(1)) = (Right(m, 5) = " True")
	If Left(m, 3) = "sw " And InStr(m, " off") = 0 Then atSwAt(Split(m, " ")(1)) = (GameTime - atT0) / 1000
	If Left(m, 3) = "sw " Then   ' the suite listens to switch closures: an aim try's first switch, a drop that ends in a lock
	atLastSw = GameTime   ' the game starts its ball search 10.5 s after the last switch (ATKeepAwake)
		If atAimArmed And atAimFirstSw < 0 Then
			If CInt(Split(m, " ")(1)) <> BldLaneSwitch Then atAimFirstSw = CInt(Split(m, " ")(1))   ' a ball the game serves closes the lane switch, never the shot
		End If
		If atAimFired And atAimName <> "" And Len(atAimSeq) < 900 Then   ' every switch of the try, in order: did it follow the whole path (AimWhole)
			If CInt(Split(m, " ")(1)) <> BldLaneSwitch Then atAimSeq = atAimSeq & " " & Split(m, " ")(1)
		End If
		If atDropOn And atDropWhere = "" And InStr(m, " in (") > 0 Then atDropWhere = "lock (sw " & Split(m, " ")(1) & ")"
	End If
End Sub

' ---- suite: the shot-window search (see the top of this block) ----
Dim atAimRenew : atAimRenew = 0   ' new games started for this shot because its ready coil stayed off
Sub AimBegin(n, am)
	atAimName = n : atAimPhase = 0 : atAimTry = 0 : atAimPct = am(4) : atAimTries = 0 : atAimNear = 0
	atAimMissLo = am(5) - 0.5 : atAimMissHi = am(6) + 0.5 : atAimHitMin = -999 : atAimHitMax = -999
	atAimRep = 0 : atAimRepHits = 0 : atAimFired = False : atAimSkips = 0 : atAimOdd = 0 : atAimMsLo = 0 : atAimMsHi = 0
	atAimMoved = 0 : atAimRenew = 0
	Set atAimShots = CreateObject("Scripting.Dictionary") : atAimRepWhole = 0 : atAimSecond = 0
	Set atAimRes = CreateObject("Scripting.Dictionary")   ' 2 x pct -> "H" / "M": every judged try, for the window's holes
	If am(8) <> -999 Then atAimPhase = 4 : atAimCentre = am(8) : ATLog "AIM " & Mid(n, 5) & " fixed at " & am(8) & " %: no search, only repeats"   ' a shot that changes the game (a lock, an open lid): a search would use it up
	ATLog "AIM " & Mid(n, 5) & " begin: " & am(0) & " flipper, proof switch " & am(1) & ", aim point " & am(2) & "," & am(3) & ", first try " & am(4) & "%, range " & am(5) & "-" & am(6) & "%"
End Sub

Function AimPhaseName
	AimPhaseName = Array("find", "low", "high", "fill", "rep", "near")(atAimPhase)
End Function

' a % between two others on the 0.5 % grid the search uses (1 % of the bat is ~4 ms of roll: whole % missed windows, r76-suite-b)
Function AimMid(lo, hi)
	AimMid = Round(lo + hi) / 2
End Function

' is a held coil on (0 = the shot needs none)
Function AimCoilOn(c)
	AimCoilOn = True
	If c > 0 Then
		AimCoilOn = False
		If atCoilOn.Exists(CStr(c)) Then AimCoilOn = atCoilOn(CStr(c))
	End If
End Function
' close the switches that get the game ready for a try, one every 0.4 s, then the wait. For a shot with a ready coil (the trunk's lid, coil 10) the ball is
' only placed once that coil is on: in rs26-second and rs27-second 13 of 31 good ramp shots rolled past a shut lid. The lid stays open 8 to 13 s
Sub AimAsk(am, s)
	Dim q, i : q = Split(am(9), ",") : atAimAsk = atAimAsk + 1
	For i = 0 To UBound(q) : vpmTimer.AddTimer 1 + 400 * i, "vpmTimer.PulseSw " & q(i) & "'" : Next
	ATLog "first: switches " & am(9) & " closed as if hit, then " & am(10) & " s"
	atBallSince = s - 3 + 0.4 * (UBound(q) + 1) + am(10)
End Sub

' the last try, now its ball is back: HIT, EARLY, LATE, LOST (no path to judge) or SKIP (never fired: the cradle failed).
' Judged from the path (AimMeasure): which side of the aim point the ball passed, on its real (curving) path up to the aim
' point's depth, or along its heading at its first bounce if it hit something before that.
Function AimJudge(am)
	atAimArmed = False
	If Not atAimFired Then AimJudge = "SKIP" : ATLog "AIM " & Mid(atAimName, 5) & " try " & atAimTry & " not fired (cradle failed)" : Exit Function
	Dim side, lat, how, r, bump : side = "?" : lat = 0 : how = "" : atAimWhole = False : bump = 0
	If atAimSkips < 3 Then bump = AimBumped(am(0))
	If Not atAimCoilOk Then AimJudge = "SKIP" : ATLog "AIM " & Mid(atAimName, 5) & " try " & atAimTry & " not ready: coil " & am(12) & " was off at the stroke; shot again" : Exit Function
	If bump > 0 Then AimJudge = "SKIP" : ATLog "AIM " & Mid(atAimName, 5) & " try " & atAimTry & " bumped: fired " & atAimMs & " ms after the bat dropped, not about " & bump & "; shot again" : Exit Function
	If IsArray(atAimP2) Then
		lat = atAimP2(0) : how = atAimP2(1)
		If lat > 0 Then side = "RIGHT" Else side = "LEFT"
	End If
	If atAimFirstSw = am(1) Then
		r = "HIT"
	ElseIf side = "?" Then
		r = "LOST"
	ElseIf (side = "LEFT") = (am(0) = "L") Then   ' left flipper: a later hit sends the ball further right; right flipper the mirror
		r = "EARLY"
	Else
		r = "LATE"
	End If
	If r = "HIT" Then atAimWhole = AimWhole(BldAimMade(atAimName))
	If side <> "?" Then atAimShots(atAimShots.Count) = Array(atAimPct, lat, atAimWhole, (r = "HIT"))
	Dim fs : If atAimFirstSw < 0 Then fs = "-" Else fs = CStr(atAimFirstSw)
	ATLog "AIM " & Mid(atAimName, 5) & " try " & atAimTry & " " & AimPhaseName & " pct " & atAimPct & " fired " & atAimFiredPct & " ms " & atAimMs & " balls " & atAimBalls & " -> " & r & " first " & fs & " path " & side & " " & Abs(Round(lat)) & IIf(how <> "", " (" & how & ")", "") & IIf(atTrackRescued, " drained", "") & IIf(atAimWhole, " whole", "") & IIf(atAimOthers <> "", " others" & atAimOthers, "")
	AimJudge = r
End Function

' did the try close the shot's switches in order ("34;35;28,29": 34, then 35, then 28 or 29)
Function AimWhole(made)
	Dim q, i, g, v, ok : q = Split(Trim(atAimSeq), " ") : i = 0 : AimWhole = True
	For Each g In Split(made, ";")
		ok = False
		Do While i <= UBound(q) And Not ok
			For Each v In Split(g, ",")
				If q(i) = v Then ok = True
			Next
			i = i + 1
		Loop
		If Not ok Then AimWhole = False : Exit Function
	Next
End Function

' Another ball on the table can knock the ball while it rolls down the bat: it reaches its % too early or too late (r125m69: 97 ms
' for 259, 1445 ms for 615; 7 of 483 tries, each with two or three balls). Such a try says nothing about the shot, hit or miss, and is shot again. Known by
' its time alone: more than 25 ms off the middle of this flipper's tries within 4 % (5 ms per %). Returns that middle, 0 = not bumped. Thrown out tries
' count for the middle too: with SERVER short of time, two of the first three strokes were 60 ms late, and then 48 of 67 good ones were thrown out (rs42-post)
Function AimBumped(side)
	Dim v, w(), n, i, t : n = 0 : AimBumped = 0
	For Each v In atAimMsSeen.Items
		If v(0) = side And Abs(v(1) - atAimPct) <= 4 Then
			ReDim Preserve w(n) : i = n : t = v(2) + 5 * (atAimPct - v(1))
			Do While i > 0
				If w(i - 1) <= t Then Exit Do
				w(i) = w(i - 1) : i = i - 1
			Loop
			w(i) = t : n = n + 1
		End If
	Next
	If n >= 3 Then
		If Abs(atAimMs - w(n \ 2)) > 25 Then AimBumped = CLng(w(n \ 2))
	End If
	atAimMsSeen(atAimMsSeen.Count) = Array(side, atAimPct, atAimMs)
End Function

' a better aim from the tries so far (lesson 84), for a first round under half and for the second series: where the shots that made the whole path passed the aim point, against where the shots at
' the aim used now pass it, over how far the pass moves per % (fitted to this shot's tries; 12 units until they are spread enough).
' It doesn't lean on the spec's aim point, which can be off itself (r125m69 right orbit: 30 units). With every miss on one side of the hits, the hits
' show only the near edge of the good range: 10 units further (rs26-second, right orbit from 84.5 %: 83.5 % without that, 1 of 10 there)
Function AimSecond(am)
	Dim v, n, mp, ml, sxx, sxy, sg, sl, gl, gn, hl, hn, cl, cp, cn, mlo, mhi : mlo = 999 : mhi = -999
	n = 0 : mp = 0 : ml = 0 : sxx = 0 : sxy = 0 : gl = 0 : gn = 0 : hl = 0 : hn = 0 : cl = 0 : cp = 0 : cn = 0
	sg = IIf(am(0) = "L", 1, -1) : sl = 12 * sg : AimSecond = atAimCentre   ' a later stroke goes further right from the left flipper, further left from the right one
	For Each v In atAimShots.Items
		If Abs(v(0) - atAimCentre) <= 8 And Abs(v(1)) <= 150 Then
			n = n + 1 : mp = mp + v(0) : ml = ml + v(1)
			If v(2) Then
				gn = gn + 1 : gl = gl + v(1)
			Else
				If v(1) < mlo Then mlo = v(1)
				If v(1) > mhi Then mhi = v(1)
			End If
			If v(3) Then hn = hn + 1 : hl = hl + v(1)
			If Abs(v(0) - atAimCentre) <= 1 Then cn = cn + 1 : cp = cp + v(0) : cl = cl + v(1)
		End If
	Next
	If cn = 0 Then Exit Function
	mp = mp / n : ml = ml / n
	For Each v In atAimShots.Items
		If Abs(v(0) - atAimCentre) <= 8 And Abs(v(1)) <= 150 Then sxx = sxx + (v(0) - mp) ^ 2 : sxy = sxy + (v(0) - mp) * (v(1) - ml)
	Next
	If sxx >= 15 Then
		If sg * sxy / sxx >= 4 And sg * sxy / sxx <= 30 Then sl = sxy / sxx
	End If
	If gn > 0 Then
		gl = gl / gn
		If mhi > -999 And mlo > gl Then
			gl = gl - 10
		ElseIf mhi > -999 And mhi < gl Then
			gl = gl + 10
		End If
	ElseIf hn > 0 Then   ' no whole path yet: those that made its first switch; none either: the aim point itself
		gl = hl / hn
	End If
	AimSecond = Round((cp / cn + (gl - cl / cn) / sl) * 2) / 2
	If AimSecond > atAimCentre + 4 Then AimSecond = atAimCentre + 4
	If AimSecond < atAimCentre - 4 Then AimSecond = atAimCentre - 4
	If AimSecond < am(5) Then AimSecond = am(5)
	If AimSecond > am(6) Then AimSecond = am(6)
End Function

' record a try's result and pick the next % down the bat; -999 when this shot is finished (a backhand's % is below 0:
' with -1 for finished, no backhand was ever fired, rs9-map)
Function AimNext(am, r)
	Dim p, nm, k, best0, best1, run0, i, holes : p = atAimPct : nm = Mid(atAimName, 5)
	AimNext = -999
	If r = "SKIP" Or (r = "LOST" And atAimPhase <> 4) Then
		atAimSkips = atAimSkips + 1
		If atAimSkips >= 5 Then ATLog "AIM " & nm & " ABORTED: " & atAimSkips & " tries in a row could not be judged" : Exit Function
		AimNext = p : Exit Function   ' the same try again
	End If
	If r <> "" Then
		atAimSkips = 0
		If atAimPhase = 4 Then
			atAimRep = atAimRep + 1
			If r = "HIT" Then atAimRepHits = atAimRepHits + 1
			If atAimWhole Then atAimRepWhole = atAimRepWhole + 1
		Else
			If r = "HIT" Then atAimRes(CLng(p * 2)) = "H" Else atAimRes(CLng(p * 2)) = "M"
			If r = "HIT" Then
				If atAimHitMin = -999 Or p < atAimHitMin Then atAimHitMin = p : atAimMsLo = atAimMs
				If atAimHitMax = -999 Or p > atAimHitMax Then atAimHitMax = p : atAimMsHi = atAimMs
			ElseIf atAimPhase = 0 Then
				If r = "EARLY" And p > atAimMissLo Then atAimMissLo = p
				If r = "LATE" And p < atAimMissHi Then atAimMissHi = p
			ElseIf atAimPhase = 1 Then   ' below the window: every miss here is a lower bound (a LATE one is off the pattern)
				If p > atAimMissLo Then atAimMissLo = p
				If r = "LATE" Then atAimOdd = atAimOdd + 1
			ElseIf atAimPhase = 2 Then
				If p < atAimMissHi Then atAimMissHi = p
				If r = "EARLY" Then atAimOdd = atAimOdd + 1
			End If
		End If
	End If
	Do
		Select Case atAimPhase
			Case 0
				If atAimHitMin > -999 Then
					atAimPhase = 1
				ElseIf atAimTry = 0 Then
					AimNext = am(4) : Exit Function
				ElseIf atAimMissHi - atAimMissLo <= 0.5 Or atAimTries >= 14 Then
					atAimPhase = 5
				Else
					AimNext = AimMid(atAimMissLo, atAimMissHi) : Exit Function
				End If
			Case 1
				If atAimHitMin - atAimMissLo <= 0.5 Then atAimPhase = 2 Else AimNext = AimMid(atAimMissLo, atAimHitMin) : Exit Function
			Case 2
				If atAimMissHi - atAimHitMax <= 0.5 Then atAimPhase = 3 Else AimNext = AimMid(atAimHitMax, atAimMissHi) : Exit Function
			Case 3   ' fill: try the points inside the window not tried yet (r76-suite-b: the house hit at 19-20 and 25-26 % but never at 23)
				Dim stp : stp = Round((atAimHitMax - atAimHitMin) * 2 / 12) : If stp < 1 Then stp = 1
				For k = CLng(atAimHitMin * 2) To CLng(atAimHitMax * 2) Step stp
					If Not atAimRes.Exists(k) Then AimNext = k / 2 : Exit Function
				Next
				' the longest run of hits (untried points between two hits count as hits); its middle is where the repeats go
				best0 = 0 : best1 = -1 : run0 = -999 : holes = ""   ' (below 0 %: a backhand, the ball hit before it is level with the pivot)
				For k = CLng(atAimHitMin * 2) To CLng(atAimHitMax * 2)
					If atAimRes.Exists(k) Then
						If atAimRes(k) = "H" Then
							If run0 = -999 Then run0 = k
							If k - run0 > best1 - best0 Then best0 = run0 : best1 = k
						Else
							run0 = -999 : holes = holes & " " & (k / 2)
						End If
					End If
				Next
				atAimCentre = Round((best0 + best1) / 2) / 2   ' keys are 2 x pct: the middle key, on the 0.5 % grid
				atAimPhase = 4
				ATLog "AIM " & nm & " window " & atAimHitMin & "-" & atAimHitMax & " % (" & atAimMsLo & "-" & atAimMsHi & " ms after the bat dropped), width " & (atAimHitMax - atAimHitMin + 0.5) & " %, centre " & atAimCentre & " %, holes" & IIf(holes = "", " none", holes) & ", " & atAimOdd & " tries off the pattern" & IIf(atAimMissLo < am(5), ", low edge at the range limit", "") & IIf(atAimMissHi > am(6), ", high edge at the range limit", "")
				If am(13) <> -999 Then atAimCentre = am(13) : ATLog "AIM " & nm & " repeats go to its known best aim, " & atAimCentre & " %"
			Case 4
				' the same % scatters (builder, 2026-12-21: a hit rate over more repeats, not one exact aim point): the centre and 0.5 %
				' either side in turn, about 1.6 ms (a real Fish Tales' button to coil took 0.8-4.2 ms, tiltforums 3212 #52). All hit: enough; else twice as many
				' fewer than half of the first round: one lucky hit can put the centre beside the shot (rs23-ready: the garage target at
				' 61.5 %, 1 of 7, with 61 % at 3 of 4). Move to a better % (AimSecond), once or twice, and count anew from there
				If atAimRep = am(7) And atAimRepHits * 2 < atAimRep And atAimMoved < 2 Then
					Dim bp : bp = AimSecond(am)
					If bp <> atAimCentre Then
						ATLog "AIM " & nm & " recentre " & atAimCentre & " -> " & bp & " % after " & atAimRepHits & "/" & atAimRep
						atAimCentre = bp : atAimMoved = atAimMoved + 1 : atAimRep = 0 : atAimRepHits = 0 : atAimRepWhole = 0
					End If
				End If
				If atAimRep >= am(7) And (atAimRepHits = atAimRep Or atAimRep >= 2 * am(7)) Then
					ATLog "AIM " & nm & " repeats " & atAimRepHits & "/" & atAimRep & " at " & atAimCentre & " %"
					' half of the whole paths or fewer: is it the table, or this aim? A second series, once, at the best other aim (r125m69 failed the
					' right orbit at 83.5 % and the trunk lock at 70 %; both made 10 of 10 at another %). Not a shot every copy runs: those add up over the copies
					If atAimSecond > 0 Or atAimRepWhole * 2 > atAimRep Or BldEveryCopy(atAimName) Then Exit Function
					atAimSecond = 1 : bp = AimSecond(am)
					If bp = atAimCentre Then ATLog "AIM " & nm & " no better aim than " & bp & " % for a second series" : Exit Function
					ATLog "AIM " & nm & " second series " & atAimCentre & " -> " & bp & " % after " & atAimRepWhole & "/" & atAimRep & " whole paths"
					atAimCentre = bp : atAimMoved = 1 : atAimRep = 0 : atAimRepHits = 0 : atAimRepWhole = 0
				End If
				AimNext = atAimCentre + Array(0, 0.5, -0.5)(atAimRep Mod 3)
				If AimNext < am(5) Then AimNext = am(5)
				If AimNext > am(6) Then AimNext = am(6)
				Exit Function
			Case 5   ' near: early and late met without a hit. The same % does not land in the same place each time (rs8-trial: 47
				' units apart at y 900), so one try at each % can step over the shot: try the points round the meeting place
				If atAimHitMin > -999 Then
					atAimPhase = 1
				ElseIf atAimNear > 8 Then
					' the search can miss a narrow shot: one miss judged to the wrong side sends it away for good (r170m611: target 26, 1.5 % wide at 83.5 %, never
					' tried between 82.5 and 85 %). So the shot is judged at the aim the spec knows: `best`, else `guess`
					atAimCentre = IIf(am(13) <> -999, am(13), am(4)) : atAimPhase = 4
					ATLog "AIM " & nm & " found no window: no hit in " & atAimTry & " tries (early up to " & atAimMissLo & "%, late from " & atAimMissHi & "%); repeats go to its known aim, " & atAimCentre & " %"
				Else
					AimNext = Array(0, 0.5, -0.5, 1, 0, 0.5, -1, 1.5, 0)(atAimNear) + atAimMissLo : atAimNear = atAimNear + 1
					If AimNext < am(5) Then AimNext = am(5)
					If AimNext > am(6) Then AimNext = am(6)
					Exit Function
				End If
		End Select
	Loop
End Function

' the try's path, every 1 ms from the moment the ball is 40 units off the bat: where it crosses the aim point's depth (the
' line through the aim point square to the direction from there to it), on its real path, so gravity's curve counts
' (r76-suite-b: a straight line from the first 160 units called the left 3-bank right of its target when the ball curved
' below it). If the ball bounces first (its velocity turns more than 8 degrees or loses 15 % in a step), its heading just
' before the bounce is carried on to that depth. atAimP2 = Array(lateral offset, + = right of the aim, how)
Sub AimMeasure(s)
	Dim b, i, k : b = GetBalls : k = -1
	For i = 0 To UBound(b)
		If b(i).ID = atTrackID Then k = i
	Next
	If k < 0 Then Exit Sub
	Dim x, y, vx, vy : x = b(k).X : y = b(k).Y : vx = b(k).VelX : vy = b(k).VelY
	If Not IsArray(atAimP1) Then
		If Sqr((x - atAimFire(0)) ^ 2 + (y - atAimFire(1)) ^ 2) >= 40 Then
			Dim am, L : am = BldAim(atAimName) : L = Sqr((am(2) - x) ^ 2 + (am(3) - y) ^ 2)
			If L < 1 Then L = 1
			atAimP1 = Array(x, y) : atAimU = Array((am(2) - x) / L, (am(3) - y) / L, L) : atAimLast = Array(vx, vy)
		End If
		Exit Sub
	End If
	Dim ux, uy, rx, ry, al, lat, pvx, pvy, sp0, sp1, c
	ux = atAimU(0) : uy = atAimU(1) : rx = x - atAimP1(0) : ry = y - atAimP1(1)
	al = rx * ux + ry * uy : lat = ux * ry - uy * rx
	pvx = atAimLast(0) : pvy = atAimLast(1) : sp0 = Sqr(pvx * pvx + pvy * pvy) : sp1 = Sqr(vx * vx + vy * vy)
	c = 1 : If sp0 > 0 And sp1 > 0 Then c = (pvx * vx + pvy * vy) / (sp0 * sp1)
	If sp0 > 0.5 And (sp1 < 0.85 * sp0 Or c < 0.99) Then   ' a bounce: carry the heading before it on to the aim's depth
		Dim va, vl : va = pvx * ux + pvy * uy : vl = ux * pvy - uy * pvx
		If va > 0.01 And al < atAimU(2) Then lat = lat + (atAimU(2) - al) * vl / va
		atAimP2 = Array(lat, "bounced at " & CInt(x) & "," & CInt(y))
	ElseIf al >= atAimU(2) Then
		atAimP2 = Array(lat, "")
	ElseIf s - atAimFireT > 2.5 Then
		atAimP2 = Array(lat, "never got that far")
	End If
	atAimLast = Array(vx, vy)
End Sub
' a suite shot starts only with its ball alone in play: another ball loose on the table hits it or sits in the cradle
' (r76-suite-c: left orbit repeats bounced off a ball at the flippers). Waits up to 15 s for the others to drain or rest. A flipper shot waits only for a
' ball just let out of a lock, whose path is being checked: the others are held in the air while it runs (ATKeepClear)
Function ATCrowded(b, a, s)
	ATCrowded = False
	If Not atSuite Or UBound(b) < 1 Then atCrowdSince = 0 : Exit Function
	Dim nx : nx = atTargets(atTarget Mod (UBound(atTargets) + 1))(0)
	If Left(nx, 4) <> "aim:" And Left(nx, 7) <> "plunge:" Then atCrowdSince = 0 : Exit Function
	Dim i, n : n = 0
	For i = 0 To UBound(b)
		If i <> a And Not ATRestSpot(b(i)) Then
			If Left(nx, 4) <> "aim:" Or atFollow.Exists(b(i).ID) Then n = n + 1
		ElseIf i <> a And Left(nx, 7) = "plunge:" And b(i).X >= %LANE_X% And b(i).Y > %LANE_Y% Then
			n = n + 1   ' a served ball already on the plunger: the placed one would sit on top of it (rs19-ready: let go 50 short)
		End If
	Next
	If n = 0 Then atCrowdSince = 0 : Exit Function
	If atCrowdSince = 0 Then atCrowdSince = s
	If s - atCrowdSince < 15 Then ATCrowded = True : Exit Function
	ATLog "crowded: " & n & " other balls loose for 15 s, trying anyway" : atCrowdSince = 0
End Function

' a drop item's ball: where has it got to (AutoTestTimer, every 100 ms)
Sub ATDropCheck(b, s)
	Dim i, k, w : k = -1 : w = ""
	For i = 0 To UBound(b)
		If b(i).ID = atTrackID Then k = i
	Next
	If atTrackRescued Then
		w = "drain"
	ElseIf atDropWhere <> "" Then
		w = atDropWhere
	ElseIf k < 0 Then
		w = "off the table"
	ElseIf b(k).X >= %LANE_X% And b(k).Y > %LANE_Y% Then
		w = "shooter lane"
	ElseIf b(k).Y > %BACK_Y% And b(k).Y > atDropY0 + 40 Then
		If b(k).X < %LEFT_LANES_X% Then
			w = "left lanes"
		ElseIf b(k).X > %RIGHT_LANES_X% Then
			w = "right lanes"
		Else
			w = "flippers"
		End If
	ElseIf Sqr(b(k).VelX ^ 2 + b(k).VelY ^ 2) < 0.3 And ATRestSpot(b(k)) And s - atDropT0 > 1 Then
		w = "kicker"
	End If
	If w <> "" Then
		Dim atPos : atPos = ""
		If k >= 0 Then atPos = " at " & CInt(b(k).X) & "," & CInt(b(k).Y)
		ATLog "DROP OK " & Mid(atLastItem, 6) & " -> " & w & atPos & " in " & FormatNumber(s - atDropT0, 1) & " s"
		atDropOn = False : atBallSince = s - 3
	ElseIf s - atDropT0 > BldDropLimit Then
		ATLog "DROP FAIL " & Mid(atLastItem, 6) & " last " & CInt(b(k).X) & "," & CInt(b(k).Y) & " after " & BldDropLimit & " s"
		atDropOn = False : atDropSkipBack = True : atBallSince = s - 3   ' the next placement takes the ball from where it is
	End If
End Sub

Function ATRestSpot(bl)
	ATRestSpot = (bl.X >= %LANE_REST_X% And bl.Y > %LANE_Y%)   ' the shooter lane, ball on the plunger
	If atFlip Then ATRestSpot = ATRestSpot Or bl.Y > %CRADLE_Y%   ' a flipper shot holds the ball in the cradle
	' a physics build parks every other ball while an item or a flipper shot runs (ATPhysParkOthers)
	If atPhys <> "" And bl.ID <> atPhysID Then ATRestSpot = True
	If atPhysBuild And atFlip And bl.ID <> atTrackID Then ATRestSpot = True
	If atClear And bl.ID <> atTrackID Then ATRestSpot = True   ' held in the shooter lane for the running flipper shot
	' a ball cradled on a flipper (in multiball, balls queue behind the held flipper: r70's 6-ball stalls at 219,1679 /
	' 259,1708 / 308,1720 were the left cradle queue, the cradle point logged at 285,1726): at rest by design
	If bl.Y > %BAT_TOP% And bl.Y < %BAT_LOW% And ((bl.X > %LEFT_BAT_A% And bl.X < %LEFT_BAT_B%) Or (bl.X > %RIGHT_BAT_A% And bl.X < %RIGHT_BAT_B%)) Then ATRestSpot = True
	Dim r : For Each r In atRest
		If Abs(bl.X - r(0)) < 40 And Abs(bl.Y - r(1)) < 40 Then ATRestSpot = True
	Next
End Function

' the ball in play: of the balls on the table, the one that has been still for the shortest time (r18: "ball 1" was a
' ball parked in a dead spot, so placements and paths followed the wrong ball)
' the ball to place is held in a kicker (the game is still holding it, e.g. the crypt): a held ball ignores a new
' position (lesson 15), so the next item would silently not happen (r48: every garage shot after a crypt shot). Wait for
' the game to kick it out, up to 10 s, then place anyway
' a ball the game has kept for 10 s: out of its kicker and back mid-table, so the suite can go on. At a kicker that is a
' finding ("STUCK <kicker> x,y after <item>", a suite failure); at a lock held by a post it is only noted ("HELD")
Sub ATFreeBall(bl)
	Dim k : k = BldFreeKick(bl.X, bl.Y)   ' kicks it loose: a ball held in a kicker ignores a new position (lesson 15)
	If atTrackUntil > 0 Then atTrackUntil = 0 : ATLog "track off " & atTrackName
	If k = "" Then
		ATLog "HELD " & CInt(bl.X) & "," & CInt(bl.Y) & " after " & atLastItem
	Else
		ATLog "STUCK " & k & " " & CInt(bl.X) & "," & CInt(bl.Y) & " after " & atLastItem
	End If
	bl.X = atRescue(0) : bl.Y = atRescue(1) : bl.Z = bl.Radius : bl.VelX = 0 : bl.VelY = 0 : bl.VelZ = 0
	atFreed = True
End Sub
' a ball the garage's post has held for 10 s and nothing else in play: the post opens for as long as the game opens it for one ball (0.38 s), and the ball
' rolls out over its switches. Never moved by hand: VPX keeps a ball that is lifted off a switch on that switch's list, so when the same ball came back
' switch 39 stayed open, the game missed a ball and stayed in a multiball (r155m610 suite1 run4). False = no such post, or it didn't help twice
Dim atLet : atLet = 0
Function ATLetOut(bl)
	Dim w : w = BldLockWatch : ATLetOut = False
	If UBound(w) < 10 Or atLet >= 2 Then Exit Function
	If SolCallback(w(10)) = "" Then Exit Function
	If atTrackUntil > 0 Then atTrackUntil = 0 : ATLog "track off " & atTrackName
	atLet = atLet + 1 : ATLetOut = True
	ATLog "HELD " & CInt(bl.X) & "," & CInt(bl.Y) & " after " & atLastItem & ": the test opens the post (coil " & w(10) & ")"
	vpmTimer.AddTimer 1, "ATPost True'" : vpmTimer.AddTimer 400, "ATPost False'"
End Function
Sub ATPost(e)
	atByTest = True : Execute SolCallback(BldLockWatch()(10)) & " " & CStr(CBool(e)) : atByTest = False
End Sub
' A scenario's last item, or the last one before a new game: while a lock still holds a ball, its way out belongs to that item. With a
' second ball in play the list ended (or the slam tilt came) 0.4 s after the house caught the ball (house-final2). Up to 40 s; the house held
' one 28.7 s. No flips meanwhile: both flippers together skip the haunt's intro. Not in the suite: a drop is judged as soon as a lock has it
Function ATHoldOn(s)
	ATHoldOn = False
	If BldLockedBalls = 0 Then atHoldSince = 0 : Exit Function
	If atSuite Or atListDone Then Exit Function
	If atTarget <= UBound(atTargets) Then
		If Not atCaseNew.Exists(atTargets(atTarget)(0)) Or atNewReady = atTarget Then atHoldSince = 0 : Exit Function
	End If
	If atHoldSince = 0 Then atHoldSince = s : ATLog "a lock still holds a ball after " & atLastItem & ": waiting for it"
	ATHoldOn = (s - atHoldSince < 40)
End Function
Function ATHeldWait(bl, s)
	ATHeldWait = False
	If (Sqr(bl.VelX ^ 2 + bl.VelY ^ 2) < 0.3 And ATRestSpot(bl) And bl.Y < %CRADLE_Y%) Or ATInLock(bl) Then   ' kickers only: not a ball cradled on a flipper or on the plunger (r49)
		If atHeldSince = 0 Then atHeldSince = s : ATLog "waiting for a held ball at " & CInt(bl.X) & "," & CInt(bl.Y)
		Dim lim : lim = 10
		If ATInLock(bl) Then   ' the lock is full: the game lets the balls go one by one, 8 to 15 s later (r112gs). Nested: VBScript's And looks at both sides, and a table without a lock has no entry 9
			If atLocked.Count >= BldLockWatch()(9) Then lim = 40
		End If
		If s - atHeldSince < lim Then ATHeldWait = True : Exit Function
		If atSuite And ATInLock(bl) Then
			If ATLetOut(bl) Then atHeldSince = s - lim + 5 : ATHeldWait = True : Exit Function   ' looks again in 5 s
		End If
		If atSuite Then ATFreeBall bl   ' the game never let it go: report it, free it, carry on (rs4-trial: one stuck crypt ball stopped the whole run)
	End If
	atHeldSince = 0
End Function
' Has the ball in play come back? The next item waits for it (lesson 43: moving the ball on after 3 s hid every ball that
' never came back: the pops trapped half of them for six milestones). Back = down at the flippers and inlanes (y > 1450),
' or resting by design (a lock, a kicker, the plunger). Not back after 25 s: logged as NOT BACK (a report failure) and the
' test moves on so one trap doesn't stop the whole run.
Function ATBack(bl, s)
	' a ball still up on a return rail is not back: the right ramp's reached y 1450 at height 65, 0.05 s before its inlane switch 5 (r123mg)
	ATBack = (bl.Y > %BACK_Y% And bl.Z - bl.Radius < 20) Or ATRestSpot(bl)
	If bl.ID = atTrackID And s >= atHighAt And s - atHighAt < 1 Then ATBack = False
	If ATBack Then Exit Function
	If atLastItem = "" Then ATBack = (s > 60) : Exit Function   ' no item yet: the game's own first ball is still coming down (r88: a false NOT BACK in every run at 25.1 s)
	' a lock held this ball, or another one's way out is awaited: not lost before 10 s after it let go, 65 s in all (trunk-final2: the house had held it 17.7 s, and
	' it was rolling down normally when the 25 s were over). The suite keeps to 25 s: there a lock may hold a ball for minutes
	If Not atSuite And s - atLockSeen < 10 And s - atItemT0 < 65 Then Exit Function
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
		If b(i).ID = atTrackID And b(i).Y < %BACK_Y% Then ATTrackedDown = False
	Next
End Function
' with two balls in play (the crypt kicker let one out) the ball that is back may not be the one being followed: r90ob cut a
' right orbit 0.07 s before it closed 32. Followed ball down, gone, held or at rest, or 25 s: the next item may start
Function ATTrackedBack(s)
	Dim b, i : b = GetBalls : ATTrackedBack = True
	If atTrackUntil = 0 Or s - atItemT0 > 25 Then Exit Function
	For i = 0 To UBound(b)
		If b(i).ID = atTrackID And s >= atHighAt And s - atHighAt < 1 Then
			ATTrackedBack = False
		ElseIf b(i).ID = atTrackID And b(i).Y < %BACK_Y% Then
			ATTrackedBack = ATRestSpot(b(i)) And Sqr(b(i).VelX ^ 2 + b(i).VelY ^ 2) < 0.3
		End If
	Next
End Function
' the followed ball is out of play: gone into a lock, or at rest in one (the garage). Then the ball the game served for it is the one in
' play: rs19-ready let that one drain, the only other ball was the locked one, and the game was over
Function ATTrackedOut(b)
	Dim i : ATTrackedOut = True
	For i = 0 To UBound(b)
		If b(i).ID = atTrackID Then ATTrackedOut = ATInLock(b(i)) Or (b(i).Y < %CRADLE_Y% And ATRestSpot(b(i)) And Sqr(b(i).VelX ^ 2 + b(i).VelY ^ 2) < 0.3)
	Next
End Function
' a suite shot holds its ball on the bat without the flipper button, so the game thinks the ball is lost: 10.5 s after the last
' switch it fires every coil, opens the control gate and drops the garage post (rs17-ready: a lit house ball let go with that gate
' open rolled into the back door). A real game doesn't search while the button holds the bat up. So: a slingshot switch, not logged
Sub ATKeepAwake
	If Not atSuite Or BldKeepAwake = 0 Or (atAimName = "" And Left(atLastItem, 7) <> "plunge:") Then Exit Sub
	If GameTime - atLastSw > 6000 Then atLastSw = GameTime : vpmTimer.PulseSw BldKeepAwake
End Sub
' the spin of a ball rolling at a fraction f of its speed (0 = none). Rolling: spin = speed / radius about the axis across the
' path; angular momentum = 0.4 x mass 1 x radius 25 ^ 2 x that = 10 x speed
Sub ATSpin(bl, f)
	bl.AngMomX = -10 * bl.VelY * f : bl.AngMomY = 10 * bl.VelX * f : bl.AngMomZ = 0
End Sub
Function ATActive(b)
	Dim i, best, bestT, t, s : best = 0 : bestT = 1E9 : s = (GameTime - atT0) / 1000
	For i = 0 To UBound(b)
		t = 0   ' how long it has been still: 0 when moving, 1E6 once reported as a stall, 5E5 held in a kicker
		If (Sqr(b(i).VelX ^ 2 + b(i).VelY ^ 2) < 0.3 And ATRestSpot(b(i))) Or ATInLock(b(i)) Then
			t = 5E5   ' r19: a ball in the crypt VUK was taken for the ball in play
			If b(i).Y >= %CRADLE_Y% Then t = 4E5   ' the ball served to the shooter lane is the next one in play, not the one in a lock (r90tb: every garage shot took the locked ball back out)
		End If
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

' a ball's exact state, for comparing shots that should be the same
Function ATState(bl)
	ATState = " at " & Round(bl.X, 2) & "," & Round(bl.Y, 2) & " v " & Round(bl.VelX, 3) & "," & Round(bl.VelY, 3) & " spin " & Round(bl.AngMomX, 1) & "," & Round(bl.AngMomY, 1) & "," & Round(bl.AngMomZ, 1)
End Function
' a lock behind a post (spec test.lock_watch: a box where a ball rests, and the box it leaves through): which shot locked each
' ball, and whether every one of them comes out: "LOCK garage in", "LOCK garage out"
Dim atLocked : Set atLocked = CreateObject("Scripting.Dictionary")
Function ATInLock(bl)   ' in the lock's box, at rest or still rolling to the post: not the test's to move (r112gm: a ball was taken out 0.4 s after it locked)
	Dim w : w = BldLockWatch : ATInLock = False
	If UBound(w) >= 0 Then ATInLock = (bl.X > w(1) And bl.Y > w(2) And bl.X < w(3) And bl.Y < w(4) And bl.Z - bl.Radius < w(11))   ' w(11): not a ball on a ramp above it
End Function
Sub ATLockWatch(bl, s)
	Dim w : w = BldLockWatch
	If UBound(w) < 0 Then Exit Sub
	If atLocked.Count > 0 And AimCoilOn(w(10)) Then atReleaseAt = s
	If ATInLock(bl) Then
		If Not atLocked.Exists(bl.ID) And Sqr(bl.VelX ^ 2 + bl.VelY ^ 2) < 0.5 Then
			atLocked(bl.ID) = s : If atLocked.Count >= w(9) Then atFullAt = s
			ATLog "LOCK " & w(0) & " in: ball " & bl.ID & " at " & CInt(bl.X) & "," & CInt(bl.Y) & " after " & atLastItem & " (" & atLocked.Count & " locked)"
		End If
	ElseIf atLocked.Exists(bl.ID) Then
		If bl.X > w(5) And bl.Y > w(6) And bl.X < w(7) And bl.Y < w(8) Then
			atLocked.Remove bl.ID : atOutAt = s : atLet = 0 : ATLog "LOCK " & w(0) & " out: ball " & bl.ID & " at " & CInt(bl.X) & "," & CInt(bl.Y) & " (" & atLocked.Count & " locked)"
		ElseIf bl.Y > w(8) Then
			atLocked.Remove bl.ID : ATLog "LOCK " & w(0) & " left another way: ball " & bl.ID & " at " & CInt(bl.X) & "," & CInt(bl.Y) & " (" & atLocked.Count & " locked)"
		End If
	End If
End Sub
' the lock is full (the game lets the balls go 8 to 15 s later, r112gs), is letting them go, or its last ball is still on its way down
Function ATReleasing(s)
	Dim w : w = BldLockWatch : ATReleasing = False
	If UBound(w) < 0 Then Exit Function
	If atLocked.Count >= w(9) And s >= atFullAt And s - atFullAt < 20 Then ATReleasing = True
	If atLocked.Count > 0 And s >= atReleaseAt And s - atReleaseAt < 4 Then ATReleasing = True
	If s >= atOutAt And s - atOutAt < 2.5 Then ATReleasing = True
End Function

' how long a ball stays in a cup at a ramp's end: from getting there (within the cup's radius, above height 20) to its switch
Sub ATCupWatch(bl, h, s)
	Dim c, k, e, sw, t : c = BldCups
	If Not atCup.Exists(bl.ID) Then
		If h > 20 And Not atParked.Exists(bl.ID) Then
			For k = 0 To UBound(c)
				If (bl.X - c(k)(1)) ^ 2 + (bl.Y - c(k)(2)) ^ 2 < c(k)(3) ^ 2 Then atCup(bl.ID) = Array(k, s, 0)
			Next
		End If
		Exit Sub
	End If
	e = atCup(bl.ID) : k = e(0) : sw = CStr(c(k)(4))
	If e(2) = 0 And h <= 20 Then e(2) = s : atCup(bl.ID) = e
	If e(2) = 0 Then
		If (bl.X - c(k)(1)) ^ 2 + (bl.Y - c(k)(2)) ^ 2 > (c(k)(3) + 30) ^ 2 Then atCup.Remove bl.ID : ATLog "CUP " & c(k)(0) & ": left at height " & CInt(h) & " after " & FormatNumber(s - e(1), 2) & " s, not through the hole (" & atLastItem & ")"
		Exit Sub
	End If
	t = -1 : If atSwAt.Exists(sw) Then t = atSwAt(sw)
	If t >= e(1) Then
		ATLog "CUP " & c(k)(0) & ": " & FormatNumber(e(2) - e(1), 2) & " s in the cup, " & FormatNumber(t - e(1), 2) & " s to switch " & sw & " (" & atLastItem & ")"
		If t - e(1) > BldCupMax Then ATLog "HANGS in the " & c(k)(0) & ", " & FormatNumber(t - e(1), 1) & " s (" & atLastItem & ")"
		atCup.Remove bl.ID
	ElseIf s - e(2) > 0.9 Or s < e(1) Then   ' fell through but missed its switch: then only the cup's own time can be too long. Before the ball counts as back (1 s)
		ATLog "CUP " & c(k)(0) & ": " & FormatNumber(e(2) - e(1), 2) & " s in the cup, switch " & sw & " not closed (" & atLastItem & ")"
		If e(2) - e(1) > BldCupMax Then ATLog "HANGS in the " & c(k)(0) & ", " & FormatNumber(e(2) - e(1), 1) & " s (" & atLastItem & ")"
		atCup.Remove bl.ID
	End If
End Sub
' a ball a lock lets go (spec locks: a new ball at the lock's exit): its path, "OUT Trunk 12: x,y,height", for 6 s, whatever ball
' the test itself follows
Sub ATFollowOut(bl, s)
	Dim x
	If Not atSeen.Exists(bl.ID) Then
		atSeen(bl.ID) = True
		For Each x In BldLockExits
			If Abs(bl.X - x(1)) < 200 And Abs(bl.Y - x(2)) < 200 Then atFollow(bl.ID) = Array(x(0), s)
		Next
	End If
	If Not atFollow.Exists(bl.ID) Then Exit Sub
	x = atFollow(bl.ID)
	If s - x(1) > 6 Or s < x(1) Then atFollow.Remove bl.ID : Exit Sub
	ATLog "OUT " & x(0) & " " & bl.ID & ": " & CInt(bl.X) & "," & CInt(bl.Y) & "," & CInt(bl.Z - bl.Radius)
End Sub
' coins and START again: the game is over
Sub ATNewGame
	atNoBallSince = 0 : atBackSince = 0 : atCrowdSince = 0 : atSkillNext = 0 : atFullAt = -99 : atReleaseAt = -99 : atOutAt = -99 : atCup.RemoveAll : atSwAt.RemoveAll : atHighAt = -99 : atLaneSeen = -99 : atLanePress = 0 : atHoldSince = 0 : atLockHeld = False : atLockSeen = -99 : atT0 = GameTime - 11500 : atStep = 0 : atNextLaunch = 0 : atNextFlip = 0 : atLastLog = 0
End Sub
' how much a ball rolls along its own path: 0 slides, 1 rolls, below 0 spins backwards (the scenario's "roll", the other way round)
Function ATRoll(bl)
	Dim v2 : v2 = bl.VelX ^ 2 + bl.VelY ^ 2 : ATRoll = 0
	If v2 > 0.25 Then ATRoll = (bl.AngMomY * bl.VelX - bl.AngMomX * bl.VelY) / (10 * v2)
End Function

Sub TrackTimer_Timer
	Dim s : s = (GameTime - atT0) / 1000
	Dim b : b = GetBalls
	Dim i, bl
	For i = 0 To UBound(b)
		Set bl = b(i)
		If atPlungeY > 0 Then
			If bl.ID = atPlungeBall And (bl.Y >= atPlungeY Or s > atPlungeT + 6) Then   ' a pull to a depth: let go
				BldPlungerKey False : BldPlungerSlow False
				ATLog "plunge: let go with the ball at " & FormatNumber(bl.Y, 1, -1, 0, 0) & " after " & CInt((s - atPlungeT) * 1000) & " ms"
				If atPlungeGate Then
					Dim gd : gd = BldGateTimes
					atGateHold = gd(1) : vpmTimer.AddTimer gd(0), "ATGateOpen'"
				End If
				atPlungeY = 0 : atPlungeTo = 0 : atPlungeGate = False
			End If
		End If
		If Sqr(bl.VelX ^ 2 + bl.VelY ^ 2) < 0.3 And Not ATRestSpot(bl) Then
			If Not atStill.Exists(bl.ID) Then
				atStill(bl.ID) = s
			ElseIf atStill(bl.ID) >= 0 And s - atStill(bl.ID) > 2 Then
				ATLog "STALL " & CInt(bl.X) & "," & CInt(bl.Y) & " (ball " & bl.ID & ", " & (UBound(b) + 1) & " on the table)" : atStill(bl.ID) = -s
			End If
		ElseIf atStill.Exists(bl.ID) Then
			atStill.Remove bl.ID
		End If
		ATLockWatch bl, s
		ATFollowOut bl, s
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
		Dim dr : For Each dr In atDrains   ' about to drain: back into play (suite: only the tracked ball or the last one; extra
		' multiball balls drain, or they stay in play for the rest of the run and crowd the flippers: r76-suite-c)
		If atSuite And UBound(b) >= 1 And bl.ID <> atTrackID And Not ATTrackedOut(b) Then Exit For
		If Left(atPhys, 11) = "phys:inlane" Then Exit For   ' this item watches where the ball ends: the other bat or the drain
		If atEnding > 0 Then Exit For   ' the old game's balls have to go
		If atSent.Exists(bl.ID) Then Exit For   ' a held ball the test let go: it is meant to drain
			If (bl.X - dr(0)) ^ 2 + (bl.Y - dr(1)) ^ 2 < dr(2) ^ 2 Then
				ATLog "RESCUE from " & CInt(bl.X) & "," & CInt(bl.Y)
				Dim mine : mine = (bl.ID = atTrackID)
				' a lock keeps the ball and lets out a new one with another ID: its drain ends the try too (rs17-ready: 25 s lost after each lit house)
				If atSuite And atAimName <> "" And Not mine Then mine = ATTrackedOut(b)
				If mine Then atTrackRescued = True   ' a suite try or drop ended in a drain
				If mine And atTrackUntil > 0 Then atTrackUntil = 0 : ATLog "track off " & atTrackName & " (caught at the drain)"
				bl.X = atRescue(0) : bl.Y = atRescue(1) : bl.Z = bl.Radius : bl.VelX = 0 : bl.VelY = 0 : bl.VelZ = 0   ' on the playfield (r27: a false HOP 50 at the rescue point)
				If atHop.Exists(bl.ID) Then atHop.Remove bl.ID
				Exit For
			End If
		Next
		Dim h : h = bl.Z - bl.Radius   ' height of the ball's bottom above the playfield
		If h > 20 And Not atParked.Exists(bl.ID) And Not ATInLock(bl) And Not ATRestSpot(bl) Then
			If bl.ID = atTrackID Then atHighAt = s
			If Not atHang.Exists(bl.ID) Then
				atHang(bl.ID) = Array(bl.X, bl.Y, s)
			ElseIf (bl.X - atHang(bl.ID)(0)) ^ 2 + (bl.Y - atHang(bl.ID)(1)) ^ 2 > 40 ^ 2 Or s < atHang(bl.ID)(2) Then
				atHang(bl.ID) = Array(bl.X, bl.Y, s)
			ElseIf s - atHang(bl.ID)(2) > 5 Then
				If atCup.Exists(bl.ID) Then
					ATLog "HANGS in the " & BldCups()(atCup(bl.ID)(0))(0) & ", " & FormatNumber(s - atCup(bl.ID)(1), 1) & " s and still there (" & atLastItem & ")" : atCup.Remove bl.ID
				Else
					ATLog "STUCK height_" & CInt(h) & " " & CInt(bl.X) & "," & CInt(bl.Y) & " after " & atLastItem
				End If
				If bl.ID = atTrackID And atTrackUntil > 0 Then atTrackUntil = 0 : ATLog "track off " & atTrackName
				bl.X = atRescue(0) : bl.Y = atRescue(1) : bl.Z = bl.Radius : bl.VelX = 0 : bl.VelY = 0 : bl.VelZ = 0
				atHang.Remove bl.ID : atHighAt = -99 : h = 0
				If bl.ID = atTrackID Then atFreed = True
				If atHop.Exists(bl.ID) Then atHop.Remove bl.ID
			End If
		ElseIf atHang.Exists(bl.ID) Then
			atHang.Remove bl.ID
		End If
		ATCupWatch bl, h, s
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
			If b(i).ID = atTrackID And b(i).X >= %LANE_X% And b(i).Y < %LANE_LEFT_Y% Then
				Dim sk : sk = BldSkillShot : atSkillAsk = atSkillAsk - 1 : atSkill = 0
				If atSkillAsk > 0 Then atSkill = 1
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
			If p <> atLastTR Then
				atLastTR = p
				If atSuite Then p = p & "," & Round(b(a).VelX, 1) & "," & Round(b(a).VelY, 1) & "," & Round(ATRoll(b(a)), 2)   ' the suite report turns a failed shot into a -Scenario: x,y vx,vy roll
				ATLog "TR " & p
			End If
			' how much of its speed the ball rolls (0 slides, 1 rolls), every 0.1 s: the start values for a placed scenario (BldShotRoll)
			atRollTick = atRollTick + 1
			If atRollTick >= 5 And b(a).VelX ^ 2 + b(a).VelY ^ 2 > 25 Then atRollTick = 0 : ATLog "ROLL " & FormatNumber(ATRoll(b(a)), 2) & " at " & CInt(b(a).X) & "," & CInt(b(a).Y) & " moving " & FormatNumber(b(a).VelX, 1, -1, 0, 0) & "," & FormatNumber(b(a).VelY, 1, -1, 0, 0)
		End If
	End If
End Sub

' A plain flip: shot starts from a set ball state (Gary, 2026-12-21: the same test shot must repeat). Two rolls down the bat from
' one cradle point end about 0.1 apart (0.3 ms of roll), and at some spots on the bat the stroke makes 5 units of that at y 1400
' (rp2 b1). So the state is set as the bat fires: touching the bat at the asked %, at the speed a ball rolled down from the cradle
' has there (BldFlipRoll: speed^2 = k x (distance along the bat - d0), measured), fully rolling. The repeats fire 0, 0.25, -0.25,
' 0.5, -0.5 ms along the roll, the same ones in every run. It is not a full cure, and a script has none: the
' engine picks one of a few fixed end points at random, up to 14 apart at y 1400 at a bad spot (rp5 e0, rp8 g1). The suite and -RealRandom builds keep the natural roll
Dim atFlipSeen : Set atFlipSeen = CreateObject("Scripting.Dictionary")   ' shot name -> how often it was fired in this run
' One ball for a flipper shot: any other loose ball is held over the shooter lane until the shot's path ends (rp3 d2: a ball the game
' kicked out of the crypt stopped a 50 % shot dead at 380,1679, in one run of two). Balls in locks and on the plunger stay. Not for
' the scenarios of a -RealRandom build: they play with whatever is on the table.
' The suite's shots too, in every build: in tonight's 930 tries (2026-12-21) a loose second ball took a shot's hits from 50 to 24 % (n 33) and
' a ball in the shooter lane from 46 to 29 % (n 17), against one-ball tries of the same shot and %; a ball locked in the garage did no harm (n 55)
Dim atClear : atClear = False   ' others are being held now: they rest by design (ATRestSpot)
Dim atParked : Set atParked = CreateObject("Scripting.Dictionary")   ' the balls held now
Dim atSent : Set atSent = CreateObject("Scripting.Dictionary")   ' balls the test sent to the drain: they may go in, and their drain ends no try
Dim atOutSince : atOutSince = 0   ' game time (ms) since when the shot's ball is locked or gone
Dim atLaneSeen, atLanePress, atAimOthers : atLaneSeen = -99 : atLanePress = 0 : atAimOthers = ""
Sub ATKeepClear
	Dim b, i, r, pk, held, n, run : atClear = False : run = False
	If Not atPhysBuild And atTrackID >= 0 And (atSuite Or Not BldRealRandom) Then
		If atFlip Then
			run = (atFlipStage >= 0)   ' before that the shot's ball is not chosen yet
		ElseIf atTrackUntil > 0 Then
			run = (Left(atTrackName, 5) = "flip:" Or Left(atTrackName, 4) = "aim:" Or Left(atTrackName, 10) = "shot:solo ")   ' solo: a replayed ball (same_play.py)
			' must meet nobody: in rs47 a ball let go at rest was 44 units away after 0.02 s, hit by another one. Other placed balls keep theirs: a lock is
			' tested with a second ball in play
		End If
	End If
	If Not run Then atOutSince = 0
	If Not run And atParked.Count = 0 Then Exit Sub
	b = GetBalls
	' the shot's ball is locked for 2 s: the next one has to come into play (rs31-park scen1: the served ball hung in the air for 17 s). Not at once: its last
	' switches are still to come (rs31-park suite1: let go as the ball rolled into the garage, a held ball drained and cut the path 0.08 s before switch 41)
	If run Then
		If Not ATTrackedOut(b) Then
			atOutSince = 0
		ElseIf atOutSince = 0 Then
			atOutSince = GameTime
		ElseIf GameTime - atOutSince > 2000 Then
			run = False
		End If
	End If
	If Not run Then ATUnpark b : Exit Sub
	pk = BldPark : n = 0 : atClear = True
	For i = 0 To UBound(b)
		held = (b(i).ID = atTrackID) Or (b(i).X >= %LANE_X% And b(i).Y > %LANE_Y%) Or ATInLock(b(i)) Or atLocked.Exists(b(i).ID) Or atFollow.Exists(b(i).ID)   ' atFollow: just let out of a lock, its path is being checked. atLocked: on its way out past the post
		For Each r In atRest
			If Abs(b(i).X - r(0)) < 40 And Abs(b(i).Y - r(1)) < 40 Then held = True
		Next
		' in the air, touching nothing: a ball lying in the lane has contacts, and each of them cuts the engine's 1 ms step for every ball on
		' the table, the shot's too (PhysicsSimulateCycle takes the earliest hit of all balls)
		If Not held Then ATPlace b(i), pk(0), pk(1) - 60 * n, 0, 0 : b(i).Z = 100 : n = n + 1 : atParked(b(i).ID) = True
	Next
End Sub

' the held balls when the shot is over. A scenario's fall into the shooter lane. The suite's go down the drain, where extra balls end there anyway, so
' the game counts them as drained; with no other ball in play (the shot's own is locked) one goes back into play
Sub ATUnpark(b)
	Dim i, need, n, k : need = True : n = 0
	If atSuite Then
		For i = 0 To UBound(b)
			If Not atParked.Exists(b(i).ID) And Not ATInLock(b(i)) And Not (b(i).Y < %CRADLE_Y% And ATRestSpot(b(i))) Then need = False
		Next
		For i = 0 To UBound(b)
			k = b(i).ID
			If atParked.Exists(k) Then
				If need Then
					ATPlace b(i), atRescue(0), atRescue(1), 0, 0 : need = False : ATLog "held ball back in play"
				Else
					ATPlace b(i), atDrains(0)(0), atDrains(0)(1) - 50 - 60 * n, 0, 5 : n = n + 1 : atSent(k) = True : ATLog "held ball to the drain"
				End If
				If atHop.Exists(k) Then atHop.Remove k
			End If
		Next
	End If
	atParked.RemoveAll
End Sub

' a suite shot with its ball ready on the bat waits (10 s at most) while a ball sits in the shooter lane: launched, it is held like the others. Then
' 3.5 s more: the game opens the control gate for a launched ball
Function ATLaneWait(b, s)
	Dim i, lane : ATLaneWait = False : lane = False
	If Not atSuite Or atAimName = "" Or s > atFlipT + 10 Then Exit Function
	For i = 0 To UBound(b)
		If b(i).ID <> atTrackID And b(i).X >= %LANE_X% And b(i).Y > %LANE_Y% Then lane = True
	Next
	If lane Then
		atLaneSeen = s
		If s > atLanePress Then
			atLanePress = s + 2 : Controller.Switch(swLaunch) = True : vpmTimer.AddTimer 200, "Controller.Switch(swLaunch) = False'"
			ATLog "waiting for the shooter lane: Launch (" & swLaunch & ")"
		End If
	End If
	ATLaneWait = (s - atLaneSeen < 3.5)
End Function

' where another ball is at the stroke, for the AIM line: held in the air, in the lock, in the shooter lane, else its place
Function ATWhere(bl)
	If atParked.Exists(bl.ID) Then
		ATWhere = "held"
	ElseIf ATInLock(bl) Then
		ATWhere = "lock"
	ElseIf bl.X >= %LANE_X% And bl.Y > %LANE_Y% Then
		ATWhere = "lane"
	Else
		ATWhere = CInt(bl.X) & "," & CInt(bl.Y)
	End If
End Function

Function ATFlipCalc(side, pct, ms)   ' Array(x, y, vx, vy, spin x, y, z) of a ball that rolled down this bat, <ms> past <pct> %; Empty: not measured
	Dim q, pv, d, h, v, w, nx, ny, vx, vy, sz : q = BldFlipRoll : ATFlipCalc = Empty
	If Not IsArray(q) Or pct < 7 Then Exit Function   ' below 7 % the ball is on the bat's round base (a backhand: before the pivot), and the formula is for the face
	For Each pv In BldPivots
		If pv(0) = side Then
			d = pct / 100 * pv(5) : v = Sqr(q(0) * (d - q(1))) : d = d + v * ms / 10   ' speeds are units per 10 ms
			h = q(2) - q(3) * d : w = -q(3) * v   ' off the centreline, and how fast that shrinks: the bat tapers
			nx = pv(4) : ny = -pv(3) : If ny > 0 Then nx = -nx : ny = -ny   ' square to the bat, on its upper side
			vx = v * pv(3) + w * nx : vy = v * pv(4) + w * ny
			sz = 10 * v : If pv(3) < 0 Then sz = -sz   ' fully rolling, on the playfield (ATSpin) and on the bat's face
			ATFlipCalc = Array(pv(1) + d * pv(3) + h * nx, pv(2) + d * pv(4) + h * ny, vx, vy, -10 * vy, 10 * vx, sz)
		End If
	Next
End Function
Sub ATSetState(bl, q)
	bl.X = q(0) : bl.Y = q(1) : bl.Z = bl.Radius : bl.VelX = q(2) : bl.VelY = q(3) : bl.VelZ = 0
	bl.AngMomX = q(4) : bl.AngMomY = q(5) : bl.AngMomZ = q(6)
End Sub
Sub ATFlipPin(bl)
	Dim q, m, n, key : If BldRealRandom Or atSuite Then Exit Sub   ' the suite counts a hit rate over naturally scattered repeats
	key = atFlipSide & ":" & atFlipDelay : n = 0
	If atFlipSeen.Exists(key) Then n = atFlipSeen(key)
	atFlipSeen(key) = n + 1
	m = Array(0, 0.25, -0.25, 0.5, -0.5)(n Mod 5)
	q = ATFlipCalc(atFlipSide, atFlipDelay, m) : If Not IsArray(q) Then Exit Sub
	If ATDist(bl, q(0), q(1)) > 10 Then   ' not on the bat. An odd roll is put right: a ball still spinning when the bat dropped arrived 4 units off (rp3 d1)
		ATLog "PIN skipped: the ball is at" & ATState(bl) & ", expected " & Round(q(0), 2) & "," & Round(q(1), 2) & " v " & Round(q(2), 2) & "," & Round(q(3), 2)
	Else
		ATSetState bl, q : ATLog "PIN " & atFlipSide & " " & atFlipDelay & "% " & m & " ms"
	End If
End Sub

' scenario row "fine x0,y0 x1,y1": every ball inside that box, every 1 ms, with its speed: what does it hit there
Sub ATFineLog
	Dim bl
	For Each bl In GetBalls
		If bl.X > atFine(0) And bl.X < atFine(2) And bl.Y > atFine(1) And bl.Y < atFine(3) And bl.VelX ^ 2 + bl.VelY ^ 2 > 1 Then ATLog "FINE " & Round(bl.X, 1) & "," & Round(bl.Y, 1) & "," & Round(bl.Z - bl.Radius, 1) & " moving " & Round(bl.VelX, 1) & "," & Round(bl.VelY, 1) & "," & Round(bl.VelZ, 1)
	Next
End Sub
Sub FlipTimer_Timer
	If IsArray(atFine) Then ATFineLog
	If atPhys <> "" Then ATPhysTick : Exit Sub   ' a physics test item runs 1 ms at a time
	If atAimArmed And Not IsArray(atAimP2) Then AimMeasure (GameTime - atT0) / 1000
	ATKeepClear
	If Not atFlip Then Exit Sub
	Dim s : s = (GameTime - atT0) / 1000
	Dim b : b = GetBalls
	Dim i, a : a = 0
	If UBound(b) >= 0 Then a = ATActive(b)
	For i = 0 To UBound(b)
		If b(i).ID = atTrackID And atFlipStage <> -1 Then a = i   ' a new shot takes the ball in play, not the one followed last (r112go: that one sat in the garage lock)
	Next
	If atPhysBuild And atFlipStage >= 0 And atTrackID >= 0 Then ATPhysParkOthers atTrackID   ' r89pj: shots of one contact point 17 degrees apart, another ball in the way
	' a flipper shot in progress: 0 settle in the cradle, 1 dropped, 2 fired, 3 released, then tracked to the end
	If atFlip Then
		Select Case atFlipStage
			Case -1   ' the flipper went up 0.3 s ago: now drop the ball onto it (r19: placed at once, the rising bat hit it)
				If s > atFlipT + 0.3 And UBound(b) >= 0 Then
					b(a).X = atFlipX : b(a).Y = atFlipY : b(a).VelX = 0 : b(a).VelY = 0 : b(a).VelZ = 0 : ATSpin b(a), 0   ' it kept the spin of its fall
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
					ATLog "cradle " & atFlipSide & " failed: ball at " & CInt(b(a).X) & "," & CInt(b(a).Y) & ", shot skipped" & IIf(atAimName = "" And atFlipRetry < 2, ", again", "")
					ATBat atFlipSide, False : atFlip = False : atTrackID = -1 : atBallSince = s - 2.9
					If atAimName = "" And atFlipRetry < 2 And atTarget > 0 Then atFlipRetry = atFlipRetry + 1 : atTarget = atTarget - 1   ' the same item once more (a suite shot picks its next try itself)
				ElseIf (s > atFlipT + 1.0 And still And near) Or (s > atFlipT + 4 And near) Then
					If UBound(b) >= 0 Then
						If Not atCradle.Exists(atFlipSide) Then atCradle(atFlipSide) = Array(b(a).X, b(a).Y) : ATLog "cradle " & atFlipSide & " point set to " & Round(b(a).X, 1) & " " & Round(b(a).Y, 1)
						b(a).X = atCradle(atFlipSide)(0) : b(a).Y = atCradle(atFlipSide)(1) : b(a).VelX = 0 : b(a).VelY = 0 : b(a).VelZ = 0
						ATLog "cradle " & atFlipSide & ": ball at " & CInt(b(a).X) & "," & CInt(b(a).Y) & IIf(still, "", " (still moving after 4 s)") & ATState(b(a))
					End If
					atFlipT = s : atFlipStage = 5 : atSettle = 0
				End If
			Case 5   ' 0.2 s with the ball pinned at the cradle point, then drop the bat
				If s > atFlipT + 0.2 And Not ATLaneWait(b, s) Then
					ATBat atFlipSide, False : atFlipT = s : atFlipStage = 1
					If atAimName <> "" Then
						ATTrackStart "aim:" & Mid(atAimName, 5) & ":" & atAimTry & ":" & atAimPct & ":" & AimPhaseName, 30
					Else
						ATTrackStart "flip:" & atFlipSide & ":" & atFlipDelay, 30
					End If
				End If
			Case 1   ' fire when the ball has rolled atFlipDelay % of the way down the dropped bat (or after 2 s)
				Dim pv2, frac : frac = -1
				If UBound(b) >= 0 Then
					For Each pv2 In BldPivots
						If pv2(0) = atFlipSide Then frac = ((b(a).X - pv2(1)) * pv2(3) + (b(a).Y - pv2(2)) * pv2(4)) / pv2(5)
					Next
				End If
				If frac * 100 >= atFlipDelay Or s >= atFlipT + 2 Then
					If atAimName <> "" Then   ' a suite try: judge it from here on (first switch, the flight off the bat)
						atTrackRescued = False   ' a drain before this moment was the last try's ball (rs6-trial: a try judged 0.7 s after firing, its ball still rolling)
						atAimFired = True : atAimArmed = True : atAimFirstSw = -1 : atAimFireT = s : atAimP1 = Empty : atAimP2 = Empty : atAimSeq = "" : atAimCoilOk = AimCoilOn(BldAim(atAimName)(12))
						atAimMs = Round((s - atFlipT) * 1000) : atAimFiredPct = Round(frac * 100)   ' atFlipT: when the bat dropped
						atAimBalls = UBound(b) + 1
						If UBound(b) >= 0 Then atAimFire = Array(b(a).X, b(a).Y)
						atAimOthers = ""
						For i = 0 To UBound(b)
							If i <> a Then atAimOthers = atAimOthers & " " & ATWhere(b(i))
						Next
					End If
					If UBound(b) >= 0 And frac * 100 >= atFlipDelay Then ATFlipPin b(a)
					atFireState = ""
					If UBound(b) >= 0 Then atFireState = ATState(b(a))   ' read before the bat moves: what differs between two shots at the same %
					ATBat atFlipSide, True : atFlipStage = 2 : atFlipRetry = 0 : atFlipT = s : atItemT0 = s : atFlipExit = False : atFlipFrac = frac
					If atAimName <> "" Then   ' a suite shot opens the gate only when its spec says so
						Dim af : af = BldAim(atAimName) : BldShotPrep atAimName
						If af(11) Then atGateHold = 3000 : ATGateOpen
					ElseIf BldShotGate("flip:" & atFlipSide & ":" & atFlipDelay) Then
						atGateHold = 3000 : ATGateOpen
					End If
					ATLog "fire " & atFlipSide & " with the ball " & Round(frac * 100) & "% down the bat (wanted " & atFlipDelay & "%)" & atFireState
				End If
			Case 2
				If UBound(b) >= 0 Then ATFlipExitCheck b(a), s
				If s >= atFlipT + 0.35 Then ATBat atFlipSide, False : atFlipStage = 3
			Case 3
				If UBound(b) >= 0 Then ATFlipExitCheck b(a), s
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
	Dim now1 : now1 = GameTime / 1000
	For Each k In atFlashOf.Keys
		For Each o In Lights(k)
			If o.State > 0 Then
				If now1 - atFlashOf(k) > 1 Then ATLog "FLASH " & k & " s=" & Round(o.State, 2)
				atFlashOf(k) = now1
			End If
		Next
	Next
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
	ATKeepAwake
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
			If atEnding > 0 Then   ' "newgame": wait until the old game's balls are gone for 2 s (30 s at most), also out of the locks: the
				' game empties the trunk about 7 s after the slam tilt, and starts no game with a ball missing (r110hs fl1)
				If (UBound(GetBalls) >= 0 Or BldLockedBalls > 0) And s - atEnding < 30 Then atEmptySince = 0 : Exit Sub
				If atEmptySince = 0 Then atEmptySince = s
				If s - atEmptySince < 2 Then Exit Sub
				ATLog "newgame: the table was empty after " & Round(atEmptySince - atEnding) & " s, balls left " & (UBound(GetBalls) + 1) & ", in locks " & BldLockedBalls
				atEnding = 0 : atEmptySince = 0 : atBallSince = -1 : atTrackUntil = 0 : atHeldSince = 0 : ATNewGame
				Exit Sub
			End If
			Dim hold : hold = ATHoldOn(s)
			' a path is followed for 30 s; not over while the game keeps its ball (rs27-second held1: held 28.9 s, its lane switch closed 0.24 s too late to count)
			If atTrackUntil > 0 And atTrackUntil < s + 10 And (hold Or (UBound(GetBalls) < 0 And BldLockedBalls > 0)) Then atTrackUntil = s + 10
			If BldLockedBalls > 0 Then atLockSeen = s
			' both flippers every 3 s, except during a flipper shot (it holds one flipper itself)
			' and not with the table empty: both flippers skip the haunt's intro, and the ball held in the house came out 0.1 s later (r110hs lit1)
			If s > atNextFlip And UBound(GetBalls) >= 0 And Not atFlip And Not atSuite And atPhys = "" And Not atPhysBuild And Not hold And (atTrackUntil = 0 Or ATTrackedDown()) Then   ' flip while the tracked ball is down: tracks now last until the ball comes back (r70: balls piled up at the flippers)
				Controller.Switch(swLLFlip) = True : Controller.Switch(swLRFlip) = True
				vpmTimer.AddTimer 250, "If Not atFlip Then Controller.Switch(swLLFlip) = False : Controller.Switch(swLRFlip) = False'"
				atNextFlip = s + 3
			End If
			Dim b : b = GetBalls
			If UBound(b) >= 0 Then
				Dim a : a = ATActive(b)
				atNoBallSince = 0
				If atBallSince < 0 Then
					atBallSince = s : ATLog "ball on the table (" & (UBound(b) + 1) & ")"
					If atLastItem = "" Then atItemT0 = s   ' NOT BACK counts from the game's first launch, not from second 0 (r87ph: a false NOT BACK at 25 s in both runs)
				End If
				' the first served ball on the copy with the skill shot: a full pull of the plunger, then the top lane (TrackTimer)
				If atSkill = 1 And b(a).X >= %LANE_X% And b(a).Y > %LANE_Y% And Not atFlip And atPlungeMs = 0 And atPlungeY = 0 And s > atSkillNext Then
					atPlungeTo = atSkillTo : atPlungeGate = False
					If atSkillTo > 0 Then   ' "skill d51": the real skill shot. Only the plunger touches the ball, and the game opens its own gate
						atSkillAsk = atSkillAsk - 1 : atSkill = IIf(atSkillAsk > 0, 1, 0) : atSkillNext = s + 15
						atPlungeMs = 6000 : atPlungeLabel = "skill:d" & atSkillTo : atManualUntil = s + 9
					Else
						atSkill = 2 : atPlungeMs = 600 : atPlungeLabel = "skill:" & BldSkillShot()(0) : atManualUntil = s + 4
					End If
				End If
				' a ball waiting in the shooter lane: press the Launch button (swLaunch) every 4 s
				If b(a).X >= %LANE_X% And b(a).Y > %LANE_Y% And atPlungeMs > 0 And s > atBallSince + 1 Then
					If atPlungeTo > 0 Then   ' TrackTimer lets go at that depth
						atPlungeY = b(a).Y + atPlungeTo : atPlungeT = s : atPlungeBall = b(a).ID : BldPlungerSlow True : BldPlungerKey True
					Else
						BldPlungerKey True : vpmTimer.AddTimer atPlungeMs, "BldPlungerKey False'"
					End If
					ATLog "plunge: pulled " & Mid(atPlungeLabel, InStr(atPlungeLabel, ":") + 1) & " (" & atPlungeMs & " ms) with the ball at " & CInt(b(a).X) & "," & CInt(b(a).Y) : atManualUntil = s + atPlungeMs / 1000 + 1
					If atPlungeGate Then   ' open the gate the way the ROM does after a real plunge (m6-rom-probe: 0.08 s after, held 3.1 s)
						Dim gt : gt = BldGateTimes
						If atPlungeY = 0 Then atGateHold = gt(1) : vpmTimer.AddTimer atPlungeMs + gt(0), "ATGateOpen'"
					End If
					ATTrackStart atPlungeLabel, 30
					atTrackID = b(a).ID : atItemT0 = s : If atPlungeY = 0 Then atPlungeGate = False
					atNextLaunch = s + 6 + atPlungeMs / 1000 : atBallSince = s + atPlungeMs / 1000 + 3 : atPlungeMs = 0   ' no new placement until the plunged ball has had 6 s (r57: the next item took it mid-flight)
				ElseIf b(a).X >= %LANE_X% And b(a).Y > %LANE_Y% And s > atNextLaunch And Not atFlip And atPlungeMs = 0 Then
					Controller.Switch(swLaunch) = True : vpmTimer.AddTimer 200, "Controller.Switch(swLaunch) = False'"
					ATLog "Launch (" & swLaunch & ") with the ball at " & CInt(b(a).X) & "," & CInt(b(a).Y) : atNextLaunch = s + 4
					' follow a ball the game served and launched itself: only then does the game open the control gate for the
					' skill shot (a ball placed in the lane by the test gets no gate, r73), so this is where "full plunge goes
					' round to the left orbit" can be checked
					If atTrackUntil = 0 Then ATTrackStart "launch", 12 : atTrackID = b(a).ID
					atBallSince = s + 5   ' no placement for 8 s: r74's one launch that fired was put on the next item 0.1 s later
				End If
				' a ball out of the shooter lane for 3 s: put it on the next item
				If atDropOn Then ATDropCheck b, s   ' a suite drop: has its ball got somewhere yet
				' back for 1.5 s before a suite try is judged (r76-suite-b: a right ramp ball at y > 1450 on the return rail was taken as
				' back before it reached inlane switch 5, its proof)
				Dim backNow : backNow = False
				If s - atBallSince > 3 And Not (b(a).X >= %LANE_X% And b(a).Y > %LANE_Y%) And Not atFlip And atPhys = "" And Not atDropOn And Not atSuiteDone Then
					If atSuite And (atTrackRescued Or atFreed) Then   ' its ball reached a drain: the try is over. With no flips the rescued ball just falls
						backNow = True                     ' between the flippers again and again, never back for 1.5 s (rs3-trial: 25 s lost on every try)
					ElseIf Not ATHeldWait(b(a), s) Then
						backNow = (atDropSkipBack Or atPhysSkip Or (ATBack(b(a), s) And ATTrackedBack(s)))
					End If
				End If
				If Not backNow Then
					atBackSince = 0
				ElseIf atBackSince = 0 Then
					atBackSince = s
				End If
				If backNow And (atAimName = "" Or atTrackRescued Or atFreed Or s - atBackSince >= 1.5) And Not ATCrowded(b, a, s) And Not hold And Not ATReleasing(s) Then
					atBackSince = 0 : atFreed = False
					atDropSkipBack = False : atPhysSkip = False
					If atTrackUntil > 0 Then atTrackUntil = 0 : ATLog "track off " & atTrackName   ' the last item's path ends once its ball is back
					' the copy's list is done (every item once, with its repeats): end VPX so the test slot frees for someone else (Gary
					' 2026-12-21: copies kept repeating their list until their time was up, holding a slot)
					Dim tg, am, np : tg = Empty
					If atTarget > UBound(atTargets) Then
						If Not atListDone Then
							atListDone = True
							If atSuite Then atSuiteDone = True : ATLog "suite done (" & (UBound(atTargets) + 1) & " items)"
							ATLog "list done: all " & (UBound(atTargets) + 1) & " items run, quitting to free the slot" : vpmTimer.AddTimer 3000, "QuitPlayer 2'"
						End If
						Exit Sub
					End If
					tg = atTargets(atTarget Mod (UBound(atTargets) + 1))
					' this item starts in a game of its own: a slam tilt ends the old one at once (not needed before the first item)
					If atCaseNew.Exists(tg(0)) And atNewReady <> atTarget Then
						atNewReady = atTarget
						If atLastItem <> "" And BldSlamSwitch > 0 Then
							ATLog "newgame: slam tilt (" & BldSlamSwitch & ") ends this game" : vpmTimer.PulseSw BldSlamSwitch
							Controller.Switch(swLLFlip) = False : Controller.Switch(swLRFlip) = False
							atEnding = s : atEmptySince = 0
							Exit Sub
						End If
					End If
					' what qualifies the shot, closed the way a hit closes it (the trunk opens after standups 25, 26 and 27), so the game
					' itself gets the mech ready; then a wait for its motor, then the ball (Gary, 2026-12-21)
					If atCaseFirst.Exists(tg(0)) And atCaseReady <> atTarget Then
						Dim fsw, fi : fsw = Split(atCaseFirst(tg(0))(0), ",")
						For fi = 0 To UBound(fsw) : vpmTimer.AddTimer 1 + 400 * fi, "vpmTimer.PulseSw " & fsw(fi) & "'" : Next
						ATLog "first: switches " & atCaseFirst(tg(0))(0) & " closed as if hit, then " & atCaseFirst(tg(0))(1) & " s"
						atCaseReady = atTarget : atBallSince = s - 3 + 0.4 * (UBound(fsw) + 1) + atCaseFirst(tg(0))(1)
						Exit Sub
					End If
					If Left(tg(0), 4) = "aim:" Then   ' a suite shot: judge the last try (its ball is back), pick the next
						am = BldAim(tg(0))
						If atAimSet And Not AimCoilOn(am(12)) And atAimAsk < 8 Then   ' the game has not answered (the trunk's lid stays shut after some sets of targets): close them again
							AimAsk am, s : Exit Sub
						ElseIf atAimSet Then   ' the switches that qualify this try are closed: now the ball
							' in a multiball the game never opens the trunk: a new game, twice at most, instead of shots that can't be judged (r155m610 run4: 5 of 5)
							If Not AimCoilOn(am(12)) And atAimRenew < 2 And BldSlamSwitch > 0 Then
								atAimRenew = atAimRenew + 1 : atAimAsk = 0
								ATLog "AIM " & Mid(atAimName, 5) & " coil " & am(12) & " stays off: a new game"
								ATLog "newgame: slam tilt (" & BldSlamSwitch & ") ends this game" : vpmTimer.PulseSw BldSlamSwitch
								Controller.Switch(swLLFlip) = False : Controller.Switch(swLRFlip) = False
								atEnding = s : atEmptySince = 0
								Exit Sub
							End If
							If Not AimCoilOn(am(12)) Then ATLog "AIM " & Mid(atAimName, 5) & " coil " & am(12) & " did not come on after " & atAimAsk & " sets of switches"
							atAimSet = False : np = atAimPct
						ElseIf atAimName <> tg(0) Then
							AimBegin tg(0), am : np = AimNext(am, "")
						Else
							np = AimNext(am, AimJudge(am))
						End If
						If np <> -999 And am(9) <> "" And Not atAimReady Then   ' closed again before every try: a ball in the trunk shuts its lid
							atAimSet = True : atAimReady = True : atAimPct = np : atAimAsk = 0 : AimAsk am, s
							Exit Sub
						End If
						atAimReady = False
						If np = -999 Then   ' this shot is finished: the next item, next time round
							atAimName = "" : atTarget = atTarget + 1 : atBallSince = s - 3 : tg = Empty
						Else
							atAimPct = np : atAimTry = atAimTry + 1 : atAimFired = False : atTrackRescued = False
							If atAimPhase = 0 Then atAimTries = atAimTries + 1
						End If
					End If
				End If
				If IsArray(tg) Then   ' place the ball for this item
					ATSeed
					atLastItem = tg(0) : atItemT0 = s : atHeldSince = 0   ' the wait for a held ball starts anew (rs21-ready: a ball just locked was taken out, the wait still ran from the lock before)
					If Left(tg(0), 5) = "phys:" Then   ' a physics test item (templates/autotest-physics.vbs): it places the ball itself
						ATPhysBegin tg, b(a), s
					ElseIf Left(tg(0), 5) = "flip:" Or Left(tg(0), 4) = "aim:" Then   ' the ball is placed by TrackTimer once the flipper is up
						If Left(tg(0), 4) = "aim:" Then
							atFlipSide = am(0) : atFlipDelay = atAimPct
						Else
							atFlipSide = Mid(tg(0), 6, 1) : atFlipDelay = CDbl(Mid(tg(0), 8))
						End If
						atFlipX = tg(1) : atFlipY = tg(2)
						atTrackID = b(a).ID   ' the ball in play, not the last shot's: that one may be locked in the garage (rs20-ready: it was taken back out for the next try)
						ATBat atFlipSide, True : atFlip = True : atFlipStage = -1 : atFlipT = s
					Else
						b(a).X = tg(1) : b(a).Y = tg(2) : b(a).VelX = tg(3) : b(a).VelY = tg(4) : b(a).VelZ = 0 : b(a).Z = 25 : ATSpin b(a), BldShotRoll(tg(0))   ' on the playfield: a ball taken off a ramp kept its height and flew over the next switch (r51)
						atTrackID = b(a).ID
						' a scenario's spin: rolling = speed / radius, so angular momentum = 0.4 x mass 1 x radius 25 x speed
						If atCaseRoll.Exists(tg(0)) Then ATSpin b(a), atCaseRoll(tg(0))
					End If
					If atCaseGate.Exists(tg(0)) Then atGateHold = 4000 : ATGateOpen
					If atCaseCoil.Exists(tg(0)) Then atCoilN = atCaseCoil(tg(0)) : vpmTimer.AddTimer 1000, "ATCoil True'" : vpmTimer.AddTimer 2567, "ATCoil False'"   ' 1.567 s = how long the ROM holds the lock post
					If atStill.Exists(b(a).ID) Then atStill.Remove b(a).ID
					ATLog "ball placed on " & tg(0) & " at " & tg(1) & "," & tg(2)
					If Left(tg(0), 4) <> "aim:" Then atTarget = atTarget + 1   ' a suite shot moves on only when its search is done
					atBallSince = s - 0.5   ' next placement 2.5 s later (a flipper shot sets its own)
					If Left(tg(0), 5) = "shot:" Then ATTrackStart tg(0), 30   ' followed until the ball is back (ATBack), not 2.5 s
					If Left(tg(0), 5) = "drop:" Then
						ATTrackStart tg(0), 30 : atDropOn = True : atDropT0 = s : atDropWhere = "" : atDropY0 = tg(2) : atTrackRescued = False
					End If
					If Left(tg(0), 7) = "plunge:" Then   ' the ball sits on the plunger; the lane branch above pulls and fires it
						Dim pg : pg = Mid(tg(0), 8) : atPlungeGate = (Right(pg, 1) = "g")
						If atPlungeGate Then pg = Left(pg, Len(pg) - 1)
						atPlungeLabel = tg(0) : atPlungeTo = 0
						If Left(pg, 1) = "d" Then atPlungeTo = CDbl(Mid(pg, 2)) : pg = 6000   ' at most 6 s for a slow pull (about half a unit per frame)
						atPlungeMs = CLng(pg) : atTrackID = -1 : atManualUntil = s + 3 + atPlungeMs / 1000
					End If
					' a right orbit the ROM would open the control gate for (0.06 s after switch 83): open it for the shot
					If BldShotGate(tg(0)) And Not atFlip Then atGateHold = 4000 : ATGateOpen
					BldShotPrep tg(0)   ' drop targets the shot needs down (spec shots targets_down)
					If Left(tg(0), 6) = "dwell:" Then ATTrackStart tg(0), 20 : atBallSince = s + 17   ' left alone 20 s: does it ever leave (TRAPPED check)
					If Not atFlip And atPhys = "" Then atProbe = s + 1.5
				End If
				' where the placed ball is 1.5 s later (shots: did it go round the orbit, or fall into the shooter lane)
				If atProbe > 0 And s > atProbe Then atProbe = 0 : ATLog "probe: ball at " & CInt(b(a).X) & "," & CInt(b(a).Y)
			Else
				If atDropOn Then ATDropCheck b, s   ' a suite drop that fell into a lock leaves the table empty (rs1-trial: 520,100 -> back door, sw 48)
				If atBallSince >= 0 Then ATLog "no ball on the table" : atBallSince = -1 : atNoBallSince = s
				If atFlip Then atFlip = False : ATBat atFlipSide, False   ' drained during a flipper shot
				If atPhys <> "" Then ATPhysLog Replace(Mid(atPhys, 6), ":", " ") & " result=noball" : ATPhysEnd
				' the lock just let its ball go: the table is empty for one more moment, and the time counts from here (house-final2: START 0.03 s
				' after the house let go, in the middle of the game)
				If BldLockedBalls > 0 Then
					atLockHeld = True
				ElseIf atLockHeld Then
					atLockHeld = False : atNoBallSince = s
				End If
				' game over (no ball for 15 s; 40 s with a ball in a lock: a haunt's intro held the house ball 16 s, r111hs lit2): coin up and start another, so the sweep goes on where it stopped
				If atNoBallSince > 0 And s - atNoBallSince > IIf(BldLockedBalls > 0, 40, 15) Then ATLog "no ball for " & Round(s - atNoBallSince) & " s: new game" : ATNewGame
			End If
			If s - atLastLog > 10 Then
				atLastLog = s
				If UBound(b) >= 0 Then ATLog "alive, balls " & (UBound(b) + 1) & ", ball 1 at " & CInt(b(0).X) & "," & CInt(b(0).Y) Else ATLog "alive, no ball"
			End If
	End Select
End Sub
' ---- end AUTOTEST ----
