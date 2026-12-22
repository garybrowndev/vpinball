# How pinball plays: what a right shot looks like, and how to find out why it isn't

For building and fixing tables. Find the symptom, read that element's section, then place the ball just before the trouble and
run only that (`Play-Test.ps1 -Scenario`). Numbers in brackets are rows of `sources.md`. Material values, flipper settings
and script recipes are in `../../vpx-table-author/shared/references/craft.md` and are not repeated here.

**How sure is it?**

| Mark | Means |
|:--|:--|
| **M** | measured by the source |
| **O** | measured by us, on our logs or on video; how is said beside it |
| **E** | an expert or the maker says so: designer, factory, tournament staff, service bulletin |
| **D** | described by a rulesheet, guide, hobby page or forum |
| **I** | our own inference. Test it before you build on it |

**Three habits that would have caught our worst misses:**
1. Write the title's `rules.md` first: every shot, its flipper, its switch order, where the ball returns (section 9).
2. Judge a guided path by how the ball travels it, not by where it ends. A bounced orbit can still reach its last switch.
3. For every place a ball can get into, know the way out before you test the way in.

## 1. Symptom table

| What you see | Most likely cause, in this order | First test |
|:--|:--|:--|
| An orbit ball bounces along instead of flowing round | A corner or a flat end stands in the path; two guides meet at an angle and chatter [11] E; a gate or its bracket in the lane (lesson 57) | Section 4 orbits: ball in the lane at the speed of table 2.2, read the first step that loses speed |
| An orbit comes out the wrong side, or goes round when it should drop into the top lanes | A gate is missing, faces the wrong way, or should be opened by the game | Look for the gate on the manual's figure; read the game's coil log for the gate; section 5, pattern 1 |
| An orbit drops into a hole behind | Too slow at the top, so it follows the floor; or the hole's catch is too wide or catches fast balls | Same shot at three speeds: slow may drop in, normal must pass |
| A ramp shot comes back down | Too slow; ramp too high or steep; it hits the entrance side wall and loses speed [37] D; the entrance flap throws it up into the bracket [97] E, [105] D | Section 4 ramps: straight up the middle at three speeds, then 15 units to each side |
| The ball jumps at a ramp entrance or off a ramp | A lip or an abrupt change of slope [105] D; a gap in the side; the table too steep or the bat too strong [116] D | Print height along the path; find the first point where it rises faster than the floor |
| A locked or held ball never comes out | The kicker works but something stands in its mouth (lesson 64); the kick is too weak; the kicker was switched on with the ball already inside it, so it never saw it [127] D | Print the ball's first samples after the coil fires, list every part within a ball's radius of the kick line |
| Balls stay in the pops | Gaps between caps smaller than a ball; no way out at the low side; a pocket between a cap, a post and a ramp [98] E | Ball at rest in the nest: it must get out by itself |
| A kick or the pops send the ball straight down the middle | Happens on real machines too: Stern cured one by adding a spring for the ball to bounce off at the pop exit [4] E | 20 exits; count where each ball crosses the flipper line |
| The ball stops where nothing is drawn | An invisible wall past the drawn edge (lessons 53, 35), a V between two parts, a flat top | Ball at rest there, then the same spot shifted 10 units each way |
| The ball stops along a guide | The guide is not steep enough to roll it off [30] E | Ball at rest against it, every 50 units: it must roll away |
| The ball rests on a guide or wire end | The end is flat or wide in the engine [126] D | Give the end a rounded or pointed top |
| The ball hops where the inlane guide meets the bat | Guide and bat are not in line, or there is a gap [81] E, [75] D | Slow and fast inlane rolls; the height must stay flat |
| A slow ball closes the switch and a fast one doesn't (or the reverse) | Real switches: an arm too high stops slow balls, too low misses fast ones [95] E. In VPX: the trigger is too small for the speed (I) | Slow and fast, in both directions |
| Flippers feel weak, far shots and steep ramps fail | On a real machine the end-of-stroke switch opens too early [95] E, [114] M; one guide says not on Data East, Sega and Stern games [113] E. In VPX: strength, or the torque settings | Exit speed against table 2.3 |
| The same shot goes somewhere else each time | Normal after a few bounces: an error grows about five times per bounce [149] D | Compare only the first switch; run it 5 times |
| Everything runs straight up and down, or floats sideways | Slope too steep, or too shallow [83] D, [81] E | Read the slope back from the built table: 6.5 |
| The table feels dead and stiff | Walls on VPX's default material (lesson 45); worn or hard rubber on a real one [85] D | Read the materials back from the built table |
| The game searches for balls or kicks for no reason | A ball rests where its switch does not stay closed [99] E; a ball is stuck | Ball at rest in every device: its switch must stay closed |

