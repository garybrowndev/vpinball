@echo off
REM Black Pyramid under cdb with a given private settings file, for screenshot runs via cab-keys.ps1.
REM Run on the cabinet via:  paexec \\virtualpin -d -i 1 cmd /c C:\Dumps\launch-cupped-shot.cmd C:\Dumps\cupped-shot-1.ini
REM The settings file is a copy of the live ini (see cupped-test.ini), so Gary's real VPinballX.ini is never written.
REM Runs the _BH exe name so JoyToKey loads the VPX profile (it matches by exe name). No -g: it would disarm the sxe filters.
cd /d "C:\Visual Pinball\debug"
start "" /min "C:\tools\Debuggers\x64\cdb.exe" -G -lines -y "SRV*C:\symcache*https://msdl.microsoft.com/download/symbols;C:\Visual Pinball\debug" -logo C:\Dumps\cupped-cdb.log -c "sxe av; sxe c0000005; sxe sov; sxe c0000094; g" "C:\Visual Pinball\debug\VPinballX_BGFX64_BH.exe" -Ini %1 -Play "D:\OneDrive\machine backups\virtualpin\Emulation\Visual Pinball\tables\Black Pyramid (Bally 1984) v600.vpx"
