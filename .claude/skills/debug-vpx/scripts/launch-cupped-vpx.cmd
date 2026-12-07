@echo off
REM Black Pyramid under cdb with the private cupped-test.ini, and no input driver: for UI checks via cab-keys.ps1.
REM Run on the cabinet via:  paexec \\virtualpin -d -i 1 cmd /c C:\Dumps\launch-cupped-vpx.cmd
cd /d "C:\Visual Pinball\debug"
start "" /min "C:\tools\Debuggers\x64\cdb.exe" -G -lines -y "SRV*C:\symcache*https://msdl.microsoft.com/download/symbols;C:\Visual Pinball\debug" -logo C:\Dumps\cupped-cdb.log -c "sxe av; sxe c0000005; sxe sov; sxe c0000094; g" "C:\Visual Pinball\debug\VPinballX_BGFX64.exe" -Ini C:\Dumps\cupped-test.ini -Play "D:\OneDrive\machine backups\virtualpin\Emulation\Visual Pinball\tables\Black Pyramid (Bally 1984) v600.vpx"
