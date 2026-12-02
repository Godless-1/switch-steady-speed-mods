# Steady game speed mods: results

Measured on one Android device with two emulators (Lichii and Eden), both in native-code CPU mode, speed limit
100 %, "sync core speed" off. Pass target: game time within 3 % of real time.

## 1. Super Smash Bros. Ultimate 13.0.5: fixed and verified on both emulators

Mod: `01006A800016E000/SteadySpeed`.

How speed is measured: during a timed match, every 12 s a screenshot and a read of the game's own
logic-step counter, with device timestamps. Correct speed = 60.0 logic steps per real second = match clock at 1.000 of
real time. The clock was checked against the counter: 1.000 clock second per 60 steps in every run.

| Emulator | Condition | Patch | Drawn fps | Logic steps/s (min-max) | Clock vs real time | Verdict |
|---|---|---|---|---|---|---|
| Lichii | normal | no | 55.9 | 64.6 | 1.076 | 7.6% too fast |
| Lichii | normal | yes | 56.5 | 59.9 (59.6-60.2) | 1.002 | pass |
| Lichii | speed limit 50% | no | 29.9 | 31.4 (31.2-31.8) | 0.524 | half speed |
| Lichii | speed limit 50% | yes | 29.8 | 59.0 (56.7-60.1) | 0.994 | pass |
| Eden | normal | no | 49.8 | 60.9 (55.3-64.8) | 1.016 | drifts +/-8% |
| Eden | normal | yes | 51.1 | 58.7 (56.3-60.4) | 0.978 | pass (2.2% slow) |
| Eden | speed limit 50% | no | 29.5 | 31.3 (31.1-31.4) | 0.530 | half speed |
| Eden | speed limit 50% | yes | 29.9 | 59.8 (59.2-60.1) | 0.996 | pass |

Findings:
- Unpatched Smash does not simply slow down with fps. It has its own frame skipping, which on these emulators
  overshoots (Lichii: 7.6% too fast) or drifts (Eden), and it falls to half speed when the emulator itself is slowed.
- With the patch the game holds 59-60 logic steps per second in every condition tested, down to 30 drawn fps.

5-minute runs with the patch (two matches each): Lichii 56.1 fps average, no audio dropouts, no crash; Eden 55.1 fps
average, no audio dropouts, no crash. Without the patch: Lichii 49.3, Eden 53.9. No fps loss, no new dropouts.

Harsher test ("slowed" = the emulator is frozen 30 ms out of every 60 ms, so real time keeps running while
the game cannot keep up):

| Emulator | Patch | Drawn fps | Logic steps/s | Clock vs real time |
|---|---|---|---|---|
| Lichii, slowed | no | 31.5 | 50.3 | 0.835 |
| Lichii, slowed | yes | 28.0 | 56.1 | 0.931 |
| Eden, slowed | no | 22.9 | 37.5 | 0.624 |
| Eden, slowed | yes | 23.2 | 52.4 | 0.894 |

With this kind of slowdown the patch is clearly better but outside 3 %: single passes longer than 66.7 ms are not caught up
(the 4-step cap). 8 CPUs at level 9 on The Great Cave Offensive (Lichii, 75 s each): 42.3 fps and 59.0 steps/s with the
patch, 38.6 fps and 58.9 steps/s without. In that scene drawing is the bottleneck and the game's own frame skipping already
holds speed; the patch changes nothing there.

## How the other games were measured

- Slowed condition: as above (freeze 30 ms of every 60 ms).
- "Time fed to the engine": the patch's own counters read from memory. This says what the engine is given, not what the
  game does with it, so each game also has an independent check from screen recordings with identical inputs:
  `period.py` (real seconds for one full camera turn) and `warp.py` (speed of one recording relative to a normal-speed
  recording of the same walk; a normal-vs-normal repeat gives the measurement error).

## 2. Pokemon Legends Z-A 2.0.2: fixed (within 3 % at normal speed; 5-9 % short under heavy slowdown)

Mod: `0100F43008C44000/SteadySpeed`.

