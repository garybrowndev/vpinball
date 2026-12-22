# Compile-check a table script with Windows Script Host, without running any of it.
# VBScript compiles the whole file before the first statement runs, so a WScript.Quit placed straight after
# Option Explicit reports every syntax error and executes nothing. It cannot see run-time errors
# (undefined names, VPX objects): those show in vpinball.log on the first load.
# Usage: pwsh -File Test-VbsSyntax.ps1 -Path <script.vbs>
#   Also: every top-level Sub/Function the table defines that a system script (core.vbs, controller.vbs, spike2.vbs)
#   defines too is reported. The system scripts load later through ExecuteGlobal, so theirs wins silently:
#   a table's Sub SolAutoPlunger(e) was replaced by core.vbs's SolAutoPlunger(p, e) (2026-12-20, "Wrong number of
#   arguments or invalid property assignment: 'SolAutoPlunger'").
#   And every script-level name that hides a VBScript built-in (Dim atN hides Atn), which the compile cannot see.
#   Exit 2 for either. Exit 3 = there is no such file.
param(
   [Parameter(Mandatory)][string]$Path,
   [string[]]$SystemScripts = @('F:\Spike2\builder\vpx-pinned\scripts\core.vbs', 'F:\Spike2\builder\vpx-pinned\scripts\controller.vbs', 'F:\Spike2\builder\elvira\vpmu\spike2.vbs')
)
if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { "SYNTAX NOT CHECKED: no such file: $Path"; exit 3 }   # it used to say "syntax ok" (2026-12-21)
function Get-TopLevelProcs([string]$file) {
   $inClass = $false
   foreach ($line in Get-Content $file) {
      if ($line -match '^\s*(Public\s+|Private\s+)?Class\s+\w+') { $inClass = $true; continue }
      if ($line -match '^\s*End\s+Class') { $inClass = $false; continue }
      if (-not $inClass -and $line -match '^\s*(Public\s+|Private\s+)?(Sub|Function)\s+(\w+)') { $Matches[3].ToLower() }
   }
}
$mine = @(Get-TopLevelProcs $Path)
$clash = 0
foreach ($sys in $SystemScripts) {
   if (-not (Test-Path $sys)) { "skip clash check (not found): $sys"; continue }
   $theirs = @(Get-TopLevelProcs $sys)
   foreach ($n in ($mine | Where-Object { $theirs -contains $_ } | Sort-Object -Unique)) { "NAME CLASH: $n is also defined in $(Split-Path $sys -Leaf)"; $clash++ }
}
# Script-level names that hide a VBScript built-in. Names ignore letter case, and a script-level Dim (even inside an If
# at top level) wins over the built-in for the whole script: the autotest's "Dim atN" made VPW's "PI = 4 * Atn(1)" index
# an Empty variable, "Type mismatch" at load (2026-12-21, Elvira r81). The engine itself is the list: in a clean script
# with Option Explicit Eval of an unknown name gives Empty with no error; a built-in
# function raises (it wants arguments) or has a value (Now, Timer, Rnd), a built-in constant has a value (vbCrLf).
function Get-TopLevelNames([string]$file) {
   $depth = 0
   foreach ($line in Get-Content $file) {
      $code = ($line -replace '"[^"]*"', '""') -replace "'.*$", ''
      if ($code -match '^\s*(Public\s+|Private\s+)?(Class|Sub|Function|Property\s+\w+)\s+(\w+)') {
         if ($Matches[2] -ne 'Class') { $Matches[3] }
         if ($code -notmatch '\bEnd\s+(Class|Sub|Function|Property)\b') { $depth++ }   # a one-line Sub X(): ...: End Sub
         continue
      }
      if ($code -match '^\s*End\s+(Class|Sub|Function|Property)\b') { $depth--; continue }
      if ($depth -gt 0) { continue }
      foreach ($stmt in $code -split ':') {
         if ($stmt -match '^\s*(Dim|Public|Private|ReDim(\s+Preserve)?|Const)\s+(.+)$') {
            foreach ($part in ($Matches[3] -replace '\([^)]*\)', '') -split ',') { if ($part -match '^\s*([A-Za-z]\w*)') { $Matches[1] } }   # not "_" (line continuation)
         }
      }
   }
}
$names = @(Get-TopLevelNames $Path | ForEach-Object { $_.ToLower() } | Sort-Object -Unique)
$probe = "Option Explicit`r`nDim n, e`r`nFor Each n In Split(WScript.Arguments(0), "","")`r`n On Error Resume Next`r`n e = Eval(""IsEmpty("" & n & "")"")`r`n If Err.Number <> 0 Then`r`n  WScript.Echo n`r`n ElseIf Not e Then`r`n  WScript.Echo n`r`n End If`r`n Err.Clear`r`n On Error Goto 0`r`nNext`r`n"
$probeFile = Join-Path ([IO.Path]::GetTempPath()) ("vbs-builtin-" + [Guid]::NewGuid().ToString('N') + '.vbs')
[IO.File]::WriteAllText($probeFile, $probe, [Text.Encoding]::Unicode)
$shadow = @()
for ($i = 0; $i -lt $names.Count; $i += 200) {   # one argument per call stays well under the command-line limit
   $shadow += @(& cscript.exe //nologo $probeFile (($names[$i..([math]::Min($i + 199, $names.Count - 1))]) -join ',') 2>&1 | Where-Object { $_ })
}
Remove-Item $probeFile
foreach ($n in $shadow) { "BUILT-IN HIDDEN: the script declares '$n' at script level, the name of a VBScript built-in (letter case does not matter): rename it, or declare it inside a Sub"; $clash++ }
$src = Get-Content $Path -Raw
$tmp = Join-Path ([IO.Path]::GetTempPath()) ("vbs-syntax-" + [Guid]::NewGuid().ToString('N') + '.vbs')
if ($src -match '(?im)^\s*Option\s+Explicit\s*$') {
   $src = [regex]::Replace($src, '(?im)^(\s*Option\s+Explicit\s*)$', "`$1`r`nWScript.Quit 0", 1)
} else {
   $src = "WScript.Quit 0`r`n" + $src
}
[IO.File]::WriteAllText($tmp, $src, [Text.Encoding]::Unicode)   # UTF-16 LE: cscript reads it with no code-page guess
$out = & cscript.exe //nologo $tmp 2>&1
$code = $LASTEXITCODE
$out | Where-Object { $_ } | ForEach-Object { "cscript: $_" }
Remove-Item $tmp
if ($code -eq 0) { "syntax ok: $Path" } else { "SYNTAX ERROR (exit $code): $Path" }
if ($clash) { "$clash name clash(es): rename the table's names (the builder prefixes its own with Bld)";if ($code -eq 0) { $code = 2 } }
exit $code
