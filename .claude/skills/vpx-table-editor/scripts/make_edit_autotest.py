"""Make a TEST copy of an EDIT table's script that plays itself on SERVER and proves each edit reaches the game.

  python -I make_edit_autotest.py <EDIT.vbs> <tests.json> <out AUTOTEST.vbs>

What the added block does (it never ships: AUTOTEST copies stay on SERVER):
- a self-rescheduling vpmTimer callback (no timer part needed, so the .vpx is untouched): after boot it pulses the coin
  switch, holds START, then whenever a ball is on the table it moves that ball onto the next placement
  (x, y, z, velocity) every `period` seconds, for `rounds` rounds; with no ball for 20 s it coins up and starts again;
- a trace line `AT <t>s <Sub name>` at the top of every Sub named in "trace", so the log says which part the ball hit;
- the game's own side comes from VPMU's `switch closures:` lines (Read-VpmuSwitches.ps1).
Trace lines go to `trace_file` (default F:\\Spike2\\editor\\test\\autotest-trace.log, appended to: delete it before a run, and give
parallel runs one each). They also go through Debug.Print, but VPX skips that for locked tables.

tests.json:
{ "hook": "Sub Table1_Init",             # a Sub that runs once at start; ATBoot is called at its top
  "coin_switch": 76, "start_switch": 73, "boot_seconds": 15, "period": 4, "rounds": 3,
  "trace": ["ShieldSpinner_Spin", "sw33_Hit"],
  "captive_balls": 0,                    # balls the table keeps for itself (captive balls), created before the first served one
  "inject": [ {"find": "exact text", "replace": "exact text + a probe"} ],   # test-only probes; each find must occur once, \\r\\n for line ends
  "placements": [ {"name": "shield spinner", "x": 700, "y": 1190, "z": 25, "vx": 2, "vy": -25, "expect": "ShieldSpinner_Spin, sw 37"} ] }
z is the ball centre: surface height + 25 (ball radius). On a ramp, interpolate the ramp's height along its length.
"""
import json, re, sys


def main():
    src, spec_path, out = sys.argv[1:4]
    with open(src, "rb") as f:
        text = f.read().decode("latin-1")
    nl = "\r\n" if "\r\n" in text else "\n"
    with open(spec_path, encoding="utf-8") as f:
        t = json.load(f)

    # 1. trace each named Sub (exactly one definition each)
    for name in t.get("trace", []):
        pat = re.compile(r"(?im)^([ \t]*Sub[ \t]+" + re.escape(name) + r"\b(?:[ \t]*\([^)\r\n]*\))?)")
        hits = pat.findall(text)
        if len(hits) != 1:
            raise SystemExit(f"trace: expected 1 'Sub {name}', found {len(hits)}")
        text = pat.sub(lambda m: m.group(1) + f' : ATLog "{name}"', text, count=1)

    # 1b. test-only probes
    for j in t.get("inject", []):
        if text.count(j["find"]) != 1:
            raise SystemExit(f"inject: expected 1 match, found {text.count(j['find'])}: {j['find'][:60]!r}")
        text = text.replace(j["find"], j["replace"])

    # 2. boot hook
    hook = t.get("hook", "Sub Table1_Init")
    pat = re.compile(r"(?im)^([ \t]*" + re.escape(hook) + r"\b(?:[ \t]*\([^)\r\n]*\))?)")
    if len(pat.findall(text)) != 1:
        raise SystemExit(f"hook: expected one '{hook}'")
    text = pat.sub(lambda m: m.group(1) + " : ATBoot", text, count=1)

    # 3. the harness
    rows = ", ".join(
        'Array("{name}", {x}, {y}, {z}, {vx}, {vy})'.format(**{**p, "z": p.get("z", 25)}) for p in t["placements"])
    boot = t.get("boot_seconds", 15)
    cap = int(t.get("captive_balls", 0))
    trace = t.get("trace_file", r"F:\Spike2\editor\test\autotest-trace.log")   # appended to; delete it before a run
    block = f"""
' ---- EDIT AUTOTEST (vpx-table-editor make_edit_autotest.py): TEST COPIES ONLY, never ship ----
Dim atT0, atStep, atI, atRound, atLast, atNoBall, atTests, atFso
' Trace to a file of its own: Debug.Print is skipped for locked tables (most community tables are), and the log
' of a shared preferences folder can be overwritten by another session's run.
Sub ATLog(m)
	Dim line, f : line = "AT " & FormatNumber((GameTime - atT0) / 1000, 1) & "s " & m
	Debug.Print line
	On Error Resume Next
	If IsEmpty(atFso) Then Set atFso = CreateObject("Scripting.FileSystemObject")
	Set f = atFso.OpenTextFile("{trace}", 8, True)
	f.WriteLine Now & " " & line : f.Close
	On Error Goto 0
End Sub
Sub ATBoot
	atT0 = GameTime : atStep = 0 : atI = 0 : atRound = 0 : atLast = 0 : atNoBall = 0
	atTests = Array({rows})
	ATLog "boot, " & (UBound(atTests) + 1) & " placements x {t.get('rounds', 3)} rounds"
	vpmTimer.AddTimer 100, "ATTick'"
End Sub
Sub ATTick
	On Error Resume Next
	Dim s, b, p, i : s = (GameTime - atT0) / 1000
	Select Case atStep
		Case 0
			If s > {boot} Then
				For i = 0 To 3 : vpmTimer.AddTimer 300 * i + 10, "vpmTimer.PulseSw {t.get('coin_switch', 76)}'" : Next
				ATLog "coins" : atStep = 1
			End If
		Case 1
			If s > {boot} + 4 Then Controller.Switch({t.get('start_switch', 73)}) = True : atStep = 2
		Case 2
			If s > {boot} + 4.4 Then Controller.Switch({t.get('start_switch', 73)}) = False : ATLog "start" : atStep = 3 : atLast = s
		Case 3
			b = GetBalls
			If UBound(b) >= {cap} Then
				atNoBall = 0
				If s - atLast > {t.get('period', 4)} Then
					If atRound >= {t.get('rounds', 3)} Then
						ATLog "done" : atStep = 4
					Else
						p = atTests(atI)
						b({cap}).X = p(1) : b({cap}).Y = p(2) : b({cap}).Z = p(3) : b({cap}).VelX = p(4) : b({cap}).VelY = p(5) : b({cap}).VelZ = 0
						ATLog "place " & p(0) & " (round " & (atRound + 1) & ")"
						atI = atI + 1 : If atI > UBound(atTests) Then atI = 0 : atRound = atRound + 1
						atLast = s
					End If
				End If
			Else
				atLast = s   ' a new ball gets a full period first: taken before it reached the shooter-lane switch, the game searches for it
				If atNoBall = 0 Then atNoBall = s
				If s - atNoBall > 20 Then ATLog "no ball for 20 s: coin up and start" : atNoBall = 0 : atStep = 0 : atT0 = GameTime - {boot} * 1000
			End If
	End Select
	If Err Then ATLog "harness error: " & Err.Description : Err.Clear
	If atStep < 4 Then vpmTimer.AddTimer 100, "ATTick'"
End Sub
' ---- end EDIT AUTOTEST ----
"""
    text = text.rstrip("\r\n") + nl + block.replace("\n", nl)
    with open(out, "wb") as f:
        f.write(text.encode("latin-1"))
    print(f"wrote {out}: {len(t.get('trace', []))} traced subs, {len(t['placements'])} placements")


if __name__ == "__main__":
    main()
