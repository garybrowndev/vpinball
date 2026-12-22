# Elvira's House of Horrors: how the game should play

Written 2026-12-21 for the build and its tests. Our ROM is code 1.13.0 (`ehoh_113h`). Everything here is in our own words.
Source marks like [R2] are listed at the end. **Trust** says how sure a line is:

- **A**: Stern itself (the readme in our ROM set, the feature matrix, the manual), the designers on the reveal stream, or the ROM's own behaviour in our logs.
- **B**: two or more independent players or guides, or one that shows the shot while saying it.
- **C**: one source, spoken once or unclear.
- **I**: our inference from the above. Test it, don't quote it.

"Gary" = Gary's own words, from `README.md` or the suite's notes in `spec.json`.

## The layout in one paragraph

It is a fan layout with two flippers. The designer counts eight major shots [R4, A]: left orbit, left ramp, garage, house
stairs, cellar (under the raised stairs), right ramp, crypt, right orbit (that list of names is ours, I). The house shot in
the centre is the key shot: it starts every haunt and finishes nearly all of them [R1, R2, R6; A]. Both orbits meet at the top,
behind the house. The three pops sit top right, under two top lanes. The back door is a hole behind the house, on the path
between the two orbits [R1, R6, R7; B].

## 1. Expected switches per shot (the test list)

Switches are in the order the ball should close them. `→` is "then". Return = where the ball should come back.
"First" = what must have happened before, or the shot does something else.

