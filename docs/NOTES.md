# Technical notes

## Why a game slows down, and what can be done

A Switch game advances its world once per displayed frame by a fixed amount. If the emulator shows 50 frames a second
instead of 60, the world runs at 83 % speed.

| Class | Engine behaviour | Fix |
|---|---|---|
| a | already uses measured time per frame | nothing; prove it by measurement |
| b | fixed step, but the step size or a "steps per frame" count is a variable | a patch that sets it each frame from measured time |
| c | logic and drawing locked together, no variable | only frame skipping inside the emulator can help |

Cheats cannot do this alone: the cheat format has no clock, and the emulator runs cheats on its own timer, not once per
game frame.

## Constraints an injected routine has to meet on these emulators

- The console clock (`nn::os::GetSystemTick`, 19.2 MHz) follows real time even when the emulator is slow or
  speed-limited. Keep the emulator option that ties the clock to the speed limit ("sync core speed") off.
- Patches are applied to the module image before the emulator rewrites system calls and clock reads for native-code mode,
  and that rewrite only scans the code section proper. A routine placed in the zero padding after the code must
  therefore not contain raw `svc` or `mrs` instructions; call the game's own import stub for `GetSystemTick` instead.
- In native-code mode code and read-only data really are read-only. A routine that keeps its variables inside the code
  section works in translated-code mode and freezes the game in native-code mode. Keep variables in unused writable
  bytes (the gap between the end of `.data` and `.bss`, or the unused tail of the last `.bss` page).
- Functions exported by `main` are not dead code even when nothing in `main` calls them: script modules import them.

## Per game

- **Smash Ultimate.** The main loop already runs `V/60` logic steps per pass and skips drawing when graphics are behind.
  On an emulator the loop does not pass exactly 60 times a second, and the game's own "one extra step" catch-up
  overshoots, so the unpatched game can run several percent too fast or drift, and at half speed under a 50 % speed
  limit. The patch times every pass and sets `V`; the native catch-up is switched off. Hooking the drawn frame
  instead of the loop pass over-corrects.
- **Legends Z-A.** The game has its own "dynamic" frame-time choice in steps of 1/60 s, normally off. Forcing it on rounds
  every frame by itself and runs 5-11 % fast at 30 fps; its frame timer under-reports when the emulator is slow. The patch
  keeps the mechanism but chooses the step from the real clock with the remainder carried over.
- **Legends: Arceus.** Frame time comes from a table indexed by the display interval plus a 1/30 s constant built in code
  in two engine functions. Camera turning is per frame and does not follow frame time.
- **Let's Go.** Same table mechanism, but changing it (or the three in-code 1/30 s constants) did not change movement.
- Engines that already use measured time per frame (most Unity titles, engines with a delta-time system) need no patch.
  Engines with logic and drawing locked together and no step variable are class c.