## 2. Numbers

### 2.1 Sizes and units

1 inch = 47.06 VPX units; 1 unit = 0.53975 mm [119] E. **Speeds are units per 10 ms** (`src/physics/physconst.h`):
10 = 1.2 mph, 20 = 2.4, 30 = 3.6, 40 = 4.8, 50 = 6.0.

| Thing | Real | VPX units | Source |
|:--|:--|:--|:--|
| Ball | 27 mm, 80 g steel | 50 across, mass 1 | [140] D, [121] E |
| Slope | 6.5°, the makers' own figure (Williams, Bally, Stern, Gottlieb) | 6.5 | [81, 106, 107, 108] E |
| 3-inch bat with rubber | 3⅛ in (calculated) | 147 in total: base radius + length + end radius | [118, 121] E |
| Flipper pivots | 6¾ in apart (6 13/16 to 7 on most 1990s Williams games) | 318 | [29, 30] E |
| Gap between bat tips | just over 2 in | just over 94 | [29] E |
| Bottom posts of the slings | 7¾ to 8½ in apart | 365 to 400 | [29] E |
| Any lane, narrowest | 1⅛ in; 1¼ in is better | 53; better 59 | [29] E |
| Side walls of a wide ramp mouth | curve of 12 to 18 in radius | 565 to 847 | [37] D |
| Flipper stroke | 25-30 ms up, about 60 ms back | - | [122] M |
| Raised bat, real Elvira | about 16° above the line through both pivots (14 to 17 measured, error about 2); whole stroke 48 to 51° | end angle about 74 | O: two machines on video, both bats (`titles/ehoh/rules.md`, V9) |
| End-of-stroke switch | opens the last 4.5 to 6° | - | [122] M |
| Pops | 8 hits back and forth in under half a second | - | [148] M |
| Ball search | after about 15 s without a switch; not while the ball is in the shooter lane or held on a bat | - | [106] E |

Elvira's bats are 20.6 + 116.5 + 11.8 = 149 units (118 in the middle until M7.1) and its pivots 316 apart, so both are right within 2 % (O). When someone says
"118 against 147", they are comparing the length setting with the total. What a new title starts from, and how it was measured: `flippers.md`.

### 2.2 How fast a ball is on its way up (use this to place test balls)

From 901 flipper shots in our logs (O; slope 6.5, playfield friction 0.22). A ball leaves the bat sliding and loses speed about
three times as fast as the slope alone explains, because it rubs until it rolls. The table fits the logs within 1 unit up to
900 units of travel. Beyond that it is calculated, and the only six shots we have there were faster (30 against 27).

| Leaves the bat at | after 400 up | after 800 | after 1200 | after 1600 |
|:--|:--|:--|:--|:--|
| 55 (hard) | 51 | 46 | 40 | 38 |
| 50 | 45 | 40 | 35 | 33 |
| 45 (normal) | 39 | 33 | 31 | 29 |
| 40 | 34 | 28 | 26 | 23 |
| 35 (weak) | 28 | 23 | 21 | 18 |

- Bat tips are near y 1700, so "800 up" is about y 900.
- **Set `roll` too:** a normal shot leaves the bat with 0, has about 0.5 after 400 units, and rolls fully (1) from about 850 up. A weak
  one rolls from 500 up, a hard one from 1250 (calculated). A test ball placed high up with no roll loses speed like a ball
  fresh off the bat, so it fails ramps a real shot makes.
- If the slope or friction changes, this table changes. Re-measure with `tools\decay2.py` in the folder named at the top of `sources.md`.