| Emulator | Condition | Patch | Frames/s | Game time vs real time |
|---|---|---|---|---|
| Lichii | normal | no | 29.5 | 0.983 |
| Lichii | normal | yes | 28.1 | 0.979 |
| Lichii | slowed | no | 19.2 | 0.639 |
| Lichii | slowed | yes | 18.5 | 0.950 |
| Eden | normal | no | 29.1 | 0.971 |
| Eden | normal | yes | 29.1 | 1.004 |
| Eden | slowed | no | 14.7 | 0.489 |
| Eden | slowed | yes | 14.9 | 0.913 |

Independent check (camera turn, Lichii): about 3.0 s per turn at normal speed, 5.7 s slowed without the patch, 3.0 s
slowed with it. On Eden: 3.1 s normal, 5.5 s slowed without the patch; the slowed patched recording was too irregular to
read a turn time (best match 6.8 s for what is probably two turns).
Alternatives that were worse: the game's own dynamic mode forced on (`SteadySpeedCoarse`: 4.6-10.8 % too fast in normal play); an
exact version using the game's own frame timer (0.80 slowed on Lichii, because that timer under-reports).

5-minute runs with the patch: Lichii 28.3 fps average, no audio dropouts, no crash. Eden: one run of three crashed after
197 s and two finished (29.0 fps, no dropouts); two unpatched Eden runs gave one clean run and one crash with the same
signature (SIGSEGV in the emulator's graphics service thread, 298 s in). The crash is therefore an emulator fault that
also happens without the patch; an open Eden report describes the same kind of crash.

## 3. Pokemon Legends: Arceus 1.1.1: patch holds walking speed under slowdown

Mod: `01001F5010DFA000/SteadySpeed`.

| Emulator | Condition | Patch | Frames/s | Walking speed vs normal unpatched run (two runs) |
|---|---|---|---|---|
| Lichii | normal (repeat) | no | 30 | 1.00 |
| Lichii | slowed | no | 20-21 | 0.75, 0.75 |
| Lichii | normal | yes | 30 | 1.12 |
| Lichii | slowed | yes | 20 | 1.10, 1.10 |
| Eden | normal (repeat) | no | 30 | 1.01 |
| Eden | slowed | no | 14-17 | 0.29, 0.34 |
| Eden | normal | yes | 30 | 1.07 |
| Eden | slowed | yes | 14-17 | 0.99, 1.14 |

- Time fed to the engine with the patch: 1.004-1.008 of real time at normal speed, 0.986 (Lichii) and 0.968 (Eden) slowed.
- A test build feeding double time made walking 2.0-2.3 times faster, so the engine uses the patched value.
- Not explained: with the patch the walk reads 7-12 % faster than the unpatched normal run, although the time fed is within
  1 % of real time (unpatched normal play is itself 1.5 % slow at 29.5 fps). The walk test spreads by several percent, so
  this may be measurement error, but it is not proven to be within 3 %.
- Camera turning is per frame in this game (3.25 s per turn at 30 fps with or without the patch, slower in proportion to
  fps); the patch does not change that. Some other things may also be per frame (38 more places build 1/30 s in code).
- A dynamic frame-time patch that keeps its variables inside the code section freezes in native-code CPU mode, where code
  is read-only. This patch keeps them in unused writable memory.

5-minute runs with the patch: Lichii 30.1 fps average, Eden 29.3 fps average, no audio dropouts, no crash.

## 4. Pokemon Let's Go, Pikachu! 1.0.2: no proven effect

Two versions of the patch (frame-time table; then also three 1/30 s constants built in code) and a double-time test build
did not change walking speed (ratio 1.00-1.06 against the unpatched run), and the unpatched game did not measurably slow
in the walk test when slowed (1.04 at 24 fps). The test scene is a small room, so the walk test is weak here; the time fed
to the engine was 0.999. Conclusion: the value this patch controls does not drive movement. Kept as experimental only.

## 5. Limits of this approach

- Engines that already use measured time per frame need no patch.
- Games with logic and drawing locked together and no step variable cannot be fixed by a patch like these; only frame
  skipping inside the emulator would help. That is not part of this repo.
