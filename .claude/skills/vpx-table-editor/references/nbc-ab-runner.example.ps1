# A/B fps runs for NBC Godzilla Pro (vpx-table-editor, 2026-12-20). Attract mode, pm-audit.ps1, 30 s each.
# Before reusing it: hold Cabinet-Lock.ps1 around the whole series (this copy only checks for a running VPX), and count script
# errors in vpinball.log after each run. pm-audit doesn't, and the EDIT runs here had a failing or stubbed timer (lessons 20-21).
$ErrorActionPreference = 'Stop'
$repo = git rev-parse --show-toplevel   # run it from a checkout that has the skills
$audit = "$repo\.claude\skills\spike-tables\scripts\pm-audit.ps1"
$T = '\\virtualpin\d$\OneDrive\machine backups\virtualpin\Emulation\Visual Pinball\Tables'
$N = "$T\pinmame\nvram"
$le = 'Godzilla (Stern 2021) limited edition 2.6 VPMU'
$nbc = 'Godzilla Pro (Stern 2021) Nightmare Before Christmas 1.0.2 VPMU'
$V = 'F:\Spike2\editor\godzilla-nbc\variants'
$c = New-CimSession -ComputerName virtualpin -SessionOption (New-CimSessionOption -Protocol Dcom)
if (Get-CimInstance -CimSession $c Win32_Process | Where-Object Name -match 'VPinball') { throw 'VPX is running: not starting' }
$stamp = 'pre-nbc-ab-20261220'
foreach ($nv in 'godzilla_117h.nv', 'godzilla_117.nv') { Copy-Item "$N\$nv" "$N\$nv.$stamp" -Force; "backup $nv" }
function Set-EditVbs($f) { Copy-Item "$V\$f" "$T\$nbc EDIT.vbs" -Force; "EDIT.vbs <- $f" }
# Before EVERY launch: another session or Gary may have started VPX since the last run (2026-12-20: the builder session
# launched Elvira 13 s after this script's first launch). A launch would kill theirs; stop instead.
function Invoke-Run($table, $label) {
   if (Get-CimInstance -CimSession $c Win32_Process | Where-Object Name -match 'VPinball') { throw "VPX is running before '$label': stopping, nothing launched" }
   & $audit -Table $table -Label $label
}
Invoke-Run $le 'le-baseline'
Invoke-Run $nbc 'nbc-orig'
Set-EditVbs 'insert.vbs'; Invoke-Run "$nbc EDIT" 'nbc-edit-insert'
Set-EditVbs 'full.vbs'; Invoke-Run "$nbc EDIT" 'nbc-edit-full'
Set-EditVbs 'diag.vbs'; Invoke-Run "$nbc EDIT" 'nbc-edit-diag-notimers'
Set-EditVbs 'full.vbs'
Start-Sleep 3
if (Get-CimInstance -CimSession $c Win32_Process | Where-Object Name -match 'VPinball') { 'WARNING: VPX still running, NVRAM not restored' } else {
   foreach ($nv in 'godzilla_117h.nv', 'godzilla_117.nv') { Copy-Item "$N\$nv.$stamp" "$N\$nv" -Force; "restored $nv match=$((Get-FileHash "$N\$nv").Hash -eq (Get-FileHash "$N\$nv.$stamp").Hash)" }
}
'done'