### 2.3 Real speeds, for comparison

| Shot | Speed | Source |
|:--|:--|:--|
| Real Elvira, right flipper to the left orbit | 49 units, 5.9 mph, about ±10 % | O: one shot, five video frames, mapped with 15 lamps and both pivots (`titles/ehoh/rules.md`) |
| Most flipper shots on real games | 5 mph or less, about 41 units | [33] M, by one hobbyist with free software |
| Our Elvira, all shots | median 46; from 40 (near the pivot) to 56 (half way down the bat) to 30 (near the tip) | O: 933 shots |
| Real Elvira, trunk kicker across the playfield | 30 to 40 units, about 4 to 5 mph | O: two balls on one video; the place is outside the mapped lamps, so rough |
| Real Elvira, ball let go by the house's post | rolls off: 3 to 4 units on average over its first 0.6 s | O: one video, time from the lock to the top lane |
| Real Elvira, ramp ball from the inlane switch to the bat | the wire drops it at the inlane's top, where it nearly stops; then 0.38 to 0.47 s; 5 to 6 units (0.25 to 0.34 m/s) just before the bat | O: seven balls, two machines (V11) |
| Fastest balls | not flipper shots: kickbacks, slings, pops, slap saves | [33] D |

On one real game, The Shadow, a shot and its neighbour were 8 ms of flip timing apart [33] M. A shot window much narrower than that is
too tight, on our table or on theirs.

## 3. How a designer knows a shot is right

- **The test is whether it is fun to hit.** Stern's designers flip a bare board and ask that first; if it feels good, leave it
  [4, 18] E. We can't feel, so we measure what they feel: does it go in, does it keep its
  speed, does it come back where a player can use it.
- **Plan the feeds, not just the shots.** Keith Elwin prints the drawing and marks where every shot returns the ball. When two
  thirds of King Kong's shots fed the left flipper, he moved a ramp to feed the right [11] E.
- **Ask what a miss does.** Pat Lawlor: is it clunky, does it come back in the player's face [3] E.
- **Smooth means no joins.** Guides that meet make chatter and a duller shot [11] E. A curved guide should
  turn the ball without costing it much speed [138] D.
- **Curves get fixed on the first board.** If a ramp doesn't carry the ball smoothly, change the radius now
  [15] E. For us: change the curve in the spec before adding speed or changing the material.
- **Flow** is shots that connect, no holding the ball, and movement that looks natural [13] D. Wide ramps forgive;
  a shot barely wider than the ball feels tight [13] D.
- **A narrow entrance can be deliberate** [37] D. Don't widen a real shot because our tests miss it.
- **Drains should be shared** between left, right and middle. A game that drains down the middle with nothing to be done is bad
  [4] E.
- **The toy is placed first, the shots around it** [151] D. So the paths to and from the toy are the ones the designer
  cared about most. Check those first.
- Dennis Nordman (Elvira) favours elaborate ramps with dips and wiggles, and flow over stopping the ball [5] D.

## 4. Each element: what it should do, how to test it, what is wrong

Speeds are for the height where you place the ball, from table 2.2. "Three speeds" = weak, normal, hard. Run each case 3 to 5
times. Command form: `-Scenario 'name: x,y vx,vy roll 0.5 x5 expect 32 63'`.

### Orbits and loops

**Should:** hug the outer guide all the way, turn without a visible bounce, and close the rollovers in order. Then either come
out the other side or stop at a gate over the top lanes and pops. Which one depends on the game and often on the mode
(section 5).

| Test | Place | Expect | Wrong |
|:--|:--|:--|:--|
| Normal shot | In the lane, 850 up from the bat, straight along it, speed 33, roll 1 | Its switches in the order of `rules.md` | One step loses 40 % of the speed; the ball leaves the guide and returns; a switch out of order |
| Hard | same, 46, roll 0.7 | same, no jump | Leaves the playfield, bounces out of the lane |
| Weak | same, 23 | Rolls back out of the same lane, or into the hole the rules name | Stops anywhere |
| Down the lane | At the top, at rest or 5 down | Rolls out the bottom to where the rules say | Drops into the shooter lane, a sling or straight down the middle |
| Gate shut and open | Normal shot, without and with `gate` | Two different, stated ends | The same end both times: the gate does nothing |

