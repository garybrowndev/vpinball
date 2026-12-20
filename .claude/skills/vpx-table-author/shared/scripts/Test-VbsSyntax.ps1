# Compile-check a table script with Windows Script Host, without running any of it.
# VBScript compiles the whole file before the first statement runs, so a WScript.Quit placed straight after
# Option Explicit reports every syntax error and executes nothing. It cannot see run-time errors
# (undefined names, VPX objects): those show in vpinball.log on the first load.
# Usage: pwsh -File Test-VbsSyntax.ps1 -Path <script.vbs>
#   Also: every top-level Sub/Function the table defines that a system script (core.vbs, controller.vbs, spike2.vbs)
#   defines too is reported. The system scripts load later through ExecuteGlobal, so theirs wins silently:
#   a table's Sub SolAutoPlunger(e) was replaced by core.vbs's SolAutoPlunger(p, e) (2026-12-20, "Wrong number of
#   arguments or invalid property assignment: 'SolAutoPlunger'").
param(
   [Parameter(Mandatory)][string]$Path,
   [string[]]$SystemScripts = @('F:\Spike2\builder\vpx-pinned\scripts\core.vbs', 'F:\Spike2\builder\vpx-pinned\scripts\controller.vbs', 'F:\Spike2\builder\elvira\vpmu\spike2.vbs')
)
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
if ($clash) { "$clash name clash(es): rename the table's procedures (the builder prefixes its own with Bld)"; if ($code -eq 0) { $code = 2 } }
exit $code
