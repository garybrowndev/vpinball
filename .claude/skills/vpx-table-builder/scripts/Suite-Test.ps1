# The pre-install suite, run before every cabinet install (Gary, 2026-12-21: "a basic test to ensure every shot is
# hittable, and feeds back to expected places ... you also drop a ball everywhere on the playfield and let it go and make
# sure it makes it to a drain or kicker or whatever. This is the test you do before install").
#   pwsh -File Suite-Test.ps1 -Title ehoh -Rev r84 [-Copies 6 | -Cabinet 3 -Server 1] [-Tag suite1]
# -Rev is an AUTOTEST build (Build-Table.ps1 -AutoTest) made with this harness (its script has BldSuite).
# It runs, spread over every free test slot (Play-Test.ps1 -Copies N -Machine auto -Suite: free cabinet slots first, then
# SERVER's; each copy takes whole shots, split by item name, and quits when its list is done):
#   1. the shot map (spec suite.shots): per shot, a ball cradled on its flipper, fired at a % down the bat; each try's
#      path says early or late, the search finds both edges of the window that makes the shot, then `repeat` shots at the
#      window's middle must each close the shot's switches in order and end where it says;
#   2. the drop sweep (spec suite.drop): a ball let go at every reachable grid point must find a way out (drain, kicker or
#      lock, shooter lane, inlanes or flippers) within limit_s.
# A spec without suite.shots (a first playable, milestone 1) has no shot map: copy 0 starts with the basic check instead
#   (templates/autotest-basic.vbs): the game serves a ball, plunger, every flipper from its button, every drain, the next ball,
#   the auto plunger's coil, no ball lost. For an install all of it has to pass (Test-SuiteGate.ps1).
# Gary's budget: the whole suite in 30 min (-Seconds caps each copy). Writes build\<Rev>\<Tag>\suite\report.md,
# report.json, aim_<shot>.png, drops.png. Exit 1 on any failure (failures do not block an install: Install-Cabinet names
# the report and lists them as known-bad). Run it with run_in_background.
param(
   [Parameter(Mandatory)][string]$Title,   # folder under titles/, or the full path of a title folder anywhere
   [Parameter(Mandatory)][string]$Rev,
   [int]$Copies = 6,              # 3 SERVER + 3 cabinet slots (2026-12-21); Play-Test takes what is free and waits for the rest
   [int]$Cabinet = 0,             # instead of -Copies: exactly this many on the cabinet (copy 0, with the plunges, is one of them)
   [int]$Server = 0,              #   and this many on SERVER, e.g. -Cabinet 3 -Server 1 while SERVER is busy with other work. -Server 1 alone: only for a spec without a shot list (its basic check needs no exact plunge: 10 of 10 there, 2026-12-22)
   [string]$Tag = "suite-$(Get-Date -Format HHmm)",
   [int]$Seconds = 1800,          # cap per copy; a copy quits as soon as its items are done
   [string]$Work = 'F:\Spike2\builder'
)
$ErrorActionPreference = 'Stop'
$skill = Split-Path $PSScriptRoot -Parent
$s = Get-Content (Join-Path $([IO.Path]::IsPathRooted($Title) ? $Title : (Join-Path $skill "titles\$Title")) 'spec.json') -Raw | ConvertFrom-Json
$out = Join-Path $Work "$($s.table.work_folder)\build\$Rev"
$vpx = Get-ChildItem $out -Filter '*AUTOTEST.vpx' -ErrorAction Stop | Select-Object -First 1
if (-not $vpx) { throw "no AUTOTEST .vpx in ${out}: build one with Build-Table.ps1 -AutoTest" }
if (-not (Select-String -Path (Join-Path $out 'pack\script.vbs') -Pattern '^Function BldSuite' -Quiet)) { throw "$Rev was built without the suite harness (no BldSuite): rebuild it" }
# no more copies than shots + drop points: each copy takes whole item names
$n = @((Get-Content (Join-Path $out 'test-items.json') -Raw | ConvertFrom-Json).items.PSObject.Properties.Name | Where-Object { $_ -match '^(aim|drop):' }).Count
$basic = @((Get-Content (Join-Path $out 'test-items.json') -Raw | ConvertFrom-Json).items.PSObject.Properties.Name | Where-Object { $_ -like 'basic:*' }).Count
if ($basic) { "no shot list in this spec yet: copy 0 starts with the basic check ($basic items)"; $n = [Math]::Max($n, 1) }
if (-not $n) { throw "no suite items in $Rev (spec suite.shots / suite.drop)" }
$Copies = [Math]::Min($Copies, $n)
$where = @('-Copies', $Copies, '-Machine', 'auto')
if ($Cabinet -or $Server) {
   if (-not $Cabinet -and -not $basic) { throw 'the plunges need the cabinet: -Cabinet 1 or more (SERVER runs the game too slowly for them)' }
   if ($Cabinet + $Server -gt $n) { throw "only $n items to share" }
   $Copies = $Cabinet + $Server; $where = @('-CabinetRuns', $Cabinet, '-Runs', $Server)
}
"$(Get-Date -Format HH:mm:ss) suite on $Rev ($n items), up to $Copies copies, tag $Tag"
& pwsh -NoProfile -File (Join-Path $PSScriptRoot 'Play-Test.ps1') -Title $Title -Rev $Rev @where -Tag $Tag -Seconds $Seconds -Work $Work -Suite
$code = $LASTEXITCODE
"report: $(Join-Path $out "$Tag\suite\report.md") (exit $code)"
exit $code