**Read the path:** speed should fall smoothly. A single drop is a head-on hit: look at the part at that point. Several small drops
are a polygon with too few points or guides that don't line up. Our rule: 13° or less a segment (lesson 46).

### One-way and controlled gates

**Should:** let a ball through one way and stop it the other [32, 38] D. A controlled gate is opened by a coil and then
passes both ways. After any repair the wire must still swing freely [102] E.
- Find every gate on the manual's figure before building the top of a table. Elvira's page 17 shows a passive gate at the top
  right that our spec missed until its `rules.md` was written (D1).
- Test both directions at slow and normal speed. A slow ball must not balance on it (lesson 14).
- A coil-held gate has to be out of the ball's way when open, bracket included (lessons 44, 57).
- Watch the game open and shut it. Elvira opens it on a plunge and often shuts it as the ball closes the far rollover (O).

### Ramps

**Should:** take a ball that enters off-centre, carry a normal shot over the top with speed to spare, and always let a slow
ball roll out by its own weight [145] D. The exit drops the ball into its inlane, calmly.

| Test | Place | Expect | Wrong |
|:--|:--|:--|:--|
| Straight | Before the entrance, on the ramp's line, 33 with roll 1 | Entry and exit switch, then the inlane | Comes back; stops at the top |
| Off-centre | same, 15 left and 15 right; then 8° across | Mostly in | Every off-centre ball rejected: side wall ends or flap edges stand proud |
| Hard | 46 | Stays on | Hops at the entrance or flies off a curve |
| Weak | 23 | Rolls back out to a flipper, not into a pocket | Wedges under the entrance or stops on it |
| At rest on the ramp | Every 100 units along it | Rolls off one end | Stops: a flat or a dip |
| Playfield ball under it | Roll a ball under each raised part and at each low edge | Passes, or is turned away | Wedges where the floor is lower than a ball (50) |

- Hopping has a known mechanism: a steel flap that flexes into a kicker [105] D. In VPX the same picture comes from a lip or a
  sudden change of slope.
- Real ramps lose balls over a gap in the rail or at a loose support [116] D.
- Heights are our weakest number. When a ramp stalls at its top, lower it inside its error before touching anything else (lesson 30).

### Inlanes, outlanes and the way to the bat

**Should:** an inlane hands the ball to the bat so that it can be trapped [28] E.
- The guide and the resting bat form one straight line [114] E. A guide 1 mm out can turn an easy feed into a sling hit
  [74] D.
- On real machines the ball hops at that joint when the guide is worn [75] D, and tournament staff shift guides to reduce it
  [81] E. Ours should not hop.
- A steeper inlane returns the ball faster [28] D.
- A gap in the divider between inlane and outlane lets a clean feed turn into a drain [28] D.
- **Test:** slow (2) and fast (14) down each inlane, and a ramp's drop into it. Expect the inlane switch, no height change, and
  the ball rolling along the bat. Then hold the bat up: the ball must go over its tip onto the other bat, not down between them. On
  two real Elviras 6 of 6 inlane balls did, slow, fast or off a ramp [188, 189] D. A held bat traps a ball that drops onto it from
  the playfield (4 of 4), or one that has nearly stopped near its base.
- A raised bat on those two machines is 14-17 degrees above the line through the pivots, a stroke of 48-51 degrees (error about 2)
  [188, 189] D.
- **Outlanes:** width is a difficulty setting, with adjustable posts [81, 142] E. Use the middle position unless the manual says.

### Flippers

- A ball at rest rolls down the bat the same way every time, so one point on the bat gives one shot [36] D. This is why our shot map
  works, and why a moving ball proves nothing about a shot.
- Later on the bat (nearer the tip) sends the ball further across to the far side [70] D.
- **Backhands** come off the part of the bat near the pivot. They are weaker and less exact, and easier for shots near the
  middle [35, 70] D. On Elvira they are the safe way into the crypt [177] D, so test them.