| Shot (spec name) | From flipper | Switches, in order | First | Return | Trust, source |
|:--|:--|:--|:--|:--|:--|
| Left orbit, normal speed (`left orbit`) | Right | 32 → 63 or 64 → pops 65-67 | - | Out of the pops, right of the house, rolling down and left | B [R5], and **seen on video (V1)** |
| Left orbit, "just the right" speed | Right | 32 → 47 → 48, coil 18 | - | Out under the raised stairs, down the middle | B [R1, R5, R6], A [R2 v0.99] |
| Left orbit, all the way round | Right | 32 → 83 → 81 | - | Down the right loop toward the left flipper | Not seen in any source. Gary, 2026-12-21: go with the manual and the video. **Not a test (D1, settled)** |
| Right orbit (`right loop`), gate opened by the ROM | Left | 81 (many) → 83 → coil 19 → 32 | ROM opens the gate | Out of the left orbit lane, above the left flipper | B [R5], A (logs), Gary |
| Right orbit, gate shut | Left | 81 → 83 → 63 or 64 → pops | - | Out of the pops | I, from the gate's position; see D6 |
| Right orbit, too weak | Left | 81 → 81 (falls back) | - | Back down the right loop. The spinner still scores | B [R1] |
| Left ramp (`left ramp`) | Right; the left flipper can backhand it | 34 → 35 → 2 | Trunk not lit | Left inlane, left flipper | B [R5, R6], Gary |
| Left ramp into the trunk (`trunk ramp`) | same | 34 → 35 → 28 (second ball: 29) | 25, 26, 27, which hold coil 10 (lid) | Ball stays; a new ball is served | A [R2, R3], ROM probe |
| House, lit (`house`) | Right ~20% down the bat (ours); both can reach it | 43 → 54 (diverter UP, 52) → coil 15 | House lit. It is lit at game start [R7; R2 v0.89] | Rolls off to the **right**, over the left top lane (63), into the pops, then out right of the house | A for 43 → 54; exit **counted on video: 16 of 16 held balls, four machines (V5). D2, settled** |
| House, not lit, or during a haunt | same | 43 → (32) | Diverter DOWN (53) | Off the top to the **left**, down the left orbit to the left flipper | A [R4], B [R5, R8, R11], confirmed by Gary 2026-12-21 (**D3, settled**) |
| House, too weak | same | 43, no 54 | - | Rolls back down the stairs | A [R2 v0.87, v0.89], B [R14] |
| House haunt started from the back door | Any left orbit or plunge that falls in | 47 → 48, coil 18 | House lit; the display says "Back door sneak-in" | Out the **middle**, under the raised stairs. Not a house release | Seen on video twice (V6) |
| Cellar | same line as the house | 44 → 48 → coil 18 | Stairs UP (49), only when the mode lights the cellar | Out under the raised stairs, down the middle | A [R2 v0.90, v1.00], ROM probe |
| Trunk kick-out (coil 11, twice) | - | - | Second ball locked | Thrown **up and right**, about 50 degrees from straight up, across the front of the house to its right side: into the pops, or back down the middle | **Counted on video: 5 of 5, three machines (V7). D11, settled**; A [R4] |
| Garage, target up (`garage`) | Right; the left flipper makes it too | 38 | - | Straight back toward the flippers | B [R5, R6, R7] |
| Garage, target down | same | 39, then 40, then 41 | 38 hit | Ball stays; a new ball is served. Third ball: coil 13 fires once per ball, first about 8 s after the lock, then 2.6 s apart (r114gz); all three come out the left orbit | A [R2, R3], ROM probe, Gary |
| Right ramp (`right ramp`) | Left; the right flipper can backhand it | 71 → 5 | - | Right inlane, right flipper | B [R5], Gary (right flipper about 1 in 10); on video 9 of 9 from the left (V12) |
| Crypt, door shut (`crypt`) | Left forehand, or **right flipper backhand (safer)** | 76, no 86 | - | Bounces back. The hit counts | B [R5, R12], A [R3] |
| Crypt, door open | same | 76 → 86 → coil 17 → one of 25, 26, 27 | Enough door hits | Thrown across at the trunk targets | A [R3, R4], B [R5, R6] |
| Crypt, skull down | same | 76 | The ball went in once (79) | Bounces off the skull | A [R4], ROM probe |
| Trunk targets (`trunk t25`-`t27`, `left 3-bank`) | Right | 25, 26, 27 | - | Back to the playfield. "Definitely dangerous" to aim at [R5] | B |
| Hand of Fate targets (`right 3-bank`) | Left | 89, 90, 91 | - | Back to the playfield | B [R6, R7] |
| House gargoyles | Either | 45, 46 | - | Fast and hard to control, often toward the middle | B [R6] |
| Crypt gargoyles | Left | 74, 75 | - | same | B [R6] |
| For Sale target (`for sale target`; the game and players call it **Wild Market Value**) | Left | 68, then often the pops | - | Into the pops' entrance, right of the house. A narrow shot: see the README, "For Sale target, measured" | B [R5, R6]; [R5, 4:30]: a little wider than a normal standup, at 45 degrees, hit from the left flipper, matters little before the final mode |
| Trunk sneak-in (`TrunkMouth`; no suite shot, it can't be aimed) | none: a lucky bounce | 28 without 34 or 35 | - | Ball locked, counts as a trunk lock | A [R2 v0.95, v1.00], B [R1, R4-R7] |

### Plunges (the ROM opens the control gate, coil 19, on every plunge)

The game's programmer explained the order on the reveal stream: the gate is open by default, the top lanes need a careful
plunge, the back door a slightly harder one, and a full plunge comes all the way round [R4, 124:14-124:33; A]. Gary gives the
same order.

| Pull | Switches, in order | Return | Trust |
|:--|:--|:--|:--|
| Soft | 83 → 81 | Back down through the spinner to the flippers (the "short plunge" players choose on purpose) | Gary; B [R13, R14] |
| Careful | 83 → 63 or 64 → pops | Out of the pops. This is the top-lane skill shot | A [R1, R4] |
| A little harder | 83 → 47 → 48, coil 18 | Out under the raised stairs (the stairs are seen up on video, V4). This is the back-door skill shot | A [R1, R2, R4] |
| Full | 83 → 32 | Down the left orbit onto the playfield, may cross to the right bank 89-91 (C [R4, 91:12]) | A [R4], Gary |

**The gate and an auto launch.** In the ROM probe a relaunch by coil 2 did not open the gate; a player's plunge did. In our
play-test logs a game launch does get it, about 0.14 s after coil 2. So judge a launch by what the ROM did: gate opened →
47/48 or 32; gate shut → 63/64 and the pops.

## 2. What qualifies each device

| Device | What it takes | What the ROM then does | Trust |
|:--|:--|:--|:--|
| House (haunt) | Lit at game start. After a haunt, more house shots are needed each time | Diverter UP (52). Next house shot is held in 54 and the haunt starts | A [R2, R4], B [R12] |
| Cellar | Only some haunt stages light it, and the last wizard mode | Stairs go UP (49) | A [R2], B [R1] |
| Back door | Nothing: always open to a ball that falls in | 47 → 48. Lights a haunt, starts one, or gives one mode shot | A [R2], B [R1, R7] |
| Garage lock | First multiball: one hit on 38 lights all three locks. Second: one hit per lock. Third: two hits per lock | 38 stays down for the first; it is raised again for the later ones | B [R1]; A for the per-lock setting [R2 v0.90] |
| Garage multiballs | Three balls: Wild Women, then Add-a-Zombie, then Attic Attack | Coil 13 lets all three out | A [R2], B [R1] |
| Trunk | 25, 26, 27, any order | Coil 10 holds the lid open until a ball lands (28) | A [R2], ROM probe |
| Trunk multiball | Two locked balls | Coil 11, once per ball, about 1.3 s apart on video | A, ROM probe; V7 |
| Crypt door | 1 hit, plus 1 for each Deadhead already beaten | Door opens (77) | B [R1], ROM probe |
| Crypt skull | 3 hits, plus 2 for each Deadhead already beaten | Skull (79), then open again (77) | B [R1], ROM probe |
| Beating a Deadhead | Ball back in the crypt; the player fires coil 17 with the action button (100) and must hit the flashing trunk targets. Misses are limited; after that it counts anyway | Coil 17 waits for the button | A [R2 v0.96] |
| Hand of Fate (left outlane, 1) | 89, 90, 91 | The ball in the outlane starts a wheel; one prize is a ball save | A [R2], B [R6] |
| Return (right outlane, 6) | Beat a Deadhead | Ball save | B [R1] |
| Double Trouble | A completed bank lights its own side's inlane (left bank → 2, right bank → 5); roll over it | 2x, again for 4x | A [R2 v0.84] |
| Un-Happy Hour | 5 ramp shots (71, or 34 + 35), +2 each time | Ramps score | B [R1, R7] |
| Drive Me Crazy | 5 orbit shots (32, 83), +2 each time | Orbits score | B [R1, R7] |
| Gar-Goils Gone Wild | All four of 45, 46, 74, 75, two rounds (up to four), then once more | Targets and orbits score | B [R1] |
| Freak Fryer / Gappa Angry | Switch hits: 150, then 25 more per level, five levels | Next house shot starts Gappa Angry | B [R1], A for the step of 25 [R2 v0.90] |
| Trailer Trash | Finish a haunt | Yellow house shot; each ramp raises it | A [R2] |
| Ball save after the crypt kick | - | 2 s by default, because the kick can go straight down the middle | A [R2 v0.90], C [R15] |

### What we saw on video (R5, frame by frame, 2026-12-21)

One player's machine, a few shots. It shows what does happen, not how often.

| # | Time | What happens |
|:--|:--|:--|
| V1 | 37:34 | A left orbit. The ball runs up past the trunk at 2254.4 s; the loop award comes; at 2256.05 s the display plays the "top lanes completed" award (the alligator) with 3X bonus, so the ball went through a top lane about 1.6 s after the shot. At 2256.9 s it rolls out of the pops right of the house, then down to the middle |
| V2 | 12:23 | A haunt starts from the house shot. When the intro ends (747.5 s) the pop area flashes within about 1 s, and the ball comes out right of the house at 750.1 s |
| V3 | 22:22 | A second haunt start. Intro ends 1345.4 s, pop area flashes from 1347.4 s, the ball comes out at the same spot at 1350.2 s |
| V4 | 37:48 | The back-door case the player describes: the stairs stand up from 2268.5 s and the ball is back in play below by 2275 s |

**Ball speed on the real machine, measured from V1.** The right-flipper shot at 2254.17 s, five frames 1/30 s apart, pixels
mapped to VPX units with 15 lamps and both flipper pivots (fit within 12 units): positions (440,1671), (381,1501), (328,1352),
(277,1209), (222,1055). Mean **49 VPX units per 10 ms = 2.6 m/s = 5.9 mph** (steps 54, 48, 46, 49; about +-10 %, one shot,
frame spacing assumed 1/30 s). Our own flipper shots over the same stretch: median 46, up to 56 with the ball half way down the
bat (933 shots in 122 logs, r8x to r9x). So our bat strength is in the right range. [measured]

### Counted on several machines (2026-12-21 evening)

Method: `../../references/how-pinball-plays.md`, "Settle it on video". The time is when the ball appears; open
`youtube.com/watch?v=<id>&t=<seconds>`. Pictures: `F:\Spike2\builder\research\how-pinball-plays\video\` on SERVER.

| # | What | Result | Where |
|:--|:--|:--|:--|
| V5 | A ball the house held (haunt start, or haunt end) is let go | **16 of 16 right**, four machines, over 63 into the pops. First seen just right of the stairs' top. It rolls: about 0.6 s to 63, first pop about 0.3 s later. Afterwards about 6 went down the right side, 5 toward the middle, 5 not followed | R5: 748, 1347. R18: 408, 505, 1012, 1088. R19: 100, 226, 368, 437, 554. R20: 489, 623, 1164, 1302, 1448 |
| V6 | Haunt started by the back door | 2 of 2 out the middle, under the raised stairs, after the stairs lamps blink | R20: 751, 1022 (display text at 731, 1002) |
| V7 | Trunk multiball start | **5 of 5 thrown up and right.** In our units 127,910 → 215,824 → 344,702 → 434,628 → 516,564; 30 to 40 units per 10 ms. Those places lie outside the mapped lamps: trust the direction | R5: 1892.9, 1894.2. R20: 2009.8, 2011.1. R21: 925.3 (a second ball not found) |
| V8 | House shot **not held** | **3 of 3 left**, all on one machine (R17): over the top, out of the left orbit lane about 1.2 s after entering the house, to the left flipper. At 1703 no haunt started. At 367 and 1550 the haunt did start, and its intro played with the ball already rolling | R17: 368.7, 1551.9, 1703 |

So the "several directions" Gary remembers are real: right when the house held the ball, left when it did not, middle after a back-door
start. Why R17's machine never holds it: Stern's readme says that with the house ramp diverter disabled the game gives the house lock's
awards at the ramp opto (43) instead [R2 v0.88]. That fits what the video shows; that this machine's diverter is disabled is our inference. [I]

(Corrected the same evening: a first version said 18 of 18 on five machines. It had counted a right-ramp and a left-ramp shot of R17 as
house balls.)

**Flippers and inlanes, on R18 and R19** (about 18.5 minutes of play scanned, 2026-12-21). Rest angle in the manual's drawing: 31.5 degrees below
the line through both pivots.

| # | What | Result | Where |
|:--|:--|:--|:--|
| V9 | Bat held up, degrees above the pivot line | **15 to 16.5**, about +-2. R19: left 14.2 to 15.2, right 16.2. R18: left 15.0 to 16.2, right 16.6 to 17.2. The same bats at rest read 31.7 to 34.9 below, so 0 to 3 more than the drawing | R19: 112.0, 112.2; rest 108. R18: 514.4, 522.4; rest 542.4 |
| V10 | Ball reaches a bat that is already held up | **From the inlane side 6 of 6 over the tip, and all 6 reached the other flipper** (none drained): 3 ramp returns, 2 slow balls that landed at the inlane's lower end, 1 fast ball through the inlane. A seventh crawled to 19 units short of the tip, then the player shot. **4 stayed**, all dropped onto the bat from the playfield. A slow ball that comes over the inlane's top without a ramp: not found | Over: R19 200.0, 516.8; R18 602.9, 1155.9, 1186.5, 532.7. Seventh: R18 679.3. Stayed: R19 118.5, 157.75, 805.5; R18 1243 |
| V11 | Ramp return, inlane switch to bat | The wire drops the ball at y 1420 to 1460, where it nearly stops for 0.3 to 0.5 s. Then **0.38 to 0.47 s** (middle 0.42, +-0.05) from the switch (y 1545) until its middle is level with the pivot, at 0.25 to 0.34 m/s. Along a held bat to the tip: 0.27 to 0.36 s | At the switch: R19 200.74, 517.45; R18 536.98, 603.57, 689.81, 1028.30, 1147.36 |
| V12 | Right ramp made: from which bat | **9 of 9 from the left bat**, three machines, the ball on its outer half or falling onto it. No backhand from the right bat among them, which fits Gary's "about 1 in 10" | The left bat's stroke: R18 534.86, 601.75, 1026.49, 1145.5, and 688.0 (ball on the left bat; the stroke is just after the last frame looked at); R17 1544.23, 1552.36, 1633.27; R19 198.69 (each good to about 0.07 s) |

So a ball that rolls over a held bat is right, but it should reach the other flipper, not the drain. Our raised bat
was 20 degrees, with no source, when this was measured: about 4 too steep.

### The haunts, as shot sequences

Only what a test needs: which shots, in which order. "House" ends almost every one. [R1; B], checked against [R2; A] where it names stages.

| Haunt | Shots |
|:--|:--|
| Night of the Living Dead | House; then any 4 shots; then the cellar |
| Teenagers from Outer Space | 3 different shots; then the right spinner (81, the orbit need not be completed); then the house |
| The Brain That Wouldn't Die | The white-flashing shot; house; 4 different shots; cellar; both ramps; house |
| The Manster | 5 shots; all six; house twice; both ramps; house |
| Manos: The Hands of Fate | One shot on the left, one on the right, house; house twice, then the red shot; house, 3 shots, cellar; the same again; house |
| The Werewolf of Washington | An orbit, then ramps and house as a combo, ended by the garage or crypt. Three times, then the house |
| Locked room (needs the key from the trunk) | Santa Claus, Giant Gila Monster (20 pop hits), Dracula, Eegah |

Gappa Angry locks one ball per stage, which makes it a full test of every lock [R2 v0.90; A]: house 54; both ramps, then
garage; both orbits and the house, then crypt; ramps, house and crypt, then trunk; five shots, then garage; then the cellar.

## 3. How the real parts behave (facts a build must respect)

- **The orbits are one path with a gate in it.** The ROM opens coil 19 on a plunge and after some hits on 83, and often shuts it
  the moment 32 closes: the ball has come round, so the gate's job is done. Measured in 133 of our own logs (builds r7x to
  r95, 2026-12-21); numbers in D6 and D13. [A]
- **A left orbit never gets the gate.** 432 hits on 32 in those logs, none opened it. Stern does not expect a left orbit to need it. [A]
- **The back door lies between the house's top exit and the left loop.** Stern counts a "sneak-in" only after a recent left
  loop or with no recent house shot [R2 v0.99]. So a ball the house throws out to the left can fall in too. [A, position I]
- **Every back-door and cellar ball leaves the same way:** stairs up, a warning, then coil 18 [R2 v0.90]. [A]
- **The garage target must not come up on a ball.** Stern limits how often it is raised, because balls got stuck behind it.
  It also considers raising it when a ball leaves either ramp (35, 71), leaves it down in multiball, and never raises it in a
  ball search [R2 v0.84, v0.86, v1.00]. [A]
  On early code a player saw the target rise under a ball and hold it for good [R15, 0:49]. [C]
- **A poor hit on the raised target leaves the ball trickling back down** toward the drain, not bouncing hard [R16, 23:05]. [C]
- **A hard hit can fail to drop the target.** One player shows it twice and says several Stern games do it [R5, 24:05 and 39:11]. [C]
- **The crypt kicker is aimed at the trunk targets, and is not exact.** Early machines missed often; later ones have a changed
  kicker [R5, R13]. Stern added a miss limit and a repeated "chaos kick" for a badly aligned one [R2 v0.93, v0.96]. [A]
- **Known places a real ball can stick:** on the spinner (a flip shakes it loose) [R5], behind the garage target [R2], and two
  balls in the crypt [R13]. A stick anywhere else is ours.
- **The orbits are the hard shots** [R7, R16]; **the left ramp is the easiest** (wide, not steep) [R5]. [B]
- **Backhands are normal here:** left ramp, crypt and house from the near flipper [R5, R9, R12, R4]. On the crypt it is the
  safe way: the forehand from the left flipper is the risky one [R5, 12:33 and 36:04]. [B]
- **The house gives the ball back in different places** [R11]: right when it was held (V5), left when it was not (V8). [B, video]
- **The house lock is a post that drops, not a kicker.** The manual gives coil 15 the up-down post assembly (5.16), and on video the ball
  rolls off slowly. [A, video]

## 4. Where our spec and tests disagreed (all 13 are built or tested by now)

Found by comparing `spec.json` on `claude/builder-m69` at `4678f51db` and the `suite` block. "Ours" is how it was **then**; the last column says
what became of it, checked against the spec and suite of r155m610. Most important first.

| # | Ours | The sources | What would settle it | State, 2026-12-22 |
|:--|:--|:--|:--|:--|
| **D1** | `left orbit` must do 32, 83, 81: all the way round and down past the spinner. The suite notes Gary: a left orbit that goes round comes out there | **A normal left orbit ends in the pops: 32, 63 or 64, 65-67** (video V1; [R5] says "normally" twice). At the right speed it drops in the back door. [R1] and [R6] confirm the back door. **p17 draws a passive gate across the top of the right orbit** (rod 800,125 to 867,55, pivot 867,55; `m6-mechs-notes.md`, position high confidence). `spec.json` has no part there. A gate that lets a ball through right to left and stops it left to right would drop left-orbit balls into the top lanes, exactly as the video shows | **Settled 2026-12-21.** Gary: go with the manual and the video. Model the gate; expect 63 or 64, then the pops | **Built (M6.9).** `TopRightGate` is the passive gate. The suite wants 32, 63 or 64, then the pops |
| **D2** | A released house ball (54, coil 15) appears at 55,200 in the left orbit | [R5] and [R11] say a ball the house keeps goes out to the **right**, into the pops. The lock's label is at x 545-600 and coil 15's at x 540-650, right of the stairs. Video V5: 16 of 16 held balls right; V8: 3 of 3 not held left. Gary: "it might sometimes go out in a multiple set of directions" | **Settled 2026-12-21 by the count.** Held: let it roll off to the right from rest, over 63 into the pops. Not held: left (D3) | **Built (M6.9).** Lock `House`, exit `HouseLockExit`. 12 of 12 held balls let go to the right into the pops (r152hs, real flips) |
| **D3** | Diverter DOWN = "rolls back down the stairs"; the shot stops at an invisible wall | [R4], [R5], [R8]: an unlit house ball is sent **left**, down the left orbit to the left flipper. Only a weak shot rolls back. Gary mentions both | **Settled 2026-12-21.** Gary confirms it goes left. Build the left exit from the stairs' top; expect 43 → 32 | **Built (M6.9).** `HouseDiverter`. 30 of 30 not-held balls went left over 32 (r152hs, real flips) |
| **D4** | No plunge test reaches the top lanes with the gate open. 350 ms falls back through the spinner, 375 ms goes in the back door | The top lanes are a skill shot and must have their own pull, between those two | Sweep 350-375 ms; expect 63 or 64 | **Done.** Plunge `d51g` wants 63 or 64; `d47g`, `d54g` and `d62g` cover soft, back door and full |
| **D5** | `launch_expect` is always 32 | True only when the ROM opened the gate. An unopened relaunch should end in the top lanes and pops | Make it depend on coil 19 | **Done.** `test.launch_ways` judges a launch by whether the game opened the gate |
| **D6** | `right orbit round` opens the gate itself; `right loop` passes at 81, 83 and height | The ROM opens the gate after 83 only sometimes: 72 of the 385 hits on 83 with the gate shut. We don't know the rule. With it shut, the ball belongs in 63/64 | Done (flipper check `right orbit, gate left to the game`). Real left-flipper shots on the M6.9 table (r111, cabinet, 2026-12-21): gate shut 5 of 5 into 63 and the pops, gate open 10 of 10 to 32. In that run the game kept it shut for the first five right orbits and opened it for the ten after them | **Done**, see left |
| **D7** | `house` expects 43 only | At game start the house is lit, so the first shot must do 43 → 54 | Expect 54 when mech 1 is UP | **Done.** The suite shoots the lit house at game start and wants 43, 54, then the pops |
| **D8** | The crypt is tested only from the left flipper, where the suite found almost no window | Players backhand it from the **right** flipper and call that the safe way | Add right-flipper crypt shots | **Done.** Suite shot `crypt backhand`, right flipper |
| **D9** | Left ramp only from the right, right ramp only from the left | Both can be backhanded | Add as "possible", not required | **Done.** Suite shots `left ramp backhand` and `right ramp backhand` |
| **D10** | The trunk takes a ball only from the ramp, with coil 10 on | A lucky bounce from the playfield also locks, with the lid shut. Stern has rules for it | Add an opening at playfield level that reaches 28 | **Done 2026-12-22.** `TrunkMouth` reaches 28, and only a ball that comes to rest in it locks: 0 of 14 balls at launch speed, before 20 of 58 (README, the trunk's lucky bounce). |
| **D11** | Trunk eject (coil 11) puts the ball on the ramp return, then the left inlane | On the stream someone says it kicks out toward the pop bumpers [R4, 22:13]. Video V7: 5 of 5 across the playfield toward the pops | **Settled 2026-12-21.** Kick about 50 degrees right of straight up, 30 to 40 units per 10 ms, nothing solid in the way | **Built (M6.9).** `TrunkExit`, 43 degrees plus or minus 3, speed 40 plus or minus 3 |
| **D12** | No shot tests target 68 | It opens and ends the game's final mode (a 30 s hurry-up on it first, the last jackpot at the end) [R2 v1.11.0; A], and is hit from the left flipper [R5]. One player with only this shot left had it within about 40 s [R18, 71:32 to 72:13; C] | Add a left-flipper shot at 68 | **Done.** Suite shot `for sale target`, left flipper. The way is about 12 wide, as drawn, so even a good aim misses often: README, "For Sale target, measured". Why it is hard: README, "For Sale target, measured" |
| **D13** | The ROM probe says the gate always stays open 3.117 s | It shuts early when 32 closes; the probe never closed 32. In 105 cases the gate shut within 0.15 s of 32 | Correct the note in `m6-rom-probe.md` | **Done.** The note in `m6-rom-probe.md` is corrected |

## 5. Sources

Read 2026-12-21. Full details and links are in `../../references/sources.md`.

| Mark | Source |
|:--|:--|
| R1 | Elvira's House of Horrors rulesheet, the Tilt Forums community wiki, now at pinballrulesheets.com. Based on code 1.01, so later changes are missing |
| R2 | Stern's own readme for this game, v0.83 to v1.13.0: `data/ELVIRA_X.XX-README.TXT` inside our ROM set `ehoh_113h.zip` |
| R3 | Stern's feature matrix (PDF) |
| R4 | Dead Flip reveal stream at Stern with Dennis Nordman (designer), Lyman Sheats (rules) and Greg Freres (art), captions |
| R5 | Alpha Bravo Pinball, game and rules overview, `2SdIZ-7Me9o`, captions and picture |
| R6 | Pinball Pursuit, tutorial, captions |
| R7 | Pride Pinball, tutorial 2022, captions |
| R8 | Kineticist / This Week in Pinball, deep dive |
| R9 | Stern Pinball, vault celebration stream, captions |
| R10 | Kineticist, community rules on the game page |
| R11 | Pinball Pursuit, review, captions |
| R12 | Mystery Pinball Theater 3000, gameplay with rules, captions |
| R13 | apzpins, one year later, captions |
| R14 | Dead Flip, code 0.96 game, captions |
| R15 | Arcade Hunters, code 0.85, captions |
| R16 | Gonzo's Pinball Flipperama, review and tour, captions |
| R17 | Outlaw Pinball, gameplay to the final wizard mode, `gRDb5X9I2I8`, picture |
| R18 | InsanityPinball, Wild Market Value complete, `55KlvUQZHic`, picture |
| R19 | SlapDrain, tutorial to Gappa Angry, `q5ngZGecHmE`, picture |
| R20 | Flip N Out Pinball, Blood Red Kiss edition stream, `vbqHZamIc8U`, captions and picture |
| R21 | Buffalo Pinball, stream of October 2019, `vKGq15fjCoA`, captions and picture |

Captions are machine-made: names and numbers in them can be wrong, so nothing rests on a caption's exact wording.

**Read and rejected:** a shop's strategy guide (cmkamusements.com) and Pinpedia's description. Both describe features the
game does not have, such as a "Crypt Multiball". **Could not open:** the owners' thread on Pinside and the IPDB page (both
refuse automated readers). The Pinside thread is worth a look by Gary: a search summary says owners discuss a one-way gate
beside the pops there, which is D1.
