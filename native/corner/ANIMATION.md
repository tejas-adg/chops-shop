# Animation state matrix

The reference is [Chop’s Shop v1.1.2](https://github.com/tejas-adg/chops-shop/releases/tag/v1.1.2) at `d4b4484f47388b460ee87ba40f85cd5dd4a414e6`. The native client builds over the Sky preview at `3aad6d723117d0541f35a3d1465ee637edfdeb59`. The tables and tests here use the public release as their reference. See [Chop Comes Home](https://github.com/tejas-adg/chops-shop/wiki/v2-Progress-Chop-Comes-Home) for the separate visual comparison and its limits.

## How to read the matrix

| File | Question it answers |
| --- | --- |
| [Animation state matrix](animation-state-matrix.tsv) | Which beat ends, what can follow, under what guard, how long it lasts, what it changes, and how interruption or retry works |
| [Routes](routes.tsv) | What each of the 900 ordinary numeric selections and the nap actually do, including an unforced witness for each |
| [Successors](successors.tsv) | Which activity can follow which, with a natural seed and the first integer microsecond of the new outing |
| [Entry witnesses](tests/entries.tsv) | Which route and retained beat each of 798 different ambient starts uses |
| [Autonomous schedule](tests/schedule.tsv) | The first 32 choices per seed for seeds 0 through 255 |
| [Successive outings](tests/history.tsv) | Which histories exercise both directions, limits and persistent changes |
| [Raster and state digests](tests/release.tsv) | The independent release expectations at 40 ms intervals |

A beat is one timed part of an outing. The same sitting pose can be the end of a walk, a wait for a ball, or a quiet gap. Its position in the outing matters. The matrix therefore identifies a beat by section, name and one-based position, followed by pose and optional visible action. It has **191 distinct beats, 460 timed edges, seven route choices, 24 join points and 12 lifecycle or control entries**. A join point can belong to many complete outings. Repeating an outing never requires repainting the room from a clean initial state.

For an ordinary row, the event fires when elapsed time reaches the end of the source beat. The two witness columns give the first covered microsecond and the first microsecond after that beat, using the named test with seed 42. A scheduler choice takes zero scene time. Non-timed controls use dashes in the witness columns. The `corner-matrix` test checks both sides of each timed handoff, verifies each retained pose and replays every listed unforced route and activity pair. Durations in the route table are observations from the stated reset, including the quiet gap. Travel distance and the previous room can change them.

## Choosing and resuming an outing

An ordinary outing has one of six approaches, one of 25 activities and one of six exits. All 900 combinations have an exact 25 Hz release raster trace and a separate natural scheduler witness. The nap is its own sequence. The six named scripts use the existing release demos.

| Approach | Sequence before the activity |
| --- | --- |
| Direct | Stand, walk, look at the destination |
| Nose led | Walk partway, sniff, scratch, finish the walk and look |
| Warm up | Stretch, trot to the approach point, walk in and look |
| Detour | Walk away, look, sit, return and look |
| Cautious | Walk near the destination, look, back up, stand, approach and look |
| Pounce | Bow, dash, shake, walk in and look |

The home exit walks home and sits. Shake-off shakes, trots to the sofa and looks back. Back-away faces the previous object while stepping away, looks, walks and stands. Zoomies bows, dashes to the other side, looks back and walks home to sit. Window-check pauses, walks to the window, sits and stargazes. Lounge scratches, walks to the sofa, yawns and curls up awake. Each ordinary exit is followed by 2.3–6 seconds of quiet sitting.

The planner honors an explicit test script first. Otherwise it checks the nap deadline at an outing boundary. The first deadline is 175–245 seconds after the origin. The next deadline is 175–245 seconds beyond the complete nap outing. A nap walks to bed, yawns, settles, curls for **310 seconds**, stirs, stretches and walks home. The previous awake activity is retained through sleep.

When no nap is due, an eligible spill requires a different previous awake activity, more than 330 seconds since the last spill started, and a random draw below 0.053. Normal selection excludes both the previous awake activity and the spill. Across 256 fixed seeds the reference produced 8,192 outings, 768 of them naps. All 650 ordered pairs between *different* members of the 26 activities including sleep occurred. There is no immediate autonomous repeat. Deliberate test sequences can repeat an activity.

The autonomous regression compares 16,128 release states and 32,256 room rasters. Each seed starts at zero with a second paint at 40 ms. For each of the following 31 changes, the test checks both sides at the first new microsecond and the one just before it. It also renders the room 40 ms before and after that boundary. This samples all 650 ordered activity pairs under the actual scheduler, including room state inherited through sleep.

Live entry chooses one of 13 quiet action points or, on the moving branch, an eligible approach leg of at least 20 art pixels in one of five longer outings. There are 11 different approach legs that qualify across the six approaches. The room starts 12–62% of the way through the retained beat, continuing its suffix and object state. The entry fixture distinguishes 468 resting and 330 moving cases by route and beat. It samples a seed for each case. It does not exhaust all fractional offsets or random numbers.

The optional entrance freezes that chosen posture, reveals the sky and room, drops the dog from 2.13 to 3.15 seconds and squashes and recovers until 3.77 seconds. The moving light fades by 4.30 seconds. Ordinary motion resumes at 3.77 seconds. The model can cancel the entrance before ordinary motion begins, as in the release interruption path. Tests cover early, middle and late cancellation. No system event is bound in this preview.

## What persists

| Object | Initial value and range | What the outgoing frame exposes |
| --- | --- | --- |
| Bowl | x = 235, range 217–258 | A slide moves Chop and the bowl together and stores the new position |
| Lamp | x = 303, range 286–318, on | Sliding preserves the switch. The switch changes at 54% of its 1.14 s gesture |
| Flowerpot | x = 382, range 372–392 | The plant and its insects follow the pot. Sliding stores the endpoint |
| Radio | Off | Tuning changes the LED and notes at 60% of 1.45 s. Synthetic display levels are separate |
| Window shade | Open | Its persisted value reverses at 60% of 1.58 s while the fabric keeps moving continuously |
| Ball | Free at (89,44) | One owner at a time. A free point, the muzzle, a flight, a bowl landing or a retained floor site |

Travel uses the larger of the authored duration and the distance limit given in the matrix. A move can last longer when the previous outing left Chop farther away. The planner independently retains position, facing and each prop. Its future endpoint is never used to paint an earlier beat.

The release’s ball motion includes a 0.49 s lift, a separate carried pose, aim, a 0.34 s release, then tracking for the remainder of the flight. Flight lasts 1.05–3.15 seconds according to the distance. A dry ball lands, bounces again and rolls at 53%, 75% and 88% of the complete flight. A banked shot reflects at 59%. A wet shot ends at the current water surface. The splash lasts up to 0.68 seconds at impact and continues for up to 0.67 seconds of the rescue run, clipped by the actual run duration. A retrieval ends with a carried return and a 0.43 s set-down. A leave outing keeps its landing for the next game.

## Cases that depend on earlier outings

The `corner-history` test compares **13 continuous sequences** with the original painter and timeline at 29,805 regular 40 ms samples and 4,305 additional boundary samples. In a running sequence each outing inherits the preceding one’s room. Each boundary replay starts afresh and samples the same sequence sparsely. These checks exercise conditional paths inside the existing beats.

| Fixture | What to look for |
| --- | --- |
| `same-place` | All six approaches begin from the window and target it again. The direct walk can have zero distance. A detour from x = 26 goes to x = 62 before returning. |
| `blind-closed` | Pull the shade down, look at the window, raise the shade, look again. The first look retains the gesture with the glint hidden. |
| `dark-lamp-slide` | Switch off the light, slide the dark lamp and switch it on in its new location. |
| `plant-reverse`, `bowl-reverse` | Three consecutive moves change direction. The final splash targets the moved bowl. |
| `radio-repeat` | Tune on, leave the shelf, return and tune off. |
| `rescue-short`, `rescue-minimum` | A ball left near the bowl shortens the recovery dash. The second sequence reaches the 1.05 s flight floor and a 0.26 s dash. |
| `rescue-maximum` | Push the landing to x = 55 and move the bowl. The wet flight reaches the 3.15 s cap. |
| `bank-left`, `bank-right` | Three dry throws leave the ball on opposite sides of the room. Follow the rebound off each wall. |
| `redirect` | A dry landing would be too close after avoiding the bowl. The throw reverses by 41 pixels. |
| `leave-retrieve` | Leave the ball, fetch it, set it down, and repeat from there. |

For example, run `native/corner/preview-nested --dev-case 78,78,78,90 --dev-corner-seed 0` for the left rebound. Seed 8 uses the opposite wall.

## Observable activities and effects

Every trigger below is an autonomous choice or a test opening. The release’s separate information popup and desktop input are outside this visual pass.

| Activity | Visible sequence and effects |
| --- | --- |
| Window watch | Sit, follow the glint, yawn. Window highlights move while the shade is open |
| Couch settle | Press a cushion, step over, curl awake, look up |
| Bed turn | Sniff, turn, walk back, stretch and sit |
| Edge scan | Stop near the far edge, turn the head and keep watch |
| Bowl drink | Inspect the water, lap and shiver |
| Bowl drag | Drink, slide the bowl, watch the water settle, drink again |
| Bowl paw | Look in, splash with a paw, startle, shake dry |
| Lamp switch | Look up, reach, watch the changing shade and glow |
| Lamp move | Inspect the base, nudge it, stop at the new site |
| Plant scent | Sniff, stretch toward the flower and sniff again |
| Plant move | Check the pot, move it and sniff at its new site |
| Plant flies | Watch, bow, startle when a fly dodges, scratch |
| Ball fetch | Throw, follow a bounce, walk to the ball, retrieve and drop |
| Ball leave | Throw, wait, follow the ball and leave it there |
| Ball splash | Throw into the bowl, react, run over, retrieve, drip and return |
| Ball rebound | Bow to aim, bank off the side, trot over and retrieve |
| Duck squeak | Inspect, raise a paw, compress the duck, startle and listen |
| Radio tune | Look toward the shelf, reach, listen and tilt the head. Notes require the on state |
| Shade pull | Stretch, pull the blind down or up, watch it settle |
| Cushion toss | Inspect, toss, dodge, walk over, curl |
| Paper catch | Flutter from the shelf, trot, brace, catch, shake loose |
| Rug straighten | Sniff the curled end, pull, stretch and sit |
| Treat jar | Sniff, tip the jar, munch with crumbs, sit |
| Mote chase | Notice a speck, stalk, dash, react and watch it escape |
| Mirror double take | Lean in, change posture, recoil, check, approach again, greet and lose interest |

Chop uses 20 poses. Walking and carrying use an 18-pixel gait cycle, trotting uses 20 and dashing uses 24. Direction and position drive those cycles. Drinking, shaking and scratching use 2.4 cycles per second. Curling has a 3.8 s phase with a separate breathing silhouette and floating Z. Other poses use their beat duration. A glance, blink, ear, tail, muzzle, raised paw or held ball can change independently of the route. The wall, window twinkle, palm, bowl glint, flower and flies continue during holds.

The room is a 408 × 53 transparent Cairo image. At 1920 × 1080 and scale 1 it begins at (0,917) and expands threefold with nearest-neighbor filtering. The 1224 × 160 observation box starts at (0,916) so its first row also checks the seam. The first two wall rows are clear. The ten-row fade reaches full opacity without fading the foreground. The sky continues behind the fade.

The cached wall, floor, rug, shelf, picture, clock, radio shell and mirror come first. Lamp light goes behind the window, shade, bed, couch, rug fold, paper and jar. The signal, reflection, duck, lamp, plant and bowl follow. A free ball is behind the dog. The carried one is drawn at the muzzle. Small action accents follow the sprite, then splash droplets, then the optional display pulse. The entrance renders the dog above the dim layer so it can cross the room boundary.

### Limits and unreachable variants

- A test reset discards the active action and restores the initial room. A repeated time does not advance it. Late paints advance through all expired beats. Backward test times require reset. The release provides no command for arbitrary mid-action redirection, independent prop presets or individual poses.
- The display painter supports silent input, a 48-band signal and the exit pulse. This client exposes artificial levels and elapsed pulse time in test mode only. Live device monitoring, sound playback, power transitions and the wider dashboard are not part of this build.
- Rain-prefixed window effects and the duck’s roll or pounce predicates are present in the release painter. No authored route emits those distinct labels. The ordinary window and duck effects are exercised. No alternate action has been invented to reach these dormant predicates.
- The short-slide fallback cannot fire from legal prop coordinates. Motion is always toward the opposite bound, at least half the interval away. Even the narrowest interval leaves 10 pixels, and every requested distance is at least eight. The fallback requires a distance below five. Similarly, a reachable free ball has x ≥ 55, so the pickup guard for x < 29 cannot fire. These guards are retained for parity with the release.
- The original ASCII fallback, popup, pointer actions and unrelated desktop behaviors have no parity claim. Offscreen equality is a different measurement from compositor output. A stepped headless presentation makes no claim about physical display timing or a different renderer.
- The measured durations and seed witnesses apply to the specific release and test inputs. Discrete routes, poses, joins and activity pairs are covered. Continuous positions, every possible seed, every time instant and arbitrary histories of previous activities are not exhaustively enumerated.

## Regression commands

The default CTest suite checks the motion catalog, a shorter raster replay, scheduled transitions, ambient and entrance cases, display effects, the matrix, both Sky versions at four view sizes and cold-start exports. To compare the full regular raster catalog from the repository root, use the build path in the [preview instructions](README.md).

```sh
"$CORNER_BUILD/build/corner-art-test" native/corner/tests/release.tsv --full
```

There are 720,847 regular samples in 928 cases. Those cases are the 900 ordinary selections, six existing demos, a 16-outing revisit script, four unforced 20-outing sequences and 17 representative ambient starts. State hashes cover positions, flags, prop values, phases, pose and action. Pixel hashes cover all ordered 408 × 53 premultiplied BGRA frames. The default raster subset has 36,275 samples in 28 cases. An additional **92,593** probes cover beat boundaries, midpoints, switch times, ball rebounds and splash endpoints, including a microsecond on either side when possible. Regular and extra sample times are disjoint.

The optional release tools below run separately with CPython 3.14 and Pycairo on little-endian Ubuntu 26.04. Set `RELEASE` to a clean detached checkout at the exact v1.1.2 commit. They import only the original motion and drawing modules, require no display or desktop services, refuse a dirty GUI checkout and create fresh files. They neither launch the native program nor read user data.

```sh
checks="$(mktemp -d)"
for name in release schedule entries display history; do
  python3 -B "native/corner/tests/derive_$name.py" "$RELEASE" "$checks/$name.tsv"
  cmp "$checks/$name.tsv" "native/corner/tests/$name.tsv"
done
python3 -B native/corner/tests/derive_matrix.py "$RELEASE" "$checks/tables" --fixtures "$checks"
for table in routes successors animation-state-matrix; do
  cmp "$checks/tables/$table.tsv" "native/corner/$table.tsv"
done
python3 -B native/corner/tests/derive_release.py "$RELEASE" "$checks/edges.tsv" --probes
"$CORNER_BUILD/build/corner-art-test" "$checks/edges.tsv" --probes
```

The matrix generator measures beat order, times, joins and route witnesses. It adds reviewed descriptions of the guards, effects and test controls. Rebuilding those descriptions alone does not verify them. Run CTest after reproducing the tables.

The SHA-256 of `edges.tsv` is `46762b63c255ce35617fbc6718f423a8de6216aaadc44e607eb69d9f8241593a`. The standard release table is `46774c50da169bf313239442cf8ea88da307e37574f9f3228acfa51e73ed342e`. Compare the generated files before treating a change as a new expectation.

## Compositor checks

The optional [launcher test](README.md#check-the-nested-compositor) checks both headless and nested labwc startup. It verifies that only the nested Wayland compositor receives the buffer workaround. The test also checks 33 presentation replies on a 1920 × 1080 output at scale 1. It includes a repeated time, a mid-action reset, both sides of a lamp switch and a return from sleep.

The test checks the clock, output geometry, reset identifiers and the order of presentation replies. The separate offscreen tests compare rendered pixels. Neither test measures physical display cadence.