- **A held bat traps a ball that drops onto it or comes slowly near its base** [70] D. A ball that rolls in along the inlane, or a
  fast ramp feed, crosses to the other bat [35] D; counts in `titles/ehoh/rules.md`, V10. Don't raise the bat to stop it.
- A ball that meets a held bat should bounce only a little [78] E. In VPX too low an end-of-stroke torque makes the held
  bat springy [118, 122] E.
- A backhand that makes a fast orbit means the bat is too strong [122] E.
- **Test:** exit speed at 10, 30, 50, 70 and 90 % down the bat against 2.3. Then: cradle, drop catch, post pass. Post passes
  depend on where the sling sits, so they may be hard on some games [36] D.

### Pops

**Should:** be entered from above or the side, throw the ball about, and let it go at a known place. Every nest has named exits
(section 5, pattern 6).
- A pop fires when the ball tilts its skirt, on the lightest touch [43, 142] D, and throws the ball away from its middle.
- Test **the way out first**: ball at rest at every point of the nest on a 20-unit grid, with the bumpers' force at 0 in a test build if
  you can. Every one must get out. (The suite's drop sweep uses a 70-unit grid: too coarse to find a pocket here.)
- Then on: 20 entries at speed 5 to 15. Expect several hits, an exit within about 10 s (I), through the named exits.
- Check the gap between caps against the ball: 50 or more, drawn cap size (lesson 39).
- A factory bulletin exists for a ball caught between a pop cap and a ramp: the guide beside it was 3/16 in short [98] E. Small
  parts near pops matter. If the manual draws a rail there, build it.
- Too steep an exit onto the middle is a fault designers fix [4] E, though some put pops there on purpose [5] D.

### Scoops, holes and kickers (VUKs)

**Should:** take the ball, keep its switch closed while the ball rests [99] E, and kick it to a flipper, or where one can catch it, never
straight down the middle [81, 142] E.

| Test | Expect | Wrong |
|:--|:--|:--|
| Shot at three speeds | Weak and normal go in; hard may rattle out on some games [52] D | A normal shot bounces out every time |
| Ball at rest in it | Switch stays closed; the game kicks it | Game kicks at once with no award, or never |
| 10 kicks | All leave; note where each crosses y 1500 | Any still within 50 units after 3 s |
| Second ball while one is inside | It goes away | It glances off the first and hangs up nearby [102] E |

- A kick from underground must lift the ball over whatever stands in front of it. Give the kicker its real height (lesson 64).
- In VPX a kicker grabs anything inside its circle. With a real hole in the mesh, use a small radius and a low hit height
  [131] D.
- Real kickers are not exact. A script can add about 2° and a little strength [121] E, after the exact kick works.

### Targets

- **Standup:** should bounce the ball off its face. Test square and at 30° from both flippers. It must not reach into a lane next to
  it. Targets low on the playfield are dangerous on real games too [76] D, so a fast return is not a bug.
- **Drop:** falls to a normal hit and stays down; a weak or edge hit may not drop it. Test raised, down, and the moment it rises. A
  ball resting on or behind a rising target is trapped: Stern limits how often Elvira's may rise for that reason [174] E.
- After a drop target falls, test the lane behind it as its own shot.

### Spinners

Light touch spins it, it hardly slows the ball, and it counts both ways (I). A ball can rest on one: players free it with a flip [177] D.
Test slow up, slow down and fast up. If a slow ball stops on it, it is a trap for us too.

### Slings

Fire when the band is pushed, anywhere between the posts, and drive the ball across. The band meets the ball at mid-height and the
kick is a full stroke, however short the touch [144] D. Test at the middle, near each post, and rolling slowly down the face: a real sensitive
sling fires even then [76] D. Too strong sends the ball straight out the far outlane; Elwin called his own Jurassic Park slings too
evil [12] E.

### Plunger and shooter lane

- On most games the strength chooses the skill shot (section 5, pattern 4), so each named strength needs its own test and its own
  expected switches. The steps between them are small: sweep the pull in 25 ms steps.
- The ball must sit centred on the plunger. Off-centre gives a weak, rattling launch [115] D.
- A ball that comes back must rest on the plunger again and launch again.
- Separate what the player's plunge does from what an automatic launch does. The game may open a gate for only one of them.

### Diverters, posts and locks

- List each position, what sends it there, and where the ball goes in each. Test the ball in every position.
- A post that holds a ball must hold it at rest and at speed 10, and release it into a clear path.
- Locks: one ball, then two, then three. The switches close in order and stay closed. On release every ball leaves, and the last one
  leaves by itself.
- Test a ball arriving when the lock is full. The rules say where it goes.

## 5. Patterns across games

From 22 rulesheets of other games and the Elvira sources. Use them as a first guess for a new title, then find the source for that game.

1. **An orbit is caught over the top lanes and pops unless something opens the way.** Attack from Mars and Monster Bash do it with
   controlled gates [54, 55], Indiana Jones with a gate at the top that depends on the mode [58], Arabian Nights, Theatre of
   Magic and Scared Stiff with a diverter [49, 60, 61]. On Elvira and the Party Monsters the right orbit always ends in the lanes
   [48]; on Star Trek TNG it usually ends in the pops [59]. The resting state differs: Medieval Madness and Theatre of Magic let the ball go
   round unless a mode wants it [53, 60]. So the question for each game is "which is normal, and what changes it". 9 games, D.
2. **Every ramp has one return, always the same inlane or flipper**, but which side differs. Attack from Mars: left ramp to the left
   flipper, right to the right [54]. Scared Stiff and Party Monsters: each to the opposite side [48, 49]. D.
3. **A weak shot has its own place to go.** Scared Stiff's weak left orbit falls onto a switch that pays [49]. Monster Bash's weak left
   ramp rolls back into the right sling, its weak right ramp to the left flipper [55]. Arabian Nights' weak ramp falls into the pops or a
   secret lock [61]. Theatre of Magic's weak left lane falls into the top lanes [60]. Medieval Madness has a moat that returns the ball to the left
   flipper [53]. An Elvira orbit at just the wrong speed falls in the back door [173]. 6 games, D. So test every shot weak, not only normal.
4. **Plunge strength picks the prize.** White Water, The Addams Family, Arabian Nights, Twilight Zone, Funhouse, Godzilla and Elvira
   [51, 52, 56, 57, 61, 63, 176]. Too hard and too soft are both real outcomes with a stated end. 7 games, D.
5. **Holding the left flipper at the plunge changes the path** for a second, better skill shot: a gate opens on Attack from Mars, a post
   drops on Metallica, and the ball goes round the orbit on Medieval Madness and Iron Maiden [53, 54, 66, 67]. 4 games, D.
6. **Pops have few exits, and rulesheets name them.** Attack from Mars: below into a scoop, or between the right two into the right loop
   [54]. Indiana Jones: up through the lanes, down the left orbit, or the captive-ball lane [58]. Theatre of Magic: only the right orbit's
   entrance [60]. Elvira: right of the house (O, video). 4 games.
7. **Kicks aim at a flipper.** Addams Family: chair to the left flipper, swamp to the right [56]. Twilight Zone: the middle of the lower right bat, when
   adjusted properly [57]. A weak kick is a known drain: Party Monsters' skull [48]. D.
8. **Toys change the path in stages**: closed, open, bash, open. Each stage needs its own test. Elvira's crypt [173, 175], D and E.

## 6. Reading a path

What the printed path says before you look at any picture:

| In the path | Means |
|:--|:--|
| Speed falls smoothly, heading steady | Free roll. Compare with table 2.2 |
| One step loses 40 % or more | Head-on hit. The part is within 25 units of that point |
| Heading turns a little at each step, speed kept | Riding a guide: good |
| Heading flips across the lane, more than twice | Rattling between walls: entry angle, lane too wide, or a proud post |
| Heading changes where nothing is drawn | Invisible part, or the underside of a ramp |
| Height above 25 where no ramp is | A hop: look one step back for a lip, a target top or a wall edge |
| Speed near 0, then the same spot again next run | A pocket. Two parts make a V, or a flat top |
| Same start, different first hit | The start is not exact: spin, a moving bat, the game's timing |
| Same first hit, different end | Normal. Judge the first hit, and count the ends over 20 runs |

**A wrong lane shows itself early.** Before any test: the lane is at least 53 wide all along; its arrow insert points into it; its
rollover lies inside it; both its ends lead somewhere named in `rules.md`. An error in any of these is a drawing misread, not a
physics problem (lesson 26).

**A bad feed shows at y 1450.** Record x, speed and direction there for every return. Good: inside an inlane, or rolling toward a bat
slower than about 20 (I). Bad: between the bats, an outlane, or fast across a sling.

## 7. How to find the cause

1. **Say what should happen**, with its source, in one line. If you can't, go back to `rules.md`. Several of our test failures were wrong expectations
   (D1 to D9 in Elvira's `rules.md`).
2. **Take the first wrong step** on the logged path, not the last. Everything after it is a consequence.
3. **Recreate only that**: position, speed and roll just before it, 3 to 5 times.
4. **List every part within 60 units** of that point, visible or not, with heights. Include raised parts' undersides and brackets.
5. **Change one thing.** Order: position from the drawing, then shape (join, corner, end), then size, then height, then material, then
   strength. Strength last: more power hides a bad shape. Weak real mechanisms are nearly always mechanical, not the coil
   [103, 113] E.
6. **Run it again, then the neighbours**: the same spot weak and hard, and the other shots that cross it.
7. **Prove it with real flipper shots**, then stop.

**When sources disagree** about a path, this order settled Elvira's:
1. What the game's own code does: its readme, and which switch opens or shuts which coil in our logs.
2. The manual's figure, looked at directly.
3. Video of the real machine, frame by frame, on more than one machine: "Settle it on video" below. VPX's own experts tune
   against video too [122] E.
4. A player who shows the shot while describing it.
5. Rulesheets, then memory, ours or anyone's. Tell the person whose memory it contradicts, with the evidence; don't just overrule it.

### Settle it on video

Use it when sources disagree, when a document is silent, or when someone remembers it differently. It answers "which way, how fast, how
often", with times anyone can check. It settled three Elvira questions in one evening (O): a house ball that was held leaves right, 16 of
16 on four machines; one that was not held goes left, 3 of 3 on a fifth; the trunk throws its balls across the playfield, 5 of 5 on three.

1. **Pick videos by their picture.** Search "<title> gameplay", "stream", "tournament". You need the whole playfield from above and the game's
   display in the same picture. Take at least three different machines: one machine can be out of level or broken.
2. **Find the moments.** Captions give multiball starts. The display gives the rest: Elvira's bottom bar goes dark in every mode intro, so
   `VB.scan` finds them by itself. No captions or bar: look at `VB.sheet` of the display only.
3. **Make a time-slice picture** (`VB.slice`): time runs right, the playfield's length runs down, one strip per band across. A ball is a
   slanted line, a lamp flash an upright bar, a blinking insert a dashed level line. It shows balls you can't see by eye in a dark corner.
4. **Check that the event is the one you mean.** Read the display just before it. Two of our "house releases" said "back door sneak-in": those
   balls never were in the house, and came out somewhere else.
5. **Draw the path of every event you count** (`VB.trail`), or look at its frames. A time-slice says when and how high, not which lane: we
   first counted a left-ramp shot, a right-ramp shot and a later flipper shot as house balls, sent the count out, and had to correct it.
   The path from the shot to the place the ball comes back must be in the pictures. If a lamp flash hides it, the event doesn't count.
6. **Take the odd machine seriously.** One machine sent every house ball left. That was no error: its house never held the ball, and
   Stern's readme says the game gives the award anyway when the diverter is disabled. The odd case showed what the direction depends on.
7. **For units and speed,** read 8 or more lamps and both pivots off one frame and run `video_to_vpx.py`. The same file takes the ends of
   the bats (`VB.bats`) and prints their angles. Measure the bat at rest too: the manual gives that angle, so it shows the error.
8. **Count, and give the count:** "16 of 16 right, four machines", with a link and second for each. Say what you did not see.

Limits: 480p is enough for a path; speed needs 720p. Positions outside the lamps you mapped are extrapolated. From above you can't see
height, and a raised ball looks shifted. A machine on video may be badly set up, so one odd ball proves nothing.
Tools: `scripts/video_ball.js` (runs in the video's page, downloads nothing) and `scripts/video_to_vpx.py`. Run one job at a time: with four
at once SERVER stood at 100 % and its VPX test copies, which run at lower priority, would have lost their timing. Keep pictures
of other people's videos on SERVER, not in the repo.

A shop's guide and a database page described features Elvira doesn't have. Check any web page about a game against the manual before
using it.

## 8. How factories test, and what that means for us

| Factory step | Source | Ours |
|:--|:--|:--|
| Paper cut-outs and CAD, feeds drawn on | [11, 15] E | `rules.md`, with the return of every shot |
| Bare board with flippers, slings and guides only, to try the shots | [151] D | Flat geometry first, `-Scenario` for each shot |
| Patch the same board: plug, move, try again | [151] D | One change per run, minutes each |
| The board's test list: shot geometry, airborne balls, stuck balls, mechanisms | [166] D | Shot map; hop check; drop sweep; each lock and toy |
| Others play it and complain | [15] E | Gary's play, with exact shots to try |
| 10 to 15 prototypes: one or two to the programmer, several on location | [151] D | Several test copies at once |
| A ball shot at a part, or a ramp cycled, a million times | [4] E | 20 or more cycles of every kick and lock |
| A camera over the game in test; designers rewatch what went wrong | [156] D | Logged paths and screenshots: read them every run |
| Playfield tested alone, then again in the cabinet | [153, 155] D | SERVER, then the cabinet |
| (Not a factory) Tournament staff played over 5,000 games to tune one event | [77] E | A long unattended run finds what a list doesn't |

Problems still reach customers: ball traps beside ramps, pops and saucers are the classic service bulletin
[98, 100, 101, 102] E. The fix is nearly always a small guide, pin or piece of foam. So every small rail in the manual is
there for a reason.

**Two counts worth keeping for a whole table** (I, from [4, 11]):
- **Feed balance:** of all made shots, how many return left and right. Two thirds to one side was a fault to Elwin.
- **Drain balance:** left outlane, right outlane, middle. If one is far above the others in a long run, find the feed that causes it.

## 9. Before modelling: the title's `rules.md`

1. **The game's readme.** Stern's SPIKE 2 sets carry it: `data/*README*.TXT` inside the ROM zip (all 15 zips in
   `F:\Spike2\roms-*`, 13 titles, 2026-12-21; the three Chicago Gaming remakes have none). Search it for: gate, loop, orbit, ramp, lock, diverter, drop target,
   stuck, search, kick, plunge.
   Its attract mode can show Stern's own tutorials, with arrows on the playfield (The Munsters does): `vpmu_view --frames` saves them.
2. A community rulesheet, two tutorials that show the playfield, and the maker's feature list. Captions are enough for the rules; for
   paths use "Settle it on video" (section 7).
3. **One row per shot:** flipper, switches in order, what must be hit first, where it returns, source and trust. Add a row for weak, normal
   and hard where they differ, and one for each plunge strength.
4. **One row per device:** what qualifies it, which coil or motor answers, how it lets go.
5. **Every gate, post and small rail** on the manual's figures, with what it is for. "Unknown" is an answer; leaving it out is not.
6. Compare with the spec and list the disagreements. Settle them as in section 7.

**Qualifying a device in a test:** close the switches the rules name (`after 25 26 27 wait 4`), check the coil or motor answered, then place
the ball. Test the unqualified case too: a trunk that swallows every ball is as wrong as one that never opens.

## 10. What we don't know

- In all our sources we found no measured bounce values for steel or plastic guides, rolling resistance, orbit or ramp losses, plunger
  speeds, or gate and kicker forces. The VPX rubber curve is the only measured bounce data we found [118, 121] M.
- We found no designer giving a shot angle, a ramp width or a ball speed in numbers.
- Our real-machine speed is one shot on one video. Three or four more, from both flippers, would make it a proper reference.
- VPX plays easier than a real machine even with good physics [130] E. A window that is wide on ours may be narrow on theirs.
