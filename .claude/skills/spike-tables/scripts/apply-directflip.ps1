param([Parameter(Mandatory)][string]$File)
# Direct-flip patch for a vpmu-patcher (map-converted) table script (the sibling <table>.vbs).
# While the ROM says the game is on (GameOnSolenoid), the LOWER flipper buttons move the flippers themselves and the ROM's
# lower flipper coils are ignored. Removes the emulated ROM's switch-to-coil delay (Munsters 1.05, 2026-12-19:
# 17 of 210 flips 10-16 ms late before, 0 of 174 after). Game off (attract, tilt): the ROM drives them as before.
# Only for scripts that have SolCallback(GameOnSolenoid) = "vpmNudge.SolGameOn" and the patcher's
# "If KeyCode = LeftFlipperKey Then Controller.Switch(9) = True" key lines. Idempotent. Writes <file>.pre-directflip.
# Reads and writes Latin-1 so every byte survives (an ASCII write once turned 14 non-ASCII bytes into '?').
$ErrorActionPreference = 'Stop'
$enc = [System.Text.Encoding]::Latin1; $t = [IO.File]::ReadAllText($File, $enc)
if ($t -match 'PadGameOnState') { return "already patched: $File" }
$L = [regex]::Match($t, 'SolCallback\(sLLFlipper\) = "(\w+)"').Groups[1].Value
$R = [regex]::Match($t, 'SolCallback\(sLRFlipper\) = "(\w+)"').Groups[1].Value
if (-not $L -or -not $R) { throw "no flipper callbacks in $File" }
function Sub-One([string]$s, [string]$pattern, [string]$repl) {
   $m = [regex]::Matches($s, $pattern)
   if ($m.Count -ne 1) { throw "pattern matched $($m.Count) times: $pattern" }
   [regex]::Replace($s, $pattern, $repl)
}
$t = Sub-One $t '(If KeyCode = LeftFlipperKey Then Controller\.Switch\(9\) = True)(\r?\n)' ('$1 : If PadGameOnState Then PadLFlipDirect True   '' direct flip$2')
$t = Sub-One $t '(If KeyCode = RightFlipperKey Then Controller\.Switch\(10\) = True)(\r?\n)' ('$1 : If PadGameOnState Then PadRFlipDirect True$2')
$t = Sub-One $t '(If KeyCode = LeftFlipperKey Then Controller\.Switch\(9\) = False)(\r?\n)' ('$1 : If PadGameOnState Then PadLFlipDirect False   '' direct flip$2')
$t = Sub-One $t '(If KeyCode = RightFlipperKey Then Controller\.Switch\(10\) = False)(\r?\n)' ('$1 : If PadGameOnState Then PadRFlipDirect False$2')
$t = Sub-One $t ('SolCallback\(sLLFlipper\) = "' + $L + '"') 'SolCallback(sLLFlipper) = "PadLFlipSol"'
$t = Sub-One $t ('SolCallback\(sLRFlipper\) = "' + $R + '"') 'SolCallback(sLRFlipper) = "PadRFlipSol"'
$t = Sub-One $t 'SolCallback\(GameOnSolenoid\) = "vpmNudge\.SolGameOn"' 'SolCallback(GameOnSolenoid) = "PadGameOn"'
$stamp = Get-Date -Format 'yyyy-MM-dd'
$block = @"

' $stamp direct flip (spike-tables skill, apply-directflip.ps1): while the ROM says the game is on (GameOnSolenoid),
' the lower flipper buttons move the flippers themselves and the ROM's lower flipper coils are ignored; this removes the
' emulated ROM's switch-to-coil delay. Game off (attract, tilt): the ROM drives them as before.
' Original coil handlers: $L / $R. Backup: .vbs.pre-directflip
Dim PadGameOnState : PadGameOnState = False
Sub PadGameOn(e)
	PadGameOnState = CBool(e)
	vpmNudge.SolGameOn e
	If Not PadGameOnState Then Call $L(False) : Call $R(False)
End Sub
Sub PadLFlipDirect(e) : Call $L(e) : End Sub
Sub PadRFlipDirect(e) : Call $R(e) : End Sub
Sub PadLFlipSol(e) : If Not PadGameOnState Then Call $L(e)
End Sub
Sub PadRFlipSol(e) : If Not PadGameOnState Then Call $R(e)
End Sub
"@
$t = $t.TrimEnd() + "`r`n" + $block
Copy-Item -LiteralPath $File "$File.pre-directflip" -Force
[IO.File]::WriteAllText($File, $t, $enc)
"patched ($L / $R): $File"
