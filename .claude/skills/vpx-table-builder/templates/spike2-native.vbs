' Stern SPIKE 2 table on VPMU, native start (VPMU README "Making a table"): no vpmu-patcher, no map.
' Numbers are the factory manual's (Switch / Driver / Light Reference). spike2.vbs, which the plugin adds when the
' game is named, sets the cabinet switches (swStartButton, swCoin1 ...) from cGameName: never declare them here.
' Built by the vpx-table-builder skill. Personal use only.
Option Explicit
Randomize

Const cGameName = "%ROM%"
Const B2ScGameName = "%B2S%"
Const Spike2UseVPMU = True
Const UseVPMModSol = 2       ' lamps and coils as levels (0..1)
Const UseSolenoids = 1       ' plain solenoid callbacks: the flippers follow the machine's flipper coils (48/46)
Const UseLamps = 1           ' core.vbs sets Lights(n).State to lamp n's level (the builder fills Lights())
Const UseSync = 0
Const HandleMech = 0
Const SSolenoidOn = ""
Const SSolenoidOff = ""
Const SCoin = ""

On Error Resume Next
ExecuteGlobal GetTextFile("controller.vbs")
If Err Then MsgBox "You need the controller.vbs in order to run this table, available in the vp10 package"
On Error Goto 0

Set Controller = CreateObject("VPMU.Controller") : Controller.GameName = cGameName   ' adds spike2.vbs

Dim bsTrough, plungerIM

SolCallback(sLLFlipper) = "BldSolLFlipper"
SolCallback(sLRFlipper) = "BldSolRFlipper"
SolCallback(GameOnSolenoid) = "vpmNudge.SolGameOn"

Sub Table1_Init
	vpmInit Me
	On Error Resume Next
	With Controller
		.GameName = cGameName
		.SolMask(2) = 2
		Err.Clear
		.Run GetPlayerHWnd
		If Err Then MsgBox "Can't start " & cGameName & ": " & Err.Description
	End With
	On Error Goto 0
	PinMAMETimer.Interval = PinMAMEInterval
	PinMAMETimer.Enabled = True
	vpmNudge.TiltSwitch = swTilt
	vpmNudge.Sensitivity = 1
	BuilderInit
	vpmNudge.SolGameOn False
	vpmTimer.AddTimer 2000, "BldTroughAgain '"
End Sub

Sub Table1_Exit
	On Error Resume Next
	Controller.Stop
End Sub
Sub Table1_Paused : Controller.Pause = 1 : End Sub
Sub Table1_UnPaused : Controller.Pause = 0 : End Sub

Sub Table1_KeyDown(ByVal KeyCode)
	If KeyCode = LockBarKey Then Controller.Switch(swLaunch) = True   ' Lockdown Button: launches
	If KeyCode = PlungerKey Then BldPlungerKey True   ' the shooter (generated: a manual plunger if the table has one, else Launch)
	If KeyCode = MechanicalTilt Then vpmNudge.DoMechTilt
	If KeyCode = LeftTiltKey Then Nudge 90, 2
	If KeyCode = RightTiltKey Then Nudge 270, 2
	If KeyCode = CenterTiltKey Then Nudge 0, 2
	If vpmKeyDown(KeyCode) Then Exit Sub
End Sub

Sub Table1_KeyUp(ByVal KeyCode)
	If KeyCode = LockBarKey Then Controller.Switch(swLaunch) = False
	If KeyCode = PlungerKey Then BldPlungerKey False
	If vpmKeyUp(KeyCode) Then Exit Sub
End Sub

'#BEGIN GENERATED
'#GENERATED
'#END GENERATED
