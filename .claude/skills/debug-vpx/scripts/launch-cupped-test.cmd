@echo off
REM Unattended cupped-inserts test: Black Pyramid under cdb with a private settings file, then an input driver.
REM Run on the cabinet via:  paexec \\virtualpin -d -i 1 cmd /c C:\Dumps\launch-cupped-test.cmd
REM -Ini points at C:\Dumps\cupped-test.ini (a copy of the live ini with the feature switched on), so Gary's real
REM VPinballX.ini is never written. Same cdb flags as launch-bp-cdb.cmd (no -g: it would disarm the sxe filters).
cd /d "C:\Visual Pinball\debug"
REM /min: cdb's console otherwise opens on top and keeps keyboard focus, so the driver's keys never reach VPX
start "" /min "C:\tools\Debuggers\x64\cdb.exe" -G -lines -y "SRV*C:\symcache*https://msdl.microsoft.com/download/symbols;C:\Visual Pinball\debug" -logo C:\Dumps\cupped-cdb.log -c "sxe av; sxe c0000005; sxe sov; sxe c0000094; g" "C:\Visual Pinball\debug\VPinballX_BGFX64.exe" -Ini C:\Dumps\cupped-test.ini -Play "D:\OneDrive\machine backups\virtualpin\Emulation\Visual Pinball\tables\Black Pyramid (Bally 1984) v600.vpx"
REM Hidden, or its console window lands on the playfield TV and takes keyboard focus from VPX
powershell -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File C:\Dumps\cupped-drive.ps1
